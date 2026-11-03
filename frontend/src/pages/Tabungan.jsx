import React, { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { ArrowDownCircle, ArrowUpCircle, Receipt as ReceiptIcon } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { PageHeader, DataTable, Field, MoneyInput, DateRange, Panel, ExportBar } from "../components/common";
import ReceiptDialog from "../components/ReceiptDialog";
import { api, errMsg, rp, fmtDate, monthStartStr, todayStr } from "../lib/api";
import { savingReceipt } from "../lib/receipt";

export default function Tabungan() {
  const [nas, setNas] = useState([]);
  const [tx, setTx] = useState([]);
  const [range, setRange] = useState([monthStartStr(), todayStr()]);
  const [act, setAct] = useState(null);
  const [amount, setAmount] = useState(0);
  const [note, setNote] = useState("");
  const [tgl, setTgl] = useState(todayStr());
  const [receipt, setReceipt] = useState(null);

  const load = useCallback(() => {
    api.get("/savings").then((r) => setNas(r.data));
    api.get("/savings/tx", { params: { start: range[0], end: range[1] } }).then((r) => setTx(r.data));
  }, [range]);
  useEffect(() => {
    load();
  }, [load]);

  const submit = async () => {
    try {
      const { data } = await api.post(act.type === "tarik" ? "/savings/withdraw" : "/savings/deposit", { nasabah_id: act.n.id, amount, note, date: tgl });
      toast.success(act.type === "tarik" ? "Penarikan tabungan berhasil" : "Setoran tabungan berhasil");
      setAct(null);
      setReceipt(savingReceipt(data));
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };

  const nCols = [
    { key: "_no", label: "No" }, { key: "name", label: "Nasabah", cls: "font-semibold" }, { key: "phone", label: "No. WA" },
    { key: "petugas_name", label: "Petugas" }, { key: "pinjaman_aktif", label: "Pinj. Aktif", right: true },
    { key: "savings", label: "Saldo Tabungan", money: true, cls: "font-bold" },
    { key: "aksi", label: "Aksi", noExport: true, render: (r, i) => (
      <div className="flex gap-1">
        <Button size="sm" variant="outline" onClick={() => { setAct({ n: r, type: "setor" }); setAmount(0); setNote(""); }} data-testid={`saving-deposit-btn-${i}`}><ArrowDownCircle className="h-4 w-4 mr-1 text-emerald-700" />Setor</Button>
        <Button size="sm" variant="outline" disabled={r.pinjaman_aktif > 0 || !r.savings} title={r.pinjaman_aktif > 0 ? "Penarikan hanya setelah pinjaman lunas" : ""} onClick={() => { setAct({ n: r, type: "tarik" }); setAmount(r.savings); setNote(""); }} data-testid={`saving-withdraw-btn-${i}`}><ArrowUpCircle className="h-4 w-4 mr-1 text-red-600" />Tarik</Button>
      </div>
    ) },
  ];
  const tCols = [
    { key: "_no", label: "No" },
    { key: "date", label: "Tanggal", text: (r) => `${fmtDate(r.date)} ${r.time}`, render: (r) => `${fmtDate(r.date)} ${r.time}` },
    { key: "nasabah_name", label: "Nasabah", cls: "font-semibold" }, { key: "note", label: "Keterangan" },
    { key: "petugas_name", label: "Petugas" },
    { key: "setor", label: "Setor", money: true, text: (r) => (r.type === "setor" ? rp(r.amount) : ""), render: (r) => (r.type === "setor" ? rp(r.amount) : "") },
    { key: "tarik", label: "Tarik", money: true, text: (r) => (r.type === "tarik" ? rp(r.amount) : ""), render: (r) => (r.type === "tarik" ? rp(r.amount) : "") },
    { key: "balance", label: "Sisa Saldo", money: true },
    { key: "k", label: "", noExport: true, render: (r, i) => <Button size="sm" variant="ghost" onClick={() => setReceipt(savingReceipt(r))} data-testid={`saving-receipt-btn-${i}`}><ReceiptIcon className="h-4 w-4" /></Button> },
  ];
  const tSetor = tx.filter((t) => t.type === "setor").reduce((s, t) => s + t.amount, 0);
  const tTarik = tx.filter((t) => t.type === "tarik").reduce((s, t) => s + t.amount, 0);
  const tFooter = [{ label: "Total", cells: { setor: tSetor, tarik: tTarik } }, { label: "Balance (Setor − Tarik)", cells: { balance: tSetor - tTarik } }];
  const nFooter = [{ label: "Total Tabungan", cells: { savings: nas.reduce((s, n) => s + (n.savings || 0), 0) } }];

  return (
    <div>
      <PageHeader title="Tabungan Nasabah" subtitle="Saldo tabungan, setoran, dan penarikan. Penarikan hanya dapat dilakukan setelah seluruh pinjaman nasabah lunas." />
      <Panel title="Saldo Tabungan per Nasabah" className="mb-6" actions={<ExportBar title="Saldo Tabungan Nasabah" columns={nCols} rows={nas} footer={nFooter} testid="savings-export" />}>
        <DataTable testid="savings-table" columns={nCols} rows={nas} footer={nFooter} />
      </Panel>
      <Panel title="Riwayat Transaksi Tabungan" actions={<ExportBar title="Transaksi Tabungan" subtitle={`${range[0]} s/d ${range[1]}`} columns={tCols} rows={tx} footer={tFooter} testid="savings-tx-export" />}>
        <div className="mb-3"><DateRange start={range[0]} end={range[1]} onChange={(a, b) => setRange([a, b])} testid="savings-range" /></div>
        <DataTable testid="savings-tx-table" columns={tCols} rows={tx} footer={tFooter} />
      </Panel>
      <Dialog open={!!act} onOpenChange={(o) => !o && setAct(null)}>
        <DialogContent className="bg-white max-w-sm" data-testid="saving-dialog">
          <DialogHeader><DialogTitle className="font-heading">{act?.type === "tarik" ? "Penarikan" : "Setoran"} Tabungan — {act?.n.name}</DialogTitle></DialogHeader>
          <div className="text-sm">Saldo saat ini: <b className="font-mono">{rp(act?.n.savings)}</b></div>
          <Field label="Jumlah"><MoneyInput value={amount} onChange={setAmount} testid="saving-amount-input" /></Field>
          <Field label="Tanggal Transaksi"><Input type="date" max={todayStr()} value={tgl} onChange={(e) => setTgl(e.target.value)} data-testid="saving-date-input" /></Field>
          <Field label="Keterangan"><Input value={note} onChange={(e) => setNote(e.target.value)} data-testid="saving-note-input" /></Field>
          <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={submit} data-testid="saving-submit-btn">Konfirmasi</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <ReceiptDialog receipt={receipt} onClose={() => setReceipt(null)} />
    </div>
  );
}
