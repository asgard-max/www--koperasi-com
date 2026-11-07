# Iteration 11 UI seed: TEST workspace with root, petugas, admin users + one loan/payment. Usage: seed | teardown <ws>
import sys, uuid, json, requests
BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
PW = "Test@1234"


def A(m, p, tok, **kw):
    r = requests.request(m, f"{API}{p}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)
    assert r.status_code == 200, r.text
    return r.json()


def login(e, p=PW):
    return requests.post(f"{API}/auth/login", json={"email": e, "password": p}).json()["token"]


main = login("sarahhafia16@gmail.com", "Asgard@2026")
if sys.argv[1] == "seed":
    s = uuid.uuid4().hex[:6]
    em = f"test_ui11r{s}@test.com"
    w = A("POST", "/workspaces", main, json={"name": f"TEST_UI11_{s}", "access_code": f"TU11{s}", "copy_data": False,
                                             "admin_name": "TEST_RootUI11", "admin_email": em, "admin_password": PW})
    root = login(em)
    A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False})
    menus = ["dasbor", "pembayaran", "tabungan", "pinjaman", "laporan_keuangan"]
    out = {"ws": w["id"], "root": em}
    for role in ("petugas", "admin"):
        e = f"test_ui11{role[0]}{s}@test.com"
        A("POST", "/users", root, json={"name": f"TEST_{role}UI", "email": e, "password": PW, "role": role, "wilayah": "TEST_W", "menus": menus})
        out[role] = e
    ln = A("POST", "/loans", root, json={"new_nasabah": {"name": "TEST_NUI", "wilayah": "TEST_W"}, "pokok": 1000000, "tenor": 10,
                                         "bunga_pct": 20, "frequency": "harian", "adm_mode": "nominal", "adm_value": 10000})
    A("POST", "/payments", root, json={"loan_id": ln["id"], "amount": 120000, "denda": 5000})
    print(json.dumps(out))
else:
    print(A("DELETE", f"/workspaces/{sys.argv[2]}", main))
