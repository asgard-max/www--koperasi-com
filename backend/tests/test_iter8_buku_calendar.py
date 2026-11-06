# Iteration 8: Buku Cicilan calendar-date columns (GET /api/buku-cicilan?month=YYYY-MM) in isolated TEST workspace
import uuid
from datetime import datetime, date, timedelta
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
    em = f"test_bk8{suf}@test.com"
    r = A("POST", "/workspaces", main, json={"name": f"TEST_BK8_{suf}", "access_code": f"TB8{suf}", "copy_data": False,
                                              "admin_name": "TEST_RootBK8", "admin_email": em, "admin_password": PW})
    assert r.status_code == 200, r.text
    ws = r.json()["id"]
    root = requests.post(f"{API}/auth/login", json={"email": em, "password": PW}).json()["token"]
    loans = {}
    # A: dated in previous month (day 25) -> payments across both months; B: dated 1st of current month
    for tag, sd in (("A", PREV.rsplit("-", 1)[0] + "-" + PREV.split("-")[1] + "-25"), ("B", f"{MONTH}-01")):
        r = A("POST", "/loans", root, json={"new_nasabah": {"name": f"TEST_Kal{tag}"}, "pokok": 500000, "tenor": 30,
                                            "bunga_pct": 20, "frequency": "harian", "start_date": sd})
        assert r.status_code == 200, r.text
        loans[tag] = r.json()
    yield {"main": main, "ws": ws, "root": root, "loans": loans}
    print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)


def row(tok, lid, **params):
    r = A("GET", "/buku-cicilan", tok, params=params)
    assert r.status_code == 200, r.text
    return [x for x in r.json() if x["loan_id"] == lid][0]


def pay(tok, lid, amt, d):
    r = A("POST", "/payments", tok, json={"loan_id": lid, "amount": amt, "date": d})
    assert r.status_code == 200, r.text
    return r.json()


class TestBukuCalendar:
    def test_saldo_is_total_utang(self, ctx):
        r = row(ctx["root"], ctx["loans"]["B"]["id"])
        assert r["pokok"] == 500000 and r["saldo"] == 600000 and r["total_utang"] == 600000
        assert r["angsuran"] == 20000
        assert len(r["cells"]) == 30 and all(c == [] for c in r["cells"]) and r["extra"] == []

    def test_default_month_is_current(self, ctx):
        lid = ctx["loans"]["B"]["id"]
        p = pay(ctx["root"], lid, 20000, f"{MONTH}-03")
        r = row(ctx["root"], lid)
        assert [x["amount"] for x in r["cells"][2]] == [20000]
        assert r["cells"][2][0]["receipt_no"] == p["receipt_no"]
        assert all(c == [] for i, c in enumerate(r["cells"]) if i != 2)
        assert r == row(ctx["root"], lid, month=MONTH)

    def test_same_day_payments_grouped(self, ctx):
        lid = ctx["loans"]["B"]["id"]
        pay(ctx["root"], lid, 15000, f"{MONTH}-02")
        pay(ctx["root"], lid, 5000, f"{MONTH}-02")
        r = row(ctx["root"], lid, month=MONTH)
        assert sum(x["amount"] for x in r["cells"][1]) == 20000 and len(r["cells"][1]) == 2
        assert r["saldo"] == 600000 and r["sisa"] == 600000 - 40000

    def test_backdated_out_of_order_lands_in_date_column(self, ctx):
        lid = ctx["loans"]["B"]["id"]
        pay(ctx["root"], lid, 20000, TODAY.isoformat())
        pay(ctx["root"], lid, 11000, f"{MONTH}-01")
        r = row(ctx["root"], lid, month=MONTH)
        assert [x["amount"] for x in r["cells"][0]] == [11000]
        assert sum(x["amount"] for x in r["cells"][TODAY.day - 1]) >= 20000

    def test_month_isolation(self, ctx):
        lid = ctx["loans"]["A"]["id"]
        pay(ctx["root"], lid, 20000, f"{PREV}-26")
        pay(ctx["root"], lid, 30000, f"{MONTH}-01")
        rp_ = row(ctx["root"], lid, month=PREV)
        rc = row(ctx["root"], lid, month=MONTH)
        assert [x["amount"] for x in rp_["cells"][25]] == [20000]
        assert sum(len(c) for c in rp_["cells"]) == 1
        assert [x["amount"] for x in rc["cells"][0]] == [30000]
        assert sum(len(c) for c in rc["cells"]) == 1

    def test_day31_goes_to_extra(self, ctx):
        if PREV_LAST.day != 31:
            pytest.skip("previous month has no day 31")
        lid = ctx["loans"]["A"]["id"]
        pay(ctx["root"], lid, 7000, f"{PREV}-31")
        r = row(ctx["root"], lid, month=PREV)
        assert [x["amount"] for x in r["extra"]] == [7000]
        assert len(r["cells"]) == 30

    def test_before_loan_date_rejected(self, ctx):
        r = A("POST", "/payments", ctx["root"], json={"loan_id": ctx["loans"]["A"]["id"], "amount": 1000, "date": f"{PREV}-20"})
        assert r.status_code == 400

    def test_future_date_rejected(self, ctx):
        r = A("POST", "/payments", ctx["root"], json={"loan_id": ctx["loans"]["B"]["id"], "amount": 1000,
                                                       "date": (TODAY + timedelta(days=1)).isoformat()})
        assert r.status_code == 400

    def test_empty_future_month(self, ctx):
        nm = (TODAY.replace(day=28) + timedelta(days=5)).strftime("%Y-%m")
        r = row(ctx["root"], ctx["loans"]["B"]["id"], month=nm)
        assert all(c == [] for c in r["cells"])

    def test_invalid_month_param(self, ctx):
        # month should be validated as YYYY-MM; a regex like '.*' should not return all payments
        r = A("GET", "/buku-cicilan", ctx["root"], params={"month": ".*"})
        if r.status_code == 200:
            rows = r.json()
            assert all(all(c == [] for c in x["cells"]) for x in rows), "month='.*' regex returns all payments (unvalidated)"
        else:
            assert r.status_code in (400, 422)
