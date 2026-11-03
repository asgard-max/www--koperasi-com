import React, { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Plus, KeyRound, Trash2 } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Switch } from "../components/ui/switch";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { PageHeader, DataTable, Field } from "../components/common";
import { api, errMsg, fmtTs } from "../lib/api";

const blank = { name: "", access_code: "", admin_name: "Admin Utama", admin_email: "", admin_password: "", copy_data: false };

export default function Salinan() {
  const [rows, setRows] = useState([]);
  const [form, setForm] = useState(null);
  const [code, setCode] = useState(null);
  const [del, setDel] = useState(null);
  const [delText, setDelText] = useState("");
  const load = useCallback(() => api.get("/workspaces").then((r) => setRows(r.data)), []);
  useEffect(() => {
    load();
  }, [load]);

  const create = async () => {
    try {
      await api.post("/workspaces", form);
      toast.success("Salinan proyek dibuat");
      setForm(null);
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const saveCode = async () => {
    try {
      await api.put(`/workspaces/${code.id}`, { access_code: code.access_code, name: code.name });
      toast.success("Kode akses diperbarui");
      setCode(null);
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const remove = async () => {
    try {
      await api.delete(`/workspaces/${del.id}`);
      toast.success("Salinan dihapus");
      setDel(null);
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };

  const columns = [
    { key: "_no", label: "No" }, { key: "name", label: "Nama Salinan", cls: "font-semibold" },
    { key: "access_code", label: "Kode Akses", render: (r) => <span className="font-mono bg-slate-100 px-2 py-0.5 rounded">{r.access_code}</span> },
    { key: "created_at", label: "Dibuat", render: (r) => fmtTs(r.created_at) }, { key: "created_by", label: "Pembuat" },
    { key: "copy_data", label: "Isi Data", render: (r) => (r.copy_data ? "Disalin dari proyek ini" : "Kosong") },
    { key: "users", label: "User", right: true }, { key: "nasabah", label: "Nasabah", right: true }, { key: "loans", label: "Pinjaman", right: true },
    { key: "aksi", label: "Aksi", render: (r, i) => (
      <div className="flex gap-1">
        <Button size="sm" variant="ghost" onClick={() => setCode({ ...r })} data-testid={`ws-code-btn-${i}`}><KeyRound className="h-4 w-4" /></Button>
        <Button size="sm" variant="ghost" onClick={() => { setDel(r); setDelText(""); }} data-testid={`ws-delete-btn-${i}`}><Trash2 className="h-4 w-4 text-red-600" /></Button>
      </div>
    ) },
  ];

  return (
    <div>
      <PageHeader title="Salinan Proyek" subtitle="Duplikat sistem dengan data terpisah, fitur dan menu sama. Pengguna salinan login langsung di halaman utama dengan email & sandinya; jika email terdaftar di beberapa proyek, sistem menampilkan pilihan proyek."
        actions={<Button className="bg-emerald-700 hover:bg-emerald-800" onClick={() => setForm({ ...blank })} data-testid="ws-add-btn"><Plus className="h-4 w-4 mr-1" />Buat Salinan</Button>} />
      <DataTable testid="ws-table" columns={columns} rows={rows} empty="Belum ada salinan proyek" />
      <Dialog open={!!form} onOpenChange={(o) => !o && setForm(null)}>
        <DialogContent className="bg-white max-w-lg" data-testid="ws-form-dialog">
          <DialogHeader><DialogTitle className="font-heading">Buat Salinan Proyek</DialogTitle></DialogHeader>
          {form && (
            <div className="grid sm:grid-cols-2 gap-3">
              <Field label="Nama Salinan"><Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} data-testid="ws-form-name" /></Field>
              <Field label="Kode Akses (min 4)"><Input value={form.access_code} onChange={(e) => setForm({ ...form, access_code: e.target.value })} className="font-mono" data-testid="ws-form-code" /></Field>
              <Field label="Nama Admin Utama Salinan"><Input value={form.admin_name} onChange={(e) => setForm({ ...form, admin_name: e.target.value })} data-testid="ws-form-admin-name" /></Field>
              <Field label="Email Admin Utama"><Input type="email" value={form.admin_email} onChange={(e) => setForm({ ...form, admin_email: e.target.value })} data-testid="ws-form-admin-email" /></Field>
              <Field label="Sandi Admin Utama"><Input value={form.admin_password} onChange={(e) => setForm({ ...form, admin_password: e.target.value })} data-testid="ws-form-admin-password" /></Field>
              <Field label="Salin data proyek ini"><div className="h-9 flex items-center gap-2"><Switch checked={form.copy_data} onCheckedChange={(v) => setForm({ ...form, copy_data: v })} data-testid="ws-form-copy-data" /><span className="text-xs text-slate-500">{form.copy_data ? "Semua data & user ikut disalin" : "Mulai kosong"}</span></div></Field>
            </div>
          )}
          <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={create} data-testid="ws-form-save-btn">Buat</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog open={!!code} onOpenChange={(o) => !o && setCode(null)}>
        <DialogContent className="bg-white max-w-sm">
          <DialogHeader><DialogTitle>Ubah Kode Akses</DialogTitle></DialogHeader>
          {code && <>
            <Field label="Nama"><Input value={code.name} onChange={(e) => setCode({ ...code, name: e.target.value })} data-testid="ws-edit-name" /></Field>
            <Field label="Kode Akses"><Input value={code.access_code} onChange={(e) => setCode({ ...code, access_code: e.target.value })} className="font-mono" data-testid="ws-edit-code" /></Field>
          </>}
          <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={saveCode} data-testid="ws-edit-save-btn">Simpan</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog open={!!del} onOpenChange={(o) => !o && setDel(null)}>
        <DialogContent className="bg-white max-w-sm">
          <DialogHeader><DialogTitle>Hapus salinan "{del?.name}"?</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-600">Semua data di salinan ini akan terhapus permanen. Ketik <b>HAPUS</b> untuk konfirmasi.</p>
          <Input value={delText} onChange={(e) => setDelText(e.target.value)} data-testid="ws-delete-confirm-input" />
          <DialogFooter><Button variant="destructive" disabled={delText !== "HAPUS"} onClick={remove} data-testid="ws-delete-confirm-btn">Hapus</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
