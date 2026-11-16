# Iteration 18: Cashbond period confirm -> archive ledger, saldo reset; petugas self-setoran; cashbond nasabah removed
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
    main_dash_before = ok(A("GET", "/dashboard", main))
    main_pers_before = len(ok(A("GET", "/cashbond/periods", main)))
    suf = uuid.uuid4().hex[:6]
    em = f"test_r18{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT18_{suf}", "access_code": f"TI18{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root18", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        pets = {}
        for tag, wil in (("A", "TEST_WA"), ("B", "TEST_WB")):
            e = f"test_pet18{tag}{suf}@test.com"
            ok(A("POST", "/users", root, json={"name": f"TEST_pet18{tag}", "email": e, "password": PW, "role": "petugas",
                                               "wilayah": wil, "menus": ["cashbond_petugas", "dasbor", "pinjaman", "laporan_keuangan"]}))
            tok = login(e)
            me = ok(A("GET", "/auth/me", tok))
            pid = me.get("id") or me.get("user", {}).get("id")
            pets[tag] = {"tok": tok, "id": pid, "wil": wil, "email": e}
        yield {"root": root, "pets": pets, "main": main}
    finally:
        if os.environ.get("KEEP_WS"):
            json.dump({"ws": ws, "email": em, "suf": suf}, open("/tmp/it18_ws.json", "w"))
        else:
            print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)
        assert ok(A("GET", "/dashboard", main))["saldo_kas"] == main_dash_before["saldo_kas"]
        assert len(ok(A("GET", "/cashbond/periods", main))) == main_pers_before


def saldo(ctx, pid):
    return [x for x in ok(A("GET", "/staff-balances", ctx["root"])) if x["id"] == pid][0]["saldo"]


def dash(ctx):
    return ok(A("GET", "/dashboard", ctx["root"]))


class TestCashbondArchive:
    def test_01_cashbond_kind_rejected(self, ctx):
        pa = ctx["pets"]["A"]
        r = A("POST", "/loans", ctx["root"], json={"kind": "cashbond", "new_nasabah": {"name": "TEST_nas18x", "wilayah": pa["wil"],
                                                   "petugas_id": pa["id"]}, "pokok": 100000, "bunga_pct": 0, "tenor": 1, "frequency": "harian"})
        assert r.status_code == 400, r.text
        assert not any(n["name"] == "TEST_nas18x" for n in ok(A("GET", "/nasabah", ctx["root"])))

    def test_02_setoran_and_flow(self, ctx):
        pa = ctx["pets"]["A"]
        r = ok(A("POST", "/cashbond/setoran", ctx["root"], json={"petugas_id": pa["id"], "amount": 1000000, "note": "TEST_s1"}))
        ctx["per1"] = r["period_id"]
        ln = ok(A("POST", "/loans", ctx["root"], json={"kind": "pinjaman", "new_nasabah": {"name": "TEST_nas18", "wilayah": pa["wil"],
                  "petugas_id": pa["id"]}, "pokok": 500000, "bunga_pct": 20, "tenor": 10, "frequency": "harian", "adm_mode": "persen",
                  "adm_value": 5, "tab_mode": "persen", "tab_value": 2, "source": "kas"}))
        ctx["loan"] = ln
        pay = ok(A("POST", "/payments", ctx["root"], json={"loan_id": ln["id"], "amount": 60000}))
        ctx["pay"] = pay
        assert saldo(ctx, pa["id"]) == 595000
        d = dash(ctx)
        assert d["saldo_kas"] == 595000 and d["cashbond_saldo"] == 595000
        assert d["arus_masuk"] == 1095000 and d["arus_keluar"] == 500000
        assert "cashbond_nasabah" not in json.dumps({k: v for k, v in d.items() if k not in ("staff", "wilayah")})

    def test_03_period_detail_open(self, ctx):
        p = ok(A("GET", f"/cashbond/periods/{ctx['per1']}", ctx["root"]))
        assert p["status"] == "open" and p["masuk"] == 1095000 and p["keluar"] == 500000 and p["saldo"] == 595000
        assert p["rows"][-1]["saldo"] == 595000 and len(p["rows"]) >= 4

    def test_04_petugas_self_setoran(self, ctx):
        pa, pb = ctx["pets"]["A"], ctx["pets"]["B"]
        # petugas B tries to deposit for A -> forced to self
        r = ok(A("POST", "/cashbond/setoran", pb["tok"], json={"petugas_id": pa["id"], "amount": 50000}))
        ctx["perB"] = r["period_id"]
        assert saldo(ctx, pb["id"]) == 50000 and saldo(ctx, pa["id"]) == 595000
        sb = ok(A("GET", "/staff-balances", pb["tok"]))
        assert len(sb) == 1 and sb[0]["saldo"] == 50000

    def test_05_confirm_authz(self, ctx):
        pb = ctx["pets"]["B"]
        assert A("POST", f"/cashbond/periods/{ctx['per1']}/confirm", pb["tok"]).status_code == 404
        assert A("GET", f"/cashbond/periods/{ctx['per1']}", pb["tok"]).status_code == 404
        assert saldo(ctx, ctx["pets"]["A"]["id"]) == 595000

    def test_06_confirm_archives(self, ctx):
        pa = ctx["pets"]["A"]
        ok(A("POST", f"/cashbond/periods/{ctx['per1']}/confirm", ctx["root"]))
        assert saldo(ctx, pa["id"]) == 0
        d = dash(ctx)
        assert d["saldo_kas"] == 50000 and d["cashbond_saldo"] == 50000  # only B left
        assert d["arus_masuk"] == 50000 and d["arus_keluar"] == 0
        pers = ok(A("GET", "/cashbond/periods", ctx["root"], params={"petugas_id": pa["id"]}))
        p = [x for x in pers if x["id"] == ctx["per1"]][0]
        assert p["status"] == "confirmed"
        det = ok(A("GET", f"/cashbond/periods/{ctx['per1']}", ctx["root"]))
        assert det["masuk"] == 1095000 and det["keluar"] == 500000 and det["saldo"] == 595000
        assert det.get("final_saldo") == 595000 and det.get("final_masuk") == 1095000 and det.get("final_keluar") == 500000
        assert all(r.get("archived") for r in det["rows"]) and det["rows"][-1]["saldo"] == 595000
        assert A("POST", f"/cashbond/periods/{ctx['per1']}/confirm", ctx["root"]).status_code == 400
        # wilayah breakdown
        assert sum(x["saldo"] for x in d["wilayah"] if x.get("petugas_id") == pa["id"]) == 0

    def test_07_reports_keep_history(self, ctx):
        pa = ctx["pets"]["A"]
        led = ok(A("GET", "/ledger", ctx["root"], params={"start": D10, "end": TD, "petugas_id": pa["id"]}))
        types = {r["type"] for r in led["rows"]}
        assert {"cashbond_petugas", "pencairan", "angsuran"} <= types
        assert led["total_masuk"] == 1095000 and led["total_keluar"] == 500000
        m = ok(A("GET", "/cashbond/mutasi", ctx["root"], params={"start": D10, "end": TD, "petugas_id": pa["id"]}))
        assert len(m["rows"]) >= 4
        print("mutasi saldo_akhir after archive:", m["saldo_akhir"])

    def test_08_new_period(self, ctx):
        pa = ctx["pets"]["A"]
        r = ok(A("POST", "/cashbond/setoran", pa["tok"], json={"petugas_id": pa["id"], "amount": 300000}))
        assert r["period_id"] != ctx["per1"]
        ctx["per2"] = r["period_id"]
        assert saldo(ctx, pa["id"]) == 300000
        pers = ok(A("GET", "/cashbond/periods", ctx["root"], params={"petugas_id": pa["id"]}))
        p2 = [x for x in pers if x["id"] == ctx["per2"]][0]
        assert p2["period_no"] == 2 and p2["status"] == "open" and p2["saldo"] == 300000
        assert dash(ctx)["saldo_kas"] == 350000

    def test_09_petugas_confirm_own(self, ctx):
        pb = ctx["pets"]["B"]
        ok(A("POST", f"/cashbond/periods/{ctx['perB']}/confirm", pb["tok"]))
        assert saldo(ctx, pb["id"]) == 0
        assert ok(A("GET", "/dashboard", pb["tok"]))["saldo_kas"] == 0
        assert dash(ctx)["saldo_kas"] == 300000

    def test_10_edit_archived_payment(self, ctx):
        # Edge: editing a payment that belongs to an archived period
        pid = ctx["pay"].get("id") or ctx["pay"].get("payment", {}).get("id")
        if not pid:
            pytest.skip("payment id unknown")
        r = A("PUT", f"/payments/{pid}", ctx["root"], json={"amount": 70000})
        print("edit archived payment:", r.status_code, r.text[:200])
        det = ok(A("GET", f"/cashbond/periods/{ctx['per1']}", ctx["root"]))
        print("confirmed period after edit: saldo", det["saldo"], "final_saldo", det.get("final_saldo"),
              "current saldo A", saldo(ctx, ctx["pets"]["A"]["id"]))
