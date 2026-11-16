# Iteration 16: Operasional (biaya operasional) CRUD, ledger sync, saldo kas, scope, range validation; isolated TEST workspace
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
D3 = (NOW - timedelta(days=3)).isoformat()
D10 = (NOW - timedelta(days=10)).isoformat()
TOM = (NOW + timedelta(days=1)).isoformat()
PW = "Test@1234"
MAIN_EMAIL, MAIN_PW = "sarahhafia16@gmail.com", "Asgard@2026"


def A(m, p, tok, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def login(em, pw=PW):
    return ok(requests.post(f"{API}/auth/login", json={"email": em, "password": pw}))["token"]


@pytest.fixture(scope="module")
def ctx():
    main = login(MAIN_EMAIL, MAIN_PW)
    main_set_before = ok(A("GET", "/settings", main))
    suf = uuid.uuid4().hex[:6]
    em = f"test_r16{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT16_{suf}", "access_code": f"TI16{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root16", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        pets = {}
        for tag, wil, menus in (("A", "TEST_WA", ["operasional", "dasbor", "laporan_petugas", "laporan_keuangan"]),
                                ("B", "TEST_WB", ["operasional", "dasbor"]), ("C", "TEST_WC", ["dasbor"])):
            e = f"test_pet16{tag}{suf}@test.com"
            ok(A("POST", "/users", root, json={"name": f"TEST_pet16{tag}", "email": e, "password": PW, "role": "petugas",
                                               "wilayah": wil, "menus": menus}))
            tok = login(e)
            me = ok(A("GET", "/auth/me", tok))
            pid = me.get("id") or me.get("user", {}).get("id")
            ok(A("POST", "/staff-modal", root, json={"petugas_id": pid, "amount": 10000000, "wilayah": wil}))
            pets[tag] = {"tok": tok, "id": pid, "wil": wil}
        yield {"root": root, "pets": pets}
    finally:
        if os.environ.get("KEEP_WS"):
            json.dump({"ws": ws, "email": em}, open("/tmp/it16_ws.json", "w"))
        else:
            print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)
        after = ok(A("GET", "/settings", main))
        for k in ("nama_koperasi", "holidays", "op_enabled"):
            assert after.get(k) == main_set_before.get(k), f"main settings {k} changed!"


def kas(ctx):
    return ok(A("GET", "/dashboard", ctx["root"]))["saldo_kas"]


def saldo(ctx, pid):
    return [x for x in ok(A("GET", "/staff-balances", ctx["root"])) if x["id"] == pid][0]["saldo"]


def led(ctx, ref, start=D10, end=TD):
    rows = ok(A("GET", "/ledger", ctx["root"], params={"start": start, "end": end, "type": "operasional"}))["rows"]
    return [r for r in rows if r.get("ref") == ref]


class TestOperasional:
    def test_create_reduces_kas_and_ledger(self, ctx):
        pa = ctx["pets"]["A"]
        k0, s0 = kas(ctx), saldo(ctx, pa["id"])
        d = ok(A("POST", "/operasional", ctx["root"], json={"petugas_id": pa["id"], "wilayah": pa["wil"], "kategori": "Konsumsi",
                                                             "amount": 75000, "date": D3, "note": "TEST_makan"}))
        assert d["amount"] == 75000 and d["date"] == D3 and d["petugas_id"] == pa["id"] and d["kategori"] == "Konsumsi"
        ctx["o1"] = d["id"]
        L = led(ctx, d["id"])
        assert len(L) == 1 and L[0]["direction"] == "out" and L[0]["date"] == D3 and L[0]["amount"] == 75000
        assert L[0]["type_label"] == "Biaya Operasional" and L[0]["petugas_id"] == pa["id"] and L[0]["wilayah"] == pa["wil"]
        assert kas(ctx) == k0 - 75000
        assert saldo(ctx, pa["id"]) == s0 - 75000

    def test_validation(self, ctx):
        pa = ctx["pets"]["A"]
        for amt in (0, -5):
            r = A("POST", "/operasional", ctx["root"], json={"petugas_id": pa["id"], "amount": amt, "date": TD})
            assert r.status_code == 400, r.text
        r = A("POST", "/operasional", ctx["root"], json={"petugas_id": pa["id"], "amount": 1000, "date": TOM})
        assert r.status_code == 400
        r = A("POST", "/operasional", ctx["root"], json={"petugas_id": "nope", "amount": 1000, "date": TD})
        assert r.status_code == 400
        r = A("GET", "/operasional", ctx["root"], params={"start": (NOW - timedelta(days=130)).isoformat(), "end": TD})
        assert r.status_code == 400
        r = A("GET", "/operasional", ctx["root"], params={"start": TD, "end": D3})
        assert r.status_code == 400
        # no ledger leaked from failed posts
        rows = ok(A("GET", "/ledger", ctx["root"], params={"start": D10, "end": TOM, "type": "operasional"}))["rows"]
        assert len(rows) == 1

    def test_list_filters(self, ctx):
        pb = ctx["pets"]["B"]
        d = ok(A("POST", "/operasional", ctx["root"], json={"petugas_id": pb["id"], "wilayah": pb["wil"], "kategori": "Pulsa",
                                                             "amount": 20000, "date": TD}))
        ctx["o2"] = d["id"]
        allr = ok(A("GET", "/operasional", ctx["root"], params={"start": D10, "end": TD}))
        assert {x["id"] for x in allr} == {ctx["o1"], ctx["o2"]}
        assert all("_id" not in x for x in allr)
        r = ok(A("GET", "/operasional", ctx["root"], params={"start": D10, "end": TD, "petugas_id": pb["id"]}))
        assert [x["id"] for x in r] == [ctx["o2"]]
        r = ok(A("GET", "/operasional", ctx["root"], params={"start": D10, "end": TD, "wilayah": "TEST_WA"}))
        assert [x["id"] for x in r] == [ctx["o1"]]
        r = ok(A("GET", "/operasional", ctx["root"], params={"start": TD, "end": TD}))
        assert [x["id"] for x in r] == [ctx["o2"]]

    def test_edit_updates_single_ledger(self, ctx):
        pa = ctx["pets"]["A"]
        k0 = kas(ctx)
        d = ok(A("PUT", f"/operasional/{ctx['o1']}", ctx["root"], json={"petugas_id": pa["id"], "wilayah": pa["wil"],
                                                                        "kategori": "Transportasi", "amount": 100000, "date": D10}))
        assert d["amount"] == 100000 and d["date"] == D10
        L = led(ctx, ctx["o1"])
        assert len(L) == 1 and L[0]["amount"] == 100000 and L[0]["date"] == D10
        assert kas(ctx) == k0 - 25000
        r = ok(A("GET", "/operasional", ctx["root"], params={"start": D10, "end": TD, "petugas_id": pa["id"]}))
        assert len(r) == 1 and r[0]["amount"] == 100000 and r[0]["kategori"] == "Transportasi"
        # invalid edit leaves ledger intact
        r = A("PUT", f"/operasional/{ctx['o1']}", ctx["root"], json={"petugas_id": pa["id"], "amount": 0, "date": D10})
        assert r.status_code == 400
        assert len(led(ctx, ctx["o1"])) == 1
        assert A("PUT", "/operasional/nope", ctx["root"], json={"amount": 10}).status_code == 404

    def test_laporan_petugas(self, ctx):
        pa = ctx["pets"]["A"]
        rep = ok(A("GET", "/reports/petugas", ctx["root"], params={"start": D10, "end": TD, "petugas_id": pa["id"]}))
        rows = rep["detail"]["rows"]
        assert any(r.get("ref") == ctx["o1"] and r["type"] == "operasional" for r in rows)
        s = [x for x in rep["summary"] if x["id"] == pa["id"]][0]
        assert s["periode_keluar"] >= 100000

    def test_non_root_scope(self, ctx):
        pa, pb, pc = ctx["pets"]["A"], ctx["pets"]["B"], ctx["pets"]["C"]
        # forced to own petugas id
        d = ok(A("POST", "/operasional", pb["tok"], json={"petugas_id": pa["id"], "wilayah": pb["wil"], "amount": 5000, "date": TD}))
        assert d["petugas_id"] == pb["id"]
        ctx["o3"] = d["id"]
        mine = ok(A("GET", "/operasional", pb["tok"], params={"start": D10, "end": TD, "petugas_id": pa["id"]}))
        assert {x["id"] for x in mine} == {ctx["o2"], ctx["o3"]}
        # cannot edit/delete others
        assert A("PUT", f"/operasional/{ctx['o1']}", pb["tok"], json={"amount": 1, "date": TD}).status_code == 404
        assert A("DELETE", f"/operasional/{ctx['o1']}", pb["tok"]).status_code == 404
        assert len(led(ctx, ctx["o1"])) == 1
        # can edit own
        e = ok(A("PUT", f"/operasional/{ctx['o3']}", pb["tok"], json={"wilayah": pb["wil"], "amount": 7000, "date": TD}))
        assert e["amount"] == 7000 and e["petugas_id"] == pb["id"]
        assert len(led(ctx, ctx["o3"])) == 1
        # no menu -> 403
        assert A("GET", "/operasional", pc["tok"], params={"start": TD, "end": TD}).status_code == 403
        assert A("POST", "/operasional", pc["tok"], json={"amount": 1000}).status_code == 403

    def test_delete_restores_kas(self, ctx):
        k0, s0 = kas(ctx), saldo(ctx, ctx["pets"]["A"]["id"])
        ok(A("DELETE", f"/operasional/{ctx['o1']}", ctx["root"]))
        assert led(ctx, ctx["o1"]) == []
        assert kas(ctx) == k0 + 100000
        assert saldo(ctx, ctx["pets"]["A"]["id"]) == s0 + 100000
        assert A("DELETE", f"/operasional/{ctx['o1']}", ctx["root"]).status_code == 404
        r = ok(A("GET", "/operasional", ctx["root"], params={"start": D10, "end": TD}))
        assert ctx["o1"] not in {x["id"] for x in r}
