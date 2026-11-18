# Iteration 21: PUT /loans/{id} edit numbers (pokok/bunga/tenor/adm/tab/date) + DELETE loan by petugas; scope, validations, archive guard
import os
import json
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
NOW = datetime.now(ZoneInfo("Asia/Jakarta")).date()
D = lambda n: (NOW - timedelta(days=n)).isoformat()
TD = NOW.isoformat()
PW = "Test@1234"
MAIN_EMAIL, MAIN_PW = "sarahhafia16@gmail.com", "Asgard@2026"


def A(m, p, tok, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def login(em, pw=PW):
    return ok(requests.post(f"{API}/auth/login", json={"email": em, "password": pw}))["token"]


def new_loan(tok, name, pet, pokok=500000, date=None):
    return ok(A("POST", "/loans", tok, json={"kind": "pinjaman", "new_nasabah": {"name": name, "wilayah": pet["wil"], "phone": "0811",
              "petugas_id": pet["id"]}, "pokok": pokok, "bunga_pct": 20, "tenor": 10, "frequency": "harian", "adm_mode": "persen",
              "adm_value": 5, "tab_mode": "persen", "tab_value": 2, "source": "kas", "color": "merah", "start_date": date}))


def body(ln, **kw):
    b = {"name": ln["nasabah_name"], "phone": ln.get("phone", ""), "wilayah": ln.get("wilayah", ""), "color": ln.get("color", ""),
         "note": "", "pokok": ln["pokok"], "bunga_pct": ln["bunga_pct"], "tenor": ln["tenor"], "frequency": ln["frequency"],
         "adm_mode": ln["adm_mode"], "adm_value": ln["adm_value"], "tab_mode": ln["tab_mode"], "tab_value": ln["tab_value"],
         "denda_per_hari": ln.get("denda_per_hari", 0), "start_date": ln["date"]}
    b.update(kw)
    return b


def ledger_for(tok, ref):
    rows = ok(A("GET", "/ledger", tok, params={"start": D(40), "end": TD}))
    rows = rows.get("rows", rows) if isinstance(rows, dict) else rows
    return [r for r in rows if r.get("ref") == ref]


@pytest.fixture(scope="module")
def ctx():
    main = login(MAIN_EMAIL, MAIN_PW)
    main_loans_before = len(ok(A("GET", "/loans", main)))
    suf = uuid.uuid4().hex[:6]
    em = f"test_r21{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT21_{suf}", "access_code": f"TI21{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root21", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        pets = {}
        for tag, wil, menus in (("A", "TEST_WA", ["pinjaman", "dasbor", "laporan_keuangan", "tabungan", "cashbond_petugas", "pembayaran"]),
                                ("B", "TEST_WB", ["pinjaman", "dasbor"]), ("C", "TEST_WC", ["dasbor"])):
            e = f"test_pet21{tag}{suf}@test.com"
            ok(A("POST", "/users", root, json={"name": f"TEST_pet21{tag}", "email": e, "password": PW, "role": "petugas",
                                               "wilayah": wil, "menus": menus}))
            tok = login(e)
            me = ok(A("GET", "/auth/me", tok))
            pets[tag] = {"tok": tok, "id": me.get("id") or me.get("user", {}).get("id"), "wil": wil, "email": e}
        yield {"root": root, "pets": pets, "main": main, "ws": ws, "email": em}
    finally:
        if os.environ.get("KEEP_WS"):
            json.dump({"ws": ws, "email": em, "suf": suf}, open("/tmp/it21_ws.json", "w"))
        else:
            print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)
        assert len(ok(A("GET", "/loans", main))) == main_loans_before


class TestLoanNumbersEdit:
    def test_01_petugas_edit_numbers_and_date(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        ln = new_loan(root, "TEST_nas21", pa, date=D(10))
        assert ln["date"] == D(10) and ln["adm"] == 25000 and ln["tabungan"] == 10000
        pay = ok(A("POST", "/payments", root, json={"loan_id": ln["id"], "amount": 60000, "date": D(8)}))
        ctx["L1"], ctx["pay1"] = ln, pay
        r = ok(A("PUT", f"/loans/{ln['id']}", pa["tok"], json=body(ln, pokok=1000000, bunga_pct=10, tenor=20, adm_value=3,
                                                                    tab_value=1, start_date=D(9))))
        assert (r["pokok"], r["total_bunga"], r["total_utang"], r["angsuran"]) == (1000000, 100000, 1100000, 55000)
        assert (r["adm"], r["tabungan"], r["cair"]) == (30000, 10000, 960000)
        assert (r["paid_total"], r["sisa"], r["status"]) == (60000, 1040000, "aktif")
        assert r["date"] == D(9) and r["start_date"] == D(9)
        led = ledger_for(root, ln["id"])
        types = sorted((x["type"], x["amount"], x["date"]) for x in led)
        assert types == [("adm", 30000, D(9)), ("pencairan", 1000000, D(9)), ("tabungan_setor", 10000, D(9))], types
        full = ok(A("GET", f"/loans/{ln['id']}", root))
        assert len(full["payments"]) == 1 and full["payments"][0]["sisa_after"] == 1040000
        assert len(full["schedule"]) == 20
        nas = [n for n in ok(A("GET", "/nasabah", root)) if n["id"] == ln["nasabah_id"]][0]
        assert nas["savings"] == 10000

    def test_02_ledger_report_new_date_only(self, ctx):
        ln = ctx["L1"]
        rows = ok(A("GET", "/ledger", ctx["root"], params={"start": D(10), "end": D(10)}))
        rows = rows.get("rows", rows) if isinstance(rows, dict) else rows
        assert not [x for x in rows if x.get("ref") == ln["id"]]
        rows = ok(A("GET", "/ledger", ctx["root"], params={"start": D(9), "end": D(9)}))
        rows = rows.get("rows", rows) if isinstance(rows, dict) else rows
        assert any(x.get("ref") == ln["id"] and x["type"] == "pencairan" and x["amount"] == 1000000 for x in rows)

    def test_03_buku_cicilan_reflects(self, ctx):
        ln = ctx["L1"]
        d = ok(A("GET", "/buku-cicilan", ctx["root"], params={"start": D(10), "end": TD}))
        rows = [r for m in d["months"] for r in m["rows"] if r["loan_id"] == ln["id"]]
        assert rows and all(r["date"] == D(9) for r in rows), rows[:1]
        assert "1100000" in json.dumps(rows) or "55000" in json.dumps(rows) or "1000000" in json.dumps(rows)

    def test_04_validations(self, ctx):
        ln, pa = ctx["L1"], ctx["pets"]["A"]
        cur = ok(A("GET", f"/loans/{ln['id']}", ctx["root"]))
        cases = [body(cur, start_date=D(7)), body(cur, start_date=(NOW + timedelta(days=2)).isoformat()), body(cur, pokok=0),
                 body(cur, pokok=50000, bunga_pct=0, adm_value=0, tab_value=0), body(cur, tenor=0), body(cur, frequency="xx"),
                 body(cur, name="  "), body(cur, start_date="2025-13-40")]
        for c in cases:
            r = A("PUT", f"/loans/{ln['id']}", pa["tok"], json=c)
            assert r.status_code == 400, (c, r.status_code, r.text)
        after = ok(A("GET", f"/loans/{ln['id']}", ctx["root"]))
        for k in ("pokok", "total_utang", "date", "sisa", "adm", "tabungan"):
            assert after[k] == cur[k], k
        assert len(ledger_for(ctx["root"], ln["id"])) == 3

    def test_05_total_equal_paid_becomes_lunas_then_back(self, ctx):
        ln = ctx["L1"]
        cur = ok(A("GET", f"/loans/{ln['id']}", ctx["root"]))
        r = ok(A("PUT", f"/loans/{ln['id']}", ctx["root"], json=body(cur, pokok=60000, bunga_pct=0, tenor=1, adm_value=0, tab_value=0)))
        assert r["status"] == "lunas" and r["sisa"] == 0
        r = ok(A("PUT", f"/loans/{ln['id']}", ctx["root"], json=body(r, pokok=1000000, bunga_pct=10, tenor=20, adm_value=3, tab_value=1)))
        assert r["status"] == "aktif" and r["sisa"] == 1040000 and "lunas_via" not in r

    def test_06_scope_other_petugas_404_no_menu_403(self, ctx):
        ln, pb, pc = ctx["L1"], ctx["pets"]["B"], ctx["pets"]["C"]
        cur = ok(A("GET", f"/loans/{ln['id']}", ctx["root"]))
        assert A("PUT", f"/loans/{ln['id']}", pb["tok"], json=body(cur, pokok=2000000)).status_code == 404
        assert A("DELETE", f"/loans/{ln['id']}", pb["tok"]).status_code == 404
        assert A("PUT", f"/loans/{ln['id']}", pc["tok"], json=body(cur)).status_code == 403
        assert A("DELETE", f"/loans/{ln['id']}", pc["tok"]).status_code == 403

    def test_07_savings_tx_replaced(self, ctx):
        # withdrawal is blocked while loan active (business rule), so verify potongan savings_tx is replaced, not duplicated
        ln, pa = ctx["L1"], ctx["pets"]["A"]
        assert A("POST", "/savings/withdraw", pa["tok"], json={"nasabah_id": ln["nasabah_id"], "amount": 10000}).status_code == 400
        cur = ok(A("GET", f"/loans/{ln['id']}", ctx["root"]))
        r = ok(A("PUT", f"/loans/{ln['id']}", pa["tok"], json=body(cur, tab_mode="nominal", tab_value=25000)))
        assert r["tabungan"] == 25000 and r["cair"] == 1000000 - 30000 - 25000
        nas = [n for n in ok(A("GET", "/nasabah", ctx["root"])) if n["id"] == ln["nasabah_id"]][0]
        assert nas["savings"] == 25000
        r = ok(A("PUT", f"/loans/{ln['id']}", pa["tok"], json=body(r, tab_mode="persen", tab_value=1)))
        nas = [n for n in ok(A("GET", "/nasabah", ctx["root"])) if n["id"] == ln["nasabah_id"]][0]
        assert nas["savings"] == 10000 and r["tabungan"] == 10000

    def test_08_topup_edit(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        base = new_loan(root, "TEST_nas21_tu", pa, pokok=300000, date=D(6))
        tu = ok(A("POST", f"/loans/{base['id']}/topup", root, json={"kind": "topup", "pokok": 800000, "bunga_pct": 20, "tenor": 10,
                 "frequency": "harian", "adm_mode": "persen", "adm_value": 0, "tab_mode": "persen", "tab_value": 0, "source": "kas",
                 "start_date": D(4)}))
        ctx["TU"], ctx["BASE"] = tu, base
        assert tu["sisa_lama"] == 360000
        assert A("PUT", f"/loans/{tu['id']}", pa["tok"], json=body(tu, pokok=300000)).status_code == 400
        r = ok(A("PUT", f"/loans/{tu['id']}", pa["tok"], json=body(tu, pokok=900000, start_date=D(3))))
        assert r["cair"] == 540000 and r["date"] == D(3)
        pel = [x for x in ledger_for(root, base["id"]) if x["type"] == "pelunasan_topup"]
        assert pel and pel[0]["date"] == D(3)
        assert A("DELETE", f"/loans/{base['id']}", pa["tok"]).status_code == 400  # child exists

    def test_09_petugas_delete_own(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        tu, base = ctx["TU"], ctx["BASE"]
        assert ok(A("DELETE", f"/loans/{tu['id']}", pa["tok"]))["ok"]
        assert A("GET", f"/loans/{tu['id']}", root).status_code == 404
        assert not ledger_for(root, tu["id"])
        b = ok(A("GET", f"/loans/{base['id']}", root))
        assert b["status"] == "aktif" and b["sisa"] == 360000
        assert ok(A("DELETE", f"/loans/{base['id']}", pa["tok"]))["ok"]
        assert not ledger_for(root, base["id"])

    def test_10_archived_blocks_edit_delete(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        ln = ctx["L1"]
        per = ok(A("POST", "/cashbond/setoran", root, json={"amount": 2000000, "petugas_id": pa["id"], "date": D(12)}))
        ok(A("POST", f"/cashbond/periods/{per['period_id']}/confirm", root))
        cur = ok(A("GET", f"/loans/{ln['id']}", root))
        r = A("PUT", f"/loans/{ln['id']}", pa["tok"], json=body(cur, pokok=1200000))
        assert r.status_code == 400 and "arsip" in r.text.lower(), r.text
        r = A("DELETE", f"/loans/{ln['id']}", pa["tok"])
        assert r.status_code == 400, r.text
        assert ok(A("GET", f"/loans/{ln['id']}", root))["pokok"] == 1000000
