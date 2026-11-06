import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "./ui/dialog";
import { Field, NSelect, MoneyInput } from "./common";
import { api, errMsg, rp, todayStr, fmtDate } from "../lib/api";

export default function BukuInputDialog({ open, rows, preset, onClose, onDone }) {
  const [lid, setLid] = useState("");
  const [date, setDate] = useState(todayStr());
  const [amount, setAmount] = useState(0);
  const [busy, setBusy] = useState(false);
  const row = rows.find((r) => r.loan_id === lid);

  useEffect(() => {
    if (open) {
      setLid(preset?.loan_id || "");
      setDate(preset?.date || todayStr());
    }
  }, [open, preset]);
  useEffect(() => {
    setAmount(row ? Math.min(row.angsuran, row.sisa) : 0);
  }, [row]);

  const submit = async () => {
    if (!row) return toast.error("Pilih nasabah terlebih dahulu");
    if (!amount) return toast.error("Isi nominal cicilan");
    setBusy(true);
    try {
      const { data } = await api.post("/payments", { loan_id: lid, amount, date });
      toast.success(`Cicilan ${rp(amount)} tercatat untuk ${row.nasabah_name}`);
      onDone(data);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  const active = rows.filter((r) => r.status === "aktif");

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-md" data-testid="buku-input-dialog">
        <DialogHeader><DialogTitle className="font-heading">Input Cicilan</DialogTitle></DialogHeader>
        <div className="space-y-4">
          <Field label="1. Nama Nasabah">
            <NSelect value={lid} onChange={setLid} disabled={!!preset} testid="buku-input-nasabah">
              <option value="">— Pilih nasabah —</option>
              {active.map((r) => <option key={r.loan_id} value={r.loan_id}>{r.nasabah_name} · {fmtDate(r.date)} · PJM {rp(r.pokok)}</option>)}
            </NSelect>
          </Field>
          {row ? (
            <>
              <div className="rounded-md bg-slate-50 border border-slate-200 p-3 text-xs grid grid-cols-2 gap-1" data-testid="buku-input-info">
                <span>Masuk ke kolom tanggal</span><b className="text-right">{Number(date.slice(8, 10)) === 31 ? "31 (Ket)" : Number(date.slice(8, 10))} · {fmtDate(date)}</b>
                <span>Angsuran harian</span><b className="text-right font-mono">{rp(row.angsuran)}</b>
                <span>Sisa utang</span><b className="text-right font-mono">{rp(row.sisa)}</b>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <Field label="2. Tanggal"><Input type="date" max={todayStr()} min={row.date} value={date} onChange={(e) => setDate(e.target.value)} data-testid="buku-input-date" /></Field>
                <Field label="3. Nominal"><MoneyInput value={amount} onChange={setAmount} testid="buku-input-amount" /></Field>
              </div>
            </>
          ) : (
            <p className="text-xs text-slate-500">Pilih nama nasabah untuk membuka pilihan tanggal dan nominal.</p>
          )}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose} data-testid="buku-input-cancel">Batal</Button>
          <Button className="bg-emerald-700 hover:bg-emerald-800" disabled={busy || !row} onClick={submit} data-testid="buku-input-submit">{busy ? "Menyimpan..." : "Simpan Cicilan"}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
