# Helper (not pytest): create TEST copy workspace TESTUI3W (root test_rootui3@x.com/Test@1234, petugas test_petm@x.com/Pet@1234
# with 2 wilayah modal entries TEST_W1/TEST_W2, loan+payment in W1, confirmed cashbond period). Usage: python ui_seed3.py [cleanup]
import os, sys, requests
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
L = lambda e, p, c="": requests.post(f"{API}/auth/login", json={"email": e, "password": p, "access_code": c}).json()["token"]
H = lambda t: {"Authorization": f"Bearer {t}"}
main = L("sarahhafia16@gmail.com", "Asgard@2026")
ws = [w for w in requests.get(f"{API}/workspaces", headers=H(main)).json() if w["access_code"] == "TESTUI3W"]
if len(sys.argv) > 1:
    for w in ws:
        print("delete", requests.delete(f"{API}/workspaces/{w['id']}", headers=H(main)).status_code)
    sys.exit()
assert not ws
requests.post(f"{API}/workspaces", headers=H(main), json={"name": "TEST_UI3W", "access_code": "TESTUI3W", "admin_name": "TEST_RootUI3",
              "admin_email": "test_rootui3@x.com", "admin_password": "Test@1234"})
t = L("test_rootui3@x.com", "Test@1234", "TESTUI3W")
M = ["dasbor", "pinjaman", "pembayaran", "laporan_keuangan", "laporan_petugas", "nasabah"]
p = requests.post(f"{API}/users", headers=H(t), json={"name": "TEST_PetM", "email": "test_petm@x.com", "password": "Pet@1234",
                  "role": "petugas", "menus": M}).json()
q = requests.post(f"{API}/users", headers=H(t), json={"name": "TEST_PetN", "email": "test_petn@x.com", "password": "Pet@1234",
                  "role": "petugas", "wilayah": "TEST_W3", "menus": M}).json()
for w, a in (("TEST_W1", 5000000), ("TEST_W2", 3000000)):
    requests.post(f"{API}/staff-modal", headers=H(t), json={"petugas_id": p["id"], "amount": a, "wilayah": w})
requests.post(f"{API}/staff-modal", headers=H(t), json={"petugas_id": q["id"], "amount": 2000000, "wilayah": "TEST_W3"})
ln = requests.post(f"{API}/loans", headers=H(t), json={"new_nasabah": {"name": "TEST_NasW1", "petugas_id": p["id"], "wilayah": "TEST_W1"},
                   "pokok": 1000000, "tenor": 10, "bunga_pct": 20, "adm_mode": "persen", "adm_value": 5}).json()
requests.post(f"{API}/loans", headers=H(t), json={"new_nasabah": {"name": "TEST_NasW2", "petugas_id": p["id"], "wilayah": "TEST_W2"},
              "pokok": 400000, "tenor": 4})
print("pay", requests.post(f"{API}/payments", headers=H(t), json={"loan_id": ln["id"], "amount": 120000, "denda": 5000}).status_code)
per = requests.post(f"{API}/cashbond/setoran", headers=H(t), json={"petugas_id": q["id"], "amount": 3000000}).json()["period_id"]
print("confirm", requests.post(f"{API}/cashbond/periods/{per}/confirm", headers=H(t)).status_code)
