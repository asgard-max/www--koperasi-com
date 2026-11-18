# UI seed for iteration 22: TEST workspace + petugas with an open cashbond period (2 setoran) and a confirmed period
import json
import uuid
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
PW = "Test@1234"
NOW = datetime.now(ZoneInfo("Asia/Jakarta")).date()
D = lambda n: (NOW - timedelta(days=n)).isoformat()


def A(m, p, tok, **kw):
    r = requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)
    assert r.status_code == 200, r.text
    return r.json()


def login(e, pw=PW):
    return requests.post(f"{API}/auth/login", json={"email": e, "password": pw}).json()["token"]


main = login("sarahhafia16@gmail.com", "Asgard@2026")
suf = uuid.uuid4().hex[:6]
em = f"test_r22ui{suf}@test.com"
w = A("POST", "/workspaces", main, json={"name": f"TEST_IT22UI_{suf}", "access_code": f"TU22{suf}", "copy_data": False,
                                          "admin_name": "TEST_Root22ui", "admin_email": em, "admin_password": PW})
root = login(em)
A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False})
pe = f"test_pet22ui{suf}@test.com"
A("POST", "/users", root, json={"name": "TEST_pet22ui", "email": pe, "password": PW, "role": "petugas", "wilayah": "TEST_WU",
                                "menus": ["pinjaman", "dasbor", "cashbond_petugas"]})
pt = login(pe)
pid = A("GET", "/auth/me", pt)
pid = pid.get("id") or pid["user"]["id"]
c = A("POST", "/cashbond/setoran", root, json={"amount": 300000, "petugas_id": pid, "date": D(6)})
A("POST", f"/cashbond/periods/{c['period_id']}/confirm", root)
o = A("POST", "/cashbond/setoran", root, json={"amount": 1000000, "petugas_id": pid, "date": D(4), "note": "TEST_a"})
A("POST", "/cashbond/setoran", root, json={"amount": 500000, "petugas_id": pid, "date": D(2), "note": "TEST_b"})
out = {"ws": w["id"], "access_code": f"TU22{suf}", "root_email": em, "pet_email": pe, "pet_id": pid,
       "open_pid": o["period_id"], "confirmed_pid": c["period_id"]}
json.dump(out, open("/tmp/it22_ui.json", "w"))
print(json.dumps(out))
