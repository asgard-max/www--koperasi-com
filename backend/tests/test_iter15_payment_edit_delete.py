# Iteration 15: PUT/DELETE /api/payments/{pid} - edit nominal, delete, ledger sync, loan recalc, topup lock, scope & holiday; isolated TEST workspace
import os
import json
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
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
    main_set_before = ok(A("GET", "/settings", main))
    suf = uuid.uuid4().hex[:6]
    em = f"test_r15{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT15_{suf}", "access_code": f"TI15{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root15", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        pets = {}
        for tag, wil in (("A", "TEST_WA"), ("B", "TEST_WB")):
            e = f"test_pet15{tag}{suf}@test.com"
            ok(A("POST", "/users", root, json={"name": f"TEST_pet15{tag}", "email": e, "password": PW, "role": "petugas",
                                               "wilayah": wil, "menus": ["pembayaran", "pinjaman", "buku_cicilan"]}))
            tok = login(e)
            me = ok(A("GET", "/auth/me", tok))
            pid = me.get("id") or me.get("user", {}).get("id")
            ok(A("POST", "/staff-modal", root, json={"petugas_id": pid, "amount": 50000000, "wilayah": wil}))
            pets[tag] = {"tok": tok, "id": pid, "wil": wil}

        def mk(name="TEST_N15", pet="A"):
            return ok(A("POST", "/loans", root, json={
                "new_nasabah": {"name": name, "wilayah": pets[pet]["wil"], "petugas_id": pets[pet]["id"]},
                "pokok": 1000000, "tenor": 10, "bunga_pct": 20, "frequency": "harian", "adm_mode": "nominal", "adm_value": 0}))

        yield {"main": main, "root": root, "mk": mk, "pets": pets}
    finally:
        if os.environ.get("KEEP_WS"):
            json.dump({"ws": ws, "email": em}, open("/tmp/it15_ws.json", "w"))
        else:
            print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)
        after = ok(A("GET", "/settings", main))
        for k in ("nama_koperasi", "holidays", "op_enabled"):
            assert after.get(k) == main_set_before.get(k), f"main settings {k} changed!"


def loan(ctx, lid):
    return ok(A("GET", f"/loans/{lid}", ctx["root"]))


def pay(ctx, lid, amt, denda=0, tok=None):
    return ok(A("POST", "/payments", tok or ctx["root"], json={"loan_id": lid, "amount": amt, "denda": denda}))


def led(ctx, ref):
    rows = ok(A("GET", "/ledger", ctx["root"], params={"start": TD, "end": TD}))["rows"]
    return [r for r in rows if r.get("ref") == ref]


# Edit payment nominal
class TestEdit:
    def test_edit_updates_payment_ledger_loan(self, ctx):
        ln = ctx["mk"]("TEST_Edit")
        p = pay(ctx, ln["id"], 50000)
        r = ok(A("PUT", f"/payments/{p['id']}", ctx["root"], json={"amount": 100000}))
        assert r["amount"] == 100000 and r["total"] == 100000
        assert r["old_amount"] == 50000 and r["edited_by"] == "TEST_Root15"
        assert r["bunga_part"] == round(100000 * ln["total_bunga"] / ln["total_utang"])
        L = loan(ctx, ln["id"])
        assert L["paid_total"] == 100000 and L["sisa"] == ln["total_utang"] - 100000 and L["status"] == "aktif"
        lg = [x for x in led(ctx, p["id"]) if x["type"] == "angsuran"]
        assert len(lg) == 1 and lg[0]["amount"] == 100000 and lg[0]["bunga_part"] == r["bunga_part"]
        # second edit keeps original old_amount
        r2 = ok(A("PUT", f"/payments/{p['id']}", ctx["root"], json={"amount": 70000}))
        assert r2["old_amount"] == 50000 and r2["amount"] == 70000
        assert loan(ctx, ln["id"])["paid_total"] == 70000

    def test_edit_with_denda_total(self, ctx):
        ln = ctx["mk"]("TEST_EditDenda")
        p = pay(ctx, ln["id"], 50000, denda=5000)
        r = ok(A("PUT", f"/payments/{p['id']}", ctx["root"], json={"amount": 60000}))
        assert r["total"] == 65000
        lg = {x["type"]: x["amount"] for x in led(ctx, p["id"])}
        assert lg == {"angsuran": 60000, "denda": 5000}

    @pytest.mark.parametrize("bad", [0, -1000])
    def test_edit_nonpositive_400(self, ctx, bad):
        ln = ctx["mk"]("TEST_EditBad")
        p = pay(ctx, ln["id"], 50000)
        r = A("PUT", f"/payments/{p['id']}", ctx["root"], json={"amount": bad})
        assert r.status_code == 400, r.text

    def test_edit_exceeds_sisa_400_and_full_lunas_then_reopen(self, ctx):
        ln = ctx["mk"]("TEST_EditLunas")
        p = pay(ctx, ln["id"], 50000)
        T = ln["total_utang"]
        r = A("PUT", f"/payments/{p['id']}", ctx["root"], json={"amount": T + 1})
        assert r.status_code == 400, r.text
        ok(A("PUT", f"/payments/{p['id']}", ctx["root"], json={"amount": T}))
        L = loan(ctx, ln["id"])
        assert L["status"] == "lunas" and L["sisa"] == 0 and L.get("lunas_at") and L.get("lunas_via") == "angsuran"
        # pay on lunas loan blocked
        assert A("POST", "/payments", ctx["root"], json={"loan_id": ln["id"], "amount": 1000}).status_code == 400
        ok(A("PUT", f"/payments/{p['id']}", ctx["root"], json={"amount": 40000}))
        L = loan(ctx, ln["id"])
        assert L["status"] == "aktif" and L["sisa"] == T - 40000
        assert "lunas_at" not in L and "lunas_via" not in L

    def test_edit_404(self, ctx):
        assert A("PUT", "/payments/nonexistent", ctx["root"], json={"amount": 1000}).status_code == 404


# Delete payment
class TestDelete:
    def test_delete_removes_payment_and_ledger(self, ctx):
        ln = ctx["mk"]("TEST_Del")
        p1 = pay(ctx, ln["id"], 30000)
        p2 = pay(ctx, ln["id"], 20000, denda=2000)
        ok(A("DELETE", f"/payments/{p2['id']}", ctx["root"]))
        L = loan(ctx, ln["id"])
        assert [x["id"] for x in L["payments"]] == [p1["id"]]
        assert L["paid_total"] == 30000 and L["sisa"] == ln["total_utang"] - 30000
        assert led(ctx, p2["id"]) == []
        assert len(led(ctx, p1["id"])) == 1
        assert A("DELETE", f"/payments/{p2['id']}", ctx["root"]).status_code == 404

    def test_delete_reopens_lunas(self, ctx):
        ln = ctx["mk"]("TEST_DelLunas")
        p1 = pay(ctx, ln["id"], 50000)
        p2 = pay(ctx, ln["id"], ln["total_utang"] - 50000)
        assert loan(ctx, ln["id"])["status"] == "lunas"
        ok(A("DELETE", f"/payments/{p2['id']}", ctx["root"]))
        L = loan(ctx, ln["id"])
        assert L["status"] == "aktif" and L["sisa"] == ln["total_utang"] - 50000 and "lunas_via" not in L

    def test_delete_payoff_reopens(self, ctx):
        ln = ctx["mk"]("TEST_DelPayoff")
        po = ok(A("POST", f"/loans/{ln['id']}/payoff", ctx["root"], json={"denda": 0}))
        assert loan(ctx, ln["id"])["lunas_via"] == "pelunasan_cepat"
        ok(A("PUT", f"/payments/{po['id']}", ctx["root"], json={"amount": 10000}))
        lg = [x for x in led(ctx, po["id"]) if x["type"] == "pelunasan_cepat"]
        assert lg and lg[0]["amount"] == 10000
        ok(A("DELETE", f"/payments/{po['id']}", ctx["root"]))
        L = loan(ctx, ln["id"])
        assert L["status"] == "aktif" and L["paid_total"] == 0


# Top-up lock
class TestTopupLock:
    def test_topup_locked(self, ctx):
        ln = ctx["mk"]("TEST_TopLock")
        p = pay(ctx, ln["id"], 50000)
        ok(A("POST", f"/loans/{ln['id']}/topup", ctx["root"], json={"pokok": 2000000, "tenor": 10, "bunga_pct": 20, "frequency": "harian",
                                                                    "adm_mode": "nominal", "adm_value": 0}))
        assert loan(ctx, ln["id"])["lunas_via"] == "topup"
        r1 = A("PUT", f"/payments/{p['id']}", ctx["root"], json={"amount": 60000})
        r2 = A("DELETE", f"/payments/{p['id']}", ctx["root"])
        assert r1.status_code == 400 and r2.status_code == 400, (r1.text, r2.text)
        L = loan(ctx, ln["id"])  # topup sets paid_total=total_utang; payment must stay untouched
        assert [x["amount"] for x in L["payments"]] == [50000] and L["status"] == "lunas"


# Scope and holiday for non-root petugas
class TestScope:
    def test_petugas_scope_and_holiday(self, ctx):
        pa, pb = ctx["pets"]["A"], ctx["pets"]["B"]
        ln = ctx["mk"]("TEST_Scope", "A")
        p = pay(ctx, ln["id"], 50000, tok=pa["tok"])
        rb = A("PUT", f"/payments/{p['id']}", pb["tok"], json={"amount": 60000})
        assert rb.status_code in (403, 404), rb.text
        assert A("DELETE", f"/payments/{p['id']}", pb["tok"]).status_code in (403, 404)
        r = ok(A("PUT", f"/payments/{p['id']}", pa["tok"], json={"amount": 60000}))
        assert r["edited_by"] == "TEST_pet15A"
        ok(A("PUT", "/settings", ctx["root"], json={"holidays": [TD]}))
        try:
            rh = A("PUT", f"/payments/{p['id']}", pa["tok"], json={"amount": 70000})
            assert rh.status_code == 403, rh.text
            assert A("DELETE", f"/payments/{p['id']}", pa["tok"]).status_code == 403
            ok(A("PUT", f"/payments/{p['id']}", ctx["root"], json={"amount": 70000}))  # root bypasses holiday
        finally:
            ok(A("PUT", "/settings", ctx["root"], json={"holidays": []}))
        ok(A("DELETE", f"/payments/{p['id']}", pa["tok"]))
        assert loan(ctx, ln["id"])["paid_total"] == 0


# Buku cicilan reflects edits
class TestBuku:
    def test_buku_jumlah(self, ctx):
        ln = ctx["mk"]("TEST_Buku")
        p = pay(ctx, ln["id"], 50000)
        ok(A("PUT", f"/payments/{p['id']}", ctx["root"], json={"amount": 100000}))
        b = ok(A("GET", "/buku-cicilan", ctx["root"], params={"start": TD, "end": TD}))
        row = [r for m in b["months"] for r in m["rows"] if r["loan_id"] == ln["id"]][0]
        assert row["jumlah"] == 100000 and row["sisa"] == ln["total_utang"] - 100000
