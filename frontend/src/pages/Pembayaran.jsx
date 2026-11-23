import React, { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { CheckCircle2, Receipt as ReceiptIcon, History, Zap, Undo2 } from "lucide-react";
import { CancelPayDialog } from "../components/CancelPayDialog";
import { DetailDialog, PayoffDialog } from "../components/LoanTable";
import BulkPayDialog from "../components/BulkPayDialog";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { PageHeader, DataTable, Field, NSelect, MoneyInput, ColorBadge, StatusBadge, ExportBar, DateRange, Panel } from "../components/common";
import { fmtDate } from "../lib/api";
import ReceiptDialog from "../components/ReceiptDialog";
import { api, errMsg, rp, todayStr, FREQ_LABEL, KIND_LABEL } from "../lib/api";
import { paymentReceipt } from "../lib/receipt";
import { useAuth } from "../context/AuthContext";

const PayDialog = ({ row, onClose, onDone }) => {
  const [amount, setAmount] = useState(Math.min(row.angsuran, row.sisa));
  const [denda, setDenda] = useState(row.state.denda_saran);
  const [tgl, setTgl] = useState(todayStr());
  const [busy, setBusy] = useState(false);
  const ke = Math.min(row.tenor, Math.floor(row.paid_total / row.angsuran) + 1);
  const go = async () => {
    setBusy(true);
    try {
      const { data } = await api.post("/payments", { loan_id: row.id, amount, denda, date: tgl });
      toast.success(data.lunas ? "Pembayaran dikonfirmasi — PINJAMAN LUNAS" : "Pembayaran dikonfirmasi");
      onDone(data);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-md" data-testid="pay-dialog">
        <DialogHeader><DialogTitle className="font-heading">Bayar Angsuran — {row.nasabah_name}</DialogTitle></DialogHeader>
        <div className="grid grid-cols-2 gap-2 text-sm">
          <div>Angsuran: <b className="font-mono">{rp(row.angsuran)}</b></div>
          <div>Tunggakan: <b className="font-mono text-amber-700">{rp(row.state.tunggakan)}</b></div>
          <div>Sisa utang: <b className="font-mono">{rp(row.sisa)}</b></div>
          <div>Telat: <b>{row.state.days_late} hari</b></div>
          <div className="col-span-2" data-testid="pay-installment-info">Angsuran ke: <b>{ke} dari {row.tenor}</b></div>
        </div>
        <Field label="Tanggal Transaksi"><Input type="date" max={todayStr()} value={tgl} onChange={(e) => setTgl(e.target.value)} data-testid="pay-date-input" /></Field>
        <Field label="Jumlah Bayar"><MoneyInput value={amount} onChange={setAmount} testid="pay-amount-input" /></Field>
        <Field label={`Denda (${rp(row.denda_per_hari)}/hari)`}><MoneyInput value={denda} onChange={setDenda} testid="pay-denda-input" /></Field>
        {amount < row.angsuran + row.state.tunggakan && amount < row.sisa && <p className="text-xs text-amber-700">Pembayaran di bawah kewajiban terjadwal akan tercatat sebagai Macet Berjalan.</p>}
        <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" disabled={busy} onClick={go} data-testid="pay-confirm-btn">Konfirmasi Pembayaran {rp(amount + denda)}</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default function Pembayaran() {
  const { isRoot } = useAuth();
  const [range, setRange] = useState([todayStr(), todayStr()]);
  const [pid, setPid] = useState("");
  const [users, setUsers] = useState([]);
  const [rows, setRows] = useState([]);
  const [pays, setPays] = useState([]);
  const [q, setQ] = useState("");
  const [pay, setPay] = useState(null);
  const [payoff, setPayoff] = useState(null);
  const [detail, setDetail] = useState(null);
  const [receipt, setReceipt] = useState(null);
  const [mode, setMode] = useState("all");
  const [bulk, setBulk] = useState(false);
  const [cancel, setCancel] = useState(null);
  const load = useCallback(() => api.get("/billing", { params: { start: range[0], end: range[1], petugas_id: pid || undefined, mode } }).then((r) => { setRows(r.data.rows); setPays(r.data.payments); }), [range, pid, mode]);
  const openDetail = async (r) => setDetail((await api.get(`/loans/${r.id}`)).data);
  useEffect(() => {
    load();
  }, [load]);
  useEffect(() => {
    if (isRoot) api.get("/users/lite").then((r) => setUsers(r.data));
  }, [isRoot]);

  const shown = rows.filter((r) => r.nasabah_name.toLowerCase().includes(q.toLowerCase()));
  const columns = [
    { key: "_no", label: "No" },
    { key: "nasabah_name", label: "Nasabah", cls: "font-semibold" },
    { key: "wilayah", label: "Wilayah" }, { key: "petugas_name", label: "Petugas" },
    { key: "kind", label: "Jenis", text: (r) => `${KIND_LABEL[r.kind]} ${FREQ_LABEL[r.frequency]}`, render: (r) => <div className="flex items-center gap-1.5">{KIND_LABEL[r.kind]}<ColorBadge v={r.color} /><span className="text-[10px] text-slate-400">{FREQ_LABEL[r.frequency]}</span></div> },
    { key: "angsuran", label: "Angsuran", money: true },
    { key: "tunggakan", label: "Tunggakan", money: true, text: (r) => rp(r.state.tunggakan), render: (r) => <span className={r.state.tunggakan > 0 ? "text-amber-700 font-semibold" : ""}>{rp(r.state.tunggakan)}</span> },
    { key: "late", label: "Telat", right: true, text: (r) => `${r.state.days_late} hari`, render: (r) => `${r.state.days_late} hr` },
    { key: "sisa", label: "Sisa Utang", money: true },
    { key: "bayar", label: "Dibayar", money: true, text: (r) => rp(r.paid_amount ?? r.payment?.amount ?? 0), render: (r) => (r.payment ? rp(r.paid_amount ?? r.payment.amount) : "-") },
    { key: "st", label: "Status", text: (r) => (r.status === "lunas" ? "Lunas" : r.paid_today ? "Sudah bayar" : "Belum bayar"), render: (r) => (r.status === "lunas" ? <StatusBadge s="lunas" /> : r.paid_today ? <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold text-xs"><CheckCircle2 className="h-4 w-4" />Sudah bayar</span> : <StatusBadge s={r.state.status_bayar} />) },
    { key: "aksi", label: "Aksi", noExport: true, render: (r, i) => (
      <div className="flex gap-1">
        <Button size="sm" disabled={r.status !== "aktif"} onClick={() => setPay(r)} className="bg-emerald-700 hover:bg-emerald-800 h-8" data-testid={`pay-btn-${i}`}>{r.status !== "aktif" ? "Lunas" : r.paid_today ? "Bayar Lagi" : "Bayar"}</Button>
        {r.status === "aktif" && <Button size="sm" variant="ghost" title="Pelunasan Cepat" onClick={() => setPayoff(r)} data-testid={`pay-payoff-btn-${i}`}><Zap className="h-4 w-4 text-amber-600" /></Button>}
        <Button size="sm" variant="ghost" title="Riwayat" onClick={() => openDetail(r)} data-testid={`pay-history-btn-${i}`}><History className="h-4 w-4" /></Button>
        {r.payment && <Button size="sm" variant="ghost" onClick={() => setReceipt(paymentReceipt(r.payment))} data-testid={`pay-receipt-btn-${i}`}><ReceiptIcon className="h-4 w-4" /></Button>}
        {r.payment && r.lunas_via !== "topup" && <Button size="sm" variant="ghost" title="Batalkan pembayaran terakhir" onClick={() => setCancel(r.payment)} data-testid={`pay-cancel-btn-${i}`}><Undo2 className="h-4 w-4 text-red-600" /></Button>}
      </div>
    ) },
  ];
  const unpaid = shown.filter((r) => !r.paid_today && r.status === "aktif");
  const footer = [
    { label: `Belum bayar: ${unpaid.length}`, cells: { angsuran: unpaid.reduce((s, r) => s + r.angsuran, 0), tunggakan: unpaid.reduce((s, r) => s + r.state.tunggakan, 0) }, money: true },
    { label: `Sudah bayar: ${shown.length - unpaid.length}`, cells: { bayar: shown.reduce((s, r) => s + (r.paid_amount ?? r.payment?.amount ?? 0), 0) }, money: true },
  ];
  const pCols = [
    { key: "_no", label: "No" },
    { key: "date", label: "Tanggal", text: (r) => `${fmtDate(r.date)} ${r.time}`, render: (r) => `${fmtDate(r.date)} ${r.time}` },
    { key: "receipt_no", label: "No Kwitansi" }, { key: "nasabah_name", label: "Nasabah", cls: "font-semibold" },
    { key: "kind", label: "Jenis", text: (r) => (r.kind === "pelunasan_cepat" ? "Pelunasan Cepat" : "Angsuran"), render: (r) => (r.kind === "pelunasan_cepat" ? "Pelunasan Cepat" : "Angsuran") },
    { key: "angsuran_ke", label: "Angsuran Ke", text: (r) => (r.angsuran_ke ? `${r.angsuran_ke} dari ${r.tenor}` : "-"), render: (r) => (r.angsuran_ke ? <b>{r.angsuran_ke} dari {r.tenor}</b> : "-") },
    { key: "amount", label: "Bayar", money: true }, { key: "denda", label: "Denda", money: true }, { key: "sisa_after", label: "Sisa", money: true },
    { key: "petugas_name", label: "Petugas" },
    { key: "x", label: "", noExport: true, render: (r, i) => (
      <div className="flex gap-1">
        <Button size="sm" variant="ghost" onClick={() => setReceipt(paymentReceipt(r))} data-testid={`kw-receipt-btn-${i}`}><ReceiptIcon className="h-4 w-4" /></Button>
        <Button size="sm" variant="ghost" title="Batalkan" onClick={() => setCancel(r)} data-testid={`kw-cancel-btn-${i}`}><Undo2 className="h-4 w-4 text-red-600" /></Button>
      </div>
    ) },
  ];
  const pFooter = [{ label: `Total ${pays.length} kwitansi`, cells: { amount: pays.reduce((s, p) => s + p.amount, 0), denda: pays.reduce((s, p) => s + p.denda, 0) } }];

  return (
    <div>
      <PageHeader title="Pembayaran" subtitle={isRoot ? "Seluruh nasabah dengan pinjaman aktif dari semua petugas. Bayar kapan saja tanpa bergantung jatuh tempo; yang sudah dibayar pindah ke bawah." : "Seluruh nasabah aktif di wilayah kerja Anda. Bayar kapan saja tanpa bergantung jatuh tempo; yang sudah dibayar pindah ke bawah."}
        actions={<><Button className="bg-amber-600 hover:bg-amber-700" onClick={() => setBulk(true)} data-testid="bulk-pay-btn">Pembayaran Massal</Button><ExportBar title="Daftar Pembayaran" subtitle={`${range[0]} s/d ${range[1]}`} columns={columns} rows={shown} footer={footer} testid="billing-export" /></>} />
      {bulk && <BulkPayDialog initRange={range} petugasId={pid} onClose={() => setBulk(false)} onDone={() => { setBulk(false); load(); }} />}
      <div className="flex flex-wrap items-end gap-3 mb-4">
        <DateRange start={range[0]} end={range[1]} onChange={(a, b) => setRange([a, b])} testid="billing-range" />
        <Field label="Tampilkan"><NSelect value={mode} onChange={setMode} testid="billing-mode-filter" className="w-56"><option value="all">Semua nasabah aktif</option><option value="due">Jatuh tempo di rentang ini</option></NSelect></Field>
        {isRoot && (
          <Field label="Petugas"><NSelect value={pid} onChange={setPid} testid="billing-petugas-filter" className="w-56"><option value="">Semua petugas</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></Field>
        )}
        <Field label="Cari nasabah"><Input value={q} onChange={(e) => setQ(e.target.value)} className="w-56 bg-white" data-testid="billing-search-input" /></Field>
      </div>
      <DataTable testid="billing-table" columns={columns} rows={shown} footer={footer} empty="Tidak ada nasabah dengan pinjaman aktif" rowClass={(r) => (r.paid_today ? "bg-slate-50 opacity-60" : "")} />
      <Panel title="Daftar Pencatatan Kwitansi" className="mt-6" actions={<ExportBar title="Daftar Kwitansi Pembayaran" subtitle={`${range[0]} s/d ${range[1]}`} columns={pCols} rows={pays} footer={pFooter} testid="kwitansi-export" />}>
        <DataTable testid="kwitansi-table" columns={pCols} rows={pays} footer={pFooter} empty="Belum ada pembayaran pada rentang ini" />
      </Panel>
      {pay && <PayDialog row={pay} onClose={() => setPay(null)} onDone={(p) => { setPay(null); setReceipt(paymentReceipt(p)); load(); }} />}
      {payoff && <PayoffDialog loan={payoff} onClose={() => setPayoff(null)} onDone={(p) => { setPayoff(null); setReceipt(paymentReceipt(p)); load(); }} />}
      <DetailDialog loan={detail} onClose={() => setDetail(null)} onReceipt={setReceipt} />
      <ReceiptDialog receipt={receipt} onClose={() => setReceipt(null)} />
      <CancelPayDialog pay={cancel} onClose={() => setCancel(null)} onDone={() => { setCancel(null); load(); }} />
    </div>
  );
}
