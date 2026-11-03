# UI seed for iteration 4: two TEST copy workspaces; test_ui4root@x.com is admin in W1 and petugas in W2 (chooser).
# test_ui4only@x.com only in W2. Usage: python ui_seed4.py  |  python ui_seed4.py cleanup
import os, sys, json, requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
T = datetime.now(ZoneInfo("Asia/Jakarta")).date()
D = lambda n: (T + timedelta(days=n)).isoformat()
STATE = "/tmp/ui_seed4.json"
main = requests.post(f"{API}/auth/login", json={"email": "sarahhafia16@gmail.com", "password": "Asgard@2026"}).json()["token"]
H = lambda t: {"Authorization": f"Bearer {t}"}
if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    st = json.load(open(STATE))
    for w in (st["w1"], st["w2"]):
        print(requests.delete(f"{API}/workspaces/{w}", headers=H(main)).status_code)
    sys.exit()
w1 = requests.post(f"{API}/workspaces", headers=H(main), json={"name": "TEST_UI4_A", "access_code": "TUI4A1", "admin_name": "TEST_UIRoot",
                   "admin_email": "test_ui4root@x.com", "admin_password": "Test@1234"}).json()["id"]
w2 = requests.post(f"{API}/workspaces", headers=H(main), json={"name": "TEST_UI4_B", "access_code": "TUI4B1", "admin_name": "TEST_UIOnly",
                   "admin_email": "test_ui4only@x.com", "admin_password": "Test@1234"}).json()["id"]
t1 = requests.post(f"{API}/auth/login", json={"email": "test_ui4root@x.com", "password": "Test@1234"}).json()["token"]
t2 = requests.post(f"{API}/auth/login", json={"email": "test_ui4only@x.com", "password": "Test@1234"}).json()["token"]
requests.post(f"{API}/users", headers=H(t2), json={"name": "TEST_DupPet", "email": "test_ui4root@x.com", "password": "Test@1234",
              "role": "petugas", "menus": ["dasbor", "pembayaran"]})
pet = requests.post(f"{API}/users", headers=H(t1), json={"name": "TEST_UIPet", "email": "test_ui4pet@x.com", "password": "Pet@1234",
                    "role": "petugas", "wilayah": "TEST_WU", "menus": ["dasbor", "pinjaman", "pembayaran", "laporan_keuangan"]}).json()["id"]
requests.post(f"{API}/staff-modal", headers=H(t1), json={"petugas_id": pet, "amount": 10000000, "wilayah": "TEST_WU", "date": D(-20)})
l1 = requests.post(f"{API}/loans", headers=H(t1), json={"new_nasabah": {"name": "TEST_UINasA", "petugas_id": pet}, "pokok": 1000000, "tenor": 10,
                   "bunga_pct": 20, "adm_mode": "persen", "adm_value": 5, "tab_mode": "persen", "tab_value": 2, "start_date": D(-10)}).json()
l2 = requests.post(f"{API}/loans", headers=H(t1), json={"new_nasabah": {"name": "TEST_UINasB", "petugas_id": pet}, "pokok": 500000, "tenor": 5,
                   "frequency": "mingguan"}).json()
print(requests.post(f"{API}/payments", headers=H(t1), json={"loan_id": l1["id"], "amount": 120000, "date": D(-3)}).json()["angsuran_ke"])
json.dump({"w1": w1, "w2": w2, "pet": pet, "l1": l1["id"], "l2": l2["id"]}, open(STATE, "w"))
print(json.dumps({"w1": w1, "w2": w2, "l1": l1["id"], "l2": l2["id"]}))
