# Iteration 13: harian holiday SKIP (no stacking), mingguan shift, libur rows in loan schedule + storting; isolated TEST workspace
import os
import json
import uuid
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
TD = datetime.now(ZoneInfo("Asia/Jakarta")).date()
PW = "Test@1234"
MAIN_EMAIL, MAIN_PW = "sarahhafia16@gmail.com", "Asgard@2026"


def A(m, p, tok, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def login(em, pw=PW):
    return ok(requests.post(f"{API}/auth/login", json={"email": em, "password": pw}))["token"]


def iso(d):
    return d.isoformat()


@pytest.fixture(scope="module")
def ctx():
    main = login(MAIN_EMAIL, MAIN_PW)
    main_hol_before = ok(A("GET", "/settings", main)).get("holidays")
    suf = uuid.uuid4().hex[:6]
    em = f"test_r13{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT13_{suf}", "access_code": f"TI13{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root13", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    root = None
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        e = f"test_pet_13{suf}@test.com"
        ok(A("POST", "/users", root, json={"name": "TEST_pet13", "email": e, "password": PW, "role": "petugas",
                                           "wilayah": "TEST_W1", "menus": ["pembayaran", "pinjaman", "storting", "buku_cicilan"]}))
        me = ok(A("GET", "/auth/me", login(e)))
        pid = me.get("id") or me.get("user", {}).get("id")
        ok(A("POST", "/staff-modal", root, json={"petugas_id": pid, "amount": 50000000, "wilayah": "TEST_W1"}))

        def mk(freq, tenor=10, start=None):
            body = {"new_nasabah": {"name": f"TEST_N13_{freq}", "wilayah": "TEST_W1", "petugas_id": pid},
                    "pokok": 1000000, "tenor": tenor, "bunga_pct": 20, "frequency": freq, "adm_mode": "nominal", "adm_value": 0}
            if start:
                body["start_date"] = start
            return ok(A("POST", "/loans", root, json=body))

        c = {"main": main, "ws": ws, "root": root, "pid": pid, "mk": mk, "email": em, "code": f"TI13{suf}"}
        yield c
    finally:
        if root:
            try:
                A("PUT", "/settings", root, json={"holidays": []})
            except Exception:
                pass
        if os.environ.get("KEEP_WS"):
            json.dump({"ws": ws, "email": em, "code": f"TI13{suf}"}, open("/tmp/it13_ws.json", "w"))
        else:
            print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)
        assert ok(A("GET", "/settings", main)).get("holidays") == main_hol_before, "main workspace holidays changed!"


def get(ctx, lid):
    return ok(A("GET", f"/loans/{lid}", ctx["root"]))


def dues(d):
    return [r["due"] for r in d["schedule"] if not r.get("libur")]


def set_hol(ctx, h):
    return ok(A("PUT", "/settings", ctx["root"], json={"holidays": h}))


class TestHarianSkip:
    def test_single_and_consecutive(self, ctx):
        start = iso(TD - timedelta(days=6))
        ln = ctx["mk"]("harian", 10, start)
        d0 = get(ctx, ln["id"])
        base = dues(d0)
        assert len(base) == 10 and not any(r.get("libur") for r in d0["schedule"])
        st0 = d0["state"]
        h = base[2]
        set_hol(ctx, [h])
        try:
            d1 = get(ctx, ln["id"])
            s1 = dues(d1)
            assert len(s1) == 10, s1
            assert len(set(s1)) == 10, "two installments share a date (stacking)"
            assert h not in s1
            assert s1[-1] == iso(date.fromisoformat(base[-1]) + timedelta(days=1))
            assert s1[:2] == base[:2] and s1[2:] == base[3:] + [s1[-1]]
            lib = [r for r in d1["schedule"] if r.get("libur")]
            assert len(lib) == 1 and lib[0]["due"] == h and lib[0]["status"] == "libur" and lib[0]["no"] == "" and lib[0]["amount"] == 0
            # ordering: libur row between 2nd and 3rd installment
            sch = d1["schedule"]
            idx = next(i for i, r in enumerate(sch) if r.get("libur"))
            assert sch[idx - 1]["no"] == 2 and sch[idx + 1]["no"] == 3
            assert [r["no"] for r in sch if not r.get("libur")] == list(range(1, 11))
            assert sum(r["amount"] for r in sch) == ln["total_utang"]
            # state: holiday (past) not counted -> due_count decreases by 1, no stacking
            st1 = d1["state"]
            assert st1["due_count"] == st0["due_count"] - 1, (st0, st1)
            assert st1["tunggakan"] == st0["tunggakan"] - ln["angsuran"]
            # consecutive holidays -> +2 days
            h2 = base[3]
            set_hol(ctx, [h, h2])
            d2 = get(ctx, ln["id"])
            s2 = dues(d2)
            assert len(s2) == 10 and len(set(s2)) == 10 and h not in s2 and h2 not in s2
            assert s2[-1] == iso(date.fromisoformat(base[-1]) + timedelta(days=2))
            assert s2[2] == base[4]
            assert len([r for r in d2["schedule"] if r.get("libur")]) == 2
            assert d2["state"]["due_count"] == st0["due_count"] - 2
            # list endpoint state consistent
            rows = ok(A("GET", "/loans", ctx["root"]))
            rows = rows if isinstance(rows, list) else rows.get("items", [])
            row = next(x for x in rows if x["id"] == ln["id"])
            assert row["state"]["due_count"] == d2["state"]["due_count"]
            assert row["state"]["tunggakan"] == d2["state"]["tunggakan"]
        finally:
            set_hol(ctx, [])
        d3 = get(ctx, ln["id"])
        assert dues(d3) == base and not any(r.get("libur") for r in d3["schedule"])
        assert d3["state"]["due_count"] == st0["due_count"]

    def test_holiday_outside_range_not_listed(self, ctx):
        ln = ctx["mk"]("harian", 3)
        last = dues(get(ctx, ln["id"]))[-1]
        far = iso(date.fromisoformat(last) + timedelta(days=5))
        set_hol(ctx, [far, ln["start_date"]])
        try:
            d = get(ctx, ln["id"])
            assert not any(r.get("libur") for r in d["schedule"]), d["schedule"]
            assert len(dues(d)) == 3
        finally:
            set_hol(ctx, [])


class TestMingguan:
    def test_shift_next_day(self, ctx):
        ln = ctx["mk"]("mingguan", 4)
        base = dues(get(ctx, ln["id"]))
        h = base[1]
        set_hol(ctx, [h])
        try:
            d = get(ctx, ln["id"])
            s = dues(d)
            assert len(s) == 4 and s[1] == iso(date.fromisoformat(h) + timedelta(days=1))
            assert s[0] == base[0] and s[2:] == base[2:]
            lib = [r for r in d["schedule"] if r.get("libur")]
            assert lib == []  # iter14: libur rows only for harian loans
        finally:
            set_hol(ctx, [])
        assert dues(get(ctx, ln["id"])) == base


class TestStortingLibur:
    def test_storting_row_libur(self, ctx):
        h = iso(TD.replace(day=1) + timedelta(days=1)) if TD.day != 2 else iso(TD.replace(day=1))
        set_hol(ctx, [h])
        try:
            r = ok(A("GET", "/reports/storting", ctx["root"], params={"month": TD.strftime("%Y-%m")}))
            libs = [x["date"] for x in r["rows"] if x["libur"]]
            assert libs == [h]
        finally:
            set_hol(ctx, [])
        r = ok(A("GET", "/reports/storting", ctx["root"], params={"month": TD.strftime("%Y-%m")}))
        assert not any(x["libur"] for x in r["rows"])
