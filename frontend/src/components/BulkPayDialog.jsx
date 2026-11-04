import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Checkbox } from "./ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "./ui/dialog";
import { DataTable, DateRange, Field } from "./common";
import { api, errMsg, rp, todayStr, FREQ_LABEL } from "../lib/api";

export default function BulkPayDialog({ initRange, petugasId, onClose, onDone }) {
  const [range, setRange] = useState(initRange);
  const [rows, setRows] = useState([]);
  const [sel, setSel] = useState([]);
  const [tgl, setTgl] = useState(todayStr());
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let stale = false;
    api.get("/payments/bulk-preview", { params: { start: range[0], end: range[1], petugas_id: petugasId || undefined } })
      .then((r) => { if (!stale) { setRows(r.data); setSel(r.data.map((x) => x.loan_id)); } })
      .catch((e) => { if (!stale) toast.error(errMsg(e)); });
    return () => { stale = true; };
  }, [range, petugasId]);

  const chosen = rows.filter((r) => sel.includes(r.loan_id));
  const toggle = (id) => setSel((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));
  const go = async () => {
    if (!chosen.length) return toast.error("Pilih minimal satu tagihan");
    setBusy(true);
    try {
      const { data } = await api.post("/payments/bulk", { items: chosen.map((r) => ({ loan_id: r.loan_id, amount: r.amount })), date: tgl });
      toast.success(`${data.payments.length} pembayaran dikonfirmasi`);
      if (data.errors.length) toast.error(`${data.errors.length} gagal: ${data.errors[0].error}`);
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };

  const columns = [
    { key: "chk", label: "", render: (r) => <Checkbox checked={sel.includes(r.loan_id)} onCheckedChange={() => toggle(r.loan_id)} data-testid={`bulk-check-${r.loan_id}`} /> },
    { key: "nasabah_name", label: "Nasabah", cls: "font-semibold" }, { key: "wilayah", label: "Wilayah" }, { key: "petugas_name", label: "Petugas" },
    { key: "angsuran", label: "Angsuran", money: true },
    { key: "count", label: "Jumlah Tagihan", right: true, render: (r) => `${r.count}x ${FREQ_LABEL[r.frequency]}` },
    { key: "amount", label: "Total Ditagih", money: true, cls: "font-bold" },
  ];
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-4xl max-h-[90vh] overflow-y-auto" data-testid="bulk-pay-dialog">
        <DialogHeader><DialogTitle className="font-heading">Pembayaran Massal</DialogTitle></DialogHeader>
        <p className="text-sm text-slate-500">Pilih rentang tanggal — semua tagihan angsuran yang jatuh tempo di periode tersebut dan belum dibayar otomatis ditandai.</p>
        <div className="flex flex-wrap items-end gap-3">
          <DateRange start={range[0]} end={range[1]} onChange={(a, b) => setRange([a, b])} testid="bulk-range" />
          <Field label="Tanggal Transaksi"><Input type="date" max={todayStr()} value={tgl} onChange={(e) => setTgl(e.target.value)} className="w-40" data-testid="bulk-date-input" /></Field>
          <Button variant="outline" size="sm" onClick={() => setSel(sel.length === rows.length ? [] : rows.map((r) => r.loan_id))} data-testid="bulk-toggle-all">{sel.length === rows.length ? "Batal pilih semua" : "Pilih semua"}</Button>
        </div>
        <div className="min-w-0">
          <DataTable testid="bulk-table" columns={columns} rows={rows} empty="Tidak ada tagihan belum dibayar di periode ini"
            footer={[{ label: `Dipilih ${chosen.length} dari ${rows.length}`, cells: { amount: chosen.reduce((s, r) => s + r.amount, 0) } }]} />
        </div>
        <DialogFooter>
          <Button className="bg-emerald-700 hover:bg-emerald-800" disabled={busy || !chosen.length} onClick={go} data-testid="bulk-confirm-btn">
            {busy ? "Memproses..." : `Konfirmasi ${chosen.length} Pembayaran ${rp(chosen.reduce((s, r) => s + r.amount, 0))}`}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
