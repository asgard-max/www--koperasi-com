# Iteration 11: holidays (check_op), role-based profit (dashboard/ledger), identitas izin_usaha/kode_pos; isolated TEST workspace
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
TODAY = datetime.now(ZoneInfo("Asia/Jakarta")).date().isoformat()
PW = "Test@1234"
MAIN_EMAIL, MAIN_PW = "sarahhafia16@gmail.com", "Asgard@2026"
HOL_MSG = "hari libur"
START = (datetime.now(ZoneInfo("Asia/Jakarta")).date() - timedelta(days=30)).isoformat()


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
    em = f"test_r11{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT11_{suf}", "access_code": f"TI11{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root11", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
        menus = ["dasbor", "pembayaran", "tabungan", "pinjaman", "laporan_keuangan", "pengaturan"]
        toks = {}
        for role in ("petugas", "admin"):
            e = f"test_{role}11{suf}@test.com"
            ok(A("POST", "/users", root, json={"name": f"TEST_{role}11", "email": e, "password": PW, "role": role,
                                               "wilayah": "TEST_W", "menus": menus}))
            toks[role] = login(e)
        me = ok(A("GET", "/auth/me", toks["petugas"]))
        pid = me.get("id") or me.get("user", {}).get("id")
        ok(A("POST", "/staff-modal", root, json={"petugas_id": pid, "amount": 5000000, "wilayah": "TEST_W"}))
        ln = ok(A("POST", "/loans", root, json={"new_nasabah": {"name": "TEST_N11", "wilayah": "TEST_W", "petugas_id": pid},
                                                "pokok": 1000000, "tenor": 10, "bunga_pct": 20, "frequency": "harian",
                                                "adm_mode": "nominal", "adm_value": 10000}))
        ok(A("POST", "/payments", root, json={"loan_id": ln["id"], "amount": 120000, "denda": 5000}))
        yield {"main": main, "ws": ws, "root": root, "pet": toks["petugas"], "adm": toks["admin"], "loan": ln, "pid": pid}
    finally:
        print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)


# ---- holidays ----
class TestHolidays:
    def test_dedupe_sort(self, ctx):
        s = ok(A("PUT", "/settings", ctx["root"], json={"holidays": ["2030-05-02", "2030-01-01", "2030-05-02"]}))
        assert s["holidays"] == ["2030-01-01", "2030-05-02"]
        assert ok(A("GET", "/settings", ctx["root"]))["holidays"] == ["2030-01-01", "2030-05-02"]

    @pytest.mark.parametrize("bad", ["2030-13-01", "abc", "2030/01/01", ""])
    def test_invalid(self, ctx, bad):
        r = A("PUT", "/settings", ctx["root"], json={"holidays": [bad]})
        assert r.status_code == 400, (bad, r.status_code, r.text)

    def test_non_root_cannot_set(self, ctx):
        assert A("PUT", "/settings", ctx["adm"], json={"holidays": [TODAY]}).status_code == 403

    def test_block_and_unblock(self, ctx):
        ok(A("PUT", "/settings", ctx["root"], json={"holidays": [TODAY]}))
        lid, nid = ctx["loan"]["id"], ctx["loan"]["nasabah_id"]
        res = {}
        try:
            for who in ("pet", "root"):
                r1 = A("POST", "/payments", ctx[who], json={"loan_id": lid, "amount": 10000})
                r2 = A("POST", "/savings/deposit", ctx[who], json={"nasabah_id": nid, "amount": 1000})
                r3 = A("POST", "/loans", ctx[who], json={"nasabah_id": nid, "kind": "cashbond", "pokok": 10000, "tenor": 1})
                res[who] = {"pay": (r1.status_code, r1.text[:120]), "dep": (r2.status_code, r2.text[:120]),
                            "loan": (r3.status_code, r3.text[:120])}
        finally:
            ok(A("PUT", "/settings", ctx["root"], json={"holidays": []}))
        print(res)
        for k in ("pay", "dep", "loan"):
            assert res["pet"][k][0] == 403 and HOL_MSG in res["pet"][k][1], (k, res["pet"][k])
        # after removing holiday petugas can transact
        ok(A("POST", "/payments", ctx["pet"], json={"loan_id": lid, "amount": 10000}))
        ok(A("POST", "/savings/deposit", ctx["pet"], json={"nasabah_id": nid, "amount": 1000}))
        ctx["root_holiday"] = res["root"]

    def test_root_also_blocked_on_payments(self, ctx):
        r = ctx.get("root_holiday")
        assert r, "depends on test_block_and_unblock"
        bad = {k: v for k, v in r.items() if v[0] != 403}
        assert not bad, f"Admin Utama not blocked on holiday: {bad}"


# ---- role-based profit ----
class TestProfit:
    def test_root_dashboard(self, ctx):
        d = ok(A("GET", "/dashboard", ctx["root"]))
        assert d["can_profit"] is True and d["profit"] > 0 and d["bunga"] > 0 and d["denda"] == 5000

    def test_root_ledger_profit(self, ctx):
        d = ok(A("GET", "/ledger", ctx["root"], params={"start": START, "end": TODAY, "type": "profit"}))
        assert d["total_masuk"] > 0

    @pytest.mark.parametrize("who", ["pet", "adm"])
    def test_nonroot_dashboard(self, ctx, who):
        d = ok(A("GET", "/dashboard", ctx[who]))
        assert d["can_profit"] is False and d["profit"] == 0 and d["bunga"] == 0 and d["denda"] == 0

    @pytest.mark.parametrize("who", ["pet", "adm"])
    @pytest.mark.parametrize("t", ["profit", "angsuran,profit"])
    def test_nonroot_ledger_profit_403(self, ctx, who, t):
        assert A("GET", "/ledger", ctx[who], params={"start": START, "end": TODAY, "type": t}).status_code == 403

    def test_nonroot_ledger_other_ok(self, ctx):
        ok(A("GET", "/ledger", ctx["pet"], params={"start": START, "end": TODAY, "type": "angsuran"}))

    def test_main_root_profit(self, ctx):
        d = ok(A("GET", "/dashboard", ctx["main"]))
        assert d["can_profit"] is True
        ok(A("GET", "/ledger", ctx["main"], params={"start": START, "end": TODAY, "type": "profit"}))


# ---- identitas ----
class TestIdentity:
    def test_izin_kodepos_persist(self, ctx):
        ok(A("PUT", "/settings", ctx["root"], json={"izin_usaha": "TEST_123/BH/2026", "kode_pos": "12345"}))
        s = ok(A("GET", "/settings", ctx["root"]))
        assert s["izin_usaha"] == "TEST_123/BH/2026" and s["kode_pos"] == "12345"

    def test_kodepos_backend_validation(self, ctx):
        r = A("PUT", "/settings", ctx["root"], json={"kode_pos": "12a-45"})
        s = ok(A("GET", "/settings", ctx["root"]))
        print("kode_pos nondigit ->", r.status_code, s["kode_pos"])
        assert r.status_code == 400 or s["kode_pos"] == "1245", f"backend stored {s['kode_pos']!r}"
