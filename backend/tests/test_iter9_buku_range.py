# Iteration 9: Buku Cicilan date range (start/end -> months[]), color/kind/lunas_via/jumlah, lunas incl. topup; isolated TEST workspace
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
TODAY = datetime.now(ZoneInfo("Asia/Jakarta")).date()
MONTH = TODAY.strftime("%Y-%m")
PREV_LAST = TODAY.replace(day=1) - timedelta(days=1)
PREV = PREV_LAST.strftime("%Y-%m")
PW = "Test@1234"


def A(m, p, tok, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)


@pytest.fixture(scope="module")
def ctx():
    main = requests.post(f"{API}/auth/login", json={"email": "sarahhafia16@gmail.com", "password": "Asgard@2026"}).json()["token"]
    suf = uuid.uuid4().hex[:6]
    em = f"test_bk9{suf}@test.com"
    r = A("POST", "/workspaces", main, json={"name": f"TEST_BK9_{suf}", "access_code": f"TB9{suf}", "copy_data": False,
                                              "admin_name": "TEST_RootBK9", "admin_email": em, "admin_password": PW})
    assert r.status_code == 200, r.text
    ws = r.json()["id"]
    root = requests.post(f"{API}/auth/login", json={"email": em, "password": PW}).json()["token"]
    r = A("POST", "/loans", root, json={"new_nasabah": {"name": "TEST_Merah"}, "pokok": 500000, "tenor": 30, "bunga_pct": 20,
                                        "frequency": "harian", "start_date": f"{PREV}-20", "color": "merah"})
    assert r.status_code == 200, r.text
    a = r.json()
    r = A("POST", "/loans", root, json={"new_nasabah": {"name": "TEST_Lunas"}, "pokok": 100000, "tenor": 10, "bunga_pct": 0,
                                        "frequency": "harian", "start_date": f"{PREV}-20"})
    assert r.status_code == 200, r.text
    b = r.json()
    yield {"main": main, "ws": ws, "root": root, "a": a, "b": b}
    print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)


def get(tok, **params):
    r = A("GET", "/buku-cicilan", tok, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def rowof(month_obj, lid):
    x = [r for r in month_obj["rows"] if r["loan_id"] == lid]
    return x[0] if x else None


def pay(tok, lid, amt, d):
    r = A("POST", "/payments", tok, json={"loan_id": lid, "amount": amt, "date": d})
    assert r.status_code == 200, r.text
    return r.json()


class TestBukuRange:
    def test_default_shape(self, ctx):
        d = get(ctx["root"])
        assert d["start"] == f"{MONTH}-01" and d["end"] == TODAY.isoformat()
        assert [m["month"] for m in d["months"]] == [MONTH]
        m = d["months"][0]
        assert m["from"] == f"{MONTH}-01" and m["to"] == TODAY.isoformat()
        r = rowof(m, ctx["a"]["id"])
        assert r["color"] == "merah" and r["kind"] == "pinjaman" and r["lunas_via"] == "" and r["jumlah"] == 0

    def test_validation(self, ctx):
        t = ctx["root"]
        assert A("GET", "/buku-cicilan", t, params={"start": "2026-01-01", "end": "2026-05-05"}).status_code == 400
        assert A("GET", "/buku-cicilan", t, params={"start": "2026-05-05", "end": "2026-05-01"}).status_code == 400
        assert A("GET", "/buku-cicilan", t, params={"start": "abc", "end": "2026-05-01"}).status_code == 400
        assert A("GET", "/buku-cicilan", t, params={"start": "2026-13-01"}).status_code == 400
        assert A("GET", "/buku-cicilan", t, params={"start": "2026-01-01", "end": "2026-05-04"}).status_code == 200  # 123 days

    def test_multi_month_and_jumlah(self, ctx):
        lid = ctx["a"]["id"]
        pay(ctx["root"], lid, 20000, f"{PREV}-21")
        pay(ctx["root"], lid, 15000, f"{PREV}-25")
        pay(ctx["root"], lid, 10000, f"{MONTH}-02")
        pay(ctx["root"], lid, 5000, f"{MONTH}-02")
        if PREV_LAST.day == 31:
            pay(ctx["root"], lid, 7000, f"{PREV}-31")
        d = get(ctx["root"], start=f"{PREV}-01", end=TODAY.isoformat())
        assert [m["month"] for m in d["months"]] == [PREV, MONTH]
        assert d["months"][0]["from"] == f"{PREV}-01" and d["months"][0]["to"] == PREV_LAST.isoformat()
        rp_ = rowof(d["months"][0], lid)
        rc = rowof(d["months"][1], lid)
        exp_prev = 35000 + (7000 if PREV_LAST.day == 31 else 0)
        assert rp_["jumlah"] == exp_prev
        assert rp_["jumlah"] == sum(p["amount"] for c in rp_["cells"] for p in c) + sum(p["amount"] for p in rp_["extra"])
        assert rc["jumlah"] == 15000

    def test_payments_only_within_range(self, ctx):
        lid = ctx["a"]["id"]
        d = get(ctx["root"], start=f"{PREV}-22", end=f"{MONTH}-01")
        rp_ = rowof(d["months"][0], lid)
        rc = rowof(d["months"][1], lid)
        assert d["months"][0]["from"] == f"{PREV}-22" and d["months"][1]["to"] == f"{MONTH}-01"
        assert rp_["cells"][20] == []  # 21st excluded
        assert sum(p["amount"] for p in rp_["cells"][24]) == 15000
        assert rc["jumlah"] == 0

    def test_loan_after_month_excluded(self, ctx):
        # create loan in current month, should not appear in prev month section
        r = A("POST", "/loans", ctx["root"], json={"new_nasabah": {"name": "TEST_Cur"}, "pokok": 100000, "tenor": 10,
                                                   "bunga_pct": 0, "frequency": "harian", "start_date": f"{MONTH}-01"})
        assert r.status_code == 200
        d = get(ctx["root"], start=f"{PREV}-01", end=TODAY.isoformat())
        assert rowof(d["months"][0], r.json()["id"]) is None
        assert rowof(d["months"][1], r.json()["id"]) is not None

    def test_normal_lunas(self, ctx):
        lid = ctx["b"]["id"]
        pay(ctx["root"], lid, 100000, f"{MONTH}-01")
        d = get(ctx["root"], status="lunas")
        r = rowof(d["months"][0], lid)
        assert r and r["status"] == "lunas" and r["lunas_via"] != "topup" and r["jumlah"] == 100000
        assert rowof(get(ctx["root"])["months"][0], lid) is None

    def test_topup_color_and_lunas_via_topup(self, ctx):
        lid = ctx["a"]["id"]
        r = A("POST", f"/loans/{lid}/topup", ctx["root"], json={"pokok": 1000000, "tenor": 30, "bunga_pct": 20, "frequency": "harian",
                                                                "start_date": TODAY.isoformat(), "color": "biru"})
        assert r.status_code == 200, r.text
        new = r.json()
        ctx["topup"] = new
        aktif = get(ctx["root"])["months"][0]
        nr = rowof(aktif, new["id"])
        assert nr["kind"] == "topup" and nr["color"] == "biru"
        assert rowof(aktif, lid) is None
        lun = get(ctx["root"], status="lunas")["months"][0]
        old = rowof(lun, lid)
        assert old and old["lunas_via"] == "topup" and old["color"] == "merah"

    def test_loan_detail_payments(self, ctx):
        r = A("GET", f"/loans/{ctx['a']['id']}", ctx["root"])
        assert r.status_code == 200
        ps = r.json()["payments"]
        assert len(ps) >= 4 and all(p["receipt_no"].startswith("KW-") for p in ps)
