# UI seed for iteration 25 (cancel LUNAS payment): TEST workspace, petugas A, loans: lunas via angsuran, lunas via payoff, partial
import json
import uuid
import sys
sys.path.insert(0, "/app/backend/tests")
from test_iter25_cancel_lunas import A, ok, login, PW, MAIN_EMAIL, MAIN_PW, TD

main = login(MAIN_EMAIL, MAIN_PW)
suf = uuid.uuid4().hex[:6]
em = f"test_r25ui{suf}@test.com"
w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT25UI_{suf}", "access_code": f"TU25{suf}", "copy_data": False,
                                             "admin_name": "TEST_Root25ui", "admin_email": em, "admin_password": PW}))
root = login(em)
ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
pe = f"test_pet25ui{suf}@test.com"
ok(A("POST", "/users", root, json={"name": "TEST_pet25ui", "email": pe, "password": PW, "role": "petugas", "wilayah": "TEST_WA",
                                   "menus": ["pembayaran", "pinjaman", "buku_cicilan", "dasbor", "cashbond_petugas"]}))
ptok = login(pe)
me = ok(A("GET", "/auth/me", ptok))
pid = me.get("id") or me["user"]["id"]
ok(A("POST", "/cashbond/setoran", root, json={"amount": 50000000, "petugas_id": pid, "date": TD, "note": "TEST_cb25"}))
out = {"ws": w["id"], "root_email": em, "pet_email": pe, "loans": {}}
for name in ("TEST_UILunas", "TEST_UIPayoff", "TEST_UIPartial", "TEST_UIPetLunas"):
    ln = ok(A("POST", "/loans", root, json={"new_nasabah": {"name": name, "wilayah": "TEST_WA", "petugas_id": pid},
                                            "pokok": 1000000, "tenor": 10, "bunga_pct": 20, "frequency": "harian", "adm_mode": "nominal",
                                            "adm_value": 0, "source": "cashbond", "cashbond_petugas_id": pid}))
    out["loans"][name] = ln["id"]
    if name == "TEST_UILunas":
        ok(A("POST", "/payments", root, json={"loan_id": ln["id"], "amount": 120000}))
        ok(A("POST", "/payments", root, json={"loan_id": ln["id"], "amount": ln["total_utang"] - 120000}))
    elif name == "TEST_UIPayoff":
        ok(A("POST", f"/loans/{ln['id']}/payoff", root, json={"denda": 0}))
    elif name == "TEST_UIPartial":
        ok(A("POST", "/payments", root, json={"loan_id": ln["id"], "amount": 120000}))
    else:
        ok(A("POST", "/payments", ptok, json={"loan_id": ln["id"], "amount": ln["total_utang"]}))
json.dump(out, open("/tmp/it25_ui.json", "w"))
print(json.dumps(out))
