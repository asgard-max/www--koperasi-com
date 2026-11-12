# Iteration 14: 2mingguan/3mingguan frequency schedules, invalid freq, late logic, koperasi identity settings; isolated TEST workspace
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
    main_set_before = ok(A("GET", "/settings", main))
    suf = uuid.uuid4().hex[:6]
    em = f"test_r14{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT14_{suf}", "access_code": f"TI14{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root14", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        e = f"test_pet_14{suf}@test.com"
        ok(A("POST", "/users", root, json={"name": "TEST_pet14", "email": e, "password": PW, "role": "petugas",
                                           "wilayah": "TEST_W1", "menus": ["pembayaran", "pinjaman"]}))
        me = ok(A("GET", "/auth/me", login(e)))
        pid = me.get("id") or me.get("user", {}).get("id")
        ok(A("POST", "/staff-modal", root, json={"petugas_id": pid, "amount": 50000000, "wilayah": "TEST_W1"}))

        def mk(freq, tenor=4, start=None, raw=False):
            body = {"new_nasabah": {"name": f"TEST_N14_{freq}", "wilayah": "TEST_W1", "petugas_id": pid},
                    "pokok": 1000000, "tenor": tenor, "bunga_pct": 20, "frequency": freq, "adm_mode": "nominal", "adm_value": 0}
            if start:
                body["start_date"] = start
            r = A("POST", "/loans", root, json=body)
            return r if raw else ok(r)

        yield {"main": main, "root": root, "mk": mk, "email": em, "code": f"TI14{suf}"}
    finally:
        if os.environ.get("KEEP_WS"):
            json.dump({"ws": ws, "email": em}, open("/tmp/it14_ws.json", "w"))
        else:
            print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)
        after = ok(A("GET", "/settings", main))
        for k in ("nama_koperasi", "alamat", "telepon", "izin_usaha", "kode_pos", "holidays"):
            assert after.get(k) == main_set_before.get(k), f"main settings {k} changed!"


def get(ctx, lid):
    return ok(A("GET", f"/loans/{lid}", ctx["root"]))


def dues(d):
    return [r["due"] for r in d["schedule"] if not r.get("libur")]


# Frequency schedules
class TestFrequency:
    @pytest.mark.parametrize("freq,step", [("mingguan", 7), ("2mingguan", 14), ("3mingguan", 21)])
    def test_schedule_steps(self, ctx, freq, step):
        start = TD - timedelta(days=1)
        ln = ctx["mk"](freq, 4, iso(start))
        assert ln["frequency"] == freq
        d = get(ctx, ln["id"])
        assert dues(d) == [iso(start + timedelta(days=step * i)) for i in range(1, 5)]
        assert not any(r.get("libur") for r in d["schedule"])
        assert sum(r["amount"] for r in d["schedule"]) == ln["total_utang"]

    def test_bulanan_still_ok(self, ctx):
        ln = ctx["mk"]("bulanan", 2, "2026-01-31")
        assert dues(get(ctx, ln["id"]))[:2] == ["2026-02-28", "2026-03-31"]

    @pytest.mark.parametrize("bad", ["4mingguan", "weekly", "", "MINGGUAN"])
    def test_invalid_frequency(self, ctx, bad):
        r = ctx["mk"](bad, 4, raw=True)
        assert r.status_code == 400, r.text

    def test_holiday_shift_2mingguan(self, ctx):
        start = TD - timedelta(days=1)
        ln = ctx["mk"]("2mingguan", 4, iso(start))
        base = dues(get(ctx, ln["id"]))
        ok(A("PUT", "/settings", ctx["root"], json={"holidays": [base[1]]}))
        try:
            d = get(ctx, ln["id"])
            s = dues(d)
            assert s[1] == iso(date.fromisoformat(base[1]) + timedelta(days=1))
            assert s[0] == base[0] and s[2:] == base[2:]
            assert not any(r.get("libur") for r in d["schedule"])  # libur rows only for harian now
        finally:
            ok(A("PUT", "/settings", ctx["root"], json={"holidays": []}))


# Late / tunggakan + payments on 2mingguan
class TestLate2Mingguan:
    def test_late_and_payments(self, ctx):
        start = TD - timedelta(days=30)  # dues at -16 and -2 are past
        ln = ctx["mk"]("2mingguan", 4, iso(start))
        a = ln["angsuran"]
        st = get(ctx, ln["id"])["state"]
        assert st["due_count"] == 2
        assert st["tunggakan"] == 2 * a
        assert st["status_bayar"] == "macet"
        assert st["next_due"] == iso(start + timedelta(days=14))
        assert st["days_late"] == 16
        p1 = ok(A("POST", "/payments", ctx["root"], json={"loan_id": ln["id"], "amount": a}))
        assert p1["angsuran_ke"] == "1" and p1["tenor"] == 4 and p1["frequency"] == "2mingguan"
        st = get(ctx, ln["id"])["state"]
        assert st["tunggakan"] == a and st["next_due"] == iso(start + timedelta(days=28))
        p2 = ok(A("POST", "/payments", ctx["root"], json={"loan_id": ln["id"], "amount": a}))
        assert p2["angsuran_ke"] == "2"
        d = get(ctx, ln["id"])
        assert d["state"]["tunggakan"] == 0 and d["state"]["status_bayar"] == "aktif"
        assert [r["status"] for r in d["schedule"]] == ["lunas", "lunas", "belum", "belum"]
        p3 = ok(A("POST", "/payments", ctx["root"], json={"loan_id": ln["id"], "amount": d["sisa"]}))
        assert p3["angsuran_ke"] == "3-4" and p3["lunas"] is True


# Identity settings
class TestIdentity:
    def test_identity_persist(self, ctx):
        body = {"nama_koperasi": "TEST_Kop Sejahtera", "alamat": "Jl. Merdeka No. 1, Bandung", "telepon": "022-123456",
                "izin_usaha": "518/123/KOP/2026", "kode_pos": "40111"}
        ok(A("PUT", "/settings", ctx["root"], json=body))
        s = ok(A("GET", "/settings", ctx["root"]))
        for k, v in body.items():
            assert s[k] == v

    def test_kode_pos_invalid(self, ctx):
        r = A("PUT", "/settings", ctx["root"], json={"kode_pos": "40a11"})
        assert r.status_code == 400, r.text
