# Iteration 4: manual transaction date -> ledger date, petugas unrestricted billing/pay, billing range, angsuran_ke,
# simplified login (no access code) + workspace chooser, multi-type ledger filter. All data in TEST_ copy workspaces.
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
SUF = uuid.uuid4().hex[:6]
ROOT_EMAIL, OTHER_EMAIL, PET_EMAIL = f"test_r4{SUF}@x.com", f"test_o4{SUF}@x.com", f"test_p4{SUF}@x.com"
PW = "Test@1234"
S = {}
MENUS = ["dasbor", "pinjaman", "pembayaran", "laporan_keuangan", "tabungan", "laporan_petugas"]


def login(email, pw, ws_id=None):
    return requests.post(f"{API}/auth/login", json={"email": email, "password": pw, **({"ws_id": ws_id} if ws_id else {})})


def A(m, p, tok=None, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok or S['tok']}"}, **kw)


def led(start, end, tok=None, type_=None):
    return A("GET", f"/ledger?start={start}&end={end}" + (f"&type={type_}" if type_ else ""), tok).json()


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["main"] = login(ADMIN["email"], ADMIN["pw"]).json()["token"]
    for k, em in (("w1", ROOT_EMAIL), ("w2", OTHER_EMAIL)):
        r = A("POST", "/workspaces", S["main"], json={"name": f"TEST_{k}_{SUF}", "access_code": f"T4{k}{SUF}",
                                                       "admin_name": f"TEST_Root_{k}", "admin_email": em, "admin_password": PW})
        assert r.status_code == 200, r.text
        S[k] = r.json()["id"]
    yield
    for k in ("w1", "w2"):
        if S.get(k):
            A("DELETE", f"/workspaces/{S[k]}", S["main"])


class TestLogin:
    def test_01_copy_only_user_direct_login(self):
        r = login(OTHER_EMAIL, PW)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "token" in d and d["user"]["ws"] == S["w2"]
        S["tok2"] = d["token"]

    def test_02_duplicate_email_choose(self):
        r = A("POST", "/users", S["tok2"], json={"name": "TEST_Dup", "email": ROOT_EMAIL, "password": PW, "role": "petugas",
                                                 "menus": MENUS})
        assert r.status_code == 200, r.text
        r = login(ROOT_EMAIL, PW)
        assert r.status_code == 200
        ch = r.json().get("choose")
        assert ch and {c["ws_id"] for c in ch} == {S["w1"], S["w2"]}, r.json()
        assert "token" not in r.json()
        r = login(ROOT_EMAIL, PW, S["w1"])
        assert r.status_code == 200 and r.json()["user"]["ws"] == S["w1"] and r.json()["user"]["role"] == "admin_utama"
        S["tok"] = r.json()["token"]
        me = A("GET", "/auth/me").json()
        assert me["workspace"]["id"] == S["w1"]
        r2 = login(ROOT_EMAIL, PW, S["w2"])
        assert r2.json()["user"]["ws"] == S["w2"] and r2.json()["user"]["role"] == "petugas"

    def test_03_wrong_password(self):
        assert login(OTHER_EMAIL, "wrongpw").status_code == 401


class TestTxDate:
    def test_10_setup_petugas_modal(self):
        r = A("POST", "/users", json={"name": "TEST_Pet4", "email": PET_EMAIL, "password": PW, "role": "petugas",
                                      "wilayah": "TEST_WX", "menus": MENUS})
        assert r.status_code == 200, r.text
        S["pid"] = r.json()["id"]
        S["ptok"] = login(PET_EMAIL, PW).json()["token"]
        r = A("POST", "/staff-modal", json={"petugas_id": S["pid"], "amount": 9000000, "wilayah": "TEST_WX", "date": D(-20)})
        assert r.status_code == 200, r.text
        S["mid"] = r.json()["id"]
        assert r.json()["date"] == D(-20)
        rows = [x for x in led(D(-20), D(-20))["rows"] if x["ref"] == S["mid"]]
        assert len(rows) == 1 and rows[0]["date"] == D(-20)

    def test_11_edit_modal_date(self):
        r = A("PUT", f"/staff-modal/{S['mid']}", json={"petugas_id": S["pid"], "amount": 9000000, "wilayah": "TEST_WX", "date": D(-15)})
        assert r.status_code == 200
        rows = [x for x in led(D(-30), D(0))["rows"] if x["ref"] == S["mid"]]
        assert rows[0]["date"] == D(-15) and rows[0]["ts"].startswith(D(-15))
        sm = [m for m in A("GET", "/staff-modal").json() if m["id"] == S["mid"]][0]
        assert sm["date"] == D(-15)

    def test_12_modal_future_rejected(self):
        r = A("POST", "/staff-modal", json={"petugas_id": S["pid"], "amount": 1000, "date": D(1)})
        assert r.status_code == 400

    def test_13_loan_backdated(self):
        r = A("POST", "/loans", json={"new_nasabah": {"name": "TEST_Nas4", "petugas_id": S["pid"]}, "pokok": 1000000, "tenor": 10,
                                      "bunga_pct": 20, "adm_mode": "persen", "adm_value": 5, "tab_mode": "persen", "tab_value": 2,
                                      "start_date": D(-10)})
        assert r.status_code == 200, r.text
        ln = r.json()
        S["lid"], S["nas"] = ln["id"], ln["nasabah_id"]
        assert ln["date"] == D(-10) and ln["start_date"] == D(-10) and ln["angsuran"] == 120000
        rows = [x for x in led(D(-10), D(-10))["rows"] if x.get("loan_id") == S["lid"]]
        assert {x["type"] for x in rows} == {"pencairan", "adm", "tabungan_setor"}
        assert all(x["date"] == D(-10) for x in rows)

    def test_14_loan_future_rejected(self):
        r = A("POST", "/loans", json={"nasabah_id": S["nas"], "pokok": 1000, "tenor": 1, "start_date": D(2)})
        assert r.status_code == 400

    def test_15_payment_backdated_and_angsuran_ke(self):
        r = A("POST", "/payments", json={"loan_id": S["lid"], "amount": 120000, "date": D(-3)})
        assert r.status_code == 200, r.text
        p = r.json()
        assert p["date"] == D(-3) and p["angsuran_ke"] == "1" and p["tenor"] == 10 and p["receipt_no"].startswith("KW-" + D(-3).replace("-", ""))
        rows = [x for x in led(D(-3), D(-3))["rows"] if x["ref"] == p["id"]]
        assert len(rows) == 1 and rows[0]["date"] == D(-3) and "angsuran ke 1 dari 10" in rows[0]["description"]
        r = A("POST", "/payments", json={"loan_id": S["lid"], "amount": 120000})
        assert r.status_code == 200 and r.json()["date"] == D(0) and r.json()["angsuran_ke"] == "2"
        r = A("POST", "/payments", json={"loan_id": S["lid"], "amount": 240000})
        assert r.status_code == 200 and r.json()["angsuran_ke"] == "3-4"
        # partial payment then remaining
        r = A("POST", "/payments", json={"loan_id": S["lid"], "amount": 60000})
        assert r.json()["angsuran_ke"] == "5"
        r = A("POST", "/payments", json={"loan_id": S["lid"], "amount": 60000})
        assert r.json()["angsuran_ke"] == "5", r.json()

    def test_16_payment_future_and_bad_date(self):
        assert A("POST", "/payments", json={"loan_id": S["lid"], "amount": 1000, "date": D(1)}).status_code == 400
        assert A("POST", "/payments", json={"loan_id": S["lid"], "amount": 1000, "date": "xx"}).status_code == 400
        det = A("GET", f"/loans/{S['lid']}").json()
        assert det["paid_total"] == 600000 and len(det["payments"]) == 5

    def test_17_ledger_report_on_date(self):
        rep = led(D(-3), D(-3))
        assert any(r["type"] == "angsuran" and r.get("loan_id") == S["lid"] for r in rep["rows"])
        assert rep["saldo_awal"] == 9000000 - 1000000 + 50000 + 20000
        # petugas report on that date
        rp = A("GET", f"/reports/petugas?start={D(-3)}&end={D(-3)}&petugas_id={S['pid']}").json()
        assert any(r["type"] == "angsuran" for r in rp["detail"]["rows"])

    def test_18_petugas_unrestricted_billing_and_double_pay(self):
        r = A("POST", "/loans", json={"nasabah_id": S["nas"], "pokok": 500000, "tenor": 5, "frequency": "mingguan"})
        assert r.status_code == 200, r.text
        S["lid2"] = r.json()["id"]
        b = A("GET", "/billing?mode=all", S["ptok"]).json()
        ids = [x["id"] for x in b["rows"]]
        assert S["lid2"] in ids and S["lid"] in ids
        r1 = A("POST", "/payments", S["ptok"], json={"loan_id": S["lid2"], "amount": 100000})
        r2 = A("POST", "/payments", S["ptok"], json={"loan_id": S["lid2"], "amount": 100000, "date": D(-1)})
        assert r1.status_code == 200 and r2.status_code == 200, (r1.text, r2.text)
        assert r1.json()["angsuran_ke"] == "1 " .strip() and r2.json()["angsuran_ke"] == "2"

    def test_19_billing_range(self):
        b = A("GET", f"/billing?start={D(-3)}&end={D(-3)}&mode=all").json()
        assert [p["date"] for p in b["payments"]] == [D(-3)]
        row = next(x for x in b["rows"] if x["id"] == S["lid"])
        assert row["paid_today"] and row["paid_amount"] == 120000
        b2 = A("GET", f"/billing?start={D(-5)}&end={D(0)}&mode=all").json()
        assert len(b2["payments"]) == 7
        assert next(x for x in b2["rows"] if x["id"] == S["lid"])["paid_amount"] == 600000
        bp = A("GET", f"/billing?start={D(-5)}&end={D(0)}&mode=due", S["ptok"]).json()
        assert "rows" in bp and "payments" in bp

    def test_20_payoff_backdated(self):
        r = A("POST", f"/loans/{S['lid2']}/payoff", json={"date": D(-1)})
        assert r.status_code == 200 and r.json()["date"] == D(-1) and r.json()["lunas"]
        rows = [x for x in led(D(-1), D(-1))["rows"] if x["ref"] == r.json()["id"]]
        assert rows and rows[0]["type"] == "pelunasan_cepat"

    def test_21_savings_backdated(self):
        before = next(n for n in A("GET", "/savings").json() if n["id"] == S["nas"])["savings"]
        r = A("POST", "/savings/deposit", json={"nasabah_id": S["nas"], "amount": 50000, "date": D(-4)})
        assert r.status_code == 200 and r.json()["date"] == D(-4)
        rows = [x for x in led(D(-4), D(-4))["rows"] if x["ref"] == r.json()["id"]]
        assert rows and rows[0]["date"] == D(-4)
        S["sav_before"] = before + 50000

    def test_22_savings_future_no_side_effect(self):
        r = A("POST", "/savings/deposit", json={"nasabah_id": S["nas"], "amount": 70000, "date": D(3)})
        assert r.status_code == 400
        after = next(n for n in A("GET", "/savings").json() if n["id"] == S["nas"])["savings"]
        assert after == S["sav_before"], f"savings balance changed despite 400: {S['sav_before']} -> {after}"

    def test_23_cashbond_setoran_backdated(self):
        r = A("POST", "/cashbond/setoran", json={"petugas_id": S["pid"], "amount": 300000, "date": D(-6)})
        assert r.status_code == 200, r.text
        rows = [x for x in led(D(-6), D(-6))["rows"] if x["type"] == "cashbond_petugas"]
        assert rows and rows[0]["date"] == D(-6)
        assert A("POST", "/cashbond/setoran", json={"petugas_id": S["pid"], "amount": 1, "date": D(1)}).status_code == 400

    def test_24_ledger_multi_type(self):
        rep = led(D(-30), D(0), type_="profit,modal")
        types = {r["type"] for r in rep["rows"]}
        assert "modal" in types and "adm" in types and "angsuran" in types
        assert "pencairan" not in types
        m = next(r for r in rep["rows"] if r["type"] == "modal")
        assert m["amount"] == 9000000
        a = next(r for r in rep["rows"] if r["type"] == "angsuran")
        assert a["type_label"] == "Bunga (Profit)" and a["amount"] == 20000
        rep2 = led(D(-30), D(0), type_="adm,modal")
        assert {r["type"] for r in rep2["rows"]} == {"adm", "modal"}

    def test_25_loan_future_new_nasabah_no_orphan(self):
        n0 = len(A("GET", "/nasabah").json())
        r = A("POST", "/loans", json={"new_nasabah": {"name": "TEST_Orphan"}, "pokok": 1000, "tenor": 1, "start_date": D(2)})
        assert r.status_code == 400
        n1 = len(A("GET", "/nasabah").json())
        assert n1 == n0, f"orphan nasabah created despite 400 ({n0}->{n1})"
