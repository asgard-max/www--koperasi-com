import React, { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Pencil, Trash2, Save, X } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { PageHeader, DataTable, Field, NSelect, MoneyInput, Panel, ExportBar, DateRange } from "../components/common";
import { api, errMsg, fmtDate, todayStr, monthStartStr, rp } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import useWilayah from "../lib/useWilayah";

const KATEGORI = ["Transportasi / BBM", "Konsumsi", "Alat Tulis & Cetak", "Pulsa & Internet", "Listrik & Air", "Sewa Kantor", "Gaji / Honor", "Perawatan", "Lainnya"];
const blank = (uid, wil = "") => ({ id: null, petugas_id: uid, wilayah: wil, kategori: KATEGORI[0], amount: 0, date: todayStr(), note: "" });

const ConfirmDialog = ({ f, pname, onClose, onOk, busy }) => (
  <Dialog open={!!f} onOpenChange={(o) => !o && onClose()}>
    <DialogContent className="bg-white max-w-sm" data-testid="ops-confirm-dialog">
      <DialogHeader><DialogTitle className="font-heading">Konfirmasi Biaya Operasional</DialogTitle></DialogHeader>
      {f && (
        <div className="text-sm space-y-1.5">
          {[["Tanggal", fmtDate(f.date)], ["Petugas", pname], ["Wilayah", f.wilayah || "-"], ["Kategori", f.kategori], ["Keterangan", f.note || "-"]].map(([k, v]) => (
            <div key={k} className="flex justify-between gap-3"><span className="text-slate-500">{k}</span><b className="text-right">{v}</b></div>
          ))}
          <div className="flex justify-between border-t pt-2 mt-2"><span className="text-slate-500">Nominal</span><b className="text-red-600 font-mono" data-testid="ops-confirm-amount">− {rp(f.amount)}</b></div>
          <p className="text-xs text-slate-500 pt-1">Jumlah ini akan langsung mengurangi SALDO KAS.</p>
        </div>
      )}
      <DialogFooter>
        <Button variant="outline" onClick={onClose} data-testid="ops-confirm-cancel">Batal</Button>
        <Button className="bg-emerald-700 hover:bg-emerald-800" disabled={busy} onClick={onOk} data-testid="ops-confirm-ok">Konfirmasi</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
);

export default function Operasional() {
  const { isRoot, user } = useAuth();
  const wilList = useWilayah();
  const [users, setUsers] = useState([]);
  const [rows, setRows] = useState([]);
  const [range, setRange] = useState({ start: monthStartStr(), end: todayStr() });
  const [fp, setFp] = useState("");
  const [fw, setFw] = useState("");
  const [f, setF] = useState(blank(user.id, user.wilayah || ""));
  const [confirm, setConfirm] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => api.get("/operasional", { params: { ...range, petugas_id: fp || undefined, wilayah: fw || undefined } }).then((r) => setRows(r.data)).catch((e) => toast.error(errMsg(e))), [range, fp, fw]);
  useEffect(() => {
    load();
  }, [load]);
  useEffect(() => {
    if (isRoot) api.get("/users/lite").then((r) => setUsers(r.data));
  }, [isRoot]);
  const pname = (id) => (id === user.id ? user.name : users.find((u) => u.id === id)?.name || "-");

  const ask = () => {
    if (!f.amount) return toast.error("Isi nominal biaya operasional");
    if (!f.petugas_id) return toast.error("Pilih nama petugas");
    setConfirm(f);
  };
  const submit = async () => {
    setBusy(true);
    try {
      if (f.id) await api.put(`/operasional/${f.id}`, f);
      else await api.post("/operasional", f);
      toast.success("Biaya operasional tercatat, saldo kas berkurang");
      setConfirm(null);
      setF(blank(user.id, user.wilayah || ""));
      load();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  const remove = async (r) => {
    if (!window.confirm(`Hapus biaya operasional ${rp(r.amount)}? Saldo kas akan dikembalikan.`)) return;
    try {
      await api.delete(`/operasional/${r.id}`);
      toast.success("Data dihapus");
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };

  const columns = [
    { key: "_no", label: "No" }, { key: "date", label: "Tanggal", date: true, text: (r) => fmtDate(r.date) },
    { key: "petugas_name", label: "Nama Petugas", cls: "font-semibold" }, { key: "wilayah", label: "Wilayah Kerja" },
    { key: "kategori", label: "Kategori" }, { key: "note", label: "Keterangan" }, { key: "input_by", label: "Input oleh" },
    { key: "amount", label: "Nominal", money: true, cls: "text-red-600" },
    { key: "aksi", label: "Aksi", noExport: true, render: (r, i) => (
      <div className="flex gap-1">
        <Button size="sm" variant="ghost" onClick={() => setF({ ...r })} data-testid={`ops-edit-btn-${i}`}><Pencil className="h-4 w-4" /></Button>
        <Button size="sm" variant="ghost" onClick={() => remove(r)} data-testid={`ops-delete-btn-${i}`}><Trash2 className="h-4 w-4 text-red-600" /></Button>
      </div>
    ) },
  ];
  const total = rows.reduce((s, r) => s + r.amount, 0);
  const foot = [{ label: "Total Biaya Operasional", cells: { amount: total } }];
  const sub = `${fmtDate(range.start)} – ${fmtDate(range.end)}${fp ? ` · Petugas: ${pname(fp)}` : ""}${fw ? ` · Wilayah: ${fw}` : ""}`;

  return (
    <div className="space-y-5">
      <PageHeader title="Operasional" subtitle="Catat setiap pengeluaran biaya operasional. Setelah dikonfirmasi, nominal langsung mengurangi saldo kas dan tercatat di Laporan Keuangan & Laporan Petugas." />
      <Panel title={f.id ? "Edit Biaya Operasional" : "Input Biaya Operasional"} className="md:p-6">
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-x-5 gap-y-4">
          <Field label="Tanggal"><Input type="date" max={todayStr()} value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} data-testid="ops-date-input" /></Field>
          <Field label="Nama Petugas">
            {isRoot ? (
              <NSelect value={f.petugas_id} onChange={(v) => setF({ ...f, petugas_id: v, wilayah: f.wilayah || users.find((u) => u.id === v)?.wilayah || "" })} testid="ops-petugas-select">
                <option value="">— Pilih —</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
              </NSelect>
            ) : <Input value={user.name} disabled data-testid="ops-petugas-fixed" />}
          </Field>
          <Field label="Wilayah Kerja"><NSelect value={f.wilayah} onChange={(v) => setF({ ...f, wilayah: v })} testid="ops-wilayah-select"><option value="">— Pilih wilayah —</option>{wilList.map((w) => <option key={w} value={w}>{w}</option>)}</NSelect></Field>
          <Field label="Kategori Biaya"><NSelect value={f.kategori} onChange={(v) => setF({ ...f, kategori: v })} testid="ops-kategori-select">{[...new Set([...KATEGORI, f.kategori])].map((k) => <option key={k} value={k}>{k}</option>)}</NSelect></Field>
          <Field label="Nominal"><MoneyInput value={f.amount} onChange={(v) => setF({ ...f, amount: v })} testid="ops-amount-input" /></Field>
          <Field label="Keterangan"><Input value={f.note} maxLength={300} onChange={(e) => setF({ ...f, note: e.target.value })} placeholder="Contoh: bensin motor penagihan" data-testid="ops-note-input" /></Field>
        </div>
        <div className="flex gap-2 mt-5">
          <Button className="bg-emerald-700 hover:bg-emerald-800" onClick={ask} data-testid="ops-save-btn"><Save className="h-4 w-4 mr-1" />{f.id ? "Simpan Perubahan" : "Catat Pengeluaran"}</Button>
          {f.id && <Button variant="outline" onClick={() => setF(blank(user.id, user.wilayah || ""))} data-testid="ops-cancel-btn"><X className="h-4 w-4 mr-1" />Batal</Button>}
        </div>
      </Panel>
      <Panel className="md:p-6">
        <div className="flex flex-wrap gap-4 items-end">
          <DateRange start={range.start} end={range.end} onChange={(s, e) => setRange({ start: s, end: e })} testid="ops-filter-range" />
          {isRoot && <Field label="Petugas"><NSelect value={fp} onChange={setFp} testid="ops-filter-petugas"><option value="">Semua petugas</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></Field>}
          <Field label="Wilayah"><NSelect value={fw} onChange={setFw} testid="ops-filter-wilayah"><option value="">Semua wilayah</option>{wilList.map((w) => <option key={w} value={w}>{w}</option>)}</NSelect></Field>
          <div className="ml-auto text-sm">Total: <b className="font-mono text-red-600" data-testid="ops-total">{rp(total)}</b></div>
        </div>
      </Panel>
      <Panel title="Riwayat Biaya Operasional" actions={<ExportBar title="Biaya Operasional" subtitle={sub} columns={columns} rows={rows} footer={foot} testid="ops-export" />}>
        <DataTable testid="ops-table" columns={columns} rows={rows} footer={foot} />
      </Panel>
      <ConfirmDialog f={confirm} pname={pname(confirm?.petugas_id)} busy={busy} onClose={() => setConfirm(null)} onOk={submit} />
    </div>
  );
}
