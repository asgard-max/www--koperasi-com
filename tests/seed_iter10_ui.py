# Iteration 10 UI seed for Storting book: python seed_iter10_ui.py seed | teardown <ws_id>
import sys
import uuid
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
PW = "Test@1234"


def A(m, p, tok, **kw):
    r = requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)
    assert r.status_code == 200, (p, r.text)
    return r.json()


main = requests.post(f"{API}/auth/login", json={"email": "sarahhafia16@gmail.com", "password": "Asgard@2026"}).json()["token"]
if sys.argv[1] == "teardown":
    print(A("DELETE", f"/workspaces/{sys.argv[2]}", main))
    sys.exit()
suf = uuid.uuid4().hex[:6]
em = f"test_ui10{suf}@test.com"
w = A("POST", "/workspaces", main, json={"name": f"TEST_UI10_{suf}", "access_code": f"TU10{suf}", "copy_data": False,
                                          "admin_name": "TEST_RootUI10", "admin_email": em, "admin_password": PW})
root = requests.post(f"{API}/auth/login", json={"email": em, "password": PW}).json()["token"]
P = A("POST", "/users", root, json={"name": "TEST_Petugas10", "email": f"test_pu10{suf}@test.com", "password": PW,
                                    "role": "petugas", "wilayah": "TEST_W1", "menus": ["storting"]})
A("POST", "/staff-modal", root, json={"petugas_id": P["id"], "amount": 5000000, "wilayah": "TEST_W1"})
nn = lambda n: {"name": n, "wilayah": "TEST_W1", "petugas_id": P["id"]}
a = A("POST", "/loans", root, json={"new_nasabah": nn("TEST_A"), "pokok": 1000000, "tenor": 20, "bunga_pct": 20,
                                    "frequency": "harian", "adm_mode": "persen", "adm_value": 5})
A("POST", "/payments", root, json={"loan_id": a["id"], "amount": 60000})
A("POST", "/cashbond/setoran", root, json={"petugas_id": P["id"], "amount": 250000})
print("WS", w["id"], "EMAIL", em, "PET", P["id"])
