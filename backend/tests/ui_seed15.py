# UI seed for iteration 15: isolated TEST workspace with 2 loans each having a 50rb payment today. `python ui_seed15.py cleanup` deletes it.
import sys
import json
import uuid
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
PW = "Test@1234"
F = "/tmp/ui15.json"


def A(m, p, tok, **kw):
    r = requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)
    assert r.status_code == 200, r.text
    return r.json()


def login(em, pw=PW):
    r = requests.post(f"{API}/auth/login", json={"email": em, "password": pw})
    assert r.status_code == 200, r.text
    return r.json()["token"]


main = login("sarahhafia16@gmail.com", "Asgard@2026")
if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    d = json.load(open(F))
    print(requests.delete(f"{API}/workspaces/{d['ws']}", headers={"Authorization": f"Bearer {main}"}).status_code)
    sys.exit()
suf = uuid.uuid4().hex[:6]
em = f"test_ui15{suf}@test.com"
w = A("POST", "/workspaces", main, json={"name": f"TEST_UI15_{suf}", "access_code": f"TU15{suf}", "copy_data": False,
                                          "admin_name": "TEST_UIRoot15", "admin_email": em, "admin_password": PW})
json.dump({"ws": w["id"]}, open(F, "w"))
root = login(em)
A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False})
e = f"test_uipet15{suf}@test.com"
A("POST", "/users", root, json={"name": "TEST_uipet15", "email": e, "password": PW, "role": "petugas",
                                "wilayah": "TEST_W1", "menus": ["pembayaran", "pinjaman"]})
me = A("GET", "/auth/me", login(e)); pid = me.get("id") or me.get("user", {}).get("id")
A("POST", "/staff-modal", root, json={"petugas_id": pid, "amount": 50000000, "wilayah": "TEST_W1"})
out = {"ws": w["id"], "email": em, "code": f"TU15{suf}", "loans": [], "pays": []}
for n in ("TEST_NasA", "TEST_NasB"):
    ln = A("POST", "/loans", root, json={"new_nasabah": {"name": n, "wilayah": "TEST_W1", "petugas_id": pid},
                                         "pokok": 1000000, "tenor": 10, "bunga_pct": 20, "frequency": "harian", "adm_mode": "nominal", "adm_value": 0})
    p = A("POST", "/payments", root, json={"loan_id": ln["id"], "amount": 50000})
    out["loans"].append(ln["id"]); out["pays"].append(p["id"])
json.dump(out, open(F, "w"))
print(json.dumps(out))
