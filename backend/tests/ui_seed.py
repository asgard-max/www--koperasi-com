# Helper: seed extra loans in TEST_UI_WS copy workspace for UI tests (not a pytest file)
import os, requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
d = lambda n: (datetime.now(ZoneInfo("Asia/Jakarta")).date() + timedelta(days=n)).isoformat()
t = requests.post(f"{API}/auth/login", json={"email": "test_ui@x.com", "password": "Test@1234", "access_code": "TESTUI02"}).json()["token"]
H = {"Authorization": f"Bearer {t}"}
users = requests.get(f"{API}/users/lite", headers=H).json()
pid = next(u["id"] for u in users if u["name"] == "TEST_PetugasUI")
for name, p in [("TEST_NasUI3", pid), ("TEST_AdminNas", None)]:
    r = requests.post(f"{API}/loans", headers=H, json={"new_nasabah": {"name": name, "petugas_id": p}, "pokok": 600000,
                      "bunga_pct": 0, "tenor": 6, "frequency": "harian", "start_date": d(-3)})
    print(name, r.status_code)
