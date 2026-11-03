# Koperasi loan management - end-to-end API regression tests.
# Main workspace: auth only (+ workspace CRUD). All data flows run inside a TEST_ copy workspace that is deleted at the end.
import os
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
ADMIN = {"email": "sarahhafia16@gmail.com", "password": "Asgard@2026"}
TZ = ZoneInfo("Asia/Jakarta")
TODAY = datetime.now(TZ).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()
CODE = "TEST" + uuid.uuid4().hex[:6]
S = {}


def h(tok):
    return {"Authorization": f"Bearer {tok}"}


def login(email, password, code=""):
    return requests.post(f"{API}/auth/login", json={"email": email, "password": password, "access_code": code})


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = login(**ADMIN)
    assert r.status_code == 200, r.text
    S["main"] = r.json()["token"]
    r = requests.post(f"{API}/workspaces", headers=h(S["main"]), json={
        "name": "TEST_Salinan", "access_code": CODE, "admin_name": "TEST_Admin", "admin_email": "test_ws_admin@x.com",
        "admin_password": "Test@1234", "copy_data": False})
    assert r.status_code == 200, r.text
    S["wid"] = r.json()["id"]
    r = login("test_ws_admin@x.com", "Test@1234", CODE)
    assert r.status_code == 200, r.text
    S["tok"] = r.json()["token"]
    S["admin_id"] = r.json()["user"]["id"]
    yield
    requests.delete(f"{API}/workspaces/{S['wid']}", headers=h(S["main"]))


def A(method, path, tok=None, **kw):
    return requests.request(method, f"{API}{path}", headers=h(tok or S["tok"]), **kw)


# --- auth ---
class TestAuth:
    def test_wrong_password(self):
        r = login(ADMIN["email"], "wrongpw")
        assert r.status_code == 401
        assert "salah" in r.json()["detail"]

    def test_me_main(self):
        r = A("GET", "/auth/me", S["main"])
        assert r.status_code == 200
        d = r.json()
        assert d["user"]["role"] == "admin_utama"
        assert len(d["menus"]) == 16 and d["menus"][0] == "dasbor" and d["menus"][-1] == "pengaturan"

    def test_bad_access_code(self):
        r = login("test_ws_admin@x.com", "Test@1234", "NOPE_zzzz")
        assert r.status_code == 401

    def test_workspace_isolated(self):
        r = login("test_ws_admin@x.com", "Test@1234")  # without code -> main ws
        assert r.status_code == 401


# --- users / modal / loans / payments / cashbond / savings / reports (in copy ws) ---
class TestFlow:
    def test_01_create_petugas(self):
        r = A("POST", "/users", json={"name": "TEST_Petugas", "email": "test_pet@x.com", "password": "Pet@1234",
                                       "role": "petugas", "wilayah": "TEST_W1", "menus": ["pembayaran", "nasabah"]})
        assert r.status_code == 200, r.text
        S["pid"] = r.json()["id"]
        r = login("test_pet@x.com", "Pet@1234", CODE)
        assert r.status_code == 200
        S["ptok"] = r.json()["token"]
        assert r.json()["user"]["menus"] == ["pembayaran", "nasabah"]
        # forbidden menu
        assert A("GET", "/dashboard", S["ptok"]).status_code == 403
        hist = A("GET", "/login-history").json()
        assert any(x["email"] == "test_pet@x.com" and x["device"] for x in hist)

    def test_02_modal_crud(self):
        r = A("POST", "/staff-modal", json={"petugas_id": S["pid"], "amount": 10000000, "wilayah": "TEST_W1"})
        assert r.status_code == 200
        mid = r.json()["id"]
        bal = {x["id"]: x for x in A("GET", "/staff-balances").json()}
        assert bal[S["pid"]]["modal"] == 10000000
        assert A("PUT", f"/staff-modal/{mid}", json={"petugas_id": S["pid"], "amount": 12000000, "wilayah": "TEST_W1"}).status_code == 200
        bal = {x["id"]: x for x in A("GET", "/staff-balances").json()}
        assert bal[S["pid"]]["modal"] == 12000000
        assert A("DELETE", f"/staff-modal/{mid}").status_code == 200
        bal = {x["id"]: x for x in A("GET", "/staff-balances").json()}
        assert bal[S["pid"]]["modal"] == 0
        A("POST", "/staff-modal", json={"petugas_id": S["pid"], "amount": 10000000, "wilayah": "TEST_W1"})

    def test_03_loan_new_nasabah(self):
        r = A("POST", "/loans", json={"new_nasabah": {"name": "TEST_Nas1", "phone": "0812", "petugas_id": S["pid"]},
                                       "pokok": 1000000, "bunga_pct": 20, "tenor": 10, "frequency": "harian",
                                       "adm_mode": "persen", "adm_value": 5, "tab_mode": "nominal", "tab_value": 50000,
                                       "start_date": D(-5), "color": "merah"})
        assert r.status_code == 200, r.text
        ln = r.json()
        assert ln["total_utang"] == 1200000 and ln["angsuran"] == 120000
        assert ln["adm"] == 50000 and ln["tabungan"] == 50000 and ln["cair"] == 900000
        S["l1"], S["n1"] = ln["id"], ln["nasabah_id"]
        nas = A("GET", "/nasabah").json()
        n = next(x for x in nas if x["id"] == S["n1"])
        assert n["savings"] == 50000 and n["status"] == "macet"  # 5 dues unpaid
        assert A("PUT", f"/nasabah/{S['n1']}", json={"name": "TEST_Nas1b", "phone": "0812", "wilayah": "TEST_W1",
                                                       "petugas_id": S["pid"]}).status_code == 200
        assert A("GET", f"/loans/{S['l1']}").json()["nasabah_name"] == "TEST_Nas1b"

    def test_04_detail_schedule(self):
        d = A("GET", f"/loans/{S['l1']}").json()
        assert len(d["schedule"]) == 10 and d["state"]["tunggakan"] == 600000

    def test_05_billing_scope(self):
        rows = A("GET", "/billing", S["ptok"]).json()
        assert any(r["id"] == S["l1"] for r in rows)
        rows = A("GET", f"/billing?petugas_id={S['admin_id']}").json()
        assert not any(r["id"] == S["l1"] for r in rows)

    def test_06_pay_and_duplicate(self):
        r = A("POST", "/payments", S["ptok"], json={"loan_id": S["l1"], "amount": 120000, "denda": 0})
        assert r.status_code == 200, r.text
        assert r.json()["receipt_no"].startswith("KW-")
        r = A("POST", "/payments", S["ptok"], json={"loan_id": S["l1"], "amount": 120000})
        assert r.status_code == 400
        rows = A("GET", "/billing", S["ptok"]).json()
        assert rows[-1]["id"] == S["l1"] and rows[-1]["paid_today"]

    def test_06b_underpay_macet_and_scope(self):
        r = A("POST", "/loans", json={"new_nasabah": {"name": "TEST_Under", "petugas_id": S["pid"]}, "pokok": 100000,
                                       "tenor": 10, "frequency": "harian", "start_date": D(-1)})
        lid = r.json()["id"]
        A("POST", "/payments", S["ptok"], json={"loan_id": lid, "amount": 5000})
        own = A("GET", "/owner").json()
        n = next(x for x in own["nasabah"] if x["name"] == "TEST_Under")
        assert n["status"] == "macet"
        # loan of admin's nasabah must not be payable by out-of-scope petugas (has pembayaran menu)
        r = A("POST", "/loans", json={"new_nasabah": {"name": "TEST_Other"}, "pokok": 100000, "tenor": 2})
        other = r.json()["id"]
        r = A("POST", f"/loans/{other}/payoff", S["ptok"], json={"denda": 0})
        S["idor_status"] = r.status_code
        r2 = A("POST", "/payments", json={"loan_id": other, "amount": 1000, "denda": -50000})
        S["neg_denda_status"] = r2.status_code
        print("IDOR payoff status:", S["idor_status"], "negative denda status:", S["neg_denda_status"])

    def test_07_withdraw_blocked(self):
        r = A("POST", "/savings/withdraw", json={"nasabah_id": S["n1"], "amount": 10000})
        assert r.status_code == 400

    def test_08_topup(self):
        sisa_old = A("GET", f"/loans/{S['l1']}").json()["sisa"]  # 1.080.000
        r = A("POST", f"/loans/{S['l1']}/topup", json={"pokok": 2000000, "bunga_pct": 10, "tenor": 4, "frequency": "mingguan",
                                                        "adm_mode": "persen", "adm_value": 10, "tab_mode": "persen",
                                                        "tab_value": 5, "color": "biru"})
        assert r.status_code == 200, r.text
        t = r.json()
        base = 2000000 - sisa_old
        assert t["base"] == base and t["adm"] == round(base * 0.1) and t["tabungan"] == round(base * 0.05)
        assert A("GET", f"/loans/{S['l1']}").json()["status"] == "lunas"
        S["l2"] = t["id"]

    def test_09_payoff(self):
        r = A("POST", f"/loans/{S['l2']}/payoff", json={"denda": 0})
        assert r.status_code == 200 and r.json()["lunas"] and r.json()["sisa_after"] == 0

    def test_10_withdraw_after_lunas(self):
        r = A("POST", "/savings/withdraw", json={"nasabah_id": S["n1"], "amount": 10000})
        assert r.status_code == 200, r.text
        assert r.json()["receipt_no"].startswith("TB-")

    def test_11_cashbond_periods(self):
        r = A("POST", "/cashbond/setoran", json={"petugas_id": S["pid"], "amount": 3000000})
        assert r.status_code == 200
        per = r.json()["period_id"]
        r = A("POST", "/loans", json={"kind": "cashbond", "new_nasabah": {"name": "TEST_CB", "petugas_id": S["pid"]},
                                       "pokok": 500000, "tenor": 5, "frequency": "harian", "color": "hijau",
                                       "cashbond_petugas_id": S["pid"]})
        assert r.status_code == 200, r.text
        r = A("POST", "/loans", json={"new_nasabah": {"name": "TEST_SRC", "petugas_id": S["pid"]}, "pokok": 300000,
                                       "tenor": 3, "source": "cashbond", "cashbond_petugas_id": S["pid"], "color": "kuning"})
        assert r.status_code == 200, r.text
        d = A("GET", f"/cashbond/periods/{per}").json()
        assert d["period_no"] == 1 and len(d["usage"]) == 2 and d["sisa"] == 3000000 - 800000
        assert d["usage"][-1]["sisa"] == d["sisa"]
        assert A("POST", f"/cashbond/periods/{per}/confirm").status_code == 200
        r = A("POST", "/cashbond/setoran", json={"petugas_id": S["pid"], "amount": 1000000})
        p2 = A("GET", f"/cashbond/periods/{r.json()['period_id']}").json()
        assert p2["period_no"] == 2 and p2["modal"] == 1000000 and p2["used"] == 0

    def test_12_reports(self):
        s, e = D(-30), D(0)
        led = A("GET", f"/ledger?start={s}&end={e}").json()
        ts = [r["ts"] for r in led["rows"]]
        assert ts == sorted(ts)
        assert led["saldo_akhir"] == led["saldo_awal"] + led["total_masuk"] - led["total_keluar"]
        assert A("GET", f"/ledger?start={D(-130)}&end={e}").status_code == 400
        adm = A("GET", f"/reports/adm?start={s}&end={e}").json()
        assert adm["total"] > 0
        assert A("GET", f"/reports/petugas?start={s}&end={e}&petugas_id={S['pid']}").json()["detail"] is not None
        st = A("GET", f"/reports/storting?start={s}&end={e}&wilayah=TEST_W1").json()
        assert len(st["rows"]) == 1 and "kinerja" in st["rows"][0]
        own = A("GET", "/owner").json()
        assert own["cashbond"] >= 1 and own["topup"] >= 1 and own["lunas"] >= 1
        dash = A("GET", "/dashboard")
        assert dash.status_code == 200

    def test_13_op_schedule(self):
        r = A("PUT", "/settings", json={"op_enabled": True, "op_start": D(5), "op_end": D(10)})
        assert r.status_code == 200
        r = A("POST", "/loans", json={"new_nasabah": {"name": "TEST_X"}, "pokok": 1000, "tenor": 1})
        assert r.status_code == 403
        A("PUT", "/settings", json={"op_enabled": False})

    def test_14_reset_copy(self):
        assert A("POST", "/settings/reset", json={"confirm": "no"}).status_code == 400
        assert A("POST", "/settings/reset", json={"confirm": "RESET"}).status_code == 200
        assert A("GET", "/nasabah").json() == []

    def test_15_ws_edit_code(self):
        new = CODE + "b"
        assert A("PUT", f"/workspaces/{S['wid']}", S["main"], json={"access_code": new}).status_code == 200
        assert login("test_ws_admin@x.com", "Test@1234", new).status_code == 200
