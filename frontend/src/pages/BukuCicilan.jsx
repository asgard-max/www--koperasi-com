import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import { Plus, Search } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { PageHeader, Panel, Field, NSelect, ExportBar, DateRange } from "../components/common";
import { DetailDialog } from "../components/LoanTable";
import BukuGrid, { DAYS } from "../components/BukuGrid";
import BukuInputDialog from "../components/BukuInputDialog";
import ReceiptDialog from "../components/ReceiptDialog";
import { api, errMsg, rp, fmtDate, todayStr, monthStartStr } from "../lib/api";
import { paymentReceipt } from "../lib/receipt";
import { useAuth } from "../context/AuthContext";
import useWilayah from "../lib/useWilayah";

const exportCols = [
  { key: "bulan", label: "Bulan" }, { key: "_no", label: "No" }, { key: "date", label: "Tgl", text: (r) => fmtDate(r.date) }, { key: "nasabah_name", label: "Nama Nasabah", text: (r) => `${r.nasabah_name}${r.kind === "topup" ? " (TOP UP)" : ""}${r.color ? ` [${r.color}]` : ""}` },
  { key: "pokok", label: "PJM", money: true }, { key: "angsuran", label: "Ags", money: true }, { key: "saldo", label: "Saldo", money: true },
  ...DAYS.map((d) => ({ key: `c${d}`, label: String(d), money: true })), { key: "c31", label: "Tgl 31", money: true }, { key: "jumlah", label: "Jumlah", money: true }, { key: "ket", label: "Ket" },
];

const CellInfo = ({ info, onClose, onReceipt, onAdd }) => (
  <Dialog open={!!info} onOpenChange={(o) => !o && onClose()}>
    <DialogContent className="bg-white max-w-sm" data-testid="buku-cell-info">
      <DialogHeader><DialogTitle className="font-heading">Tgl {info && fmtDate(info.d)} — {info?.r.nasabah_name}</DialogTitle></DialogHeader>
      {info && info.ps.map((p, k) => (
        <div key={p.id} className="text-sm space-y-1 border-b border-slate-100 pb-2">
          {[["Jam", p.time], ["Nominal", rp(p.amount)], ["No Kwitansi", p.receipt_no], ["Angsuran ke", `${p.angsuran_ke} dari ${info.r.tenor}`], ["Petugas", p.petugas_name]].map(([a, v]) => (
            <div key={a} className="flex justify-between"><span className="text-slate-500">{a}</span><b>{v}</b></div>
          ))}
          <Button size="sm" variant="outline" className="mt-1" onClick={() => onReceipt(p)} data-testid={`buku-cell-receipt-${k}`}>Lihat Kwitansi</Button>
        </div>
      ))}
      {info?.r.status === "aktif" && <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={onAdd} data-testid="buku-cell-add">Tambah Cicilan Tgl Ini</Button></DialogFooter>}
    </DialogContent>
  </Dialog>
);

const KetDialog = ({ row, onClose, onSaved }) => {
  const [v, setV] = useState("");
  useEffect(() => { setV(row?.ket || ""); }, [row]);
  const save = async () => {
    try {
      await api.put(`/buku-cicilan/${row.loan_id}/ket`, { ket: v });
      toast.success("Keterangan disimpan");
      onSaved();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={!!row} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-sm" data-testid="buku-ket-dialog">
        <DialogHeader><DialogTitle className="font-heading">Keterangan — {row?.nasabah_name}</DialogTitle></DialogHeader>
        <Input value={v} onChange={(e) => setV(e.target.value)} maxLength={200} data-testid="buku-ket-input" />
        <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={save} data-testid="buku-ket-save">Simpan</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default function BukuCicilan() {
  const { isRoot, settings } = useAuth();
  const wilList = useWilayah();
  const [data, setData] = useState({ months: [] });
  const [users, setUsers] = useState([]);
  const [pet, setPet] = useState("");
  const [wil, setWil] = useState("");
  const [status, setStatus] = useState("aktif");
  const [range, setRange] = useState({ start: monthStartStr(), end: todayStr() });
  const [q, setQ] = useState("");
  const [input, setInput] = useState(null);
  const [info, setInfo] = useState(null);
  const [ket, setKet] = useState(null);
  const [receipt, setReceipt] = useState(null);
  const [detail, setDetail] = useState(null);

  const reqId = useRef(0);
  const load = useCallback(() => {
    const id = ++reqId.current;
    return api.get("/buku-cicilan", { params: { petugas_id: pet || undefined, wilayah: wil || undefined, status: status || undefined, ...range } })
      .then((r) => { if (id === reqId.current) setData(r.data); })
      .catch((e) => { if (id === reqId.current) toast.error(errMsg(e)); });
  }, [pet, wil, status, range]);
  useEffect(() => {
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, [load]);
  useEffect(() => {
    if (isRoot) api.get("/users/lite").then((r) => setUsers(r.data));
  }, [isRoot]);

  const flt = useCallback((rs) => rs.filter((r) => !q || r.nasabah_name.toLowerCase().includes(q.trim().toLowerCase())), [q]);
  const months = useMemo(() => data.months.map((m) => ({ ...m, rows: flt(m.rows) })), [data, flt]);
  const rows = useMemo(() => data.months[data.months.length - 1]?.rows || [], [data]);
  const shown = months[months.length - 1]?.rows || [];
  const flat = useMemo(() => months.flatMap((m) => m.rows.map((r, i) => ({ ...r, _no: i + 1, bulan: m.month, ...Object.fromEntries(DAYS.map((d, k) => [`c${d}`, r.cells[k].reduce((s, p) => s + p.amount, 0)])), c31: r.extra.reduce((s, p) => s + p.amount, 0) }))), [months]);
  const setoran = months.reduce((s, m) => s + m.rows.reduce((a, r) => a + r.jumlah, 0), 0);
  const totals = { pokok: shown.reduce((s, r) => s + r.pokok, 0), angsuran: shown.reduce((s, r) => s + r.angsuran, 0), saldo: shown.reduce((s, r) => s + r.saldo, 0) };
  const onCell = (r, i, d) => (r.cells[i].length ? setInfo({ r, d, ps: r.cells[i] }) : setInput({ preset: { loan_id: r.loan_id, date: d } }));
  const onName = (r) => api.get(`/loans/${r.loan_id}`).then((x) => setDetail(x.data)).catch((e) => toast.error(errMsg(e)));
  const done = (p) => { setInput(null); setReceipt(paymentReceipt(p)); load(); };

  return (
    <div className="space-y-5">
      <PageHeader title="Buku Cicilan" subtitle="Kolom 1–30 = tanggal transaksi. Rentang lebih dari satu bulan ditampilkan satu tabel per bulan. Klik nama nasabah untuk riwayat transaksi." />
      <Panel className="md:p-6">
        <div className="grid sm:grid-cols-2 lg:grid-cols-[auto_1fr_1fr_1fr_140px_auto] gap-4 items-end" data-testid="buku-filters">
          <DateRange start={range.start} end={range.end} onChange={(s, e) => setRange({ start: s, end: e })} testid="buku-filter-range" />
          <Field label="Nama Nasabah">
            <div className="relative"><Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" /><Input className="pl-9" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Cari nama..." data-testid="buku-filter-nasabah" /></div>
          </Field>
          {isRoot && (
            <Field label="Petugas"><NSelect value={pet} onChange={setPet} testid="buku-filter-petugas"><option value="">Semua petugas</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></Field>
          )}
          <Field label="Wilayah Kerja"><NSelect value={wil} onChange={setWil} testid="buku-filter-wilayah"><option value="">Semua wilayah</option>{wilList.map((w) => <option key={w} value={w}>{w}</option>)}</NSelect></Field>
          <Field label="Status"><NSelect value={status} onChange={setStatus} testid="buku-filter-status"><option value="aktif">Aktif</option><option value="lunas">Lunas</option><option value="">Semua</option></NSelect></Field>
          <Button className="bg-emerald-700 hover:bg-emerald-800" onClick={() => setInput({ preset: null })} data-testid="buku-input-btn"><Plus className="h-4 w-4 mr-1" />Input Cicilan</Button>
        </div>
      </Panel>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-x-6 gap-y-1 text-sm" data-testid="buku-summary">
          <span>Total PJM <b className="font-mono">{rp(totals.pokok)}</b></span>
          <span>Total Ags/hari <b className="font-mono">{rp(totals.angsuran)}</b></span>
          <span>Total Saldo <b className="font-mono">{rp(totals.saldo)}</b></span>
          <span>Total Setoran Periode <b className="font-mono text-emerald-700" data-testid="buku-total-setoran">{rp(setoran)}</b></span>
        </div>
        <ExportBar title={`Buku Cicilan ${settings?.nama_koperasi || ""}`} subtitle={`Periode ${fmtDate(range.start)} – ${fmtDate(range.end)}`} columns={exportCols} rows={flat} footer={[{ label: "Jumlah", cells: { pokok: totals.pokok, angsuran: totals.angsuran, saldo: totals.saldo, jumlah: setoran } }]} testid="buku-export" />
      </div>
      <div className="text-center font-heading font-black text-lg md:text-2xl tracking-wide uppercase text-slate-800" data-testid="buku-title">{settings?.nama_koperasi}</div>
      {months.map((m) => (
        <section key={m.month} className="space-y-2" data-testid={`buku-month-${m.month}`}>
          <h3 className="font-heading font-bold text-slate-700 text-sm md:text-base">{new Date(`${m.month}-01T00:00:00`).toLocaleDateString("id-ID", { month: "long", year: "numeric" })} <span className="text-xs font-normal text-slate-400">({fmtDate(m.from)} – {fmtDate(m.to)})</span></h3>
          <BukuGrid rows={m.rows} onCell={onCell} onKet={setKet} onName={onName} month={m.month} from={m.from} to={m.to} holidays={settings?.holidays} />
        </section>
      ))}
      <DetailDialog loan={detail} onClose={() => setDetail(null)} onReceipt={setReceipt} />
      <BukuInputDialog open={!!input} rows={rows} preset={input?.preset} onClose={() => setInput(null)} onDone={done} />
      <CellInfo info={info} onClose={() => setInfo(null)} onReceipt={(p) => { setReceipt(paymentReceipt(p)); setInfo(null); }} onAdd={() => { setInput({ preset: { loan_id: info.r.loan_id, date: info.d } }); setInfo(null); }} />
      <KetDialog row={ket} onClose={() => setKet(null)} onSaved={() => { setKet(null); load(); }} />
      <ReceiptDialog receipt={receipt} onClose={() => setReceipt(null)} />
    </div>
  );
}
