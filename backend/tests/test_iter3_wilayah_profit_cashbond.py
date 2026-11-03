# Iteration 3: cashbond dashboard reset, multi-wilayah modal/saldo, wilayah filters, profit ledger type.
# All tests run in a throwaway copy workspace (TESTIT3X) and delete it at teardown. Main workspace is read-only.
import os
import pytest
import requests
from datetime import datetime
from zoneinfo import ZoneInfo

API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
CODE = "TESTIT3X"
TODAY = datetime.now(ZoneInfo("Asia/Jakarta")).date().isoformat()
H = lambda t: {"Authorization": f"Bearer {t}"}


def login(e, p, c=""):
    r = requests.post(f"{API}/auth/login", json={"email": e, "password": p, "access_code": c})
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="module")
def env():
    main = login("sarahhafia16@gmail.com", "Asgard@2026")
    for w in requests.get(f"{API}/workspaces", headers=H(main)).json():
        if w["access_code"] == CODE:
            requests.delete(f"{API}/workspaces/{w['id']}", headers=H(main))
    r = requests.post(f"{API}/workspaces", headers=H(main), json={
        "name": "TEST_IT3", "access_code": CODE, "admin_name": "TEST_Root3", "admin_email": "test_root3@x.com",
        "admin_password": "Test@1234", "copy_data": False})
    assert r.status_code == 200, r.text
    wid = r.json()["id"]
    t = login("test_root3@x.com", "Test@1234", CODE)
    M = ["dasbor", "pinjaman", "pembayaran", "laporan_keuangan", "laporan_petugas", "tabungan", "nasabah"]
    p = requests.post(f"{API}/users", headers=H(t), json={"name": "TEST_PetX", "email": "test_petx@x.com", "password": "Pet@1234",
                      "role": "petugas", "wilayah": "", "menus": M}).json()
    p2 = requests.post(f"{API}/users", headers=H(t), json={"name": "TEST_PetY", "email": "test_pety@x.com", "password": "Pet@1234",
                       "role": "petugas", "wilayah": "TEST_W3", "menus": M}).json()
    ctx = {"main": main, "wid": wid, "t": t, "pid": p["id"], "pid2": p2["id"]}
    yield ctx
    print("cleanup", requests.delete(f"{API}/workspaces/{wid}", headers=H(main)).status_code)


def dash(t):
    r = requests.get(f"{API}/dashboard", headers=H(t))
    assert r.status_code == 200, r.text
    return r.json()


def wrow(d, pid, w):
    return next((r for r in d["wilayah"] if r["petugas_id"] == pid and r["wilayah"] == w), None)


class TestCashbondReset:
    def test_setoran_confirm_reset(self, env):
        t = env["t"]
        r = requests.post(f"{API}/cashbond/setoran", headers=H(t), json={"petugas_id": env["pid2"], "amount": 3000000})
        assert r.status_code == 200
        per = r.json()["period_id"]
        d = dash(t)
        assert d["cashbond_petugas_modal"] == 3000000
        assert d["cashbond_petugas_sisa"] == 3000000
        # use part of it via cashbond nasabah
        lr = requests.post(f"{API}/loans", headers=H(t), json={"kind": "cashbond", "new_nasabah": {"name": "TEST_CbNas", "petugas_id": env["pid2"]},
                           "pokok": 1000000, "tenor": 10, "bunga_pct": 20, "cashbond_petugas_id": env["pid2"]})
        assert lr.status_code == 200, lr.text
        d = dash(t)
        assert d["cashbond_petugas_used"] == 1000000 and d["cashbond_petugas_sisa"] == 2000000
        c = requests.post(f"{API}/cashbond/periods/{per}/confirm", headers=H(t))
        assert c.status_code == 200
        d = dash(t)
        assert (d["cashbond_petugas_modal"], d["cashbond_petugas_used"], d["cashbond_petugas_sisa"]) == (0, 0, 0)
        # double confirm rejected
        assert requests.post(f"{API}/cashbond/periods/{per}/confirm", headers=H(t)).status_code == 400
        r2 = requests.post(f"{API}/cashbond/setoran", headers=H(t), json={"petugas_id": env["pid2"], "amount": 500000})
        assert r2.json()["period_id"] != per
        d = dash(t)
        assert d["cashbond_petugas_modal"] == 500000 and d["cashbond_petugas_sisa"] == 500000
        periods = requests.get(f"{API}/cashbond/periods", headers=H(t), params={"petugas_id": env["pid2"]}).json()
        assert len(periods) == 2 and periods[1]["period_no"] == 2


class TestMultiWilayah:
    def test_two_modals_separate_rows(self, env):
        t, pid = env["t"], env["pid"]
        for w, a in (("TEST_W1", 5000000), ("TEST_W2", 3000000)):
            r = requests.post(f"{API}/staff-modal", headers=H(t), json={"petugas_id": pid, "amount": a, "wilayah": w})
            assert r.status_code == 200
        d = dash(t)
        r1, r2 = wrow(d, pid, "TEST_W1"), wrow(d, pid, "TEST_W2")
        assert r1 and r2, d["wilayah"]
        assert r1["modal"] == 5000000 and r1["saldo"] == 5000000
        assert r2["modal"] == 3000000 and r2["saldo"] == 3000000
        users = requests.get(f"{API}/users", headers=H(t)).json()
        assert next(u for u in users if u["id"] == pid)["wilayah"] == "TEST_W1"  # primary not overwritten

    def test_loan_and_payment_affect_only_w1(self, env):
        t, pid = env["t"], env["pid"]
        lr = requests.post(f"{API}/loans", headers=H(t), json={"new_nasabah": {"name": "TEST_NasW1", "petugas_id": pid, "wilayah": "TEST_W1"},
                           "pokok": 1000000, "tenor": 10, "bunga_pct": 20, "adm_mode": "persen", "adm_value": 5})
        assert lr.status_code == 200, lr.text
        ln = lr.json()
        assert ln["angsuran"] == 120000 and ln["wilayah"] == "TEST_W1"
        env["loan_id"] = ln["id"]
        d = dash(t)
        r1, r2 = wrow(d, pid, "TEST_W1"), wrow(d, pid, "TEST_W2")
        assert r1["keluar"] == 1000000 and r1["masuk"] == 50000
        assert r1["saldo"] == 5000000 - 1000000 + 50000
        assert r2["saldo"] == 3000000 and r2["keluar"] == 0
        p = requests.post(f"{API}/payments", headers=H(t), json={"loan_id": ln["id"], "amount": 120000, "denda": 5000})
        assert p.status_code == 200, p.text
        assert p.json()["bunga_part"] == 20000
        d = dash(t)
        r1, r2 = wrow(d, pid, "TEST_W1"), wrow(d, pid, "TEST_W2")
        assert r1["saldo"] == 4050000 + 125000
        assert r2["saldo"] == 3000000
        # W2 nasabah loan
        lr2 = requests.post(f"{API}/loans", headers=H(t), json={"new_nasabah": {"name": "TEST_NasW2", "petugas_id": pid, "wilayah": "TEST_W2"},
                            "pokok": 400000, "tenor": 4, "bunga_pct": 0})
        assert lr2.status_code == 200
        d = dash(t)
        assert wrow(d, pid, "TEST_W2")["saldo"] == 2600000
        assert wrow(d, pid, "TEST_W1")["saldo"] == 4175000

    def test_petugas_scope_both_wilayah(self, env):
        tp = login("test_petx@x.com", "Pet@1234", CODE)
        names = {n["name"] for n in requests.get(f"{API}/nasabah", headers=H(tp)).json()}
        assert {"TEST_NasW1", "TEST_NasW2"} <= names
        assert "TEST_CbNas" not in names  # pid2 / TEST_W3
        me = requests.get(f"{API}/auth/me", headers=H(tp)).json()["user"]
        assert me["wilayahs"] == ["TEST_W1", "TEST_W2"]
        assert requests.get(f"{API}/wilayah", headers=H(tp)).json() == ["TEST_W1", "TEST_W2"]
        d = dash(tp)
        assert {r["wilayah"] for r in d["wilayah"]} == {"TEST_W1", "TEST_W2"}
        env["tp"] = tp


class TestFilters:
    def test_wilayah_list_root(self, env):
        r = requests.get(f"{API}/wilayah", headers=H(env["t"]))
        assert r.status_code == 200
        assert {"TEST_W1", "TEST_W2", "TEST_W3"} <= set(r.json())

    def test_ledger_wilayah_filter(self, env):
        t = env["t"]
        p = {"start": TODAY, "end": TODAY}
        rows = requests.get(f"{API}/ledger", headers=H(t), params={**p, "wilayah": "TEST_W1"}).json()["rows"]
        assert rows and all(r["wilayah"] == "TEST_W1" for r in rows)
        comb = requests.get(f"{API}/ledger", headers=H(t), params={**p, "wilayah": "TEST_W3", "petugas_id": env["pid"]}).json()
        assert comb["rows"] == []
        comb2 = requests.get(f"{API}/ledger", headers=H(t), params={**p, "wilayah": "TEST_W2", "petugas_id": env["pid"]}).json()
        assert comb2["rows"] and all(r["wilayah"] == "TEST_W2" and r["petugas_id"] == env["pid"] for r in comb2["rows"])
        # modal W2 in + pencairan W2 out
        assert comb2["saldo_akhir"] == 2600000

    def test_report_petugas_wilayah(self, env):
        t = env["t"]
        p = {"start": TODAY, "end": TODAY}
        s = requests.get(f"{API}/reports/petugas", headers=H(t), params={**p, "wilayah": "TEST_W2"}).json()
        ids = {u["id"] for u in s["summary"]}
        assert env["pid"] in ids and env["pid2"] not in ids
        me = next(u for u in s["summary"] if u["id"] == env["pid"])
        assert me["wilayahs"] == ["TEST_W1", "TEST_W2"]
        dd = requests.get(f"{API}/reports/petugas", headers=H(t), params={**p, "wilayah": "TEST_W2", "petugas_id": env["pid"]}).json()
        assert dd["detail"]["rows"] and all(r["wilayah"] == "TEST_W2" for r in dd["detail"]["rows"])

    def test_profit_type(self, env):
        t = env["t"]
        r = requests.get(f"{API}/ledger", headers=H(t), params={"start": TODAY, "end": TODAY, "type": "profit"}).json()
        types = {x["type"] for x in r["rows"]}
        assert types <= {"adm", "denda", "angsuran", "pelunasan_cepat", "pelunasan_topup"}
        bunga_rows = [x for x in r["rows"] if x["type_label"] == "Bunga (Profit)"]
        assert any(x["amount"] == 20000 for x in bunga_rows)
        assert all(x["direction"] == "in" for x in r["rows"])
        d = dash(t)
        assert r["saldo_akhir"] == d["profit"] == d["biaya_adm"] + d["bunga"] + d["denda"]
        # profit + wilayah combo
        rw = requests.get(f"{API}/ledger", headers=H(t), params={"start": TODAY, "end": TODAY, "type": "profit", "wilayah": "TEST_W1"}).json()
        assert rw["saldo_akhir"] == 50000 + 20000 + 5000

    def test_admin_pay_same_day_twice(self, env):
        t = env["t"]
        p = requests.post(f"{API}/payments", headers=H(t), json={"loan_id": env["loan_id"], "amount": 120000})
        assert p.status_code == 200

    def test_petugas_ledger_scope_wilayah(self, env):
        tp = env.get("tp") or login("test_petx@x.com", "Pet@1234", CODE)
        r = requests.get(f"{API}/ledger", headers=H(tp), params={"start": TODAY, "end": TODAY, "wilayah": "TEST_W3"}).json()
        assert r["rows"] == []
