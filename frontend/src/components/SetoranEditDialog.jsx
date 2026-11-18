import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "./ui/dialog";
import { Field, MoneyInput } from "./common";
import { api, errMsg, rp, todayStr } from "../lib/api";

export const SetoranEditDialog = ({ row, mode, onClose, onDone }) => {
  const [f, setF] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    setF(row ? { amount: row.amount, date: row.date, note: row.note || "" } : null);
  }, [row]);
  const run = async () => {
    setBusy(true);
    try {
      const r = mode === "delete" ? await api.delete(`/cashbond/setoran/${row.id}`) : await api.put(`/cashbond/setoran/${row.id}`, { ...f, amount: Number(f.amount) });
      toast.success(mode === "delete" ? "Setoran cashbond dihapus" : "Setoran cashbond diperbarui");
      onDone(r.data);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open={!!row} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-sm" data-testid="setoran-edit-dialog">
        <DialogHeader><DialogTitle>{mode === "delete" ? "Hapus setoran cashbond?" : "Edit Setoran Cashbond"}</DialogTitle></DialogHeader>
        {row && f && (mode === "delete" ? (
          <p className="text-sm text-slate-600">Setoran {rp(row.amount)} tanggal {row.date} akan dihapus dan saldo periode ini berkurang sebesar nominal tersebut (saldo boleh menjadi minus jika dana sudah terpakai).</p>
        ) : (
          <div className="space-y-3">
            <Field label="Tanggal"><Input type="date" max={todayStr()} value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} data-testid="setoran-edit-date" /></Field>
            <Field label="Jumlah"><MoneyInput value={f.amount} onChange={(v) => setF({ ...f, amount: v })} testid="setoran-edit-amount" /></Field>
            <Field label="Catatan"><Input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} data-testid="setoran-edit-note" /></Field>
          </div>
        ))}
        <DialogFooter>
          <Button variant="outline" onClick={onClose} data-testid="setoran-edit-cancel-btn">Batal</Button>
          <Button className={mode === "delete" ? "bg-red-600 hover:bg-red-700" : "bg-emerald-700 hover:bg-emerald-800"} disabled={busy} onClick={run} data-testid="setoran-edit-submit-btn">{mode === "delete" ? "Ya, Hapus" : "Simpan"}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
