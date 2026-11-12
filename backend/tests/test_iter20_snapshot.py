import sys
sys.path.insert(0, "/app/backend/tests")
from test_iter15_payment_edit_delete import A, ok, pay, loan, ctx  # noqa: F401


def test_snapshot_recalc(ctx):  # noqa: F811
    lid = ctx["mk"]()["id"]
    p1 = pay(ctx, lid, 50000)
    p2 = pay(ctx, lid, 50000)
    ok(A("PUT", f"/payments/{p1['id']}", ctx["root"], json={"amount": 100000}))
    ln = loan(ctx, lid)
    pays = {p["id"]: p for p in ln.get("payments", [])}
    assert pays[p1["id"]]["paid_total"] == 100000
    assert pays[p2["id"]]["paid_total"] == 150000
    assert pays[p2["id"]]["sisa_after"] == ln["sisa"]
