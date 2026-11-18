# Iteration 23: Cashbond setoran edit/delete on OPEN + CONFIRMED periods (no saldo guard), and editing/deleting
# transactions archived in confirmed periods (loan, payment, savings, operasional) keeps rows archived w/ same archive_period_id
import os
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests
from pymongo import MongoClient

BASE = os.environ.get("REACT_APP_BACKEND_URL") or open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
API = f"{BASE.rstrip('/')}/api"
NOW = datetime.now(ZoneInfo("Asia/Jakarta")).date()
D = lambda n: (NOW - timedelta(days=n)).isoformat()
PW = "Test@1234"
MAIN_EMAIL, MAIN_PW = "sarahhafia16@gmail.com", "Asgard@2026"
ENV = dict(l.split("=", 1) for l in open("/app/backend/.env").read().splitlines() if "=" in l)
MDB = MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]


def A(m, p, tok, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def login(em, pw=PW):
    return ok(requests.post(f"{API}/auth/login", json={"email": em, "password": pw}))["token"]


def saldo(root, pid):
    return [x for x in ok(A("GET", "/staff-balances", root)) if x["id"] == pid][0]["saldo"]


def period(tok, pid):
    return ok(A("GET", f"/cashbond/periods/{pid}", tok))


def led_rows(ws, ref):
    return list(MDB.ledger.find({"ws": ws, "ref": ref}, {"_id": 0}))


def assert_archived(ws, ref, cpid):
    rows = led_rows(ws, ref)
    assert rows, f"no ledger rows for {ref}"
    for r in rows:
        assert r.get("archived") is True and r.get("archive_period_id") == cpid, (r["type"], r.get("archived"), r.get("archive_period_id"))


def loan_body(ln, **kw):
    b = {"name": ln["nasabah_name"], "phone": ln.get("phone", ""), "wilayah": ln.get("wilayah", ""), "color": ln.get("color", ""),
         "note": "", "pokok": ln["pokok"], "bunga_pct": ln["bunga_pct"], "tenor": ln["tenor"], "frequency": ln["frequency"],
         "adm_mode": ln["adm_mode"], "adm_value": ln["adm_value"], "tab_mode": ln["tab_mode"], "tab_value": ln["tab_value"],
         "denda_per_hari": ln.get("denda_per_hari", 0), "start_date": ln["date"]}
    b.update(kw)
    return b


@pytest.fixture(scope="module")
def ctx():
    main = login(MAIN_EMAIL, MAIN_PW)
    main_periods_before = len(ok(A("GET", "/cashbond/periods", main)))
    suf = uuid.uuid4().hex[:6]
    em = f"test_r23{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT23_{suf}", "access_code": f"TI23{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root23", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        pets = {}
        for tag, wil in (("A", "TEST_WA"), ("B", "TEST_WB")):
            e = f"test_pet23{tag}{suf}@test.com"
            ok(A("POST", "/users", root, json={"name": f"TEST_pet23{tag}", "email": e, "password": PW, "role": "petugas", "wilayah": wil,
                                               "menus": ["pinjaman", "dasbor", "cashbond_petugas", "pembayaran", "tabungan", "operasional"]}))
            tok = login(e)
            me = ok(A("GET", "/auth/me", tok))
            pets[tag] = {"tok": tok, "id": me.get("id") or me.get("user", {}).get("id"), "wil": wil}
        yield {"root": root, "pets": pets, "ws": ws}
    finally:
        print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)
        assert len(ok(A("GET", "/cashbond/periods", main))) == main_periods_before


class TestConfirmedPeriodEdits:
    def test_01_setup_confirm(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        c = ok(A("POST", "/cashbond/setoran", root, json={"amount": 1000000, "petugas_id": pa["id"], "date": D(6), "note": "TEST_c1"}))
        ctx["cpid"] = c["period_id"]
        ln = ok(A("POST", "/loans", root, json={"kind": "pinjaman", "new_nasabah": {"name": "TEST_nas23", "wilayah": pa["wil"], "phone": "0811",
                  "petugas_id": pa["id"]}, "pokok": 200000, "bunga_pct": 20, "tenor": 10, "frequency": "harian", "adm_mode": "persen",
                  "adm_value": 5, "tab_mode": "nominal", "tab_value": 10000, "source": "kas", "start_date": D(5)}))
        ctx["ln"] = ln
        ctx["pay"] = ok(A("POST", "/payments", root, json={"loan_id": ln["id"], "amount": 24000, "date": D(4)}))
        ctx["sav"] = ok(A("POST", "/savings/deposit", root, json={"nasabah_id": ln["nasabah_id"], "amount": 5000, "date": D(4)}))
        ctx["ops"] = ok(A("POST", "/operasional", root, json={"petugas_id": pa["id"], "wilayah": pa["wil"], "kategori": "TEST_bensin",
                                                               "amount": 15000, "date": D(4)}))
        p = period(root, ctx["cpid"])
        # 1000000 - 200000 + 10000 adm + 10000 tab + 24000 + 5000 - 15000
        assert p["saldo"] == 834000, p["saldo"]
        ok(A("POST", f"/cashbond/periods/{ctx['cpid']}/confirm", root))
        p = period(root, ctx["cpid"])
        assert p["status"] == "confirmed" and p["saldo"] == 834000
        ctx["sid_c"] = p["setoran"][0]["id"]
        o = ok(A("POST", "/cashbond/setoran", root, json={"amount": 400000, "petugas_id": pa["id"], "date": D(1), "note": "TEST_o1"}))
        assert o["period_id"] != ctx["cpid"]
        ctx["opid"] = o["period_id"]
        assert saldo(root, pa["id"]) == 400000
        assert ok(A("GET", "/dashboard", pa["tok"]))["cashbond_saldo"] == 400000

    def test_02_owner_edit_confirmed_setoran_below_used(self, ctx):
        pa, root, ws = ctx["pets"]["A"], ctx["root"], ctx["ws"]
        ok(A("PUT", f"/cashbond/setoran/{ctx['sid_c']}", pa["tok"], json={"amount": 100000, "date": D(6), "note": "TEST_edit"}))
        p = period(root, ctx["cpid"])
        assert p["status"] == "confirmed" and p["modal"] == 100000
        assert p["saldo"] == -66000 and p["masuk"] == 149000, (p["saldo"], p["masuk"])
        row = MDB.ledger.find_one({"ws": ws, "setoran_id": ctx["sid_c"]})
        assert row["amount"] == 100000 and row["archived"] is True and row["archive_period_id"] == ctx["cpid"]
        assert saldo(root, pa["id"]) == 400000
        assert ok(A("GET", "/dashboard", pa["tok"]))["cashbond_saldo"] == 400000

    def test_03_other_petugas_404_root_ok(self, ctx):
        pb, root = ctx["pets"]["B"], ctx["root"]
        assert A("PUT", f"/cashbond/setoran/{ctx['sid_c']}", pb["tok"], json={"amount": 1, "date": D(6)}).status_code == 404
        assert A("DELETE", f"/cashbond/setoran/{ctx['sid_c']}", pb["tok"]).status_code == 404
        ok(A("PUT", f"/cashbond/setoran/{ctx['sid_c']}", root, json={"amount": 900000, "date": D(6), "note": "TEST_root"}))
        p = period(root, ctx["cpid"])
        assert p["saldo"] == 734000 and p["setoran"][0]["edited_by"] == "TEST_Root23"
        assert saldo(root, ctx["pets"]["A"]["id"]) == 400000

    def test_04_edit_archived_loan_stays_archived(self, ctx):
        pa, root, ws = ctx["pets"]["A"], ctx["root"], ctx["ws"]
        ln = ctx["ln"]
        r = A("PUT", f"/loans/{ln['id']}", pa["tok"], json=loan_body(ln, pokok=300000))
        assert r.status_code == 200, r.text
        assert_archived(ws, ln["id"], ctx["cpid"])
        p = period(root, ctx["cpid"])
        # pencairan 300000, adm 15000 -> saldo 734000 -100000 +5000
        assert p["saldo"] == 639000, p["saldo"]
        assert saldo(root, pa["id"]) == 400000
        ctx["ln"] = ok(A("GET", f"/loans/{ln['id']}", root))

    def test_05_edit_archived_payment(self, ctx):
        root, ws = ctx["root"], ctx["ws"]
        r = A("PUT", f"/payments/{ctx['pay']['id']}", root, json={"amount": 36000})
        assert r.status_code == 200, r.text
        assert_archived(ws, ctx["pay"]["id"], ctx["cpid"])
        assert period(root, ctx["cpid"])["saldo"] == 651000
        assert saldo(root, ctx["pets"]["A"]["id"]) == 400000

    def test_06_edit_archived_savings(self, ctx):
        root, ws = ctx["root"], ctx["ws"]
        r = A("PUT", f"/savings/tx/{ctx['sav']['id']}", root, json={"amount": 8000, "note": "TEST_e", "date": D(4)})
        assert r.status_code == 200, r.text
        assert_archived(ws, ctx["sav"]["id"], ctx["cpid"])
        assert period(root, ctx["cpid"])["saldo"] == 654000
        assert saldo(root, ctx["pets"]["A"]["id"]) == 400000

    def test_07_edit_archived_operasional(self, ctx):
        pa, root, ws = ctx["pets"]["A"], ctx["root"], ctx["ws"]
        r = A("PUT", f"/operasional/{ctx['ops']['id']}", root, json={"petugas_id": pa["id"], "wilayah": pa["wil"], "kategori": "TEST_bensin2",
                                                                      "amount": 20000, "date": D(4)})
        assert r.status_code == 200, r.text
        assert_archived(ws, ctx["ops"]["id"], ctx["cpid"])
        assert period(root, ctx["cpid"])["saldo"] == 649000
        assert saldo(root, pa["id"]) == 400000

    def test_08_delete_archived_savings_ops_payment(self, ctx):
        root, ws = ctx["root"], ctx["ws"]
        ok(A("DELETE", f"/savings/tx/{ctx['sav']['id']}", root))
        ok(A("DELETE", f"/operasional/{ctx['ops']['id']}", root))
        ok(A("DELETE", f"/payments/{ctx['pay']['id']}", root))
        assert not led_rows(ws, ctx["sav"]["id"]) and not led_rows(ws, ctx["ops"]["id"]) and not led_rows(ws, ctx["pay"]["id"])
        # 649000 - 8000 + 20000 - 36000
        assert period(root, ctx["cpid"])["saldo"] == 625000
        assert saldo(root, ctx["pets"]["A"]["id"]) == 400000

    def test_09_delete_archived_loan(self, ctx):
        pa, root, ws = ctx["pets"]["A"], ctx["root"], ctx["ws"]
        r = A("DELETE", f"/loans/{ctx['ln']['id']}", pa["tok"])
        assert r.status_code == 200, r.text
        assert A("GET", f"/loans/{ctx['ln']['id']}", root).status_code == 404
        # 625000 + 300000 - 15000 - 10000
        assert period(root, ctx["cpid"])["saldo"] == 900000
        assert saldo(root, pa["id"]) == 400000

    def test_10_delete_confirmed_setoran_keeps_period(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        d = ok(A("DELETE", f"/cashbond/setoran/{ctx['sid_c']}", pa["tok"]))
        assert d["period_deleted"] is False
        p = period(root, ctx["cpid"])
        assert p["status"] == "confirmed" and p["setoran"] == [] and p["modal"] == 0 and p["saldo"] == 0
        assert saldo(root, pa["id"]) == 400000
        assert len([x for x in ok(A("GET", "/cashbond/periods", root, params={"petugas_id": pa["id"]}))]) == 2

    def test_11_open_period_lower_below_used_allowed(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        ok(A("POST", "/loans", root, json={"kind": "pinjaman", "new_nasabah": {"name": "TEST_nas23cb", "wilayah": pa["wil"], "phone": "0812",
             "petugas_id": pa["id"]}, "pokok": 150000, "bunga_pct": 20, "tenor": 10, "frequency": "harian", "adm_mode": "persen",
             "adm_value": 0, "tab_mode": "persen", "tab_value": 0, "source": "cashbond", "cashbond_petugas_id": pa["id"], "start_date": D(1)}))
        sid = period(root, ctx["opid"])["setoran"][0]["id"]
        ok(A("PUT", f"/cashbond/setoran/{sid}", pa["tok"], json={"amount": 10000, "date": D(1)}))
        assert saldo(root, pa["id"]) == -140000
        d = ok(A("DELETE", f"/cashbond/setoran/{sid}", pa["tok"]))
        assert d["period_deleted"] is False
        assert saldo(root, pa["id"]) == -150000
        assert period(root, ctx["opid"])["status"] == "open"

    def test_12_open_empty_period_auto_deleted(self, ctx):
        pb, root = ctx["pets"]["B"], ctx["root"]
        r = ok(A("POST", "/cashbond/setoran", root, json={"amount": 250000, "petugas_id": pb["id"], "date": D(1)}))
        sid = period(pb["tok"], r["period_id"])["setoran"][0]["id"]
        d = ok(A("DELETE", f"/cashbond/setoran/{sid}", pb["tok"]))
        assert d["period_deleted"] is True
        assert A("GET", f"/cashbond/periods/{r['period_id']}", pb["tok"]).status_code == 404

    def test_13_validation(self, ctx):
        pa = ctx["pets"]["A"]
        assert A("PUT", "/cashbond/setoran/nope", pa["tok"], json={"amount": 5}).status_code == 404
        assert A("DELETE", "/cashbond/setoran/nope", pa["tok"]).status_code == 404
