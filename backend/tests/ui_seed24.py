# UI seed for iteration 24 (reset-user): TEST workspace + 2 petugas with data; petugas B has 'pengaturan' menu
import json
import uuid
import sys
sys.path.insert(0, "/app/backend/tests")
from test_iter24_reset_user import A, ok, login, seed_user, PW, MAIN_EMAIL, MAIN_PW

main = login(MAIN_EMAIL, MAIN_PW)
suf = uuid.uuid4().hex[:6]
em = f"test_r24ui{suf}@test.com"
w = ok(A("POST", "/workspaces", main, json={"name": f"TEST_IT24UI_{suf}", "access_code": f"TU24{suf}", "copy_data": False,
                                             "admin_name": "TEST_Root24ui", "admin_email": em, "admin_password": PW}))
root = login(em)
ok(A("PUT", "/settings", root, json={"holidays": [], "op_enabled": False}))
out = {"ws": w["id"], "root_email": em}
for tag, wil, menus in (("A", "TEST_WA", []), ("B", "TEST_WB", ["pengaturan"])):
    e = f"test_pet24ui{tag}{suf}@test.com"
    ok(A("POST", "/users", root, json={"name": f"TEST_pet24ui{tag}", "email": e, "password": PW, "role": "petugas", "wilayah": wil,
                                       "menus": ["pinjaman", "dasbor", "cashbond_petugas", "pembayaran", "tabungan", "operasional", "storting"] + menus}))
    tok = login(e)
    me = ok(A("GET", "/auth/me", tok))
    pid = me.get("id") or me["user"]["id"]
    seed_user(root, {"id": pid}, wil, f"ui{tag}")
    out[f"pet{tag}_email"], out[f"pet{tag}_id"] = e, pid
json.dump(out, open("/tmp/it24_ui.json", "w"))
print(json.dumps(out))
