import React, { useCallback, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { ArrowDownCircle, ArrowUpCircle, Receipt as ReceiptIcon, Pencil, Trash2, Search } from "lucide-react";
import useWilayah from "../lib/useWilayah";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { PageHeader, DataTable, Field, MoneyInput, DateRange, Panel, ExportBar, NSelect } from "../components/common";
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
  const [editTx, setEditTx] = useState(null);
  const [delTx, setDelTx] = useState(null);
  const [q, setQ] = useState("");
  const [pet, setPet] = useState("");
  const [wil, setWil] = useState("");
  const wilApi = useWilayah();
  const saveEdit = async () => {
    try {
      await api.put(`/savings/tx/${editTx.id}`, { amount: editTx.amount, note: editTx.note || "", date: editTx.date });
      toast.success("Transaksi tabungan diperbarui");
      setEditTx(null);
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const doDelete = async () => {
    try {
      await api.delete(`/savings/tx/${delTx.id}`);
      toast.success("Transaksi tabungan dihapus");
      setDelTx(null);
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };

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
    { key: "petugas_name", label: "Petugas" }, { key: "wilayah", label: "Wilayah" }, { key: "pinjaman_aktif", label: "Pinj. Aktif", right: true },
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
    { key: "k", label: "Aksi", noExport: true, render: (r, i) => (
      <div className="flex gap-1">
        <Button size="sm" variant="ghost" onClick={() => setReceipt(savingReceipt(r))} data-testid={`saving-receipt-btn-${i}`}><ReceiptIcon className="h-4 w-4" /></Button>
        {r.ref === r.id && <Button size="sm" variant="ghost" onClick={() => setEditTx({ ...r })} data-testid={`saving-edit-btn-${i}`}><Pencil className="h-4 w-4" /></Button>}
        {r.ref === r.id && <Button size="sm" variant="ghost" onClick={() => setDelTx(r)} data-testid={`saving-delete-btn-${i}`}><Trash2 className="h-4 w-4 text-red-600" /></Button>}
      </div>
    ) },
  ];
  const byId = useMemo(() => Object.fromEntries(nas.map((n) => [n.id, n])), [nas]);
  const petList = useMemo(() => [...new Set(nas.map((n) => n.petugas_name).filter(Boolean))].sort(), [nas]);
  const wilList = useMemo(() => [...new Set([...wilApi, ...nas.map((n) => n.wilayah).filter(Boolean)])].sort(), [wilApi, nas]);
  const match = useCallback((n, name) => !!n && (!q || (name || "").toLowerCase().includes(q.trim().toLowerCase())) && (!pet || n.petugas_name === pet) && (!wil || n.wilayah === wil), [q, pet, wil]);
  const nasF = useMemo(() => nas.filter((n) => match(n, n.name)), [nas, match]);
  const txF = useMemo(() => tx.filter((t) => match(byId[t.nasabah_id], t.nasabah_name)), [tx, byId, match]);
  const tSetor = txF.filter((t) => t.type === "setor").reduce((s, t) => s + t.amount, 0);
  const tTarik = txF.filter((t) => t.type === "tarik").reduce((s, t) => s + t.amount, 0);
  const tFooter = [{ label: "Total", cells: { setor: tSetor, tarik: tTarik } }, { label: "Balance (Setor − Tarik)", cells: { balance: tSetor - tTarik } }];
  const nFooter = [{ label: "Total Tabungan", cells: { savings: nasF.reduce((s, n) => s + (n.savings || 0), 0) } }];

  return (
    <div>
      <PageHeader title="Tabungan Nasabah" subtitle="Saldo tabungan, setoran, dan penarikan. Penarikan hanya dapat dilakukan setelah seluruh pinjaman nasabah lunas." />
      <div className="mb-5 flex flex-wrap items-end gap-4" data-testid="savings-filters">
        <DateRange start={range[0]} end={range[1]} onChange={(a, b) => setRange([a, b])} testid="savings-range" />
        <Field label="Nama Nasabah">
          <div className="relative">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <Input className="pl-9 w-56" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Cari nama nasabah..." data-testid="savings-filter-nasabah" />
          </div>
        </Field>
        <Field label="Wilayah Kerja"><NSelect value={wil} onChange={setWil} testid="savings-filter-wilayah"><option value="">Semua wilayah</option>{wilList.map((w) => <option key={w} value={w}>{w}</option>)}</NSelect></Field>
        <Field label="Petugas"><NSelect value={pet} onChange={setPet} testid="savings-filter-petugas"><option value="">Semua petugas</option>{petList.map((p) => <option key={p} value={p}>{p}</option>)}</NSelect></Field>
      </div>
      <Panel title="Saldo Tabungan per Nasabah" className="mb-6" actions={<ExportBar title="Saldo Tabungan Nasabah" columns={nCols} rows={nasF} footer={nFooter} testid="savings-export" />}>
        <DataTable testid="savings-table" columns={nCols} rows={nasF} footer={nFooter} />
      </Panel>
      <Panel title="Riwayat Transaksi Tabungan" actions={<ExportBar title="Transaksi Tabungan" subtitle={`${range[0]} s/d ${range[1]}`} columns={tCols} rows={txF} footer={tFooter} testid="savings-tx-export" />}>
        <DataTable testid="savings-tx-table" columns={tCols} rows={txF} footer={tFooter} />
      </Panel>
      <Dialog open={!!editTx} onOpenChange={(o) => !o && setEditTx(null)}>
        <DialogContent className="bg-white max-w-sm" data-testid="saving-edit-dialog">
          <DialogHeader><DialogTitle className="font-heading">Edit {editTx?.type === "tarik" ? "Penarikan" : "Setoran"} — {editTx?.nasabah_name}</DialogTitle></DialogHeader>
          {editTx && <>
            <Field label="Jumlah"><MoneyInput value={editTx.amount} onChange={(v) => setEditTx({ ...editTx, amount: v })} testid="saving-edit-amount" /></Field>
            <Field label="Tanggal Transaksi"><Input type="date" max={todayStr()} value={editTx.date} onChange={(e) => setEditTx({ ...editTx, date: e.target.value })} data-testid="saving-edit-date" /></Field>
            <Field label="Keterangan"><Input value={editTx.note || ""} onChange={(e) => setEditTx({ ...editTx, note: e.target.value })} data-testid="saving-edit-note" /></Field>
          </>}
          <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={saveEdit} data-testid="saving-edit-save-btn">Simpan</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog open={!!delTx} onOpenChange={(o) => !o && setDelTx(null)}>
        <DialogContent className="bg-white max-w-sm">
          <DialogHeader><DialogTitle>Hapus transaksi tabungan?</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-600">{delTx?.nasabah_name} — {rp(delTx?.amount)}. Saldo dan laporan keuangan ikut diperbarui.</p>
          <DialogFooter><Button variant="destructive" onClick={doDelete} data-testid="saving-delete-confirm-btn">Hapus</Button></DialogFooter>
        </DialogContent>
      </Dialog>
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
