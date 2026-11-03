# Helper (not pytest): create TEST copy workspace TESTUI03 with petugas A/B + loans for iteration-2 UI tests.
# Usage: python ui_seed2.py [cleanup]
import os, sys, requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
d = lambda n: (datetime.now(ZoneInfo("Asia/Jakarta")).date() + timedelta(days=n)).isoformat()
L = lambda e, p, c="": requests.post(f"{API}/auth/login", json={"email": e, "password": p, "access_code": c}).json()["token"]
H = lambda t: {"Authorization": f"Bearer {t}"}
main = L("sarahhafia16@gmail.com", "Asgard@2026")
ws = [w for w in requests.get(f"{API}/workspaces", headers=H(main)).json() if w["access_code"] == "TESTUI03"]
if len(sys.argv) > 1:
    for w in ws:
        print("delete", requests.delete(f"{API}/workspaces/{w['id']}", headers=H(main)).status_code)
    sys.exit()
assert not ws
r = requests.post(f"{API}/workspaces", headers=H(main), json={"name": "TEST_UI3", "access_code": "TESTUI03", "admin_name": "TEST_RootUI",
                  "admin_email": "test_rootui@x.com", "admin_password": "Test@1234"})
print("ws", r.status_code)
t = L("test_rootui@x.com", "Test@1234", "TESTUI03")
M = ["dasbor", "pinjaman", "pembayaran", "laporan_keuangan", "adm", "owner", "tabungan", "laporan_petugas", "storting", "modal_staff"]
ids = {}
for k, w, amt in (("a", "TEST_W1", 5000000), ("b", "TEST_W2", 7000000)):
    u = requests.post(f"{API}/users", headers=H(t), json={"name": f"TEST_Pet{k.upper()}", "email": f"test_pet{k}@x.com",
                      "password": "Pet@1234", "role": "petugas", "wilayah": w, "menus": M}).json()
    ids[k] = u["id"]
    requests.post(f"{API}/staff-modal", headers=H(t), json={"petugas_id": u["id"], "amount": amt, "wilayah": w})
for name, k, pokok, start in (("TEST_NasA", "a", 1000000, d(-3)), ("TEST_NasB", "b", 2000000, d(-3)), ("TEST_NasA2", "a", 500000, None)):
    r = requests.post(f"{API}/loans", headers=H(t), json={"new_nasabah": {"name": name, "petugas_id": ids[k]}, "pokok": pokok,
                      "tenor": 10, "bunga_pct": 20, "adm_mode": "persen", "adm_value": 5, "start_date": start})
    print(name, r.status_code)
