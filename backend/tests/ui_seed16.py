# UI seed for iteration 16 (Operasional): isolated TEST workspace with 2 petugas + modal. `python ui_seed16.py cleanup` deletes it.
import sys
import json
import uuid
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
PW = "Test@1234"
F = "/tmp/ui16.json"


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
em = f"test_ui16{suf}@test.com"
w = A("POST", "/workspaces", main, json={"name": f"TEST_UI16_{suf}", "access_code": f"TU16{suf}", "copy_data": False,
                                          "admin_name": "TEST_UIRoot16", "admin_email": em, "admin_password": PW})
json.dump({"ws": w["id"]}, open(F, "w"))
root = login(em)
A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False})
out = {"ws": w["id"], "email": em, "code": f"TU16{suf}", "pets": []}
for tag, wil in (("A", "TEST_W1"), ("B", "TEST_W2")):
    e = f"test_uipet16{tag}{suf}@test.com"
    A("POST", "/users", root, json={"name": f"TEST_uipet16{tag}", "email": e, "password": PW, "role": "petugas",
                                    "wilayah": wil, "menus": ["operasional", "dasbor"]})
    me = A("GET", "/auth/me", login(e)); pid = me.get("id") or me.get("user", {}).get("id")
    A("POST", "/staff-modal", root, json={"petugas_id": pid, "amount": 5000000, "wilayah": wil})
    out["pets"].append({"id": pid, "email": e, "wil": wil})
json.dump(out, open(F, "w"))
print(json.dumps(out))
