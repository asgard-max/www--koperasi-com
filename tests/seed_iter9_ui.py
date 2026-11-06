# Seed/teardown TEST workspace for iteration-9 Buku Cicilan range UI tests. Usage: python seed_iter9_ui.py seed | teardown <ws_id>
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
em, pw = f"test_ui9{suf}@test.com", "Test@1234"
r = A("POST", "/workspaces", main, json={"name": f"TEST_UI9_{suf}", "access_code": f"TU9{suf}", "copy_data": False,
                                          "admin_name": "TEST_RootUI9", "admin_email": em, "admin_password": pw})
assert r.status_code == 200, r.text
ws = r.json()["id"]
tok = requests.post(f"{API}/auth/login", json={"email": em, "password": pw}).json()["token"]
out = {"ws": ws, "email": em, "pw": pw, "code": f"TU9{suf}"}
r = A("POST", "/loans", tok, json={"new_nasabah": {"name": "TEST_Merah"}, "pokok": 500000, "tenor": 30, "bunga_pct": 20,
                                   "frequency": "harian", "start_date": f"{PREV}-10", "color": "merah"})
assert r.status_code == 200, r.text
out["a"] = r.json()["id"]
for amt, d in ((20000, f"{PREV}-15"), (30000, f"{PREV}-20"), (9000, f"{PREV}-31"), (25000, f"{MONTH}-02")):
    rr = A("POST", "/payments", tok, json={"loan_id": out["a"], "amount": amt, "date": d})
    print(d, rr.status_code)
r = A("POST", "/loans", tok, json={"new_nasabah": {"name": "TEST_Kuning"}, "pokok": 200000, "tenor": 20, "bunga_pct": 0,
                                   "frequency": "harian", "start_date": f"{PREV}-25", "color": "kuning"})
out["b"] = r.json()["id"]
A("POST", "/payments", tok, json={"loan_id": out["b"], "amount": 10000, "date": f"{PREV}-26"})
A("POST", "/payments", tok, json={"loan_id": out["b"], "amount": 10000, "date": f"{MONTH}-03"})
print(json.dumps(out))
