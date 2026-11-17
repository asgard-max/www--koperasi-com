# Iteration 19: Loan edit info (PUT /loans/{id}/info) & delete by petugas, scoped; amounts immutable; guards (topup child, archived)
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
TD = NOW.isoformat()
D10 = (NOW - timedelta(days=10)).isoformat()
PW = "Test@1234"
MAIN_EMAIL, MAIN_PW = "sarahhafia16@gmail.com", "Asgard@2026"


def A(m, p, tok, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def login(em, pw=PW):
    return ok(requests.post(f"{API}/auth/login", json={"email": em, "password": pw}))["token"]


def new_loan(tok, name, pet, pokok=500000):
    return ok(A("POST", "/loans", tok, json={"kind": "pinjaman", "new_nasabah": {"name": name, "wilayah": pet["wil"], "phone": "0811",
              "petugas_id": pet["id"]}, "pokok": pokok, "bunga_pct": 20, "tenor": 10, "frequency": "harian", "adm_mode": "persen",
              "adm_value": 5, "tab_mode": "persen", "tab_value": 2, "source": "kas", "color": "merah"}))


@pytest.fixture(scope="module")
def ctx():
    main = login(MAIN_EMAIL, MAIN_PW)
    main_loans_before = len(ok(A("GET", "/loans", main)))
    suf = uuid.uuid4().hex[:6]
    em = f"test_r19{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT19_{suf}", "access_code": f"TI19{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root19", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        pets = {}
        for tag, wil, menus in (("A", "TEST_WA", ["pinjaman", "dasbor", "laporan_keuangan", "tabungan", "cashbond_petugas"]),
                                ("B", "TEST_WB", ["pinjaman", "dasbor"]), ("C", "TEST_WC", ["dasbor"])):
            e = f"test_pet19{tag}{suf}@test.com"
            ok(A("POST", "/users", root, json={"name": f"TEST_pet19{tag}", "email": e, "password": PW, "role": "petugas",
                                               "wilayah": wil, "menus": menus}))
            tok = login(e)
            me = ok(A("GET", "/auth/me", tok))
            pid = me.get("id") or me.get("user", {}).get("id")
            pets[tag] = {"tok": tok, "id": pid, "wil": wil, "email": e}
        yield {"root": root, "pets": pets, "main": main}
    finally:
        if os.environ.get("KEEP_WS"):
            json.dump({"ws": ws, "email": em, "suf": suf}, open("/tmp/it19_ws.json", "w"))
        else:
            print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)
        assert len(ok(A("GET", "/loans", main))) == main_loans_before


class TestLoanEditDelete:
    def test_01_petugas_edit_own_loan(self, ctx):
        pa = ctx["pets"]["A"]
        ln = new_loan(ctx["root"], "TEST_nas19", pa)
        ctx["L1"] = ln
        pay = ok(A("POST", "/payments", ctx["root"], json={"loan_id": ln["id"], "amount": 60000}))
        ctx["pay1"] = pay
        r = ok(A("PUT", f"/loans/{ln['id']}/info", pa["tok"], json={"name": "  TEST_nas19_edit ", "nik": "123", "phone": "0899",
                 "address": "Jl TEST", "wilayah": pa["wil"], "color": "hijau", "note": "TEST_note",
                 "pokok": 1, "tenor": 99, "bunga_pct": 0}))
        assert r["nasabah_name"] == "TEST_nas19_edit" and r["phone"] == "0899" and r["color"] == "hijau" and r["note"] == "TEST_note"
        # amounts immutable
        for k in ("pokok", "tenor", "bunga_pct", "total_utang", "angsuran", "paid_total", "sisa"):
            assert r[k] == ln[k] or (k in ("paid_total", "sisa")), k
        assert r["pokok"] == 500000 and r["tenor"] == 10 and r["bunga_pct"] == 20
        lst = [x for x in ok(A("GET", "/loans", pa["tok"])) if x["id"] == ln["id"]][0]
        assert lst["nasabah_name"] == "TEST_nas19_edit"
        nas = [n for n in ok(A("GET", "/nasabah", ctx["root"])) if n["id"] == ln["nasabah_id"]][0]
        assert nas["name"] == "TEST_nas19_edit" and nas["nik"] == "123" and nas["address"] == "Jl TEST" and nas["phone"] == "0899"
        det = ok(A("GET", f"/loans/{ln['id']}", ctx["root"]))
        assert all(p["nasabah_name"] == "TEST_nas19_edit" for p in det["payments"]) and det["payments"]
        led = ok(A("GET", "/ledger", ctx["root"], params={"start": D10, "end": TD}))
        mine = [r for r in led["rows"] if r.get("nasabah_id") == ln["nasabah_id"] or r.get("ref") in (ln["id"], pay.get("id"))]
        assert mine and all(r["nasabah_name"] == "TEST_nas19_edit" for r in mine), [r.get("nasabah_name") for r in mine]
        st = ok(A("GET", "/savings/tx", ctx["root"], params={"start": D10, "end": TD, "nasabah_id": ln["nasabah_id"]}))
        rows = st["rows"] if isinstance(st, dict) else st
        assert rows and all(x["nasabah_name"] == "TEST_nas19_edit" for x in rows)

    def test_02_empty_name_400(self, ctx):
        pa = ctx["pets"]["A"]
        for nm in ("", "   "):
            r = A("PUT", f"/loans/{ctx['L1']['id']}/info", pa["tok"], json={"name": nm})
            assert r.status_code == 400, r.text
        assert A("PUT", f"/loans/{ctx['L1']['id']}/info", pa["tok"], json={}).status_code == 422

    def test_03_other_petugas_404(self, ctx):
        pb = ctx["pets"]["B"]
        lid = ctx["L1"]["id"]
        assert A("PUT", f"/loans/{lid}/info", pb["tok"], json={"name": "TEST_hack"}).status_code == 404
        assert A("DELETE", f"/loans/{lid}", pb["tok"]).status_code == 404
        assert ok(A("GET", f"/loans/{lid}", ctx["root"]))["nasabah_name"] == "TEST_nas19_edit"

    def test_04_no_menu_403(self, ctx):
        pc = ctx["pets"]["C"]
        lid = ctx["L1"]["id"]
        assert A("PUT", f"/loans/{lid}/info", pc["tok"], json={"name": "TEST_x"}).status_code == 403
        assert A("DELETE", f"/loans/{lid}", pc["tok"]).status_code == 403

    def test_05_topup_child_blocks_delete(self, ctx):
        pa = ctx["pets"]["A"]
        lid = ctx["L1"]["id"]
        tu = ok(A("POST", f"/loans/{lid}/topup", pa["tok"], json={"kind": "topup", "pokok": 800000, "bunga_pct": 20, "tenor": 10,
                  "frequency": "harian", "adm_mode": "persen", "adm_value": 0, "tab_mode": "persen", "tab_value": 0, "source": "kas"}))
        r = A("DELETE", f"/loans/{lid}", pa["tok"])
        assert r.status_code == 400, r.text
        ok(A("DELETE", f"/loans/{tu['id']}", pa["tok"]))
        prev = ok(A("GET", f"/loans/{lid}", ctx["root"]))
        assert prev["status"] == "aktif" and prev["paid_total"] == 60000

    def test_06_petugas_delete_own(self, ctx):
        pa = ctx["pets"]["A"]
        ln = ctx["L1"]
        sav_before = [n for n in ok(A("GET", "/nasabah", ctx["root"])) if n["id"] == ln["nasabah_id"]][0]["savings"]
        ok(A("DELETE", f"/loans/{ln['id']}", pa["tok"]))
        assert A("GET", f"/loans/{ln['id']}", ctx["root"]).status_code == 404
        assert not any(x["id"] == ln["id"] for x in ok(A("GET", "/loans", ctx["root"])))
        led = ok(A("GET", "/ledger", ctx["root"], params={"start": D10, "end": TD}))
        assert not any(r.get("ref") in (ln["id"], ctx["pay1"].get("id")) for r in led["rows"])
        pays = ok(A("GET", "/payments", ctx["root"], params={"start": D10, "end": TD}))
        prow = pays["rows"] if isinstance(pays, dict) else pays
        assert not any(p.get("loan_id") == ln["id"] for p in prow)
        sav_after = [n for n in ok(A("GET", "/nasabah", ctx["root"])) if n["id"] == ln["nasabah_id"]][0]["savings"]
        assert sav_after == sav_before - ln["tabungan"]

    def test_07_archived_blocks_delete(self, ctx):
        pa = ctx["pets"]["A"]
        r = ok(A("POST", "/cashbond/setoran", ctx["root"], json={"petugas_id": pa["id"], "amount": 1000000, "note": "TEST_s19"}))
        ln = new_loan(ctx["root"], "TEST_nas19b", pa, 300000)
        ok(A("POST", f"/cashbond/periods/{r['period_id']}/confirm", ctx["root"]))
        d = A("DELETE", f"/loans/{ln['id']}", pa["tok"])
        assert d.status_code == 400, d.text
        d2 = A("DELETE", f"/loans/{ln['id']}", ctx["root"])
        assert d2.status_code == 400, d2.text
        # edit info still allowed on archived loan (name only metadata)
        e = A("PUT", f"/loans/{ln['id']}/info", pa["tok"], json={"name": "TEST_nas19b_edit", "wilayah": pa["wil"]})
        print("edit archived loan info:", e.status_code)
        assert ok(A("GET", f"/loans/{ln['id']}", ctx["root"]))["pokok"] == 300000
