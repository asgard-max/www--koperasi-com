import React, { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Pencil, Trash2, Plus } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Switch } from "../components/ui/switch";
import { Checkbox } from "../components/ui/checkbox";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../components/ui/tabs";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { PageHeader, DataTable, Field, NSelect, ExportBar } from "../components/common";
import { api, errMsg, fmtTs, MENU_LIST, ROLE_LABEL } from "../lib/api";
import { useAuth } from "../context/AuthContext";

const DEF_MENUS = ["dasbor", "nasabah", "pinjaman", "pembayaran", "tabungan"];
const blank = { name: "", email: "", password: "", role: "petugas", wilayah: "", menus: DEF_MENUS, active: true };

export const LoginHistoryTable = ({ rows }) => {
  const cols = [
    { key: "_no", label: "No" }, { key: "ts", label: "Waktu Masuk", text: (r) => fmtTs(r.ts), render: (r) => fmtTs(r.ts) },
    { key: "name", label: "Nama", cls: "font-semibold" }, { key: "email", label: "Email" },
    { key: "role", label: "Peran", text: (r) => ROLE_LABEL[r.role], render: (r) => ROLE_LABEL[r.role] },
    { key: "device", label: "Perangkat" }, { key: "ip", label: "IP" },
  ];
  return (
    <>
      <div className="flex justify-end mb-2"><ExportBar title="Riwayat Login" columns={cols} rows={rows} testid="login-history-export" /></div>
      <DataTable testid="login-history-table" columns={cols} rows={rows} />
    </>
  );
};

export default function Users() {
  const { user: me, isRoot } = useAuth();
  const [rows, setRows] = useState([]);
  const [hist, setHist] = useState([]);
  const [edit, setEdit] = useState(null);
  const [del, setDel] = useState(null);
  const load = useCallback(() => {
    api.get("/users").then((r) => setRows(r.data));
    api.get("/login-history").then((r) => setHist(r.data));
  }, []);
  useEffect(() => {
    load();
  }, [load]);

  const save = async () => {
    try {
      if (edit.id) await api.put(`/users/${edit.id}`, edit);
      else await api.post("/users", edit);
      toast.success("Pengguna disimpan");
      setEdit(null);
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const remove = async () => {
    try {
      await api.delete(`/users/${del.id}`);
      toast.success("Pengguna dihapus");
      setDel(null);
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const toggleMenu = (k) => setEdit((e) => ({ ...e, menus: e.menus.includes(k) ? e.menus.filter((m) => m !== k) : [...e.menus, k] }));

  const columns = [
    { key: "_no", label: "No" }, { key: "name", label: "Nama", cls: "font-semibold" }, { key: "email", label: "Email" },
    { key: "role", label: "Peran", render: (r) => <span className={`text-xs font-bold ${r.role === "admin_utama" ? "text-amber-700" : "text-slate-700"}`}>{ROLE_LABEL[r.role]}</span> },
    { key: "wilayah", label: "Wilayah" },
    { key: "menus", label: "Akses Menu", render: (r) => (r.role === "admin_utama" ? "Semua menu" : `${r.menus.length} menu`) },
    { key: "active", label: "Status", render: (r) => <span className={r.active ? "text-emerald-700 text-xs font-semibold" : "text-red-600 text-xs font-semibold"}>{r.active ? "Aktif" : "Nonaktif"}</span> },
    { key: "last_login", label: "Login Terakhir", render: (r) => <span className="text-xs">{fmtTs(r.last_login)}<span className="block text-slate-400">{r.last_device || ""}</span></span> },
    ...(isRoot ? [{ key: "aksi", label: "Aksi", render: (r, i) => (
      <div className="flex gap-1">
        <Button size="sm" variant="ghost" onClick={() => setEdit({ ...r, password: "" })} data-testid={`user-edit-btn-${i}`}><Pencil className="h-4 w-4" /></Button>
        {r.id !== me.id && <Button size="sm" variant="ghost" onClick={() => setDel(r)} data-testid={`user-delete-btn-${i}`}><Trash2 className="h-4 w-4 text-red-600" /></Button>}
      </div>
    ) }] : []),
  ];

  return (
    <div>
      <PageHeader title="User" subtitle={`Kelola pengguna, peran, dan akses menu. ${rows.length}/20 pengguna terdaftar.`}
        actions={isRoot && <Button className="bg-emerald-700 hover:bg-emerald-800" disabled={rows.length >= 20} onClick={() => setEdit({ ...blank })} data-testid="user-add-btn"><Plus className="h-4 w-4 mr-1" />Tambah Pengguna</Button>} />
      <Tabs defaultValue="users">
        <TabsList className="mb-4">
          <TabsTrigger value="users" data-testid="tab-users">Daftar Pengguna</TabsTrigger>
          <TabsTrigger value="history" data-testid="tab-login-history">Riwayat Login</TabsTrigger>
        </TabsList>
        <TabsContent value="users"><DataTable testid="users-table" columns={columns} rows={rows} /></TabsContent>
        <TabsContent value="history"><LoginHistoryTable rows={hist} /></TabsContent>
      </Tabs>
      <Dialog open={!!edit} onOpenChange={(o) => !o && setEdit(null)}>
        <DialogContent className="bg-white max-w-2xl max-h-[90vh] overflow-y-auto" data-testid="user-form-dialog">
          <DialogHeader><DialogTitle className="font-heading">{edit?.id ? "Edit Pengguna" : "Tambah Pengguna"}</DialogTitle></DialogHeader>
          {edit && (
            <div className="space-y-4">
              <div className="grid sm:grid-cols-2 gap-3">
                <Field label="Nama"><Input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} data-testid="user-form-name" /></Field>
                <Field label="Email"><Input type="email" value={edit.email} onChange={(e) => setEdit({ ...edit, email: e.target.value })} data-testid="user-form-email" /></Field>
                <Field label={edit.id ? "Sandi Baru (kosongkan jika tetap)" : "Sandi"}><Input type="text" value={edit.password} onChange={(e) => setEdit({ ...edit, password: e.target.value })} data-testid="user-form-password" /></Field>
                <Field label="Peran">
                  <NSelect value={edit.role} onChange={(v) => setEdit({ ...edit, role: v })} testid="user-form-role" disabled={edit.id === me.id}>
                    {Object.entries(ROLE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                  </NSelect>
                </Field>
                <Field label="Wilayah Kerja"><Input value={edit.wilayah} onChange={(e) => setEdit({ ...edit, wilayah: e.target.value })} data-testid="user-form-wilayah" /></Field>
                <Field label="Status Aktif"><div className="h-9 flex items-center"><Switch checked={edit.active} onCheckedChange={(v) => setEdit({ ...edit, active: v })} disabled={edit.id === me.id} data-testid="user-form-active" /></div></Field>
              </div>
              {edit.role !== "admin_utama" && (
                <div>
                  <div className="text-xs font-semibold uppercase text-slate-500 mb-2">Akses Menu</div>
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                    {MENU_LIST.map((m) => (
                      <label key={m.key} className="flex items-center gap-2 text-sm rounded border border-slate-200 px-2 py-1.5 cursor-pointer hover:bg-slate-50">
                        <Checkbox checked={edit.menus.includes(m.key)} onCheckedChange={() => toggleMenu(m.key)} data-testid={`user-menu-${m.key}`} />{m.label}
                      </label>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
          <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={save} data-testid="user-form-save-btn">Simpan</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog open={!!del} onOpenChange={(o) => !o && setDel(null)}>
        <DialogContent className="bg-white max-w-sm">
          <DialogHeader><DialogTitle>Hapus {del?.name}?</DialogTitle></DialogHeader>
          <DialogFooter><Button variant="destructive" onClick={remove} data-testid="user-delete-confirm-btn">Hapus</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
