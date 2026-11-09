# UI seed for iteration 13: isolated TEST workspace + harian loan + holiday (run: python ui_seed13.py [cleanup])
import sys
import json
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
API = f"{BASE}/api"
TD = datetime.now(ZoneInfo("Asia/Jakarta")).date()
PW = "Test@1234"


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
    c = json.load(open("/tmp/it13_ui.json"))
    A("PUT", "/settings", login(c["email"]), json={"holidays": []})
    print(requests.delete(f"{API}/workspaces/{c['ws']}", headers={"Authorization": f"Bearer {main}"}).status_code)
    sys.exit()
suf = uuid.uuid4().hex[:6]
em = f"test_ui13{suf}@test.com"
w = A("POST", "/workspaces", main, json={"name": f"TEST_UI13_{suf}", "access_code": f"TU13{suf}", "copy_data": False,
                                          "admin_name": "TEST_RootUI13", "admin_email": em, "admin_password": PW})
root = login(em)
A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False})
pe = f"test_pui13{suf}@test.com"
A("POST", "/users", root, json={"name": "TEST_petUI13", "email": pe, "password": PW, "role": "petugas", "wilayah": "TEST_W1",
                                "menus": ["pembayaran", "pinjaman", "storting", "buku_cicilan"]})
me = A("GET", "/auth/me", login(pe))
pid = me.get("id") or me.get("user", {}).get("id")
A("POST", "/staff-modal", root, json={"petugas_id": pid, "amount": 50000000, "wilayah": "TEST_W1"})
start = TD - timedelta(days=6)
ln = A("POST", "/loans", root, json={"new_nasabah": {"name": "TEST_N13_UI", "wilayah": "TEST_W1", "petugas_id": pid},
                                     "pokok": 1000000, "tenor": 10, "bunga_pct": 20, "frequency": "harian",
                                     "adm_mode": "nominal", "adm_value": 0, "start_date": start.isoformat()})
hol = (TD - timedelta(days=3)).isoformat()
A("PUT", "/settings", root, json={"holidays": [hol]})
json.dump({"ws": w["id"], "email": em, "code": f"TU13{suf}", "loan": ln["id"], "hol": hol, "pid": pid}, open("/tmp/it13_ui.json", "w"))
print(json.dumps({"ws": w["id"], "email": em, "code": f"TU13{suf}", "loan": ln["id"], "hol": hol, "pid": pid}))
