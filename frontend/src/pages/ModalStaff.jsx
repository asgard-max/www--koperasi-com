import React, { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Pencil, Trash2, Save, X } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { PageHeader, DataTable, Field, NSelect, MoneyInput, Panel, ExportBar } from "../components/common";
import { api, errMsg, fmtDate, todayStr, ROLE_LABEL } from "../lib/api";
import { useAuth } from "../context/AuthContext";

const blank = () => ({ id: null, petugas_id: "", amount: 0, wilayah: "", date: todayStr(), note: "" });

export default function ModalStaff() {
  const { isRoot } = useAuth();
  const [rows, setRows] = useState([]);
  const [bal, setBal] = useState([]);
  const [users, setUsers] = useState([]);
  const [f, setF] = useState(blank());

  const load = useCallback(() => {
    api.get("/staff-modal").then((r) => setRows(r.data));
    api.get("/staff-balances").then((r) => setBal(r.data));
  }, []);
  useEffect(() => {
    load();
    api.get("/users/lite").then((r) => setUsers(r.data));
    const t = setInterval(() => api.get("/staff-balances").then((r) => setBal(r.data)), 10000);
    return () => clearInterval(t);
  }, [load]);

  const save = async () => {
    if (!f.petugas_id || !f.amount) return toast.error("Pilih petugas dan isi jumlah modal");
    try {
      if (f.id) await api.put(`/staff-modal/${f.id}`, f);
      else await api.post("/staff-modal", f);
      toast.success("Modal staff disimpan");
      setF(blank());
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const remove = async (r) => {
    try {
      await api.delete(`/staff-modal/${r.id}`);
      toast.success("Modal dihapus");
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const pickUser = (v) => setF({ ...f, petugas_id: v, wilayah: f.wilayah || users.find((u) => u.id === v)?.wilayah || "" });

  const columns = [
    { key: "_no", label: "No" }, { key: "date", label: "Tanggal", date: true, text: (r) => fmtDate(r.date) },
    { key: "petugas_name", label: "Nama Petugas", cls: "font-semibold" }, { key: "wilayah", label: "Wilayah Kerja" },
    { key: "note", label: "Catatan" }, { key: "input_by", label: "Input oleh" }, { key: "amount", label: "Jumlah Modal", money: true },
    ...(isRoot ? [{ key: "aksi", label: "Aksi", noExport: true, render: (r, i) => (
      <div className="flex gap-1">
        <Button size="sm" variant="ghost" onClick={() => setF({ ...r })} data-testid={`modal-edit-btn-${i}`}><Pencil className="h-4 w-4" /></Button>
        <Button size="sm" variant="ghost" onClick={() => remove(r)} data-testid={`modal-delete-btn-${i}`}><Trash2 className="h-4 w-4 text-red-600" /></Button>
      </div>
    ) }] : []),
  ];
  const bCols = [
    { key: "_no", label: "No" }, { key: "name", label: "Petugas", cls: "font-semibold" }, { key: "role", label: "Peran", text: (r) => ROLE_LABEL[r.role], render: (r) => ROLE_LABEL[r.role] },
    { key: "wilayah", label: "Wilayah", text: (r) => (r.wilayahs || []).join(", "), render: (r) => (r.wilayahs?.length ? r.wilayahs.join(", ") : "-") }, { key: "modal", label: "Modal", money: true }, { key: "masuk", label: "Uang Masuk", money: true },
    { key: "keluar", label: "Uang Keluar", money: true }, { key: "saldo", label: "Saldo Real-time", money: true, cls: "font-bold text-emerald-800" },
  ];
  const s = (arr, k) => arr.reduce((a, r) => a + (r[k] || 0), 0);

  return (
    <div>
      <PageHeader title="Modal Staff" subtitle="Tetapkan nominal modal dan wilayah kerja untuk setiap petugas. Saldo bertambah dari angsuran nasabah kelolaannya dan berkurang dari pencairan/top up secara otomatis." />
      {isRoot && (
        <Panel title={f.id ? "Edit Modal" : "Input Modal Petugas"} className="mb-5">
          <div className="grid sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end">
            <Field label="Nama Petugas"><NSelect value={f.petugas_id} onChange={pickUser} testid="modal-petugas-select"><option value="">— Pilih —</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></Field>
            <Field label="Jumlah Modal"><MoneyInput value={f.amount} onChange={(v) => setF({ ...f, amount: v })} testid="modal-amount-input" /></Field>
            <Field label="Wilayah Kerja"><Input value={f.wilayah} onChange={(e) => setF({ ...f, wilayah: e.target.value })} list="wilayah-list" data-testid="modal-wilayah-input" /></Field>
            <Field label="Tanggal"><Input type="date" max={todayStr()} value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} data-testid="modal-date-input" /></Field>
            <Field label="Catatan"><Input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} data-testid="modal-note-input" /></Field>
            <div className="flex gap-2">
              <Button className="bg-emerald-700 hover:bg-emerald-800 flex-1" onClick={save} data-testid="modal-save-btn"><Save className="h-4 w-4 mr-1" />Simpan</Button>
              {f.id && <Button variant="outline" onClick={() => setF(blank())} data-testid="modal-cancel-btn"><X className="h-4 w-4" /></Button>}
            </div>
          </div>
          <datalist id="wilayah-list">{[...new Set(users.map((u) => u.wilayah).filter(Boolean))].map((w) => <option key={w} value={w} />)}</datalist>
        </Panel>
      )}
      <Panel title="Saldo Modal Petugas" className="mb-5" actions={<ExportBar title="Saldo Modal Petugas" columns={bCols} rows={bal} footer={[{ label: "Total", cells: { modal: s(bal, "modal"), masuk: s(bal, "masuk"), keluar: s(bal, "keluar"), saldo: s(bal, "saldo") } }]} testid="balance-export" />}>
        <DataTable testid="staff-balance-table" columns={bCols} rows={bal} footer={[{ label: "Total", cells: { modal: s(bal, "modal"), masuk: s(bal, "masuk"), keluar: s(bal, "keluar"), saldo: s(bal, "saldo") } }]} />
      </Panel>
      <Panel title="Riwayat Input Modal" actions={<ExportBar title="Riwayat Modal Staff" columns={columns} rows={rows} footer={[{ label: "Total", cells: { amount: s(rows, "amount") } }]} testid="modal-export" />}>
        <DataTable testid="modal-table" columns={columns} rows={rows} footer={[{ label: "Total Modal", cells: { amount: s(rows, "amount") } }]} />
      </Panel>
    </div>
  );
}
