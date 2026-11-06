# Iteration 7: Buku Cicilan (GET /api/buku-cicilan, PUT /api/buku-cicilan/{lid}/ket) in an isolated TEST workspace
import os, uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
TODAY = datetime.now(ZoneInfo("Asia/Jakarta")).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()
PW = "Test@1234"


def A(m, p, tok, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)


@pytest.fixture(scope="module")
def ctx():
    main = requests.post(f"{API}/auth/login", json={"email": "sarahhafia16@gmail.com", "password": "Asgard@2026"}).json()["token"]
    suf = uuid.uuid4().hex[:6]
    em = f"test_bk{suf}@test.com"
    r = A("POST", "/workspaces", main, json={"name": f"TEST_BK_{suf}", "access_code": f"TBK{suf}", "copy_data": False,
                                              "admin_name": "TEST_RootBK", "admin_email": em, "admin_password": PW})
    assert r.status_code == 200, r.text
    ws = r.json()["id"]
    root = requests.post(f"{API}/auth/login", json={"email": em, "password": PW}).json()["token"]
    pets = {}
    for tag, wil, menus in (("A", "TEST_WA", ["dasbor", "nasabah", "pinjaman", "pembayaran"]),
                            ("B", "TEST_WB", ["dasbor", "nasabah", "pinjaman", "pembayaran"]),
                            ("C", "TEST_WC", ["dasbor", "buku_cicilan"]),
                            ("N", "TEST_WN", ["dasbor", "nasabah"])):
        pe = f"test_bkp{tag.lower()}{suf}@test.com"
        r = A("POST", "/users", root, json={"name": f"TEST_Pet{tag}", "email": pe, "password": PW, "role": "petugas",
                                            "wilayah": wil, "menus": menus})
        assert r.status_code == 200, r.text
        tok = requests.post(f"{API}/auth/login", json={"email": pe, "password": PW}).json()["token"]
        pets[tag] = {"id": r.json()["id"], "tok": tok, "wil": wil}
    loans = {}
    for tag, pt in (("A", "A"), ("B", "B")):
        r = A("POST", "/loans", root, json={"new_nasabah": {"name": f"TEST_Buku{tag}", "petugas_id": pets[pt]["id"], "wilayah": pets[pt]["wil"]},
                                            "pokok": 1000000, "tenor": 30, "bunga_pct": 20, "frequency": "harian", "start_date": D(-5)})
        assert r.status_code == 200, r.text
        loans[tag] = r.json()
    yield {"main": main, "ws": ws, "root": root, "pets": pets, "loans": loans}
    print("teardown", A("DELETE", f"/workspaces/{ws}", main).status_code)


def rows_of(tok, **params):
    r = A("GET", "/buku-cicilan", tok, params=params)
    assert r.status_code == 200, r.text
    return r.json()


class TestBuku:
    def test_loans_appear_with_fixed_saldo(self, ctx):
        rows = rows_of(ctx["root"])
        assert len(rows) == 2
        for r in rows:
            assert r["pokok"] == 1000000 and r["saldo"] == 200000
            assert r["angsuran"] == 40000
            assert r["cells"] == [] and r["status"] == "aktif"
            assert r["date"] == D(-5)
        assert "_id" not in rows[0]

    def test_payment_fills_cells_in_order(self, ctx):
        lid = ctx["loans"]["A"]["id"]
        p1 = A("POST", "/payments", ctx["root"], json={"loan_id": lid, "amount": 40000, "date": D(-3)})
        assert p1.status_code == 200, p1.text
        p2 = A("POST", "/payments", ctx["root"], json={"loan_id": lid, "amount": 50000, "date": D(0)})
        assert p2.status_code == 200, p2.text
        row = [r for r in rows_of(ctx["root"]) if r["loan_id"] == lid][0]
        assert [c["amount"] for c in row["cells"]] == [40000, 50000]
        assert row["cells"][0]["receipt_no"] == p1.json()["receipt_no"]
        assert row["saldo"] == 200000
        assert row["sisa"] == 1200000 - 90000
        ln = A("GET", f"/loans/{lid}", ctx["root"]).json()
        assert ln["sisa"] == 1110000

    def test_ledger_has_angsuran(self, ctx):
        r = A("GET", "/ledger", ctx["root"], params={"start": D(-10), "end": D(0), "type": "angsuran"})
        assert r.status_code == 200, r.text
        txt = str(r.json())
        assert "TEST_BukuA" in txt

    def test_ket_persist(self, ctx):
        lid = ctx["loans"]["A"]["id"]
        r = A("PUT", f"/buku-cicilan/{lid}/ket", ctx["root"], json={"ket": "  TEST_ket catatan  "})
        assert r.status_code == 200
        row = [x for x in rows_of(ctx["root"]) if x["loan_id"] == lid][0]
        assert row["ket"] == "TEST_ket catatan"

    def test_ket_404(self, ctx):
        r = A("PUT", "/buku-cicilan/nonexistent/ket", ctx["root"], json={"ket": "x"})
        assert r.status_code == 404

    def test_filters(self, ctx):
        pa = ctx["pets"]["A"]["id"]
        assert [r["nasabah_name"] for r in rows_of(ctx["root"], petugas_id=pa)] == ["TEST_BukuA"]
        assert [r["nasabah_name"] for r in rows_of(ctx["root"], wilayah="TEST_WB")] == ["TEST_BukuB"]
        assert rows_of(ctx["root"], petugas_id=pa, wilayah="TEST_WB") == []
        assert rows_of(ctx["root"], status="lunas") == []

    def test_petugas_scope(self, ctx):
        rows = rows_of(ctx["pets"]["A"]["tok"])
        assert [r["nasabah_name"] for r in rows] == ["TEST_BukuA"]
        # petugas A cannot edit ket of B's loan
        r = A("PUT", f"/buku-cicilan/{ctx['loans']['B']['id']}/ket", ctx["pets"]["A"]["tok"], json={"ket": "x"})
        assert r.status_code == 404
        # petugas trying petugas_id of B gets nothing
        assert rows_of(ctx["pets"]["A"]["tok"], petugas_id=ctx["pets"]["B"]["id"]) == []

    def test_petugas_without_menu_forbidden(self, ctx):
        r = A("GET", "/buku-cicilan", ctx["pets"]["N"]["tok"])
        assert r.status_code == 403

    def test_buku_only_menu_can_view(self, ctx):
        r = A("GET", "/buku-cicilan", ctx["pets"]["C"]["tok"])
        assert r.status_code == 200

    def test_buku_only_menu_can_pay(self, ctx):
        # user with only buku_cicilan menu (no pembayaran) - can they input cicilan? (needs a loan in own scope)
        r = A("POST", "/loans", ctx["root"], json={"new_nasabah": {"name": "TEST_BukuC", "petugas_id": ctx["pets"]["C"]["id"], "wilayah": "TEST_WC"},
                                                   "pokok": 500000, "tenor": 30, "bunga_pct": 20, "frequency": "harian", "start_date": D(-2)})
        assert r.status_code == 200, r.text
        lid = r.json()["id"]
        rows = rows_of(ctx["pets"]["C"]["tok"])
        assert any(x["loan_id"] == lid for x in rows)
        p = A("POST", "/payments", ctx["pets"]["C"]["tok"], json={"loan_id": lid, "amount": 20000})
        assert p.status_code == 200, f"buku_cicilan-only user cannot pay: {p.status_code} {p.text}"

    def test_lunas_status_and_saldo(self, ctx):
        lid = ctx["loans"]["B"]["id"]
        for i in range(31):
            row = [x for x in rows_of(ctx["root"], status="") if x["loan_id"] == lid][0]
            if row["status"] != "aktif":
                break
            amt = min(40000, row["sisa"])
            assert A("POST", "/payments", ctx["root"], json={"loan_id": lid, "amount": amt}).status_code == 200
        row = [x for x in rows_of(ctx["root"], status="lunas") if x["loan_id"] == lid][0]
        assert row["status"] == "lunas" and len(row["cells"]) == 30 and row["saldo"] == 200000
        assert all(x["loan_id"] != lid for x in rows_of(ctx["root"]))
        r = A("POST", "/payments", ctx["root"], json={"loan_id": lid, "amount": 1000})
        assert r.status_code == 400
