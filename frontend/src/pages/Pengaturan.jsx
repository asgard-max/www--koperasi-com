import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { Upload, Save, AlertOctagon } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Switch } from "../components/ui/switch";
import { PageHeader, Field, Panel, NSelect, MoneyInput } from "../components/common";
import { api, errMsg, fmtDate } from "../lib/api";
import { useAuth } from "../context/AuthContext";

const resizeImage = (file) =>
  new Promise((res, rej) => {
    const rd = new FileReader();
    rd.onload = () => {
      const img = new Image();
      img.onload = () => {
        const s = Math.min(1, 256 / Math.max(img.width, img.height));
        const c = document.createElement("canvas");
        c.width = img.width * s;
        c.height = img.height * s;
        c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
        res(c.toDataURL("image/png"));
      };
      img.onerror = rej;
      img.src = rd.result;
    };
    rd.readAsDataURL(file);
  });

export default function Pengaturan() {
  const { settings, workspace, reload, isRoot } = useAuth();
  const [f, setF] = useState(settings);
  const [code, setCode] = useState(workspace?.access_code || "");
  const [reset, setReset] = useState("");
  useEffect(() => {
    setF(settings);
  }, [settings]);

  const save = async (patch) => {
    try {
      await api.put("/settings", patch || f);
      toast.success("Pengaturan disimpan");
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const onLogo = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const logo = await resizeImage(file);
    setF({ ...f, logo });
    save({ logo, nama_koperasi: f.nama_koperasi, alamat: f.alamat, telepon: f.telepon });
  };
  const saveCode = async () => {
    try {
      await api.put(`/workspaces/${workspace.id}`, { access_code: code });
      toast.success("Kode akses salinan diperbarui");
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const doReset = async () => {
    try {
      await api.post("/settings/reset", { confirm: reset });
      toast.success("Semua data & pengaturan direset");
      setReset("");
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  if (!f) return null;
  const dis = !isRoot;

  return (
    <div className="space-y-5 max-w-4xl">
      <PageHeader title="Pengaturan" subtitle={dis ? "Hanya Admin Utama yang dapat mengubah pengaturan." : "Identitas koperasi, logo, jadwal operasional, dan reset data."} />
      <Panel title="Identitas Koperasi">
        <div className="grid md:grid-cols-[160px_1fr] gap-5">
          <div className="space-y-2">
            <div className="h-36 w-36 rounded-lg border-2 border-dashed border-slate-300 grid place-items-center bg-slate-50 overflow-hidden" data-testid="settings-logo-preview">
              {f.logo ? <img src={f.logo} alt="logo" className="h-full w-full object-contain" /> : <span className="text-xs text-slate-400">Belum ada logo</span>}
            </div>
            <label className={`inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 ${dis ? "opacity-50" : "cursor-pointer hover:underline"}`}>
              <Upload className="h-3.5 w-3.5" />Ganti logo
              <input type="file" accept="image/*" className="hidden" onChange={onLogo} disabled={dis} data-testid="settings-logo-input" />
            </label>
            {f.logo && !dis && <button className="block text-xs text-red-600 hover:underline" onClick={() => { setF({ ...f, logo: "" }); save({ logo: "" }); }} data-testid="settings-logo-remove">Hapus logo</button>}
          </div>
          <div className="grid sm:grid-cols-2 gap-3 content-start">
            <Field label="Nama Koperasi" className="sm:col-span-2"><Input value={f.nama_koperasi} onChange={(e) => setF({ ...f, nama_koperasi: e.target.value })} disabled={dis} data-testid="settings-name-input" /></Field>
            <Field label="Alamat"><Input value={f.alamat} onChange={(e) => setF({ ...f, alamat: e.target.value })} disabled={dis} data-testid="settings-address-input" /></Field>
            <Field label="Telepon"><Input value={f.telepon} onChange={(e) => setF({ ...f, telepon: e.target.value })} disabled={dis} data-testid="settings-phone-input" /></Field>
            <div><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={() => save({ nama_koperasi: f.nama_koperasi, alamat: f.alamat, telepon: f.telepon })} disabled={dis} data-testid="settings-save-btn"><Save className="h-4 w-4 mr-1" />Simpan</Button></div>
          </div>
        </div>
      </Panel>
      <Panel title="Nilai Standar Biaya Pinjaman">
        <p className="text-sm text-slate-500 mb-4">Terisi otomatis di form Pinjaman Baru dan Cashbond Nasabah, dihitung dari pokok pinjaman. Petugas tetap bisa mengubahnya di setiap pengajuan.</p>
        <div className="grid sm:grid-cols-2 gap-5">
          {[["adm", "Biaya Administrasi"], ["tab", "Potongan Tabungan"]].map(([k, label]) => (
            <Field key={k} label={`${label} Standar`}>
              <div className="flex gap-2">
                <NSelect value={f[`def_${k}_mode`] || "persen"} onChange={(v) => setF({ ...f, [`def_${k}_mode`]: v })} disabled={dis} testid={`settings-def-${k}-mode`} className="w-32 shrink-0">
                  <option value="persen">Persen %</option>
                  <option value="nominal">Nominal Rp</option>
                </NSelect>
                {(f[`def_${k}_mode`] || "persen") === "persen" ? (
                  <Input type="number" step="0.1" min="0" value={f[`def_${k}_value`] ?? 0} onChange={(e) => setF({ ...f, [`def_${k}_value`]: e.target.value })} disabled={dis} data-testid={`settings-def-${k}-value`} />
                ) : (
                  <MoneyInput value={f[`def_${k}_value`] || 0} onChange={(v) => setF({ ...f, [`def_${k}_value`]: v })} testid={`settings-def-${k}-value`} />
                )}
              </div>
            </Field>
          ))}
        </div>
        <Button className="mt-4 bg-emerald-700 hover:bg-emerald-800" disabled={dis} data-testid="settings-def-save-btn" onClick={() => save({ def_adm_mode: f.def_adm_mode || "persen", def_adm_value: Number(f.def_adm_value) || 0, def_tab_mode: f.def_tab_mode || "persen", def_tab_value: Number(f.def_tab_value) || 0 })}><Save className="h-4 w-4 mr-1" />Simpan Nilai Standar</Button>
      </Panel>
      <Panel title="Jadwal Operasional">
        <p className="text-sm text-slate-500 mb-3">Jika diaktifkan, transaksi (pencairan, pembayaran, tabungan) hanya dapat dilakukan di antara tanggal berikut.</p>
        <div className="flex flex-wrap items-end gap-4">
          <Field label="Aktifkan"><div className="h-9 flex items-center"><Switch checked={!!f.op_enabled} onCheckedChange={(v) => setF({ ...f, op_enabled: v })} disabled={dis} data-testid="settings-op-switch" /></div></Field>
          <Field label="Dari tanggal"><Input type="date" value={f.op_start} onChange={(e) => setF({ ...f, op_start: e.target.value })} disabled={dis} data-testid="settings-op-start" /></Field>
          <Field label="Sampai tanggal"><Input type="date" value={f.op_end} onChange={(e) => setF({ ...f, op_end: e.target.value })} disabled={dis} data-testid="settings-op-end" /></Field>
          <Button variant="outline" onClick={() => save({ op_enabled: !!f.op_enabled, op_start: f.op_start, op_end: f.op_end })} disabled={dis} data-testid="settings-op-save-btn">Simpan Jadwal</Button>
        </div>
        {settings.op_enabled && <p className="text-xs text-emerald-700 mt-2" data-testid="settings-op-status">Aktif: {fmtDate(settings.op_start)} s/d {fmtDate(settings.op_end)}</p>}
      </Panel>
      {workspace && (
        <Panel title="Kode Akses Salinan Ini">
          <div className="flex items-end gap-3">
            <Field label="Kode Akses"><Input value={code} onChange={(e) => setCode(e.target.value)} className="font-mono w-56" disabled={dis} data-testid="settings-ws-code-input" /></Field>
            <Button variant="outline" onClick={saveCode} disabled={dis} data-testid="settings-ws-code-save">Simpan Kode</Button>
          </div>
        </Panel>
      )}
      {isRoot && (
        <Panel title="Reset Data & Pengaturan" className="border-red-200">
          <div className="flex items-start gap-3 text-sm text-red-700 mb-3"><AlertOctagon className="h-5 w-5 shrink-0" />Menghapus seluruh nasabah, pinjaman, pembayaran, tabungan, modal, cashbond, laporan, riwayat login dan mengembalikan pengaturan ke awal. Akun pengguna tetap ada. Tindakan ini tidak dapat dibatalkan.</div>
          <div className="flex items-end gap-3">
            <Field label="Ketik RESET untuk konfirmasi"><Input value={reset} onChange={(e) => setReset(e.target.value)} className="w-56" data-testid="settings-reset-input" /></Field>
            <Button variant="destructive" disabled={reset !== "RESET"} onClick={doReset} data-testid="settings-reset-btn">Reset Semua</Button>
          </div>
        </Panel>
      )}
    </div>
  );
}
