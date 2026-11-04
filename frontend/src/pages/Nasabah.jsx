import React, { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Pencil, Trash2, Plus, Search, FolderOpen } from "lucide-react";
import NasabahFiles from "../components/NasabahFiles";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { PageHeader, DataTable, Field, NSelect, StatusBadge, ExportBar } from "../components/common";
import { api, errMsg, rp, fmtDate } from "../lib/api";
import { useAuth } from "../context/AuthContext";

const empty = { name: "", nik: "", phone: "", address: "", wilayah: "", petugas_id: "" };

export default function Nasabah() {
  const { isRoot } = useAuth();
  const [rows, setRows] = useState([]);
  const [users, setUsers] = useState([]);
  const [q, setQ] = useState("");
  const [edit, setEdit] = useState(null);
  const [del, setDel] = useState(null);
  const [filesOf, setFilesOf] = useState(null);

  const load = useCallback(() => api.get("/nasabah").then((r) => setRows(r.data)), []);
  useEffect(() => {
    load();
    api.get("/users/lite").then((r) => setUsers(r.data));
  }, [load]);

  const save = async () => {
    try {
      const body = { ...edit, petugas_id: edit.petugas_id || null };
      if (edit.id) await api.put(`/nasabah/${edit.id}`, body);
      else await api.post("/nasabah", body);
      toast.success("Data nasabah disimpan");
      setEdit(null);
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const remove = async () => {
    try {
      await api.delete(`/nasabah/${del.id}`);
      toast.success("Nasabah dihapus");
      setDel(null);
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };

  const shown = rows.filter((r) => `${r.name} ${r.phone} ${r.wilayah} ${r.petugas_name}`.toLowerCase().includes(q.toLowerCase()));
  const columns = [
    { key: "_no", label: "No" },
    { key: "created_at", label: "Terdaftar", text: (r) => fmtDate(r.created_at), render: (r) => fmtDate(r.created_at) },
    { key: "name", label: "Nama", cls: "font-semibold" }, { key: "nik", label: "NIK" }, { key: "phone", label: "No. WA" },
    { key: "address", label: "Alamat" }, { key: "wilayah", label: "Wilayah" }, { key: "petugas_name", label: "Petugas" },
    { key: "pinjaman_aktif", label: "Pinj. Aktif", right: true }, { key: "sisa_utang", label: "Sisa Utang", money: true },
    { key: "savings", label: "Tabungan", money: true },
    { key: "status", label: "Status", text: (r) => r.status, render: (r) => <StatusBadge s={r.status} /> },
    { key: "aksi", label: "Aksi", noExport: true, render: (r, i) => (
      <div className="flex gap-1">
        <Button size="sm" variant="ghost" title="Dokumen & Foto" onClick={() => setFilesOf(r)} data-testid={`nasabah-files-btn-${i}`}><FolderOpen className="h-4 w-4 text-emerald-700" /></Button>
        <Button size="sm" variant="ghost" onClick={() => setEdit({ ...r })} data-testid={`nasabah-edit-btn-${i}`}><Pencil className="h-4 w-4" /></Button>
        <Button size="sm" variant="ghost" onClick={() => setDel(r)} data-testid={`nasabah-delete-btn-${i}`}><Trash2 className="h-4 w-4 text-red-600" /></Button>
      </div>
    ) },
  ];
  const footer = [{ label: `Total ${shown.length} nasabah`, cells: { sisa_utang: shown.reduce((s, r) => s + r.sisa_utang, 0), savings: shown.reduce((s, r) => s + (r.savings || 0), 0) } }];

  return (
    <div>
      <PageHeader title="Nasabah" subtitle="Data nasabah, penugasan petugas & wilayah. Nasabah yang dibuat dari Pengajuan Pinjaman bisa disesuaikan di sini."
        actions={<><ExportBar title="Daftar Nasabah" columns={columns} rows={shown} footer={footer} testid="nasabah-export" /><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={() => setEdit({ ...empty })} data-testid="nasabah-add-btn"><Plus className="h-4 w-4 mr-1" />Tambah</Button></>} />
      <div className="relative mb-4 max-w-sm">
        <Search className="h-4 w-4 absolute left-3 top-2.5 text-slate-400" />
        <Input className="pl-9 bg-white" placeholder="Cari nama, wilayah, petugas..." value={q} onChange={(e) => setQ(e.target.value)} data-testid="nasabah-search-input" />
      </div>
      <DataTable testid="nasabah-table" columns={columns} rows={shown} footer={footer} />
      {filesOf && <NasabahFiles nasabah={filesOf} onClose={() => setFilesOf(null)} />}
      <Dialog open={!!edit} onOpenChange={(o) => !o && setEdit(null)}>
        <DialogContent className="bg-white max-w-lg" data-testid="nasabah-form-dialog">
          <DialogHeader><DialogTitle className="font-heading">{edit?.id ? "Edit Nasabah" : "Tambah Nasabah"}</DialogTitle></DialogHeader>
          {edit && (
            <div className="grid sm:grid-cols-2 gap-3">
              {[["name", "Nama *"], ["phone", "No. WhatsApp"], ["nik", "NIK"], ["wilayah", "Wilayah"]].map(([k, l]) => (
                <Field key={k} label={l}><Input value={edit[k] || ""} onChange={(e) => setEdit({ ...edit, [k]: e.target.value })} data-testid={`nasabah-form-${k}`} /></Field>
              ))}
              <Field label="Alamat" className="sm:col-span-2"><Input value={edit.address || ""} onChange={(e) => setEdit({ ...edit, address: e.target.value })} data-testid="nasabah-form-address" /></Field>
              {isRoot && (
                <Field label="Petugas Pengelola" className="sm:col-span-2">
                  <NSelect value={edit.petugas_id} onChange={(v) => setEdit({ ...edit, petugas_id: v })} testid="nasabah-form-petugas">
                    <option value="">— Saya —</option>
                    {users.map((u) => <option key={u.id} value={u.id}>{u.name}{u.wilayah ? ` — ${u.wilayah}` : ""}</option>)}
                  </NSelect>
                </Field>
              )}
            </div>
          )}
          <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={save} data-testid="nasabah-form-save-btn">Simpan</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog open={!!del} onOpenChange={(o) => !o && setDel(null)}>
        <DialogContent className="bg-white max-w-sm">
          <DialogHeader><DialogTitle>Hapus {del?.name}?</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-600">Nasabah yang memiliki riwayat pinjaman tidak dapat dihapus. Sisa utang: {rp(del?.sisa_utang)}</p>
          <DialogFooter><Button variant="destructive" onClick={remove} data-testid="nasabah-delete-confirm-btn">Hapus</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
