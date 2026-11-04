# Iteration 6: top-up adm/tab from new pokok, storting kinerja capped at 100%. Uses an isolated TEST workspace.
import os
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
import requests

BASE = os.environ.get("REACT_APP_BACKEND_URL") or open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
API = BASE.rstrip("/") + "/api"
TODAY = datetime.now(ZoneInfo("Asia/Jakarta")).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()


def call(m, p, tok, **kw):
    return requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)


@pytest.fixture(scope="module")
def ws():
    main = requests.post(f"{API}/auth/login", json={"email": "sarahhafia16@gmail.com", "password": "Asgard@2026"}).json()["token"]
    suf = uuid.uuid4().hex[:6]
    em, pw = f"test_it6{suf}@test.com", "Test@1234"
    r = call("POST", "/workspaces", main, json={"name": f"TEST_IT6_{suf}", "access_code": f"TI6{suf}", "copy_data": False,
                                                "admin_name": "TEST_RootIT6", "admin_email": em, "admin_password": pw})
    assert r.status_code == 200, r.text
    wid = r.json()["id"]
    tok = requests.post(f"{API}/auth/login", json={"email": em, "password": pw}).json()["token"]
    r = call("POST", "/users", tok, json={"name": "TEST_PetIT6", "email": f"test_pi6{suf}@test.com", "password": pw,
                                         "role": "petugas", "wilayah": "TEST_W6", "menus": ["pinjaman", "pembayaran", "storting"]})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    r = call("POST", "/staff-modal", tok, json={"petugas_id": pid, "amount": 50000000, "wilayah": "TEST_W6", "date": D(-30)})
    assert r.status_code == 200, r.text
    yield {"tok": tok, "pid": pid}
    print("teardown ws", call("DELETE", f"/workspaces/{wid}", main).status_code)


def mk_loan(ws, name, pokok=1000000, start=-5, tenor=10, **kw):
    body = {"new_nasabah": {"name": name, "petugas_id": ws["pid"], "wilayah": "TEST_W6"}, "pokok": pokok, "tenor": tenor,
            "bunga_pct": 20, "frequency": "harian", "start_date": D(start), **kw}
    r = call("POST", "/loans", ws["tok"], json=body)
    assert r.status_code == 200, r.text
    return r.json()


# Top up persen mode: adm/tab from new pokok
def test_topup_persen_from_new_pokok(ws):
    ln = mk_loan(ws, "TEST_TopP")
    sisa = ln["sisa"]
    P = 3000000
    r = call("POST", f"/loans/{ln['id']}/topup", ws["tok"], json={"pokok": P, "tenor": 10, "bunga_pct": 20, "frequency": "harian",
                                                                 "adm_mode": "persen", "adm_value": 5, "tab_mode": "persen", "tab_value": 2, "start_date": D(0)})
    assert r.status_code == 200, r.text
    t = r.json()
    assert t["adm"] == round(P * 5 / 100) == 150000
    assert t["tabungan"] == round(P * 2 / 100) == 60000
    assert t["sisa_lama"] == sisa
    assert t["cair"] == (P - sisa) - 150000 - 60000
    g = call("GET", f"/loans/{t['id']}", ws["tok"]).json()
    g = g.get("loan", g)
    assert g["adm"] == 150000 and g["cair"] == t["cair"]
    old = call("GET", f"/loans/{ln['id']}", ws["tok"]).json()
    old = old.get("loan", old)
    assert old["status"] == "lunas"


# Top up nominal mode unchanged
def test_topup_nominal(ws):
    ln = mk_loan(ws, "TEST_TopN")
    sisa = ln["sisa"]
    P = 2500000
    r = call("POST", f"/loans/{ln['id']}/topup", ws["tok"], json={"pokok": P, "tenor": 10, "bunga_pct": 20, "frequency": "harian",
                                                                 "adm_mode": "nominal", "adm_value": 40000, "tab_mode": "nominal", "tab_value": 15000, "start_date": D(0)})
    assert r.status_code == 200, r.text
    t = r.json()
    assert t["adm"] == 40000 and t["tabungan"] == 15000
    assert t["cair"] == (P - sisa) - 55000


# Top up where adm/tab exceed base -> 400
def test_topup_adm_exceeds_base(ws):
    ln = mk_loan(ws, "TEST_TopX", pokok=1000000)
    P = ln["sisa"] + 10000
    r = call("POST", f"/loans/{ln['id']}/topup", ws["tok"], json={"pokok": P, "tenor": 10, "bunga_pct": 20, "frequency": "harian",
                                                                 "adm_mode": "persen", "adm_value": 5, "start_date": D(0)})
    assert r.status_code == 400, r.text


# Storting kinerja capped at 100
def test_storting_kinerja_capped(ws):
    ln = mk_loan(ws, "TEST_Stort", pokok=1000000, start=-3)
    for _ in range(3):
        r = call("POST", "/payments", ws["tok"], json={"loan_id": ln["id"], "amount": ln["angsuran"] * 2, "date": D(0)})
        assert r.status_code == 200, r.text
    r = call("GET", f"/reports/storting?start={D(-1)}&end={D(0)}", ws["tok"])
    assert r.status_code == 200, r.text
    rows = r.json()["rows"]
    pet = [x for x in rows if x["petugas_id"] == ws["pid"]][0]
    print(pet)
    assert pet["storting"] > pet["target"] > 0
    assert pet["kinerja"] == 100.0
    assert all(x["kinerja"] <= 100 for x in rows)
