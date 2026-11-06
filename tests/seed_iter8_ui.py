# Seed/teardown TEST workspace for iteration-8 Buku Cicilan calendar UI tests. Usage: python seed_iter8_ui.py seed | teardown <ws_id>
import sys, json, uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
TODAY = datetime.now(ZoneInfo("Asia/Jakarta")).date()
MONTH = TODAY.strftime("%Y-%m")
PREV = (TODAY.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
A = lambda m, p, tok, **kw: requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)

main = requests.post(f"{API}/auth/login", json={"email": "sarahhafia16@gmail.com", "password": "Asgard@2026"}).json()["token"]
if sys.argv[1] == "teardown":
    print(A("DELETE", f"/workspaces/{sys.argv[2]}", main).status_code)
    sys.exit()
suf = uuid.uuid4().hex[:6]
em, pw = f"test_ui8{suf}@test.com", "Test@1234"
r = A("POST", "/workspaces", main, json={"name": f"TEST_UI8_{suf}", "access_code": f"TU8{suf}", "copy_data": False,
                                          "admin_name": "TEST_RootUI8", "admin_email": em, "admin_password": pw})
assert r.status_code == 200, r.text
ws = r.json()["id"]
tok = requests.post(f"{API}/auth/login", json={"email": em, "password": pw}).json()["token"]
out = {"ws": ws, "email": em, "pw": pw, "code": f"TU8{suf}"}
r = A("POST", "/loans", tok, json={"new_nasabah": {"name": "TEST_OldOct"}, "pokok": 1000000, "tenor": 30, "bunga_pct": 20,
                                   "frequency": "harian", "start_date": f"{PREV}-10"})
assert r.status_code == 200, r.text
out["old"] = r.json()["id"]
assert A("POST", "/payments", tok, json={"loan_id": out["old"], "amount": 40000, "date": f"{PREV}-15"}).status_code == 200
print(json.dumps(out))
