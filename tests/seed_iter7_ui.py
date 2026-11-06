# Seed/teardown TEST workspace for iteration-7 Buku Cicilan UI tests. Usage: python seed_iter7_ui.py seed | teardown <ws_id>
import sys, json, uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
TODAY = datetime.now(ZoneInfo("Asia/Jakarta")).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()
A = lambda m, p, tok, **kw: requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)

main = requests.post(f"{API}/auth/login", json={"email": "sarahhafia16@gmail.com", "password": "Asgard@2026"}).json()["token"]
if sys.argv[1] == "teardown":
    print(A("DELETE", f"/workspaces/{sys.argv[2]}", main).status_code)
    sys.exit()
suf = uuid.uuid4().hex[:6]
em, pw = f"test_ui7{suf}@test.com", "Test@1234"
r = A("POST", "/workspaces", main, json={"name": f"TEST_UI7_{suf}", "access_code": f"TU7{suf}", "copy_data": False,
                                          "admin_name": "TEST_RootUI7", "admin_email": em, "admin_password": pw})
assert r.status_code == 200, r.text
ws = r.json()["id"]
tok = requests.post(f"{API}/auth/login", json={"email": em, "password": pw}).json()["token"]
out = {"ws": ws, "email": em, "pw": pw}
for tag, wil in (("A", "TEST_WA"), ("B", "TEST_WB")):
    pe = f"test_p7{tag.lower()}{suf}@test.com"
    r = A("POST", "/users", tok, json={"name": f"TEST_Pet7{tag}", "email": pe, "password": pw, "role": "petugas", "wilayah": wil,
                                       "menus": ["dasbor", "nasabah", "pinjaman", "pembayaran"]})
    assert r.status_code == 200, r.text
    out[f"p{tag}"] = r.json()["id"]
    out[f"e{tag}"] = pe
r = A("POST", "/loans", tok, json={"new_nasabah": {"name": "TEST_OldB", "petugas_id": out["pB"], "wilayah": "TEST_WB"},
                                   "pokok": 2000000, "tenor": 30, "bunga_pct": 20, "frequency": "harian", "start_date": D(-10)})
assert r.status_code == 200, r.text
out["oldB"] = r.json()["id"]
print(json.dumps(out))
