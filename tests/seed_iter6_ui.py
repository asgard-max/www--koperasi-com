# Seed/teardown a TEST workspace for iteration-6 UI tests. Usage: python seed_iter6_ui.py seed | teardown <ws_id>
import os, sys, json, uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
TODAY = datetime.now(ZoneInfo("Asia/Jakarta")).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()


def A(m, p, tok, **kw):
    r = requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)
    return r


main = requests.post(f"{API}/auth/login", json={"email": "sarahhafia16@gmail.com", "password": "Asgard@2026"}).json()["token"]
if sys.argv[1] == "teardown":
    print(A("DELETE", f"/workspaces/{sys.argv[2]}", main).status_code)
    sys.exit()
suf = uuid.uuid4().hex[:6]
em, pw = f"test_ui6{suf}@test.com", "Test@1234"
r = A("POST", "/workspaces", main, json={"name": f"TEST_UI6_{suf}", "access_code": f"TU6{suf}", "copy_data": False,
                                          "admin_name": "TEST_RootUI6", "admin_email": em, "admin_password": pw})
assert r.status_code == 200, r.text
ws = r.json()["id"]
tok = requests.post(f"{API}/auth/login", json={"email": em, "password": pw}).json()["token"]
r = A("POST", "/users", tok, json={"name": "TEST_PetUI6", "email": f"test_pu6{suf}@test.com", "password": pw, "role": "petugas",
                                   "wilayah": "TEST_WUI", "menus": ["dasbor", "nasabah", "pinjaman", "pembayaran", "tabungan", "storting"]})
assert r.status_code == 200, r.text
pid = r.json()["id"]
r = A("POST", "/staff-modal", tok, json={"petugas_id": pid, "amount": 9000000, "wilayah": "TEST_WUI", "date": D(-20)})
assert r.status_code == 200, r.text
loans = []
for name in ("TEST_BulkA", "TEST_BulkB"):
    r = A("POST", "/loans", tok, json={"new_nasabah": {"name": name, "petugas_id": pid, "wilayah": "TEST_WUI"},
                                       "pokok": 1000000, "tenor": 10, "bunga_pct": 20, "tab_mode": "persen", "tab_value": 2,
                                       "frequency": "harian", "start_date": D(-5)})
    assert r.status_code == 200, r.text
    loans.append(r.json()["id"])
r = A("POST", "/nasabah", tok, json={"name": "TEST_SavUI", "petugas_id": pid})
sn = r.json()["id"]
r = A("POST", "/savings/deposit", tok, json={"nasabah_id": sn, "amount": 100000, "date": D(-3)})
assert r.status_code == 200, r.text
print(json.dumps({"ws": ws, "email": em, "pw": pw, "pid": pid, "loans": loans, "sn": sn, "dep": r.json()["id"]}))
