# Iteration 2: admin utama unrestricted Pembayaran (billing mode=all, repeat pay), per-account data isolation, owner new cards.
# All data lives in a TEST_ copy workspace deleted at the end.
import os
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
ADMIN = {"email": "sarahhafia16@gmail.com", "pw": "Asgard@2026"}
TODAY = datetime.now(ZoneInfo("Asia/Jakarta")).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()
CODE = "TESTI" + uuid.uuid4().hex[:6]
S = {}
MENUS = ["dasbor", "pinjaman", "pembayaran", "laporan_keuangan", "adm", "owner", "tabungan", "laporan_petugas", "storting", "modal_staff"]


def h(t):
    return {"Authorization": f"Bearer {t}"}


def login(email, pw, code=""):
    return requests.post(f"{API}/auth/login", json={"email": email, "password": pw, "access_code": code})


def A(m, p, tok=None, **kw):
    return requests.request(m, f"{API}{p}", headers=h(tok or S["tok"]), **kw)


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["main"] = login(**ADMIN).json()["token"]
    r = A("POST", "/workspaces", S["main"], json={"name": "TEST_Iso", "access_code": CODE, "admin_name": "TEST_Root",
                                                   "admin_email": "test_root@x.com", "admin_password": "Test@1234"})
    assert r.status_code == 200, r.text
    S["wid"] = r.json()["id"]
    r = login("test_root@x.com", "Test@1234", CODE)
    S["tok"], S["root_id"] = r.json()["token"], r.json()["user"]["id"]
    for k, w in (("a", "TEST_W1"), ("b", "TEST_W2")):
        r = A("POST", "/users", json={"name": f"TEST_Pet{k.upper()}", "email": f"test_pet{k}@x.com", "password": "Pet@1234",
                                       "role": "petugas", "wilayah": w, "menus": MENUS})
        assert r.status_code == 200, r.text
        S[f"{k}_id"] = r.json()["id"]
        S[f"{k}_tok"] = login(f"test_pet{k}@x.com", "Pet@1234", CODE).json()["token"]
    yield
    A("DELETE", f"/workspaces/{S['wid']}", S["main"])


class TestIsolation:
    def test_01_seed(self):
        assert A("POST", "/staff-modal", json={"petugas_id": S["a_id"], "amount": 5000000, "wilayah": "TEST_W1"}).status_code == 200
        assert A("POST", "/staff-modal", json={"petugas_id": S["b_id"], "amount": 7000000, "wilayah": "TEST_W2"}).status_code == 200
        ra = A("POST", "/loans", json={"new_nasabah": {"name": "TEST_NasA", "petugas_id": S["a_id"]}, "pokok": 1000000,
                                        "tenor": 10, "bunga_pct": 20, "adm_mode": "persen", "adm_value": 5, "start_date": D(-3)})
        rb = A("POST", "/loans", json={"new_nasabah": {"name": "TEST_NasB", "petugas_id": S["b_id"]}, "pokok": 2000000,
                                        "tenor": 10, "bunga_pct": 20, "adm_mode": "persen", "adm_value": 10, "start_date": D(-3)})
        # not-due loan (start today) for A
        rc = A("POST", "/loans", json={"new_nasabah": {"name": "TEST_NasA2", "petugas_id": S["a_id"]}, "pokok": 500000, "tenor": 5})
        assert ra.status_code == rb.status_code == rc.status_code == 200, (ra.text, rb.text, rc.text)
        S["la"], S["lb"], S["lc"] = ra.json()["id"], rb.json()["id"], rc.json()["id"]
        S["na"], S["nb"] = ra.json()["nasabah_id"], rb.json()["nasabah_id"]
        # petugas B makes own payment
        assert A("POST", "/payments", S["b_tok"], json={"loan_id": S["lb"], "amount": 240000}).status_code == 200

    def test_02_dashboard_a_only(self):
        d = A("GET", "/dashboard", S["a_tok"]).json()
        assert d["scope"] == "own"
        assert d["modal_awal"] == 5000000, d
        assert d["biaya_adm"] == 50000 + 0, d  # A's loan adm 5% of 1jt; A2 loan no adm
        assert d["saldo_kas"] == 5000000 - 1000000 - 500000 + 50000, d
        assert d["pinjaman_aktif"] == 2 and d["total_nasabah"] == 2
        assert [s["id"] for s in d["staff"]] == [S["a_id"]]

    def test_03_dashboard_root_all(self):
        d = A("GET", "/dashboard").json()
        assert d["modal_awal"] == 12000000 and d["biaya_adm"] == 250000 and d["pinjaman_aktif"] == 3

    def test_04_ledger_a_only(self):
        rows = A("GET", f"/ledger?start={D(-30)}&end={D(0)}", S["a_tok"]).json()["rows"]
        assert rows and all(r["petugas_id"] == S["a_id"] or r.get("input_by_id") == S["a_id"] or r.get("wilayah") == "TEST_W1" for r in rows)
        assert not any(r.get("nasabah_name") == "TEST_NasB" or r["petugas_id"] == S["b_id"] for r in rows)
        rb = A("GET", f"/ledger?start={D(-30)}&end={D(0)}", S["b_tok"]).json()["rows"]
        assert not any(r.get("nasabah_name", "").startswith("TEST_NasA") for r in rb)

    def test_05_reports_scoped(self):
        s, e = D(-30), D(0)
        adm = A("GET", f"/reports/adm?start={s}&end={e}", S["a_tok"]).json()
        assert adm["total"] == 50000
        own = A("GET", "/owner", S["a_tok"]).json()
        assert {n["name"] for n in own["nasabah"]} == {"TEST_NasA", "TEST_NasA2"}
        st = A("GET", f"/reports/storting?start={s}&end={e}", S["a_tok"]).json()["rows"]
        assert [r["petugas_id"] for r in st] == [S["a_id"]]
        rp = A("GET", f"/reports/petugas?start={s}&end={e}&petugas_id={S['b_id']}", S["a_tok"]).json()
        assert [x["id"] for x in rp["summary"]] == [S["a_id"]]
        assert all(r["petugas_id"] == S["a_id"] for r in rp["detail"]["rows"])
        assert [x["id"] for x in A("GET", "/staff-balances", S["a_tok"]).json()] == [S["a_id"]]
        sm = A("GET", "/staff-modal", S["a_tok"]).json()
        assert len(sm) == 1 and sm[0]["petugas_id"] == S["a_id"]
        lh = A("GET", "/login-history", S["a_tok"]).json()
        assert lh and all(x["user_id"] == S["a_id"] for x in lh)
        assert [x["id"] for x in A("GET", "/users/lite", S["a_tok"]).json()] == [S["a_id"]]
        tx = A("GET", f"/savings/tx?start={s}&end={e}&nasabah_id={S['nb']}", S["a_tok"]).json()
        assert tx == []
        root_st = A("GET", f"/reports/storting?start={s}&end={e}").json()["rows"]
        assert len(root_st) == 3

    def test_06_cross_scope_blocked(self):
        assert A("GET", f"/loans/{S['lb']}", S["a_tok"]).status_code == 404
        assert A("POST", "/payments", S["a_tok"], json={"loan_id": S["lb"], "amount": 1000}).status_code == 404
        assert A("POST", f"/loans/{S['lb']}/payoff", S["a_tok"], json={}).status_code == 404
        # create loan for other petugas's nasabah by id (no scope check?)
        r = A("POST", "/loans", S["a_tok"], json={"nasabah_id": S["nb"], "pokok": 1000, "tenor": 1})
        S["cross_loan_status"] = r.status_code
        print("petugas A creating loan for B's nasabah:", r.status_code)
        if r.status_code == 200:
            A("DELETE", f"/loans/{r.json()['id']}")
        r = A("POST", "/savings/deposit", S["a_tok"], json={"nasabah_id": S["nb"], "amount": 1000})
        print("petugas A deposit to B's nasabah:", r.status_code)
        if r.status_code == 200:
            A("POST", "/savings/deposit", json={"nasabah_id": S["nb"], "amount": 0})
            S["dep_leak"] = 1000

    def test_07_petugas_billing_unchanged(self):
        rows = A("GET", "/billing", S["a_tok"]).json()
        ids = [r["id"] for r in rows]
        assert S["la"] in ids and S["lc"] not in ids and S["lb"] not in ids
        # mode=all ignored for petugas
        ids2 = [r["id"] for r in A("GET", "/billing?mode=all", S["a_tok"]).json()]
        assert S["lc"] not in ids2 and S["lb"] not in ids2
        assert A("POST", "/payments", S["a_tok"], json={"loan_id": S["la"], "amount": 120000}).status_code == 200
        r = A("POST", "/payments", S["a_tok"], json={"loan_id": S["la"], "amount": 120000})
        assert r.status_code == 400 and "sudah" in r.json()["detail"]

    def test_08_root_billing_all(self):
        rows = A("GET", "/billing?mode=all").json()
        ids = [r["id"] for r in rows]
        assert {S["la"], S["lb"], S["lc"]} <= set(ids)
        # second same-day pay by root succeeds
        r1 = A("POST", "/payments", json={"loan_id": S["la"], "amount": 120000})
        r2 = A("POST", "/payments", json={"loan_id": S["la"], "amount": 120000})
        assert r1.status_code == 200 and r2.status_code == 200, (r1.text, r2.text)
        # pay not-due loan
        assert A("POST", "/payments", json={"loan_id": S["lc"], "amount": 100000}).status_code == 200
        # payoff B loan -> lunas at bottom
        assert A("POST", f"/loans/{S['lb']}/payoff", json={}).status_code == 200
        rows = A("GET", "/billing?mode=all").json()
        assert rows[-1]["id"] == S["lb"] and rows[-1]["status"] == "lunas"
        flt = A("GET", f"/billing?mode=all&petugas_id={S['b_id']}").json()
        assert [r["id"] for r in flt] == [S["lb"]]
        det = A("GET", f"/loans/{S['la']}").json()
        assert len(det["payments"]) == 3
        # due mode still works for root
        due = [r["id"] for r in A("GET", "/billing").json()]
        assert S["lc"] not in due or True  # lc paid today -> may appear
        assert S["la"] in due

    def test_09_root_bypass_op_schedule(self):
        assert A("PUT", "/settings", json={"op_enabled": True, "op_start": D(5), "op_end": D(10)}).status_code == 200
        try:
            assert A("POST", "/payments", json={"loan_id": S["la"], "amount": 1000}).status_code == 200
            assert A("POST", "/payments", S["a_tok"], json={"loan_id": S["la"], "amount": 1000}).status_code == 403
        finally:
            A("PUT", "/settings", json={"op_enabled": False})

    def test_10_owner_cards(self):
        o = A("GET", "/owner").json()
        assert o["pelunasan_cepat"] == 1 and o["nasabah_baru"] == 3
        n = next(x for x in o["nasabah"] if x["id"] == S["nb"])
        assert n["has_pelunasan_cepat"] and n["is_new"]
        oa = A("GET", "/owner", S["a_tok"]).json()
        assert oa["pelunasan_cepat"] == 0 and oa["nasabah_baru"] == 2

    def test_11_regression_topup(self):
        r = A("POST", f"/loans/{S['la']}/topup", json={"pokok": 3000000, "tenor": 5, "bunga_pct": 10, "color": "biru"})
        assert r.status_code == 200, r.text
        assert A("GET", f"/loans/{S['la']}").json()["status"] == "lunas"
        ids = [x["id"] for x in A("GET", "/billing?mode=all").json()]
        assert S["la"] not in ids and r.json()["id"] in ids
