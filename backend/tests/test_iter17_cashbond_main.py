# Iteration 17: Cashbond as main per-petugas account (saldo = ledger in - out, modal ignored), mutasi, confirm, cashbond-source loan check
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


@pytest.fixture(scope="module")
def ctx():
    main = login(MAIN_EMAIL, MAIN_PW)
    main_set_before = ok(A("GET", "/settings", main))
    main_dash_before = ok(A("GET", "/dashboard", main))
    suf = uuid.uuid4().hex[:6]
    em = f"test_r17{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT17_{suf}", "access_code": f"TI17{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root17", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        pets = {}
        for tag, wil, menus in (("A", "TEST_WA", ["cashbond_petugas", "dasbor", "pinjaman", "laporan_keuangan"]),
                                ("B", "TEST_WB", ["cashbond_petugas", "dasbor"])):
            e = f"test_pet17{tag}{suf}@test.com"
            ok(A("POST", "/users", root, json={"name": f"TEST_pet17{tag}", "email": e, "password": PW, "role": "petugas",
                                               "wilayah": wil, "menus": menus}))
            tok = login(e)
            me = ok(A("GET", "/auth/me", tok))
            pid = me.get("id") or me.get("user", {}).get("id")
            pets[tag] = {"tok": tok, "id": pid, "wil": wil}
        yield {"root": root, "pets": pets, "main": main}
    finally:
        if os.environ.get("KEEP_WS"):
            json.dump({"ws": ws, "email": em}, open("/tmp/it17_ws.json", "w"))
        else:
            print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)
        after = ok(A("GET", "/settings", main))
        for k in ("nama_koperasi", "holidays", "op_enabled"):
            assert after.get(k) == main_set_before.get(k), f"main settings {k} changed!"
        assert ok(A("GET", "/dashboard", main))["saldo_kas"] == main_dash_before["saldo_kas"]


def saldo(ctx, pid):
    return [x for x in ok(A("GET", "/staff-balances", ctx["root"])) if x["id"] == pid][0]["saldo"]


def dash(ctx):
    return ok(A("GET", "/dashboard", ctx["root"]))


class TestCashbondMain:
    def test_01_setoran(self, ctx):
        pa = ctx["pets"]["A"]
        r = ok(A("POST", "/cashbond/setoran", ctx["root"], json={"petugas_id": pa["id"], "amount": 1000000, "note": "TEST_s1"}))
        ctx["per1"] = r["period_id"]
        assert saldo(ctx, pa["id"]) == 1000000
        d = dash(ctx)
        assert d["cashbond_saldo"] == 1000000 and d["saldo_kas"] == 1000000
        assert d["modal_awal"] == 0
        sb = [x for x in d["staff"] if x["id"] == pa["id"]][0]
        assert sb["saldo"] == 1000000
        wb = [x for x in d["wilayah"] if x["petugas_id"] == pa["id"]]
        assert sum(x["saldo"] for x in wb) == 1000000
        rows = ok(A("GET", "/ledger", ctx["root"], params={"start": TD, "end": TD, "type": "cashbond_petugas"}))["rows"]
        assert len(rows) == 1 and rows[0]["direction"] == "in"

    def test_02_modal_ignored(self, ctx):
        pa = ctx["pets"]["A"]
        r = A("POST", "/staff-modal", ctx["root"], json={"petugas_id": pa["id"], "amount": 777000, "wilayah": pa["wil"]})
        print("staff-modal POST still available:", r.status_code)
        assert saldo(ctx, pa["id"]) == 1000000
        d = dash(ctx)
        assert d["modal_awal"] == 0 and d["saldo_kas"] == 1000000
        rows = ok(A("GET", "/ledger", ctx["root"], params={"start": D10, "end": TD}))["rows"]
        assert all(x["type"] != "modal" for x in rows)
        rows = ok(A("GET", "/ledger", ctx["root"], params={"start": D10, "end": TD, "type": "modal"}))["rows"]
        assert rows == []

    def test_03_loan_flow(self, ctx):
        pa = ctx["pets"]["A"]
        body = {"kind": "pinjaman", "new_nasabah": {"name": "TEST_nas17", "wilayah": pa["wil"], "petugas_id": pa["id"]},
                "pokok": 500000, "bunga_pct": 20, "tenor": 10, "frequency": "harian", "adm_mode": "persen", "adm_value": 5,
                "tab_mode": "persen", "tab_value": 2, "source": "kas"}
        ln = ok(A("POST", "/loans", ctx["root"], json=body))
        assert ln["adm"] == 25000 and ln["tabungan"] == 10000 and ln["cair"] == 465000
        ctx["loan"] = ln
        s = saldo(ctx, pa["id"])
        assert s == 1000000 - 500000 + 25000 + 10000 == 535000
        ok(A("POST", "/payments", ctx["root"], json={"loan_id": ln["id"], "amount": 60000}))
        assert saldo(ctx, pa["id"]) == 595000
        ok(A("POST", "/operasional", ctx["root"], json={"petugas_id": pa["id"], "wilayah": pa["wil"], "kategori": "TEST",
                                                        "amount": 15000, "date": TD}))
        assert saldo(ctx, pa["id"]) == 580000
        # tabungan setor + tarik on a nasabah without active loan
        n2 = ok(A("POST", "/nasabah", ctx["root"], json={"name": "TEST_nas17b", "wilayah": pa["wil"], "petugas_id": pa["id"]}))
        ctx["n2"] = n2["id"]
        ok(A("POST", "/savings/deposit", ctx["root"], json={"nasabah_id": n2["id"], "amount": 50000}))
        assert saldo(ctx, pa["id"]) == 630000
        ok(A("POST", "/savings/withdraw", ctx["root"], json={"nasabah_id": n2["id"], "amount": 20000}))
        assert saldo(ctx, pa["id"]) == 610000
        assert dash(ctx)["cashbond_saldo"] == 610000

    def test_04_confirm_keeps_saldo(self, ctx):
        pa = ctx["pets"]["A"]
        ok(A("POST", f"/cashbond/periods/{ctx['per1']}/confirm", ctx["root"]))
        assert saldo(ctx, pa["id"]) == 610000
        assert dash(ctx)["cashbond_saldo"] == 610000
        r = A("POST", f"/cashbond/periods/{ctx['per1']}/confirm", ctx["root"])
        assert r.status_code == 400
        r2 = ok(A("POST", "/cashbond/setoran", ctx["root"], json={"petugas_id": pa["id"], "amount": 200000}))
        assert r2["period_id"] != ctx["per1"]
        ctx["per2"] = r2["period_id"]
        assert saldo(ctx, pa["id"]) == 810000
        pers = ok(A("GET", "/cashbond/periods", ctx["root"], params={"petugas_id": pa["id"]}))
        st = {p["id"]: p["status"] for p in pers}
        assert st[ctx["per1"]] == "confirmed" and st[ctx["per2"]] == "open"

    def test_05_cashbond_source_loan_check(self, ctx):
        pa, pb = ctx["pets"]["A"], ctx["pets"]["B"]
        base = {"kind": "pinjaman", "new_nasabah": {"name": "TEST_nas17c", "wilayah": pa["wil"], "petugas_id": pa["id"]},
                "pokok": 900000, "bunga_pct": 0, "tenor": 1, "frequency": "harian", "source": "cashbond",
                "cashbond_petugas_id": pa["id"]}
        r = A("POST", "/loans", ctx["root"], json=base)
        assert r.status_code == 400 and "Saldo cashbond tidak cukup" in r.text, r.text
        # nasabah not left behind
        nas = ok(A("GET", "/nasabah", ctx["root"]))
        assert not any(n["name"] == "TEST_nas17c" for n in nas)
        # petugas B has zero saldo
        r = A("POST", "/loans", ctx["root"], json={**base, "pokok": 1000, "cashbond_petugas_id": pb["id"]})
        assert r.status_code == 400
        # within saldo ok
        ln = ok(A("POST", "/loans", ctx["root"], json={**base, "pokok": 100000}))
        assert ln["source"] == "cashbond" and ln["cashbond_period_id"] == ctx["per2"]
        assert saldo(ctx, pa["id"]) == 710000

    def test_06_mutasi(self, ctx):
        pa, pb = ctx["pets"]["A"], ctx["pets"]["B"]
        m = ok(A("GET", "/cashbond/mutasi", ctx["root"], params={"start": D10, "end": TD, "petugas_id": pa["id"]}))
        assert m["saldo_akhir"] == 710000 and m["saldo_awal"] == 0
        assert all(r["petugas_id"] == pa["id"] for r in m["rows"])
        assert all(r["type"] != "modal" for r in m["rows"])
        assert m["rows"][-1]["saldo"] == 710000
        types = {r["type"] for r in m["rows"]}
        assert {"cashbond_petugas", "pencairan", "adm", "tabungan_setor", "angsuran", "operasional", "penarikan_tabungan"} <= types
        # non-root forced own
        mb = ok(A("GET", "/cashbond/mutasi", pb["tok"], params={"start": D10, "end": TD, "petugas_id": pa["id"]}))
        assert mb["rows"] == [] and mb["saldo_akhir"] == 0
        ma = ok(A("GET", "/cashbond/mutasi", pa["tok"], params={"start": D10, "end": TD}))
        assert ma["saldo_akhir"] == 710000
        # range validation
        r = A("GET", "/cashbond/mutasi", ctx["root"], params={"start": TD, "end": D10})
        assert r.status_code == 400
        # non-root staff-balances own only
        sbs = ok(A("GET", "/staff-balances", pa["tok"]))
        assert len(sbs) == 1 and sbs[0]["saldo"] == 710000

    def test_07_non_root_dashboard(self, ctx):
        pa = ctx["pets"]["A"]
        d = ok(A("GET", "/dashboard", pa["tok"]))
        assert d["cashbond_saldo"] == 710000 and d["modal_awal"] == 0
        assert A("POST", "/cashbond/setoran", pa["tok"], json={"petugas_id": pa["id"], "amount": 1}).status_code == 403
