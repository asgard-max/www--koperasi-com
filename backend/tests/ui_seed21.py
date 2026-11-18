# UI seed for iteration 21: isolated TEST workspace with root, petugas A, one loan + one payment. Prints JSON.
import sys, json, uuid
sys.path.insert(0, "/app/backend/tests")
from test_iter21_loan_numbers_edit import A, ok, login, new_loan, D, PW, MAIN_EMAIL, MAIN_PW

main = login(MAIN_EMAIL, MAIN_PW)
suf = uuid.uuid4().hex[:6]
em = f"test_r21ui{suf}@test.com"
w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT21UI_{suf}", "access_code": f"TU21{suf}", "copy_data": False,
                                             "admin_name": "TEST_Root21UI", "admin_email": em, "admin_password": PW}))
root = login(em)
ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
pe = f"test_pet21ui{suf}@test.com"
ok(A("POST", "/users", root, json={"name": "TEST_pet21UI", "email": pe, "password": PW, "role": "petugas", "wilayah": "TEST_WA",
                                   "menus": ["pinjaman", "dasbor", "laporan_keuangan"]}))
pt = login(pe)
me = ok(A("GET", "/auth/me", pt))
pet = {"id": me.get("id") or me.get("user", {}).get("id"), "wil": "TEST_WA"}
ln = new_loan(root, "TEST_nasUI21", pet, date=D(10))
ok(A("POST", "/payments", root, json={"loan_id": ln["id"], "amount": 60000, "date": D(8)}))
ln2 = new_loan(root, "TEST_nasUI21_del", pet, pokok=200000, date=D(5))
out = {"ws": w["id"], "root": em, "pet": pe, "loan": ln["id"], "loan2": ln2["id"]}
json.dump(out, open("/tmp/it21_ui.json", "w"))
print(json.dumps(out))
