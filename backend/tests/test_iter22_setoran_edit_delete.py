# Iteration 22: Cashbond setoran edit/delete on OPEN period (PUT/DELETE /cashbond/setoran/{sid}), legacy id backfill,
# plus regression of loan edit/delete minor fixes (ts ordering, cashbond saldo re-check, cashbond_usage, savings guard on delete)
import os
import json
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests
from pymongo import MongoClient

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
NOW = datetime.now(ZoneInfo("Asia/Jakarta")).date()
D = lambda n: (NOW - timedelta(days=n)).isoformat()
TD = NOW.isoformat()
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


def periods(tok, pid=None):
    return ok(A("GET", "/cashbond/periods", tok, params={"petugas_id": pid} if pid else {}))


def open_p(tok, pid=None):
    return [p for p in periods(tok, pid) if p["status"] == "open"]


def body(ln, **kw):
    b = {"name": ln["nasabah_name"], "phone": ln.get("phone", ""), "wilayah": ln.get("wilayah", ""), "color": ln.get("color", ""),
         "note": "", "pokok": ln["pokok"], "bunga_pct": ln["bunga_pct"], "tenor": ln["tenor"], "frequency": ln["frequency"],
         "adm_mode": ln["adm_mode"], "adm_value": ln["adm_value"], "tab_mode": ln["tab_mode"], "tab_value": ln["tab_value"],
         "denda_per_hari": ln.get("denda_per_hari", 0), "start_date": ln["date"]}
    b.update(kw)
    return b


@pytest.fixture(scope="module")
def ctx():
    main = login(MAIN_EMAIL, MAIN_PW)
    main_periods_before = len(periods(main))
    suf = uuid.uuid4().hex[:6]
    em = f"test_r22{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT22_{suf}", "access_code": f"TI22{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root22", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        pets = {}
        for tag, wil in (("A", "TEST_WA"), ("B", "TEST_WB")):
            e = f"test_pet22{tag}{suf}@test.com"
            ok(A("POST", "/users", root, json={"name": f"TEST_pet22{tag}", "email": e, "password": PW, "role": "petugas", "wilayah": wil,
                                               "menus": ["pinjaman", "dasbor", "cashbond_petugas", "pembayaran", "tabungan"]}))
            tok = login(e)
            me = ok(A("GET", "/auth/me", tok))
            pets[tag] = {"tok": tok, "id": me.get("id") or me.get("user", {}).get("id"), "wil": wil, "email": e}
        yield {"root": root, "pets": pets, "main": main, "ws": ws, "email": em}
    finally:
        if os.environ.get("KEEP_WS"):
            json.dump({"ws": ws, "email": em, "suf": suf}, open("/tmp/it22_ws.json", "w"))
        else:
            print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)
        assert len(periods(main)) == main_periods_before


class TestSetoranEditDelete:
    def test_01_setoran_ids_and_saldo(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        r1 = ok(A("POST", "/cashbond/setoran", root, json={"amount": 1000000, "petugas_id": pa["id"], "date": D(5), "note": "TEST_s1"}))
        r2 = ok(A("POST", "/cashbond/setoran", pa["tok"], json={"amount": 500000, "date": D(3), "note": "TEST_s2"}))
        assert r1["period_id"] == r2["period_id"]
        ctx["pid"] = r1["period_id"]
        p = ok(A("GET", f"/cashbond/periods/{ctx['pid']}", pa["tok"]))
        assert len(p["setoran"]) == 2 and all(e.get("id") for e in p["setoran"])
        assert p["modal"] == 1500000 and p["saldo"] == 1500000
        ctx["s1"], ctx["s2"] = p["setoran"][0]["id"], p["setoran"][1]["id"]
        assert saldo(root, pa["id"]) == 1500000
        assert ok(A("GET", "/dashboard", pa["tok"]))["cashbond_saldo"] == 1500000

    def test_02_owner_edit_updates_period_ledger_saldo(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        ok(A("PUT", f"/cashbond/setoran/{ctx['s1']}", pa["tok"], json={"amount": 800000, "date": D(6), "note": "TEST_edited"}))
        p = ok(A("GET", f"/cashbond/periods/{ctx['pid']}", root))
        e = [x for x in p["setoran"] if x["id"] == ctx["s1"]][0]
        assert (e["amount"], e["date"], e["note"]) == (800000, D(6), "TEST_edited")
        assert p["modal"] == 1300000 and p["start_date"] == D(6) and p["saldo"] == 1300000
        led = [x for x in p["rows"] if x.get("setoran_id") == ctx["s1"]]
        assert len(led) == 1 and led[0]["amount"] == 800000 and led[0]["date"] == D(6)
        assert saldo(root, pa["id"]) == 1300000
        assert ok(A("GET", "/dashboard", pa["tok"]))["cashbond_saldo"] == 1300000

    def test_03_root_edit(self, ctx):
        ok(A("PUT", f"/cashbond/setoran/{ctx['s2']}", ctx["root"], json={"amount": 600000, "date": D(3), "note": "TEST_root"}))
        assert saldo(ctx["root"], ctx["pets"]["A"]["id"]) == 1400000

    def test_04_scope_and_validation(self, ctx):
        pb, pa = ctx["pets"]["B"], ctx["pets"]["A"]
        assert A("PUT", f"/cashbond/setoran/{ctx['s1']}", pb["tok"], json={"amount": 1, "date": D(1)}).status_code == 404
        assert A("DELETE", f"/cashbond/setoran/{ctx['s1']}", pb["tok"]).status_code == 404
        assert A("PUT", f"/cashbond/setoran/{ctx['s1']}", pa["tok"], json={"amount": 0, "date": D(1)}).status_code == 400
        assert A("PUT", f"/cashbond/setoran/{ctx['s1']}", pa["tok"], json={"amount": 5, "date": (NOW + timedelta(days=3)).isoformat()}).status_code == 400
        assert A("PUT", "/cashbond/setoran/nope", pa["tok"], json={"amount": 5}).status_code == 404
        assert A("DELETE", "/cashbond/setoran/nope", pa["tok"]).status_code == 404
        assert A("GET", f"/cashbond/periods/{ctx['pid']}", pb["tok"]).status_code == 404
        assert saldo(ctx["root"], pa["id"]) == 1400000

    def test_05_delete_one_keeps_period(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        r = ok(A("DELETE", f"/cashbond/setoran/{ctx['s2']}", pa["tok"]))
        assert r["period_deleted"] is False
        p = ok(A("GET", f"/cashbond/periods/{ctx['pid']}", root))
        assert [x["id"] for x in p["setoran"]] == [ctx["s1"]] and p["modal"] == 800000
        assert not [x for x in p["rows"] if x.get("setoran_id") == ctx["s2"]]
        assert saldo(root, pa["id"]) == 800000

    def test_06_delete_last_with_other_mutations_keeps_period(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        ln = ok(A("POST", "/loans", root, json={"kind": "pinjaman", "new_nasabah": {"name": "TEST_nas22", "wilayah": pa["wil"], "phone": "0811",
                  "petugas_id": pa["id"]}, "pokok": 100000, "bunga_pct": 20, "tenor": 10, "frequency": "harian", "adm_mode": "persen",
                  "adm_value": 0, "tab_mode": "persen", "tab_value": 0, "source": "kas", "start_date": D(2)}))
        ctx["ln"] = ln
        r = ok(A("DELETE", f"/cashbond/setoran/{ctx['s1']}", pa["tok"]))
        assert r["period_deleted"] is False
        p = ok(A("GET", f"/cashbond/periods/{ctx['pid']}", root))
        assert p["setoran"] == [] and p["modal"] == 0 and p["status"] == "open"
        assert saldo(root, pa["id"]) == -100000  # loan pencairan remains
        # new setoran goes into same open period
        r = ok(A("POST", "/cashbond/setoran", root, json={"amount": 300000, "petugas_id": pa["id"], "date": D(2)}))
        assert r["period_id"] == ctx["pid"]
        assert saldo(root, pa["id"]) == 200000

    def test_07_delete_last_no_mutations_deletes_period(self, ctx):
        pb, root = ctx["pets"]["B"], ctx["root"]
        r = ok(A("POST", "/cashbond/setoran", root, json={"amount": 250000, "petugas_id": pb["id"], "date": D(1)}))
        p = ok(A("GET", f"/cashbond/periods/{r['period_id']}", pb["tok"]))
        d = ok(A("DELETE", f"/cashbond/setoran/{p['setoran'][0]['id']}", pb["tok"]))
        assert d["period_deleted"] is True
        assert A("GET", f"/cashbond/periods/{r['period_id']}", pb["tok"]).status_code == 404
        assert saldo(root, pb["id"]) == 0 and periods(root, pb["id"]) == []

    def test_08_confirmed_period_blocks(self, ctx):
        pb, root = ctx["pets"]["B"], ctx["root"]
        r = ok(A("POST", "/cashbond/setoran", root, json={"amount": 400000, "petugas_id": pb["id"], "date": D(1)}))
        p = ok(A("GET", f"/cashbond/periods/{r['period_id']}", pb["tok"]))
        assert p["period_no"] == 1
        sid = p["setoran"][0]["id"]
        ok(A("POST", f"/cashbond/periods/{r['period_id']}/confirm", root))
        for tok in (pb["tok"], root):
            r1 = A("PUT", f"/cashbond/setoran/{sid}", tok, json={"amount": 1, "date": D(1)})
            assert r1.status_code == 400, r1.text
            assert A("DELETE", f"/cashbond/setoran/{sid}", tok).status_code == 400
        p2 = ok(A("GET", f"/cashbond/periods/{r['period_id']}", root))
        assert p2["setoran"][0]["amount"] == 400000 and p2["saldo"] == 400000

    def test_09_legacy_setoran_without_id(self, ctx):
        pb, root = ctx["pets"]["B"], ctx["root"]
        r = ok(A("POST", "/cashbond/setoran", root, json={"amount": 111000, "petugas_id": pb["id"], "date": D(1)}))
        ok(A("POST", "/cashbond/setoran", root, json={"amount": 222000, "petugas_id": pb["id"], "date": D(1)}))
        pid, ws = r["period_id"], ctx["ws"]
        doc = MDB.cashbond_periods.find_one({"id": pid, "ws": ws})
        legacy = [{k: v for k, v in e.items() if k != "id"} for e in doc["setoran"]]
        MDB.cashbond_periods.update_one({"id": pid, "ws": ws}, {"$set": {"setoran": legacy}})
        MDB.ledger.update_many({"ws": ws, "ref": pid, "type": "cashbond_petugas"}, {"$unset": {"setoran_id": ""}})
        p = ok(A("GET", f"/cashbond/periods/{pid}", pb["tok"]))
        assert all(e.get("id") for e in p["setoran"])
        ids = [e["id"] for e in p["setoran"]]
        p_again = ok(A("GET", f"/cashbond/periods/{pid}", pb["tok"]))
        assert [e["id"] for e in p_again["setoran"]] == ids  # stable
        ok(A("PUT", f"/cashbond/setoran/{ids[1]}", pb["tok"], json={"amount": 200000, "date": D(1)}))
        led = MDB.ledger.find_one({"ws": ws, "setoran_id": ids[1]})
        assert led and led["amount"] == 200000
        assert saldo(root, pb["id"]) == 311000
        d = ok(A("DELETE", f"/cashbond/setoran/{ids[0]}", pb["tok"]))
        assert d["period_deleted"] is False
        assert saldo(root, pb["id"]) == 200000

    def test_10_delete_setoran_used_by_cashbond_loan_saldo_negative_probe(self, ctx):
        """Probe: deleting/lowering setoran after cashbond funds were disbursed -> saldo goes negative (no guard)."""
        pb, root = ctx["pets"]["B"], ctx["root"]
        pid = open_p(root, pb["id"])[0]["id"]
        sid = ok(A("GET", f"/cashbond/periods/{pid}", root))["setoran"][0]["id"]
        ln = ok(A("POST", "/loans", root, json={"kind": "pinjaman", "new_nasabah": {"name": "TEST_nas22cb", "wilayah": pb["wil"], "phone": "0812",
                  "petugas_id": pb["id"]}, "pokok": 150000, "bunga_pct": 20, "tenor": 10, "frequency": "harian", "adm_mode": "persen",
                  "adm_value": 0, "tab_mode": "persen", "tab_value": 0, "source": "cashbond", "cashbond_petugas_id": pb["id"], "start_date": D(1)}))
        ctx["cbln"] = ln
        r = A("PUT", f"/cashbond/setoran/{sid}", pb["tok"], json={"amount": 10000, "date": D(1)})
        print("lower setoran below used:", r.status_code, r.text, "saldo", saldo(root, pb["id"]))
        ctx["probe_negative"] = (r.status_code, saldo(root, pb["id"]))
        if r.status_code == 200:
            ok(A("PUT", f"/cashbond/setoran/{sid}", pb["tok"], json={"amount": 200000, "date": D(1)}))
        assert r.status_code == 400, f"no guard: saldo became {ctx['probe_negative'][1]}"


class TestLoanRegression:
    def test_11_same_day_as_first_payment_ts_order(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        ln = ok(A("POST", "/loans", root, json={"kind": "pinjaman", "new_nasabah": {"name": "TEST_nas22b", "wilayah": pa["wil"], "phone": "0811",
                  "petugas_id": pa["id"]}, "pokok": 100000, "bunga_pct": 20, "tenor": 10, "frequency": "harian", "adm_mode": "persen",
                  "adm_value": 0, "tab_mode": "persen", "tab_value": 0, "source": "kas", "start_date": D(4)}))
        pay = ok(A("POST", "/payments", root, json={"loan_id": ln["id"], "amount": 12000, "date": D(2)}))
        r = ok(A("PUT", f"/loans/{ln['id']}", pa["tok"], json=body(ln, start_date=D(2))))
        full = ok(A("GET", f"/loans/{ln['id']}", root))
        p0 = full["payments"][0]
        assert r["date"] == D(2) and r["ts"] < p0["ts"], (r["ts"], p0["ts"])
        led = MDB.ledger.find_one({"ws": ctx["ws"], "ref": ln["id"], "type": "pencairan"})
        assert led["ts"] < p0["ts"]

    def test_12_cashbond_loan_edit_saldo_check_and_usage(self, ctx):
        pb, root = ctx["pets"]["B"], ctx["root"]
        ln = ctx["cbln"]
        s = saldo(root, pb["id"])
        r = A("PUT", f"/loans/{ln['id']}", root, json=body(ln, pokok=ln["pokok"] + s + 50000))
        assert r.status_code == 400 and "cashbond" in r.text.lower(), r.text
        r = ok(A("PUT", f"/loans/{ln['id']}", root, json=body(ln, pokok=ln["pokok"] + 10000)))
        u = list(MDB.cashbond_usage.find({"ws": ctx["ws"], "loan_id": ln["id"]}))
        assert u and u[0]["amount"] == r["cair"]

    def test_13_check_op_on_edit_delete(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        ln = ctx["ln"]
        ok(A("PUT", "/settings", root, json={"holidays": [TD], "op_enabled": False}))
        try:
            assert A("PUT", f"/loans/{ln['id']}", pa["tok"], json=body(ln)).status_code == 403
            assert A("DELETE", f"/loans/{ln['id']}", pa["tok"]).status_code == 403
        finally:
            ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))

    def test_14_delete_loan_savings_negative_guard(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        ln = ok(A("POST", "/loans", root, json={"kind": "pinjaman", "new_nasabah": {"name": "TEST_nas22c", "wilayah": pa["wil"], "phone": "0811",
                  "petugas_id": pa["id"]}, "pokok": 100000, "bunga_pct": 0, "tenor": 1, "frequency": "harian", "adm_mode": "persen",
                  "adm_value": 0, "tab_mode": "nominal", "tab_value": 20000, "source": "kas", "start_date": D(3)}))
        ok(A("POST", "/payments", root, json={"loan_id": ln["id"], "amount": 100000, "date": D(2)}))
        w = A("POST", "/savings/withdraw", root, json={"nasabah_id": ln["nasabah_id"], "amount": 15000})
        assert w.status_code == 200, w.text
        r = A("DELETE", f"/loans/{ln['id']}", root)
        assert r.status_code == 400, r.text
        assert A("GET", f"/loans/{ln['id']}", root).status_code == 200
        nas = [n for n in ok(A("GET", "/nasabah", root)) if n["id"] == ln["nasabah_id"]][0]
        assert nas["savings"] == 5000
