import React, { useState } from "react";
import { toast } from "sonner";
import { Eye, Zap, ArrowUpCircle, Trash2, Pencil, Receipt as ReceiptIcon } from "lucide-react";
import { LoanEditDialog } from "./LoanEditDialog";
import { Button } from "./ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "./ui/dialog";
import { DataTable, ColorBadge, StatusBadge, MoneyInput, Field, ExportBar } from "./common";
import LoanForm from "./LoanForm";
import ReceiptDialog from "./ReceiptDialog";
import { api, errMsg, rp, fmtDate, todayStr, FREQ_LABEL, KIND_LABEL } from "../lib/api";
import { Input } from "./ui/input";
import { paymentReceipt } from "../lib/receipt";
import { useAuth } from "../context/AuthContext";

export const loanColumns = [
  { key: "_no", label: "No" },
  { key: "date", label: "Tanggal", date: true, text: (r) => `${fmtDate(r.date)} ${r.time}` , render: (r) => <span className="whitespace-nowrap">{fmtDate(r.date)} <span className="text-slate-400">{r.time}</span></span> },
  { key: "nasabah_name", label: "Nasabah", cls: "font-semibold" },
  { key: "kind", label: "Jenis", text: (r) => KIND_LABEL[r.kind], render: (r) => KIND_LABEL[r.kind] },
  { key: "color", label: "Warna", render: (r) => <ColorBadge v={r.color} /> },
  { key: "petugas_name", label: "Petugas" },
  { key: "pokok", label: "Pokok", money: true },
  { key: "bunga_pct", label: "Bunga", right: true, text: (r) => `${r.bunga_pct}%`, render: (r) => `${r.bunga_pct}%` },
  { key: "total_utang", label: "Total Utang", money: true },
  { key: "angsuran", label: "Angsuran", right: true, text: (r) => `${rp(r.angsuran)} x${r.tenor} ${FREQ_LABEL[r.frequency]}`, render: (r) => <span>{rp(r.angsuran)}<span className="block text-[10px] text-slate-400">x{r.tenor} {FREQ_LABEL[r.frequency]}</span></span> },
  { key: "adm", label: "Biaya Adm", money: true },
  { key: "tabungan", label: "Tabungan", money: true },
  { key: "cair", label: "Dicairkan", money: true },
  { key: "paid_total", label: "Terbayar", money: true },
  { key: "sisa", label: "Sisa Utang", money: true, cls: "font-bold" },
  { key: "status", label: "Status", text: (r) => r.status === "lunas" ? "Lunas" : r.state?.status_bayar, render: (r) => <StatusBadge s={r.status === "lunas" ? "lunas" : r.state?.status_bayar} /> },
];

export const loanFooter = (rows) => [{
  label: `Total (${rows.length})`,
  cells: ["pokok", "total_utang", "adm", "tabungan", "cair", "paid_total", "sisa"].reduce((a, k) => ({ ...a, [k]: rows.reduce((s, r) => s + (r[k] || 0), 0) }), {}),
}];

const schedCols = [
  { key: "no", label: "Ke" }, { key: "due", label: "Jatuh Tempo", date: true, text: (r) => fmtDate(r.due) }, { key: "amount", label: "Angsuran", money: true, render: (r) => (r.libur ? <span className="text-slate-400">-</span> : rp(r.amount)) },
  { key: "status", label: "Status", text: (r) => (r.libur ? "LIBUR" : r.status === "lunas" ? "Lunas" : r.status === "sebagian" ? "Sebagian" : "Belum"), render: (r) => (r.libur ? <span className="rounded bg-rose-100 text-rose-700 px-2 py-0.5 text-[10px] font-bold" data-testid="schedule-libur">LIBUR</span> : <span className={r.status === "lunas" ? "text-emerald-700 font-semibold" : r.status === "sebagian" ? "text-amber-600" : "text-slate-400"}>{r.status === "lunas" ? "Lunas" : r.status === "sebagian" ? "Sebagian" : "Belum"}</span>) },
];
const payCols = (onReceipt) => [
  { key: "_no", label: "No" },
  { key: "date", label: "Tanggal", text: (r) => `${fmtDate(r.date)} ${r.time}`, render: (r) => `${fmtDate(r.date)} ${r.time}` }, { key: "receipt_no", label: "No Kwitansi" },
  { key: "kind", label: "Jenis", text: (r) => (r.kind === "pelunasan_cepat" ? "Pelunasan Cepat" : "Angsuran"), render: (r) => (r.kind === "pelunasan_cepat" ? "Pelunasan Cepat" : "Angsuran") },
  { key: "angsuran_ke", label: "Angsuran Ke", text: (r) => (r.angsuran_ke ? `${r.angsuran_ke} dari ${r.tenor}` : "-"), render: (r) => (r.angsuran_ke ? `${r.angsuran_ke} dari ${r.tenor}` : "-") },
  { key: "amount", label: "Bayar", money: true }, { key: "denda", label: "Denda", money: true }, { key: "sisa_after", label: "Sisa", money: true },
  { key: "petugas_name", label: "Petugas" },
  { key: "x", label: "", noExport: true, render: (r) => <Button size="sm" variant="ghost" onClick={() => onReceipt(paymentReceipt(r))} data-testid={`payment-receipt-${r.id}`}><ReceiptIcon className="h-4 w-4" /></Button> },
];
const summaryRows = (l) => [
  ["Nasabah", l.nasabah_name], ["No. WA", l.phone || "-"], ["Wilayah", l.wilayah || "-"], ["Petugas", l.petugas_name],
  ["Jenis", KIND_LABEL[l.kind]], ["Kode Warna", l.color || "-"], ["Tanggal Pinjaman", `${fmtDate(l.date)} ${l.time}`], ["Mulai Angsuran", fmtDate(l.start_date)],
  ["Pokok Pinjaman", rp(l.pokok)], ["Bunga Flat", `${l.bunga_pct}%`], ["Total Bunga", rp(l.total_bunga)], ["Total Utang", rp(l.total_utang)],
  ["Angsuran", `${rp(l.angsuran)} x ${l.tenor} (${FREQ_LABEL[l.frequency]})`], ["Biaya Administrasi", rp(l.adm)], ["Potongan Tabungan", rp(l.tabungan)],
  ...(l.sisa_lama ? [["Pelunasan Utang Lama (Top Up)", rp(l.sisa_lama)]] : []),
  ["Dana Dicairkan", rp(l.cair)], ["Sumber Dana", l.source === "cashbond" ? "Cashbond" : "Kas"], ["Denda / Hari", rp(l.denda_per_hari)],
  ["Terbayar", rp(l.paid_total)], ["Sisa Utang", rp(l.sisa)], ["Status", l.status === "lunas" ? "Lunas" : "Aktif"], ["Input oleh", l.input_by],
].map(([k, v]) => ({ k, v }));
const fullSections = (l, onReceipt) => [
  { title: "Ringkasan Pinjaman", columns: [{ key: "k", label: "Keterangan" }, { key: "v", label: "Nilai" }], rows: summaryRows(l) },
  { title: "Jadwal Angsuran", columns: schedCols, rows: l.schedule, footer: [{ label: "Total", cells: { amount: l.total_utang } }] },
  { title: "Riwayat Pembayaran", columns: payCols(onReceipt), rows: l.payments, footer: [{ label: "Total", cells: { amount: l.payments.reduce((s, p) => s + p.amount, 0), denda: l.payments.reduce((s, p) => s + p.denda, 0), sisa_after: l.sisa } }] },
];
const loanInfo = (l) => `${l.nasabah_name} · ${KIND_LABEL[l.kind]} ${FREQ_LABEL[l.frequency]} · Tgl ${fmtDate(l.date)} · Petugas ${l.petugas_name} · Pokok ${rp(l.pokok)} · Bunga ${l.bunga_pct}% · Total ${rp(l.total_utang)} · Angsuran ${rp(l.angsuran)} x${l.tenor} · Adm ${rp(l.adm)} · Tabungan ${rp(l.tabungan)} · Dicairkan ${rp(l.cair)} · Terbayar ${rp(l.paid_total)} · Sisa ${rp(l.sisa)}`;

export const DetailDialog = ({ loan, onClose, onReceipt }) => (
  <Dialog open={!!loan} onOpenChange={(o) => !o && onClose()}>
    <DialogContent className="bg-white max-w-3xl max-h-[90vh] overflow-y-auto" data-testid="loan-detail-dialog">
      <DialogHeader><DialogTitle className="font-heading">Detail {KIND_LABEL[loan?.kind]} — {loan?.nasabah_name}</DialogTitle></DialogHeader>
      {loan && (
        <div className="space-y-4 min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-emerald-50 border border-emerald-200 p-2.5">
            <span className="text-xs font-bold uppercase text-emerald-800">Unduh detail lengkap (ringkasan + jadwal + pembayaran)</span>
            <ExportBar title={`Detail Pinjaman ${loan.nasabah_name}`} subtitle={loanInfo(loan)} sections={fullSections(loan, onReceipt)} testid="loan-full-export" />
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-sm">
            {[["Pokok", rp(loan.pokok)], ["Total Utang", rp(loan.total_utang)], ["Terbayar", rp(loan.paid_total)], ["Sisa", rp(loan.sisa)], ["Biaya Adm", rp(loan.adm)], ["Tabungan", rp(loan.tabungan)], ["Dicairkan", rp(loan.cair)], ["Denda/hari", rp(loan.denda_per_hari)]].map(([k, v]) => (
              <div key={k} className="rounded border border-slate-200 p-2"><div className="text-[10px] uppercase text-slate-500 font-bold">{k}</div><div className="font-mono font-semibold">{v}</div></div>
            ))}
          </div>
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <div className="text-xs font-bold uppercase text-slate-500">Jadwal Angsuran</div>
              <ExportBar title={`Jadwal Angsuran ${loan.nasabah_name}`} subtitle={loanInfo(loan)} columns={schedCols} rows={loan.schedule} footer={[{ label: "Total", cells: { amount: loan.total_utang } }]} testid="schedule-export" />
            </div>
            <DataTable testid="schedule-table" rows={loan.schedule} columns={schedCols} rowClass={(r) => (r.libur ? "bg-rose-50/60" : "")} footer={[{ label: "Total", cells: { amount: loan.total_utang } }]} />
          </div>
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <div className="text-xs font-bold uppercase text-slate-500">Riwayat Pembayaran</div>
              <ExportBar title={`Riwayat Pembayaran ${loan.nasabah_name}`} subtitle={loanInfo(loan)} columns={payCols(onReceipt)} rows={loan.payments} footer={[{ label: "Total", cells: { amount: loan.payments.reduce((s, p) => s + p.amount, 0), denda: loan.payments.reduce((s, p) => s + p.denda, 0), sisa_after: loan.sisa } }]} testid="payments-export" />
            </div>
            <DataTable testid="loan-payments-table" rows={loan.payments} columns={payCols(onReceipt)} footer={[{ label: "Total", cells: { amount: loan.payments.reduce((s, p) => s + p.amount, 0), denda: loan.payments.reduce((s, p) => s + p.denda, 0), sisa_after: loan.sisa } }]} />
          </div>
        </div>
      )}
    </DialogContent>
  </Dialog>
);

export const PayoffDialog = ({ loan, onClose, onDone }) => {
  const [denda, setDenda] = useState(loan?.state?.denda_saran || 0);
  const [tgl, setTgl] = useState(todayStr());
  const [busy, setBusy] = useState(false);
  if (!loan) return null;
  const go = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/loans/${loan.id}/payoff`, { denda, date: tgl });
      toast.success("Pelunasan cepat berhasil");
      onDone(data);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-md" data-testid="payoff-dialog">
        <DialogHeader><DialogTitle className="font-heading">Pelunasan Cepat — {loan.nasabah_name}</DialogTitle></DialogHeader>
        <div className="space-y-3 text-sm">
          <div className="flex justify-between"><span>Sisa utang</span><b className="font-mono" data-testid="payoff-sisa">{rp(loan.sisa)}</b></div>
          <Field label="Tanggal Transaksi"><Input type="date" max={todayStr()} value={tgl} onChange={(e) => setTgl(e.target.value)} data-testid="payoff-date-input" /></Field>
          <Field label="Denda keterlambatan"><MoneyInput value={denda} onChange={setDenda} testid="payoff-denda" /></Field>
          <div className="flex justify-between text-base border-t pt-2"><span>Total dibayar</span><b className="font-mono text-emerald-700">{rp(loan.sisa + denda)}</b></div>
        </div>
        <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" disabled={busy} onClick={go} data-testid="payoff-confirm-btn">Konfirmasi Pelunasan</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default function LoanTable({ rows, reload, testid = "loans-table", allowTopup = true }) {
  const { can } = useAuth();
  const [edit, setEdit] = useState(null);
  const [detail, setDetail] = useState(null);
  const [payoff, setPayoff] = useState(null);
  const [topup, setTopup] = useState(null);
  const [receipt, setReceipt] = useState(null);
  const [del, setDel] = useState(null);

  const openDetail = async (r) => {
    const { data } = await api.get(`/loans/${r.id}`);
    setDetail(data);
  };
  const doDelete = async () => {
    try {
      await api.delete(`/loans/${del.id}`);
      toast.success("Data pinjaman dihapus");
      setDel(null);
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const columns = [
    ...loanColumns,
    {
      key: "aksi", label: "Aksi", noExport: true, render: (r, i) => (
        <div className="flex gap-1 whitespace-nowrap">
          <Button size="sm" variant="ghost" title="Detail" onClick={() => openDetail(r)} data-testid={`loan-detail-btn-${i}`}><Eye className="h-4 w-4" /></Button>
          {r.status === "aktif" && (can("pinjaman") || can("pembayaran")) && <Button size="sm" variant="ghost" title="Pelunasan Cepat" onClick={() => setPayoff(r)} data-testid={`loan-payoff-btn-${i}`}><Zap className="h-4 w-4 text-amber-600" /></Button>}
          {r.status === "aktif" && allowTopup && can("pinjaman") && <Button size="sm" variant="ghost" title="Top Up" onClick={() => setTopup(r)} data-testid={`loan-topup-btn-${i}`}><ArrowUpCircle className="h-4 w-4 text-blue-600" /></Button>}
          {can("pinjaman") && <Button size="sm" variant="ghost" title="Edit" onClick={() => setEdit(r)} data-testid={`loan-edit-btn-${i}`}><Pencil className="h-4 w-4 text-slate-700" /></Button>}
          {can("pinjaman") && <Button size="sm" variant="ghost" title="Hapus" onClick={() => setDel(r)} data-testid={`loan-delete-btn-${i}`}><Trash2 className="h-4 w-4 text-red-600" /></Button>}
        </div>
      ),
    },
  ];
  return (
    <>
      <DataTable testid={testid} columns={columns} rows={rows} footer={loanFooter(rows)} rowClass={(r) => (r.status === "lunas" ? "opacity-60" : "")} />
      <DetailDialog loan={detail} onClose={() => setDetail(null)} onReceipt={setReceipt} />
      {payoff && <PayoffDialog loan={payoff} onClose={() => setPayoff(null)} onDone={(p) => { setPayoff(null); setReceipt(paymentReceipt(p)); reload(); }} />}
      <Dialog open={!!topup} onOpenChange={(o) => !o && setTopup(null)}>
        <DialogContent className="bg-white max-w-5xl max-h-[92vh] overflow-y-auto" data-testid="topup-dialog">
          <DialogHeader><DialogTitle className="font-heading">Top Up Pinjaman</DialogTitle></DialogHeader>
          {topup && <LoanForm mode="topup" prev={topup} onDone={() => { setTopup(null); reload(); }} />}
        </DialogContent>
      </Dialog>
      <Dialog open={!!del} onOpenChange={(o) => !o && setDel(null)}>
        <DialogContent className="bg-white max-w-sm" data-testid="loan-delete-dialog">
          <DialogHeader><DialogTitle>Hapus data pinjaman?</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-600">Seluruh transaksi terkait ({del?.nasabah_name}) di laporan keuangan juga akan dihapus.</p>
          <DialogFooter><Button variant="destructive" onClick={doDelete} data-testid="loan-delete-confirm-btn">Hapus</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <ReceiptDialog receipt={receipt} onClose={() => setReceipt(null)} />
      <LoanEditDialog loan={edit} onClose={() => setEdit(null)} onDone={() => { setEdit(null); reload(); }} />
    </>
  );
}
