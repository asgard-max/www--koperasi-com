# Iteration 25: cancel (DELETE /api/payments/{id}) of LUNAS payments — billing shows LUNAS rows w/ payment, loan reopens,
# ledger/dashboard kas updated, petugas scope/holiday, topup lock. Isolated TEST_ workspace (deleted on teardown).
import os
import json
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
import requests

BASE = os.environ.get("REACT_APP_BACKEND_URL") or open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
API = f"{BASE.rstrip('/')}/api"
TD = datetime.now(ZoneInfo("Asia/Jakarta")).date().isoformat()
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
    suf = uuid.uuid4().hex[:6]
    em = f"test_r25{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT25_{suf}", "access_code": f"TI25{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root25", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        pets = {}
        for tag, wil in (("A", "TEST_WA"), ("B", "TEST_WB")):
            e = f"test_pet25{tag}{suf}@test.com"
            ok(A("POST", "/users", root, json={"name": f"TEST_pet25{tag}", "email": e, "password": PW, "role": "petugas", "wilayah": wil,
                                               "menus": ["pembayaran", "pinjaman", "buku_cicilan", "dasbor", "cashbond_petugas"]}))
            tok = login(e)
            me = ok(A("GET", "/auth/me", tok))
            pid = me.get("id") or me.get("user", {}).get("id")
            ok(A("POST", "/cashbond/setoran", root, json={"amount": 50000000, "petugas_id": pid, "date": TD, "note": "TEST_cb25"}))
            pets[tag] = {"tok": tok, "id": pid, "wil": wil, "email": e}

        def mk(name, pet="A"):
            return ok(A("POST", "/loans", root, json={
                "new_nasabah": {"name": name, "wilayah": pets[pet]["wil"], "petugas_id": pets[pet]["id"]},
                "pokok": 1000000, "tenor": 10, "bunga_pct": 20, "frequency": "harian", "adm_mode": "nominal", "adm_value": 0,
                "source": "cashbond", "cashbond_petugas_id": pets[pet]["id"]}))

        yield {"main": main, "root": root, "mk": mk, "pets": pets, "ws": ws, "email": em}
    finally:
        if os.environ.get("KEEP_WS"):
            json.dump({"ws": ws, "email": em, "pets": {k: v["email"] for k, v in pets.items()}}, open("/tmp/it25_ws.json", "w"))
        else:
            print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)


def loan(ctx, lid):
    return ok(A("GET", f"/loans/{lid}", ctx["root"]))


def billing(tok):
    return ok(A("GET", "/billing", tok, params={"start": TD, "end": TD, "mode": "all"}))


def led(ctx, ref):
    return [r for r in ok(A("GET", "/ledger", ctx["root"], params={"start": TD, "end": TD}))["rows"] if r.get("ref") == ref]


# Billing exposes LUNAS rows (with today's payment) so cancel button can render
class TestBillingLunasRow:
    def test_lunas_row_visible_and_cancel_reopens(self, ctx):
        ln = ctx["mk"]("TEST_BillLunas")
        p1 = ok(A("POST", "/payments", ctx["root"], json={"loan_id": ln["id"], "amount": 120000}))
        kas0 = ok(A("GET", "/dashboard", ctx["root"]))["saldo_kas"]
        p2 = ok(A("POST", "/payments", ctx["root"], json={"loan_id": ln["id"], "amount": ln["total_utang"] - 120000, "denda": 3000}))
        assert p2["lunas"] is True
        b = billing(ctx["root"])
        row = [r for r in b["rows"] if r["id"] == ln["id"]][0]
        assert row["status"] == "lunas" and row["payment"]["id"] == p2["id"] and row.get("lunas_via") == "angsuran"
        assert {p1["id"], p2["id"]} <= {x["id"] for x in b["payments"]}
        kas1 = ok(A("GET", "/dashboard", ctx["root"]))["saldo_kas"]
        assert kas1 - kas0 == ln["total_utang"] - 120000 + 3000
        ok(A("DELETE", f"/payments/{p2['id']}", ctx["root"]))
        L = loan(ctx, ln["id"])
        assert L["status"] == "aktif" and L["sisa"] == ln["total_utang"] - 120000 and L["paid_total"] == 120000
        assert "lunas_via" not in L and "lunas_at" not in L
        assert led(ctx, p2["id"]) == []
        assert ok(A("GET", "/dashboard", ctx["root"]))["saldo_kas"] == kas0
        row = [r for r in billing(ctx["root"])["rows"] if r["id"] == ln["id"]][0]
        assert row["status"] == "aktif" and row["payment"]["id"] == p1["id"]
        # can pay again after reopen
        ok(A("POST", "/payments", ctx["root"], json={"loan_id": ln["id"], "amount": 10000}))

    def test_payoff_cancel_reopens(self, ctx):
        ln = ctx["mk"]("TEST_PayoffCancel")
        po = ok(A("POST", f"/loans/{ln['id']}/payoff", ctx["root"], json={"denda": 0}))
        assert po["kind"] == "pelunasan_cepat" and po["lunas"]
        ok(A("DELETE", f"/payments/{po['id']}", ctx["root"]))
        L = loan(ctx, ln["id"])
        assert L["status"] == "aktif" and L["sisa"] == ln["total_utang"] and L["paid_total"] == 0
        assert led(ctx, po["id"]) == []


# Petugas cancels own scoped LUNAS payment; other petugas cannot; holiday blocks petugas
class TestPetugas:
    def test_petugas_cancel_own_lunas(self, ctx):
        pa, pb = ctx["pets"]["A"], ctx["pets"]["B"]
        ln = ctx["mk"]("TEST_PetLunas", "A")
        p = ok(A("POST", "/payments", pa["tok"], json={"loan_id": ln["id"], "amount": ln["total_utang"]}))
        assert loan(ctx, ln["id"])["status"] == "lunas"
        rows = billing(pa["tok"])["rows"]
        assert any(r["id"] == ln["id"] and r["status"] == "lunas" for r in rows)
        assert not any(r["id"] == ln["id"] for r in billing(pb["tok"])["rows"])
        assert A("DELETE", f"/payments/{p['id']}", pb["tok"]).status_code in (403, 404)
        ok(A("PUT", "/settings", ctx["root"], json={"holidays": [TD]}))
        try:
            assert A("DELETE", f"/payments/{p['id']}", pa["tok"]).status_code == 403
        finally:
            ok(A("PUT", "/settings", ctx["root"], json={"holidays": []}))
        assert loan(ctx, ln["id"])["status"] == "lunas"
        ok(A("DELETE", f"/payments/{p['id']}", pa["tok"]))
        L = loan(ctx, ln["id"])
        assert L["status"] == "aktif" and L["sisa"] == ln["total_utang"]


# Top-up-lunas loans: hidden from billing, delete blocked 400
class TestTopup:
    def test_topup_lunas_not_cancellable(self, ctx):
        ln = ctx["mk"]("TEST_Top25")
        p = ok(A("POST", "/payments", ctx["root"], json={"loan_id": ln["id"], "amount": 50000}))
        ok(A("POST", f"/loans/{ln['id']}/topup", ctx["root"], json={"pokok": 2000000, "tenor": 10, "bunga_pct": 20, "frequency": "harian",
                                                                    "adm_mode": "nominal", "adm_value": 0}))
        assert not any(r["id"] == ln["id"] for r in billing(ctx["root"])["rows"])
        r = A("DELETE", f"/payments/{p['id']}", ctx["root"])
        assert r.status_code == 400 and "top up" in r.text
        assert loan(ctx, ln["id"])["lunas_via"] == "topup"
