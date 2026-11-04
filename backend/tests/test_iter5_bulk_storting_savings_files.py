# Iteration 5: bulk payment (preview/confirm), storting detail, savings edit/delete + recompute, nasabah file storage.
# All data lives in TEST_ workspaces created by the main admin and deleted at teardown.
import os
import io
import struct
import zlib
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
ADMIN = {"email": "sarahhafia16@gmail.com", "pw": "Asgard@2026"}
TODAY = datetime.now(ZoneInfo("Asia/Jakarta")).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()
SUF = uuid.uuid4().hex[:6]
ROOT_EMAIL, OTHER_EMAIL, PET_EMAIL = f"test_r5{SUF}@test.com", f"test_o5{SUF}@test.com", f"test_p5{SUF}@test.com"
PW = "Test@1234"
S = {}
MENUS = ["dasbor", "nasabah", "pinjaman", "pembayaran", "tabungan", "storting"]


def png_bytes():
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    raw = b"".join(b"\x00" + b"\xff\x00\x00" * 4 for _ in range(4))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"


def login(email, pw, ws_id=None):
    return requests.post(f"{API}/auth/login", json={"email": email, "password": pw, **({"ws_id": ws_id} if ws_id else {})})


def A(m, p, tok=None, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok or S['tok']}"}, timeout=120, **kw)


def sav(nid_):
    return next(n for n in A("GET", "/savings").json() if n["id"] == nid_)["savings"]


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["main"] = login(ADMIN["email"], ADMIN["pw"]).json()["token"]
    for k, em in (("w1", ROOT_EMAIL), ("w2", OTHER_EMAIL)):
        r = A("POST", "/workspaces", S["main"], json={"name": f"TEST_{k}_{SUF}", "access_code": f"T5{k}{SUF}", "copy_data": False,
                                                       "admin_name": f"TEST_Root_{k}", "admin_email": em, "admin_password": PW})
        assert r.status_code == 200, r.text
        S[k] = r.json()["id"]
    r = login(ROOT_EMAIL, PW)
    assert r.status_code == 200 and "token" in r.json(), r.text
    S["tok"] = r.json()["token"]
    S["tok2"] = login(OTHER_EMAIL, PW).json()["token"]
    yield
    for k in ("w1", "w2"):
        if S.get(k):
            A("DELETE", f"/workspaces/{S[k]}", S["main"])


class TestBulk:
    def test_01_setup(self):
        r = A("POST", "/users", json={"name": "TEST_Pet5", "email": PET_EMAIL, "password": PW, "role": "petugas",
                                      "wilayah": "TEST_W5", "menus": MENUS})
        assert r.status_code == 200, r.text
        S["pid"] = r.json()["id"]
        r = A("POST", "/staff-modal", json={"petugas_id": S["pid"], "amount": 9000000, "wilayah": "TEST_W5", "date": D(-20)})
        assert r.status_code == 200, r.text
        for key, name in (("l1", "TEST_Bulk1"), ("l2", "TEST_Bulk2")):
            r = A("POST", "/loans", json={"new_nasabah": {"name": name, "petugas_id": S["pid"], "wilayah": "TEST_W5"},
                                          "pokok": 1000000, "tenor": 10, "bunga_pct": 20, "tab_mode": "persen", "tab_value": 2,
                                          "frequency": "harian", "start_date": D(-5)})
            assert r.status_code == 200, r.text
            assert r.json()["angsuran"] == 120000
            S[key], S[key + "n"] = r.json()["id"], r.json()["nasabah_id"]
        # partial payment on loan2
        r = A("POST", "/payments", json={"loan_id": S["l2"], "amount": 180000})
        assert r.status_code == 200 and r.json()["angsuran_ke"] == "1-2"

    def test_02_preview_amounts(self):
        rows = A("GET", f"/payments/bulk-preview?start={D(-4)}&end={D(0)}").json()
        r1 = next(x for x in rows if x["loan_id"] == S["l1"])
        assert r1["amount"] == 600000 and r1["count"] == 5, r1
        r2 = next(x for x in rows if x["loan_id"] == S["l2"])
        assert r2["amount"] == 420000, r2
        # later sub-range: installments 3..5, paid 180k already covers 1..2 only -> 360k
        rows = A("GET", f"/payments/bulk-preview?start={D(-2)}&end={D(0)}").json()
        assert next(x for x in rows if x["loan_id"] == S["l2"])["amount"] == 360000
        assert next(x for x in rows if x["loan_id"] == S["l1"])["count"] == 3

    def test_03_preview_bad_range(self):
        assert A("GET", "/payments/bulk-preview?start=xx&end=yy").status_code == 400

    def test_04_bulk_confirm(self):
        r = A("POST", "/payments/bulk", json={"items": [{"loan_id": S["l1"], "amount": 600000},
                                                        {"loan_id": "nonexistent", "amount": 1000}], "date": D(0)})
        assert r.status_code == 200, r.text
        d = r.json()
        assert len(d["payments"]) == 1 and d["payments"][0]["angsuran_ke"] == "1-5" and d["payments"][0]["amount"] == 600000
        assert d["payments"][0]["date"] == D(0)
        assert len(d["errors"]) == 1 and d["errors"][0]["loan_id"] == "nonexistent"
        det = A("GET", f"/loans/{S['l1']}").json()
        assert det["paid_total"] == 600000 and det["sisa"] == 600000

    def test_05_preview_after_confirm(self):
        rows = A("GET", f"/payments/bulk-preview?start={D(-4)}&end={D(0)}").json()
        assert not any(x["loan_id"] == S["l1"] for x in rows)
        assert any(x["loan_id"] == S["l2"] for x in rows)

    def test_06_bulk_partial_loan2_backdated(self):
        r = A("POST", "/payments/bulk", json={"items": [{"loan_id": S["l2"], "amount": 420000}], "date": D(-1)})
        assert r.status_code == 200 and r.json()["payments"][0]["angsuran_ke"] == "2-5", r.json()
        assert r.json()["payments"][0]["date"] == D(-1)
        assert A("POST", "/payments/bulk", json={"items": [{"loan_id": S["l2"], "amount": 1}], "date": D(1)}).json()["errors"]


class TestStorting:
    def test_10_detail(self):
        r = A("GET", f"/reports/storting/detail?start={D(-4)}&end={D(0)}&petugas_id={S['pid']}")
        assert r.status_code == 200, r.text
        d = r.json()
        rows = {x["id"]: x for x in d["loans"]}
        assert rows[S["l1"]]["target"] == 600000 and rows[S["l1"]]["storting"] == 600000 and rows[S["l1"]]["kurang"] == 0
        assert rows[S["l2"]]["target"] == 600000 and rows[S["l2"]]["storting"] == 600000
        assert len(d["payments"]) == 3
        summ = A("GET", f"/reports/storting?start={D(-4)}&end={D(0)}&petugas_id={S['pid']}").json()["rows"][0]
        assert summ["target"] == sum(x["target"] for x in d["loans"]) and summ["storting"] == sum(x["storting"] for x in d["loans"])


class TestSavings:
    def test_20_setup(self):
        r = A("POST", "/nasabah", json={"name": "TEST_Sav5", "petugas_id": S["pid"]})
        assert r.status_code == 200, r.text
        S["sn"] = r.json()["id"]
        r = A("POST", "/savings/deposit", json={"nasabah_id": S["sn"], "amount": 100000, "date": D(-3)})
        assert r.status_code == 200, r.text
        S["dep"] = r.json()["id"]
        r = A("POST", "/savings/withdraw", json={"nasabah_id": S["sn"], "amount": 80000, "date": D(-1)})
        assert r.status_code == 200, r.text
        S["wd"] = r.json()["id"]
        assert sav(S["sn"]) == 20000

    def test_21_edit_negative_rejected(self):
        r = A("PUT", f"/savings/tx/{S['dep']}", json={"amount": 50000})
        assert r.status_code == 400
        assert sav(S["sn"]) == 20000
        tx = {t["id"]: t for t in A("GET", f"/savings/tx?start={D(-10)}&end={D(0)}&nasabah_id={S['sn']}").json()}
        assert tx[S["dep"]]["amount"] == 100000 and tx[S["wd"]]["balance"] == 20000

    def test_22_edit_moving_date_after_withdraw_rejected(self):
        # moving deposit after the withdrawal would make intermediate balance negative
        r = A("PUT", f"/savings/tx/{S['dep']}", json={"amount": 100000, "date": D(0)})
        assert r.status_code == 400
        tx = {t["id"]: t for t in A("GET", f"/savings/tx?start={D(-10)}&end={D(0)}&nasabah_id={S['sn']}").json()}
        assert tx[S["dep"]]["date"] == D(-3)

    def test_23_edit_ok_updates_balance_and_ledger(self):
        r = A("PUT", f"/savings/tx/{S['dep']}", json={"amount": 150000, "date": D(-2), "note": "TEST edit"})
        assert r.status_code == 200, r.text
        assert sav(S["sn"]) == 70000
        tx = {t["id"]: t for t in A("GET", f"/savings/tx?start={D(-10)}&end={D(0)}&nasabah_id={S['sn']}").json()}
        assert tx[S["dep"]]["amount"] == 150000 and tx[S["dep"]]["date"] == D(-2) and tx[S["dep"]]["balance"] == 150000
        assert tx[S["wd"]]["balance"] == 70000
        led = [x for x in A("GET", f"/ledger?start={D(-10)}&end={D(0)}").json()["rows"] if x["ref"] == S["dep"]]
        assert len(led) == 1 and led[0]["amount"] == 150000 and led[0]["date"] == D(-2)

    def test_24_edit_future_rejected(self):
        assert A("PUT", f"/savings/tx/{S['dep']}", json={"amount": 150000, "date": D(2)}).status_code == 400

    def test_25_delete_negative_rejected(self):
        r = A("DELETE", f"/savings/tx/{S['dep']}")
        assert r.status_code == 400
        assert sav(S["sn"]) == 70000
        ids = [t["id"] for t in A("GET", f"/savings/tx?start={D(-10)}&end={D(0)}&nasabah_id={S['sn']}").json()]
        assert S["dep"] in ids

    def test_26_delete_withdraw_ok(self):
        r = A("DELETE", f"/savings/tx/{S['wd']}")
        assert r.status_code == 200
        assert sav(S["sn"]) == 150000
        led = [x for x in A("GET", f"/ledger?start={D(-10)}&end={D(0)}").json()["rows"] if x["ref"] == S["wd"]]
        assert led == []

    def test_27_loan_potongan_protected(self):
        txs = A("GET", f"/savings/tx?start={D(-10)}&end={D(0)}&nasabah_id={S['l1n']}").json()
        pot = next(t for t in txs if t["ref"] == S["l1"])
        assert A("PUT", f"/savings/tx/{pot['id']}", json={"amount": 1}).status_code == 400
        assert A("DELETE", f"/savings/tx/{pot['id']}").status_code == 400
        assert A("DELETE", "/savings/tx/nonexistent").status_code == 404

    def test_28_other_ws_cannot_edit(self):
        assert A("PUT", f"/savings/tx/{S['dep']}", S["tok2"], json={"amount": 1}).status_code == 404


class TestFiles:
    def test_30_upload_png_pdf(self):
        r = A("POST", f"/nasabah/{S['sn']}/files", files={"file": ("ktp.png", png_bytes(), "image/png")}, data={"label": "KTP"})
        assert r.status_code == 200, r.text
        S["f1"] = r.json()["id"]
        assert r.json()["label"] == "KTP" and r.json()["content_type"] == "image/png" and "_id" not in r.json()
        r = A("POST", f"/nasabah/{S['sn']}/files", files={"file": ("kontrak.pdf", PDF, "application/pdf")}, data={"label": "Kontrak"})
        assert r.status_code == 200, r.text
        S["f2"] = r.json()["id"]

    def test_31_invalid_ext(self):
        r = A("POST", f"/nasabah/{S['sn']}/files", files={"file": ("x.txt", b"hello", "text/plain")}, data={"label": "Lainnya"})
        assert r.status_code == 400
        r = A("POST", f"/nasabah/{S['sn']}/files", files={"file": ("noext", b"hello", "text/plain")})
        assert r.status_code == 400

    def test_32_too_large(self):
        r = A("POST", f"/nasabah/{S['sn']}/files", files={"file": ("big.png", b"0" * (10 * 1024 * 1024 + 1), "image/png")})
        assert r.status_code == 400

    def test_33_list_and_download(self):
        lst = A("GET", f"/nasabah/{S['sn']}/files").json()
        assert {f["id"] for f in lst} == {S["f1"], S["f2"]}
        r = A("GET", f"/files/{S['f1']}")
        assert r.status_code == 200 and r.content == png_bytes() and r.headers["content-type"].startswith("image/png")
        r = A("GET", f"/files/{S['f2']}")
        assert r.status_code == 200 and r.content.startswith(b"%PDF") and "pdf" in r.headers["content-type"]

    def test_34_isolation(self):
        assert A("GET", f"/files/{S['f1']}", S["tok2"]).status_code == 404
        assert A("GET", f"/nasabah/{S['sn']}/files", S["tok2"]).status_code == 404
        assert A("DELETE", f"/files/{S['f1']}", S["tok2"]).status_code == 404
        assert requests.get(f"{API}/files/{S['f1']}").status_code in (401, 403)

    def test_35_unknown_nasabah(self):
        r = A("POST", "/nasabah/nonexistent/files", files={"file": ("a.png", png_bytes(), "image/png")})
        assert r.status_code == 404

    def test_36_soft_delete(self):
        assert A("DELETE", f"/files/{S['f2']}").status_code == 200
        lst = A("GET", f"/nasabah/{S['sn']}/files").json()
        assert [f["id"] for f in lst] == [S["f1"]]
        assert A("GET", f"/files/{S['f2']}").status_code == 404
        assert A("DELETE", f"/files/{S['f2']}").status_code == 404
