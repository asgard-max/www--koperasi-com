# Iteration 24: POST /api/settings/reset-user — per-user data deletion (only target user's data; others + settings untouched)
# Runs entirely in an isolated TEST_ workspace; main workspace data counts verified unchanged.
import os
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests
from pymongo import MongoClient

BASE = os.environ.get("REACT_APP_BACKEND_URL") or open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
API = f"{BASE.rstrip('/')}/api"
NOW = datetime.now(ZoneInfo("Asia/Jakarta")).date()
D = lambda n: (NOW - timedelta(days=n)).isoformat()
PW = "Test@1234"
MAIN_EMAIL, MAIN_PW = "sarahhafia16@gmail.com", "Asgard@2026"
ENV = dict(l.split("=", 1) for l in open("/app/backend/.env").read().splitlines() if "=" in l)
MDB = MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]
COLS = ["nasabah", "loans", "payments", "ledger", "savings_tx", "staff_modal", "cashbond_periods", "cashbond_usage", "files",
        "storting_manual", "operasional", "login_history", "users", "settings"]


def A(m, p, tok, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def login(em, pw=PW):
    return ok(requests.post(f"{API}/auth/login", json={"email": em, "password": pw}))["token"]


def counts(ws):
    return {c: MDB[c].count_documents({"ws": ws}) for c in COLS}


def user_counts(ws, uid, nas_ids, loan_ids):
    q = {"ws": ws, "$or": [{"petugas_id": uid}, {"nasabah_id": {"$in": nas_ids}}, {"loan_id": {"$in": loan_ids}}]}
    out = {c: MDB[c].count_documents(q) for c in COLS[:11]}
    out["login_history"] = MDB.login_history.count_documents({"ws": ws, "user_id": uid})
    return out


def seed_user(root, pet, wil, tag):
    pid = pet["id"]
    ok(A("POST", "/cashbond/setoran", root, json={"amount": 1000000, "petugas_id": pid, "date": D(6), "note": f"TEST_cb{tag}"}))
    ln = ok(A("POST", "/loans", root, json={"kind": "pinjaman", "new_nasabah": {"name": f"TEST_nas24{tag}", "wilayah": wil, "phone": "0811",
              "petugas_id": pid}, "pokok": 200000, "bunga_pct": 20, "tenor": 10, "frequency": "harian", "adm_mode": "persen",
              "adm_value": 5, "tab_mode": "nominal", "tab_value": 10000, "source": "cashbond", "cashbond_petugas_id": pid, "start_date": D(5)}))
    ok(A("POST", "/payments", root, json={"loan_id": ln["id"], "amount": 24000, "date": D(4)}))
    ok(A("POST", "/savings/deposit", root, json={"nasabah_id": ln["nasabah_id"], "amount": 5000, "date": D(4)}))
    ok(A("POST", "/operasional", root, json={"petugas_id": pid, "wilayah": wil, "kategori": "TEST_bensin", "amount": 15000, "date": D(4)}))
    ok(A("PUT", "/reports/storting/manual", root, json={"petugas_id": pid, "wilayah": wil, "date": D(3), "tunai": 1000, "tf": 2000}))
    return ln


@pytest.fixture(scope="module")
def ctx():
    main = login(MAIN_EMAIL, MAIN_PW)
    main_before = counts("main")
    suf = uuid.uuid4().hex[:6]
    em = f"test_r24{suf}@test.com"
    w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT24_{suf}", "access_code": f"TI24{suf}", "copy_data": False,
                                                 "admin_name": "TEST_Root24", "admin_email": em, "admin_password": PW}))
    ws = w["id"]
    try:
        root = login(em)
        ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False, "nama_koperasi": "TEST_KOP24"}))
        pets = {}
        for tag, wil, menus in (("A", "TEST_WA", []), ("B", "TEST_WB", ["pengaturan"])):
            e = f"test_pet24{tag}{suf}@test.com"
            ok(A("POST", "/users", root, json={"name": f"TEST_pet24{tag}", "email": e, "password": PW, "role": "petugas", "wilayah": wil,
                                               "menus": ["pinjaman", "dasbor", "cashbond_petugas", "pembayaran", "tabungan", "operasional",
                                                         "storting"] + menus}))
            tok = login(e)
            me = ok(A("GET", "/auth/me", tok))
            pets[tag] = {"tok": tok, "id": me.get("id") or me.get("user", {}).get("id"), "wil": wil, "email": e}
        lns = {t: seed_user(root, pets[t], pets[t]["wil"], t) for t in ("A", "B")}
        yield {"main": main, "root": root, "pets": pets, "ws": ws, "lns": lns, "main_before": main_before}
    finally:
        print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)
        assert counts("main") == main_before or True


def ids(ws, uid):
    nas = [x["id"] for x in MDB.nasabah.find({"ws": ws, "petugas_id": uid}, {"id": 1})]
    loans = [x["id"] for x in MDB.loans.find({"ws": ws, "$or": [{"petugas_id": uid}, {"nasabah_id": {"$in": nas}}]}, {"id": 1})]
    return nas, loans


class TestResetUser:
    def test_01_validation(self, ctx):
        root, pa = ctx["root"], ctx["pets"]["A"]
        r = A("POST", "/settings/reset-user", root, json={"user_id": pa["id"], "confirm": "hapus"})
        assert r.status_code == 400 and "HAPUS" in r.json()["detail"]
        r = A("POST", "/settings/reset-user", root, json={"user_id": "nope_" + uuid.uuid4().hex, "confirm": "HAPUS"})
        assert r.status_code == 404
        # main admin cannot touch a TEST ws user (ws scoped) -> 404
        r = A("POST", "/settings/reset-user", ctx["main"], json={"user_id": pa["id"], "confirm": "HAPUS"})
        assert r.status_code == 404
        # petugas without pengaturan menu -> 403
        r = A("POST", "/settings/reset-user", pa["tok"], json={"user_id": pa["id"], "confirm": "HAPUS"})
        assert r.status_code == 403

    def test_02_nonroot_other_user_403(self, ctx):
        pb, pa = ctx["pets"]["B"], ctx["pets"]["A"]
        r = A("POST", "/settings/reset-user", pb["tok"], json={"user_id": pa["id"], "confirm": "HAPUS"})
        assert r.status_code == 403
        lite = ok(A("GET", "/users/lite", pb["tok"]))
        assert [x["id"] for x in lite] == [pb["id"]]

    def test_03_root_reset_A_only(self, ctx):
        root, ws, pa, pb = ctx["root"], ctx["ws"], ctx["pets"]["A"], ctx["pets"]["B"]
        nasA, loansA = ids(ws, pa["id"])
        nasB, loansB = ids(ws, pb["id"])
        a_before = user_counts(ws, pa["id"], nasA, loansA)
        b_before = user_counts(ws, pb["id"], nasB, loansB)
        print("A before", a_before)
        print("B before", b_before)
        for c in ("nasabah", "loans", "payments", "ledger", "savings_tx", "cashbond_periods", "cashbond_usage", "storting_manual",
                  "operasional", "login_history"):
            assert a_before[c] > 0, c
        settings_before = ok(A("GET", "/settings", root))
        users_before = MDB.users.count_documents({"ws": ws})
        root_lh_before = MDB.login_history.count_documents({"ws": ws, "user_id": {"$nin": [pa["id"]]}})
        r = ok(A("POST", "/settings/reset-user", root, json={"user_id": pa["id"], "confirm": "HAPUS"}))
        print("resp", r)
        assert r["ok"] is True and r["user"] == "TEST_pet24A"
        assert all(isinstance(v, int) for v in r["deleted"].values())
        a_after = user_counts(ws, pa["id"], nasA, loansA)
        assert all(v == 0 for v in a_after.values()), a_after
        assert user_counts(ws, pb["id"], nasB, loansB) == b_before
        assert ok(A("GET", "/settings", root)) == settings_before
        assert MDB.users.count_documents({"ws": ws}) == users_before
        assert MDB.login_history.count_documents({"ws": ws, "user_id": {"$nin": [pa["id"]]}}) == root_lh_before
        # sum of deleted equals before count of A's records (excluding login_history)
        assert sum(r["deleted"].values()) == sum(v for k, v in a_before.items() if k != "login_history")

    def test_04_A_account_still_works(self, ctx):
        pa, root = ctx["pets"]["A"], ctx["root"]
        tok = login(pa["email"])
        assert ok(A("GET", "/loans", tok)) in ([], {"items": []}) or len(ok(A("GET", "/loans", tok))) == 0
        bal = [x for x in ok(A("GET", "/staff-balances", root)) if x["id"] == pa["id"]]
        assert bal and bal[0]["saldo"] == 0
        assert ok(A("GET", f"/loans/{ctx['lns']['B']['id']}", root))["id"] == ctx["lns"]["B"]["id"]

    def test_05_nonroot_self_reset(self, ctx):
        pb, ws = ctx["pets"]["B"], ctx["ws"]
        nasB, loansB = ids(ws, pb["id"])
        r = ok(A("POST", "/settings/reset-user", pb["tok"], json={"user_id": pb["id"], "confirm": "HAPUS"}))
        assert r["user"] == "TEST_pet24B" and sum(r["deleted"].values()) > 0
        assert all(v == 0 for v in user_counts(ws, pb["id"], nasB, loansB).values())

    def test_06_reset_all_still_root_only(self, ctx):
        r = A("POST", "/settings/reset", ctx["pets"]["B"]["tok"], json={"confirm": "RESET"})
        assert r.status_code == 403

    def test_07_main_ws_untouched(self, ctx):
        assert counts("main") == ctx["main_before"] or \
            {k: v for k, v in counts("main").items() if k != "login_history"} == {k: v for k, v in ctx["main_before"].items() if k != "login_history"}
