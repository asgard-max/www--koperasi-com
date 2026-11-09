# Iteration 12: due-date holiday shift (schedule_dates) + Storting saldo (sisa utang); isolated TEST workspace
import uuid
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
TD = datetime.now(ZoneInfo("Asia/Jakarta")).date()
TODAY = TD.isoformat()
MONTH = TODAY[:7]
PREV_LAST = TD.replace(day=1) - timedelta(days=1)
PREV_MONTH = PREV_LAST.isoformat()[:7]
PW = "Test@1234"
MAIN_EMAIL, MAIN_PW = "sarahhafia16@gmail.com", "Asgard@2026"


def A(m, p, tok, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def login(em, pw=PW):
    return ok(requests.post(f"{API}/auth/login", json={"email": em, "password": pw}))["token"]


def sched(ctx, lid):
    return ok(A("GET", f"/loans/{lid}", ctx["root"]))


def set_hol(ctx, h):
    return ok(A("PUT", "/settings", ctx["root"], json={"holidays": h}))


@pytest.fixture(scope="module")
def ctx():
    main = login(MAIN_EMAIL, MAIN_PW)
    main_hol_before = ok(A("GET", "/settings", main)).get("holidays")
    suf = uuid.uuid4().hex[:6]
    em = f"test_r12{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT12_{suf}", "access_code": f"TI12{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root12", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        pids = []
        for i in (1, 2):
            e = f"test_pet{i}_12{suf}@test.com"
            ok(A("POST", "/users", root, json={"name": f"TEST_pet{i}_12", "email": e, "password": PW, "role": "petugas",
                                               "wilayah": f"TEST_W{i}", "menus": ["pembayaran", "pinjaman", "storting"]}))
            me = ok(A("GET", "/auth/me", login(e)))
            pids.append(me.get("id") or me.get("user", {}).get("id"))
        ok(A("POST", "/staff-modal", root, json={"petugas_id": pids[0], "amount": 50000000, "wilayah": "TEST_W1"}))
        ok(A("POST", "/staff-modal", root, json={"petugas_id": pids[1], "amount": 50000000, "wilayah": "TEST_W2"}))
        c = {"main": main, "ws": ws, "root": root, "pids": pids}

        def mk(freq, tenor=10, pokok=1000000, pi=0, start=None):
            body = {"new_nasabah": {"name": f"TEST_N12_{freq}", "wilayah": f"TEST_W{pi+1}", "petugas_id": pids[pi]},
                    "pokok": pokok, "tenor": tenor, "bunga_pct": 20, "frequency": freq, "adm_mode": "nominal", "adm_value": 0}
            if start:
                body["start_date"] = start
            return ok(A("POST", "/loans", root, json=body))
        c["mk"] = mk
        yield c
    finally:
        try:
            A("PUT", "/settings", root, json={"holidays": []})
        except Exception:
            pass
        import os, json
        if os.environ.get("KEEP_WS"):
            json.dump({"ws": ws, "email": em, "code": f"TI12{suf}"}, open("/tmp/it12_ws.json", "w"))
        else:
            print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)
        assert ok(A("GET", "/settings", main)).get("holidays") == main_hol_before, "main workspace holidays changed!"


@pytest.mark.skip(reason="Superseded by test_iter13_holiday_skip_libur.py (schedule now includes libur rows; harian skips holidays)")
class TestHolidayShift:
    def test_harian_single_and_consecutive(self, ctx):
        ln = ctx["mk"]("harian")
        base = [s["due"] for s in sched(ctx, ln["id"])["schedule"]]
        assert len(base) == 10
        assert base[0] == (date.fromisoformat(ln["start_date"]) + timedelta(days=1)).isoformat()
        total0 = sum(s["amount"] for s in sched(ctx, ln["id"])["schedule"])
        h = base[2]
        set_hol(ctx, [h])
        try:
            d = sched(ctx, ln["id"])
            s1 = [s["due"] for s in d["schedule"]]
            assert len(s1) == 10 and sum(s["amount"] for s in d["schedule"]) == total0 == ln["total_utang"]
            assert h not in s1
            assert s1[2] == (date.fromisoformat(h) + timedelta(days=1)).isoformat()
            assert s1[:2] == base[:2] and s1[3:] == base[3:]
            # two consecutive holidays
            h2 = base[3]
            set_hol(ctx, [h, h2])
            s2 = [s["due"] for s in sched(ctx, ln["id"])["schedule"]]
            assert len(s2) == 10 and h not in s2 and h2 not in s2
            assert s2[2] == s2[3] == base[4], s2
        finally:
            set_hol(ctx, [])
        assert [s["due"] for s in sched(ctx, ln["id"])["schedule"]] == base

    def test_last_installment_holiday_extends(self, ctx):
        ln = ctx["mk"]("harian", tenor=5)
        base = [s["due"] for s in sched(ctx, ln["id"])["schedule"]]
        set_hol(ctx, [base[-1]])
        try:
            s1 = [s["due"] for s in sched(ctx, ln["id"])["schedule"]]
            assert len(s1) == 5 and s1[-1] == (date.fromisoformat(base[-1]) + timedelta(days=1)).isoformat()
        finally:
            set_hol(ctx, [])

    @pytest.mark.parametrize("freq", ["mingguan", "bulanan"])
    def test_weekly_monthly(self, ctx, freq):
        ln = ctx["mk"](freq, tenor=4)
        base = [s["due"] for s in sched(ctx, ln["id"])["schedule"]]
        h = base[1]
        nxt = (date.fromisoformat(h) + timedelta(days=1)).isoformat()
        set_hol(ctx, [h, nxt])
        try:
            d = sched(ctx, ln["id"])
            s1 = [s["due"] for s in d["schedule"]]
            assert len(s1) == 4
            assert s1[1] == (date.fromisoformat(h) + timedelta(days=2)).isoformat()
            assert s1[0] == base[0] and s1[2:] == base[2:]
            assert sum(s["amount"] for s in d["schedule"]) == ln["total_utang"]
        finally:
            set_hol(ctx, [])
        assert [s["due"] for s in sched(ctx, ln["id"])["schedule"]] == base

    def test_state_next_due_shifts(self, ctx):
        ln = ctx["mk"]("mingguan", tenor=3)
        first = sched(ctx, ln["id"])["schedule"][0]["due"]
        set_hol(ctx, [first])
        try:
            st = sched(ctx, ln["id"])["state"]
            assert st["next_due"] == (date.fromisoformat(first) + timedelta(days=1)).isoformat()
            lst = ok(A("GET", "/loans", ctx["root"]))
            rows = lst if isinstance(lst, list) else lst.get("items", lst.get("rows", []))
            row = next(x for x in rows if x["id"] == ln["id"])
            assert row["state"]["next_due"] == st["next_due"]
        finally:
            set_hol(ctx, [])


class TestStortingSaldo:
    def saldo(self, ctx, **p):
        return ok(A("GET", "/reports/storting", ctx["root"], params=p))["saldo"]

    def test_saldo_flow(self, ctx):
        pid = ctx["pids"][1]
        s0 = self.saldo(ctx, month=MONTH, petugas_id=pid)
        start = PREV_LAST.replace(day=1).isoformat()
        a = ctx["mk"]("harian", tenor=20, pokok=1000000, pi=1, start=start)  # total 1.2M
        b = ctx["mk"]("harian", tenor=5, pokok=100000, pi=1)  # total 120k
        assert self.saldo(ctx, month=MONTH, petugas_id=pid) == s0 + a["total_utang"] + b["total_utang"]
        # payment in previous month
        ok(A("POST", "/payments", ctx["root"], json={"loan_id": a["id"], "amount": 200000, "date": PREV_LAST.isoformat()}))
        prev = self.saldo(ctx, month=PREV_MONTH, petugas_id=pid)
        assert prev == a["total_utang"] - 200000, prev
        cur = self.saldo(ctx, month=MONTH, petugas_id=pid)
        assert cur == s0 + a["total_utang"] - 200000 + b["total_utang"]
        # payment today decreases current saldo by X, prev unchanged
        ok(A("POST", "/payments", ctx["root"], json={"loan_id": a["id"], "amount": 60000}))
        assert self.saldo(ctx, month=MONTH, petugas_id=pid) == cur - 60000
        assert self.saldo(ctx, month=PREV_MONTH, petugas_id=pid) == prev
        # lunas loan contributes 0
        ok(A("POST", "/payments", ctx["root"], json={"loan_id": b["id"], "amount": b["total_utang"]}))
        assert self.saldo(ctx, month=MONTH, petugas_id=pid) == cur - 60000 - b["total_utang"]
        # wilayah scope + all scope
        assert self.saldo(ctx, month=MONTH, wilayah="TEST_W2") == cur - 60000 - b["total_utang"]
        # sum(total_utang - paid) of active loans for petugas
        lst = ok(A("GET", "/loans", ctx["root"]))
        rows = lst if isinstance(lst, list) else lst.get("items", lst.get("rows", []))
        exp = sum(x["total_utang"] - x["paid_total"] for x in rows if x["petugas_id"] == pid and x["status"] == "aktif")
        assert self.saldo(ctx, month=MONTH, petugas_id=pid) == exp
        allx = sum(x["total_utang"] - x["paid_total"] for x in rows if x["status"] == "aktif")
        assert self.saldo(ctx, month=MONTH) == allx
        ctx["saldo_pet2"] = exp
        # month before loan existed -> 0
        before = (PREV_LAST.replace(day=1) - timedelta(days=1)).isoformat()[:7]
        assert self.saldo(ctx, month=before, petugas_id=pid) == 0
