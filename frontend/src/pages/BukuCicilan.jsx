import React, { useCallback, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { Plus, Search } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { PageHeader, Panel, Field, NSelect, ExportBar } from "../components/common";
import BukuGrid, { DAYS } from "../components/BukuGrid";
import BukuInputDialog from "../components/BukuInputDialog";
import ReceiptDialog from "../components/ReceiptDialog";
import { api, errMsg, rp, fmtDate, todayStr } from "../lib/api";
import { paymentReceipt } from "../lib/receipt";
import { useAuth } from "../context/AuthContext";
import useWilayah from "../lib/useWilayah";

const exportCols = [
  { key: "_no", label: "No" }, { key: "date", label: "Tgl", text: (r) => fmtDate(r.date) }, { key: "nasabah_name", label: "Nama Nasabah" },
  { key: "pokok", label: "PJM", money: true }, { key: "angsuran", label: "Ags", money: true }, { key: "saldo", label: "Saldo", money: true },
  ...DAYS.map((d) => ({ key: `c${d}`, label: String(d), money: true })), { key: "c31", label: "Tgl 31", money: true }, { key: "ket", label: "Ket" },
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
  const [rows, setRows] = useState([]);
  const [users, setUsers] = useState([]);
  const [pet, setPet] = useState("");
  const [wil, setWil] = useState("");
  const [status, setStatus] = useState("aktif");
  const [month, setMonth] = useState(todayStr().slice(0, 7));
  const [q, setQ] = useState("");
  const [input, setInput] = useState(null);
  const [info, setInfo] = useState(null);
  const [ket, setKet] = useState(null);
  const [receipt, setReceipt] = useState(null);

  const load = useCallback(() => api.get("/buku-cicilan", { params: { petugas_id: pet || undefined, wilayah: wil || undefined, status: status || undefined, month } }).then((r) => setRows(r.data)).catch(() => {}), [pet, wil, status, month]);
  useEffect(() => {
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, [load]);
  useEffect(() => {
    if (isRoot) api.get("/users/lite").then((r) => setUsers(r.data));
  }, [isRoot]);

  const shown = useMemo(() => rows.filter((r) => !q || r.nasabah_name.toLowerCase().includes(q.trim().toLowerCase())), [rows, q]);
  const flat = useMemo(() => shown.map((r) => ({ ...r, ...Object.fromEntries(DAYS.map((d, i) => [`c${d}`, r.cells[i].reduce((s, p) => s + p.amount, 0)])), c31: r.extra.reduce((s, p) => s + p.amount, 0) })), [shown]);
  const totals = useMemo(() => ({ pokok: shown.reduce((s, r) => s + r.pokok, 0), angsuran: shown.reduce((s, r) => s + r.angsuran, 0), saldo: shown.reduce((s, r) => s + r.saldo, 0) }), [shown]);
  const onCell = (r, i, d) => (r.cells[i].length ? setInfo({ r, d, ps: r.cells[i] }) : setInput({ preset: { loan_id: r.loan_id, date: d } }));
  const done = (p) => { setInput(null); setReceipt(paymentReceipt(p)); load(); };

  return (
    <div className="space-y-5">
      <PageHeader title="Buku Cicilan" subtitle="Kolom 1–30 = tanggal transaksi pada bulan yang dipilih. Klik sel tanggal atau tombol Input Cicilan untuk mencatat pembayaran." />
      <Panel className="md:p-6">
        <div className="grid sm:grid-cols-2 lg:grid-cols-[1.3fr_1fr_1fr_150px_130px_auto] gap-4 items-end" data-testid="buku-filters">
          <Field label="Bulan"><Input type="month" value={month} max={todayStr().slice(0, 7)} onChange={(e) => e.target.value && setMonth(e.target.value)} data-testid="buku-filter-month" /></Field>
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
        </div>
        <ExportBar title={`Buku Cicilan ${settings?.nama_koperasi || ""} — ${month}`} columns={exportCols} rows={flat} footer={[{ label: "Jumlah", cells: { pokok: totals.pokok, angsuran: totals.angsuran, saldo: totals.saldo } }]} testid="buku-export" />
      </div>
      <div className="text-center font-heading font-black text-lg md:text-2xl tracking-wide uppercase text-slate-800" data-testid="buku-title">{settings?.nama_koperasi}</div>
      <BukuGrid rows={shown} onCell={onCell} onKet={setKet} month={month} />
      <BukuInputDialog open={!!input} rows={rows} preset={input?.preset} onClose={() => setInput(null)} onDone={done} />
      <CellInfo info={info} onClose={() => setInfo(null)} onReceipt={(p) => { setReceipt(paymentReceipt(p)); setInfo(null); }} onAdd={() => { setInput({ preset: { loan_id: info.r.loan_id, date: info.d } }); setInfo(null); }} />
      <KetDialog row={ket} onClose={() => setKet(null)} onSaved={() => { setKet(null); load(); }} />
      <ReceiptDialog receipt={receipt} onClose={() => setReceipt(null)} />
    </div>
  );
}
