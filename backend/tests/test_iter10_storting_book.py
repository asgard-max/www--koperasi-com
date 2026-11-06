# Iteration 10: Storting paper-book report (GET /reports/storting, PUT /reports/storting/manual); isolated TEST workspace
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
TODAY = datetime.now(ZoneInfo("Asia/Jakarta")).date()
MONTH = TODAY.strftime("%Y-%m")
D2 = f"{MONTH}-02"
PW = "Test@1234"


def A(m, p, tok, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module")
def ctx():
    assert TODAY.day >= 3, "test expects today >= 3rd of month"
    main = requests.post(f"{API}/auth/login", json={"email": "sarahhafia16@gmail.com", "password": "Asgard@2026"}).json()["token"]
    suf = uuid.uuid4().hex[:6]
    em = f"test_st10{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_ST10_{suf}", "access_code": f"TS10{suf}", "copy_data": False,
                                                 "admin_name": "TEST_RootST10", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = requests.post(f"{API}/auth/login", json={"email": em, "password": PW}).json()["token"]
        pem = f"test_pet10{suf}@test.com"
        P = ok(A("POST", "/users", root, json={"name": "TEST_Petugas10", "email": pem, "password": PW, "role": "petugas",
                                               "wilayah": "TEST_W1", "menus": ["storting", "dasbor"]}))
        ptok = requests.post(f"{API}/auth/login", json={"email": pem, "password": PW}).json()["token"]
        ok(A("POST", "/staff-modal", root, json={"petugas_id": P["id"], "amount": 5000000, "wilayah": "TEST_W1"}))
        nn = lambda n: {"name": n, "wilayah": "TEST_W1", "petugas_id": P["id"]}
        c = ok(A("POST", "/loans", root, json={"new_nasabah": nn("TEST_C"), "pokok": 200000, "tenor": 10, "bunga_pct": 0,
                                               "frequency": "harian", "start_date": D2}))
        a = ok(A("POST", "/loans", root, json={"new_nasabah": nn("TEST_A"), "pokok": 1000000, "tenor": 20, "bunga_pct": 20,
                                               "frequency": "harian", "adm_mode": "persen", "adm_value": 5}))
        b = ok(A("POST", "/loans", root, json={"new_nasabah": nn("TEST_B"), "pokok": 100000, "tenor": 10, "bunga_pct": 0,
                                               "frequency": "harian", "adm_mode": "nominal", "adm_value": 5000,
                                               "tab_mode": "nominal", "tab_value": 3000}))
        ok(A("POST", "/payments", root, json={"loan_id": a["id"], "amount": 60000}))
        ok(A("POST", "/payments", root, json={"loan_id": b["id"], "amount": 100000}))
        ok(A("POST", f"/loans/{c['id']}/topup", root, json={"pokok": 500000, "tenor": 10, "bunga_pct": 0, "frequency": "harian"}))
        ok(A("POST", "/savings/withdraw", root, json={"nasabah_id": b["nasabah_id"], "amount": 3000}))
        ok(A("POST", "/cashbond/setoran", root, json={"petugas_id": P["id"], "amount": 250000}))
        yield {"main": main, "ws": ws, "root": root, "P": P, "ptok": ptok, "rootid": None}
    finally:
        print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)


def get(tok, **params):
    return ok(A("GET", "/reports/storting", tok, params=params))


def row(d, day):
    return [r for r in d["rows"] if r["day"] == day][0]


class TestStortingBook:
    def test_shape_and_rows(self, ctx):
        d = get(ctx["root"], month=MONTH)
        assert d["month"] == MONTH and d["nama"] == "Semua Petugas" and d["editable"] is False
        import calendar
        assert len(d["rows"]) == calendar.monthrange(TODAY.year, TODAY.month)[1]
        assert all(r["future"] == (r["day"] > TODAY.day) for r in d["rows"])
        d2 = get(ctx["root"])
        assert d2["month"] == MONTH

    def test_invalid_month(self, ctx):
        for m in ("2026-13", "abc", "2026-1", "2026-00"):
            assert A("GET", "/reports/storting", ctx["root"], params={"month": m}).status_code == 400

    def test_today_values(self, ctx):
        d = get(ctx["root"], month=MONTH, petugas_id=ctx["P"]["id"])
        assert d["nama"] == "TEST_Petugas10" and d["editable"] is True
        t = row(d, TODAY.day)
        exp = {"ang_m": 2, "ang_k": 1, "ang_j": 2, "tg_m": 120000, "tg_k": 30000, "tg_j": 110000,
               "drop_h": 1600000, "drop_j": 1800000, "adm_h": 55000, "adm_j": 55000, "tab_k": 3000, "tab_j": 3000,
               "st_h": 160000, "st_j": 160000, "kasbon": 250000}
        bad = {k: (t[k], v) for k, v in exp.items() if t[k] != v}
        assert not bad, bad

    def test_earlier_days(self, ctx):
        d = get(ctx["root"], month=MONTH, petugas_id=ctx["P"]["id"])
        r2 = row(d, 2)
        assert (r2["ang_m"], r2["ang_j"], r2["tg_m"], r2["tg_j"], r2["drop_h"], r2["drop_j"]) == (1, 1, 20000, 20000, 200000, 200000)
        r1 = row(d, 1)
        assert r1["ang_j"] == 0 and r1["drop_j"] == 0
        if TODAY.day > 3:
            r3 = row(d, 3)
            assert r3["ang_m"] == 0 and r3["ang_j"] == 1 and r3["tg_j"] == 20000 and r3["drop_h"] == 0 and r3["drop_j"] == 200000

    def test_saldo(self, ctx):
        # 5,000,000 - 1,800,000 + 55,000 adm + 3,000 tab setor + 160,000 bayar + 200,000 pelunasan_topup - 3,000 tarik
        d = get(ctx["root"], month=MONTH, petugas_id=ctx["P"]["id"])
        assert d["saldo"] == 3615000
        assert get(ctx["root"], month=MONTH, petugas_id=ctx["P"]["id"], wilayah="TEST_W1")["saldo"] == 3615000
        w2 = get(ctx["root"], month=MONTH, petugas_id=ctx["P"]["id"], wilayah="TEST_W2")
        assert w2["saldo"] == 0 and row(w2, TODAY.day)["st_h"] == 0 and w2["wilayah"] == "TEST_W2"

    def test_manual_upsert(self, ctx):
        pid = ctx["P"]["id"]
        body = {"petugas_id": pid, "wilayah": "", "date": TODAY.isoformat(), "tunai": 100000, "tf": 60000}
        assert ok(A("PUT", "/reports/storting/manual", ctx["root"], json=body))["ok"] is True
        body["tunai"] = 120000
        ok(A("PUT", "/reports/storting/manual", ctx["root"], json=body))
        t = row(get(ctx["root"], month=MONTH, petugas_id=pid), TODAY.day)
        assert t["tunai"] == 120000 and t["tf"] == 60000

    def test_manual_validation(self, ctx):
        pid = ctx["P"]["id"]
        r = A("PUT", "/reports/storting/manual", ctx["root"], json={"petugas_id": pid, "date": TODAY.isoformat(), "tunai": -1, "tf": 0})
        assert r.status_code == 400
        r = A("PUT", "/reports/storting/manual", ctx["root"], json={"petugas_id": pid, "date": "xx", "tunai": 1, "tf": 0})
        assert r.status_code == 400

    def test_non_root_forced_and_403(self, ctx):
        me = ok(A("GET", "/auth/me", ctx["root"]))["user"]
        d = get(ctx["ptok"], month=MONTH, petugas_id=me["id"])
        assert d["nama"] == "TEST_Petugas10" and d["editable"] is True
        assert row(d, TODAY.day)["drop_h"] == 1600000
        r = A("PUT", "/reports/storting/manual", ctx["ptok"], json={"petugas_id": me["id"], "date": TODAY.isoformat(), "tunai": 1, "tf": 1})
        assert r.status_code == 403
        r = A("PUT", "/reports/storting/manual", ctx["ptok"], json={"petugas_id": ctx["P"]["id"], "date": TODAY.isoformat(), "tunai": 5000, "tf": 0})
        assert r.status_code == 200

    def test_old_detail_removed(self, ctx):
        r = A("GET", "/reports/storting/detail", ctx["root"], params={"month": MONTH})
        assert r.status_code in (404, 405)
