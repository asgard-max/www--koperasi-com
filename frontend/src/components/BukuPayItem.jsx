import React, { useState } from "react";
import { toast } from "sonner";
import { Pencil, Trash2, Check, X } from "lucide-react";
import { Button } from "./ui/button";
import { MoneyInput } from "./common";
import { api, errMsg, rp } from "../lib/api";

export default function BukuPayItem({ p, k, tenor, locked, onReceipt, onChanged }) {
  const [edit, setEdit] = useState(false);
  const [amt, setAmt] = useState(p.amount);
  const [confirmDel, setConfirmDel] = useState(false);
  const [busy, setBusy] = useState(false);
  const run = async (fn, msg) => {
    setBusy(true);
    try {
      await fn();
      toast.success(msg);
      onChanged();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  const save = () => run(() => api.put(`/payments/${p.id}`, { amount: amt }), `Nominal diubah menjadi ${rp(amt)}`);
  const del = () => run(() => api.delete(`/payments/${p.id}`), "Transaksi dihapus");

  return (
    <div className="text-sm space-y-1 border-b border-slate-100 pb-3" data-testid={`buku-pay-item-${k}`}>
      {[["Jam", p.time], ["No Kwitansi", p.receipt_no], ["Angsuran ke", `${p.angsuran_ke} dari ${tenor}`], ["Petugas", p.petugas_name]].map(([a, v]) => (
        <div key={a} className="flex justify-between"><span className="text-slate-500">{a}</span><b>{v}</b></div>
      ))}
      <div className="flex justify-between items-center gap-2">
        <span className="text-slate-500">Nominal</span>
        {edit ? <div className="w-40"><MoneyInput value={amt} onChange={setAmt} testid={`buku-pay-edit-amount-${k}`} /></div> : <b data-testid={`buku-pay-amount-${k}`}>{rp(p.amount)}</b>}
      </div>
      {p.edited_by && <div className="text-[11px] text-amber-700">Diubah oleh {p.edited_by} (semula {rp(p.old_amount)})</div>}
      <div className="flex flex-wrap gap-2 pt-1">
        {edit ? (
          <>
            <Button size="sm" className="bg-emerald-700 hover:bg-emerald-800" disabled={busy || !amt} onClick={save} data-testid={`buku-pay-save-${k}`}><Check className="h-3.5 w-3.5 mr-1" />Simpan</Button>
            <Button size="sm" variant="outline" onClick={() => { setEdit(false); setAmt(p.amount); }} data-testid={`buku-pay-cancel-${k}`}><X className="h-3.5 w-3.5 mr-1" />Batal</Button>
          </>
        ) : confirmDel ? (
          <>
            <span className="text-xs text-red-600 self-center">Hapus transaksi ini?</span>
            <Button size="sm" variant="destructive" disabled={busy} onClick={del} data-testid={`buku-pay-delete-confirm-${k}`}>Ya, Hapus</Button>
            <Button size="sm" variant="outline" onClick={() => setConfirmDel(false)} data-testid={`buku-pay-delete-cancel-${k}`}>Batal</Button>
          </>
        ) : (
          <>
            <Button size="sm" variant="outline" onClick={() => onReceipt(p)} data-testid={`buku-cell-receipt-${k}`}>Lihat Kwitansi</Button>
            {!locked && <Button size="sm" variant="outline" onClick={() => setEdit(true)} data-testid={`buku-pay-edit-${k}`}><Pencil className="h-3.5 w-3.5 mr-1" />Edit</Button>}
            {!locked && <Button size="sm" variant="outline" className="text-red-600 hover:text-red-700" onClick={() => setConfirmDel(true)} data-testid={`buku-pay-delete-${k}`}><Trash2 className="h-3.5 w-3.5 mr-1" />Hapus</Button>}
          </>
        )}
      </div>
    </div>
  );
}
