import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { Upload, Save, AlertOctagon, Plus, X } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Switch } from "../components/ui/switch";
import { PageHeader, Panel, Field, FeeInput } from "../components/common";
import { api, errMsg, fmtDate, todayStr } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { ResetUserPanel } from "../components/ResetUserPanel";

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
  const [hol, setHol] = useState("");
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
    save({ logo, nama_koperasi: f.nama_koperasi, alamat: f.alamat, telepon: f.telepon, izin_usaha: f.izin_usaha || "", kode_pos: f.kode_pos || "" });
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
            <div className="grid sm:grid-cols-2 gap-4">
              <Field label="Nomor Izin Usaha"><Input value={f.izin_usaha || ""} onChange={(e) => setF({ ...f, izin_usaha: e.target.value })} disabled={dis} placeholder="Contoh: 123/BH/XII/2026" data-testid="settings-izin-input" /></Field>
              <Field label="Kode Pos"><Input value={f.kode_pos || ""} inputMode="numeric" maxLength={10} onChange={(e) => setF({ ...f, kode_pos: e.target.value.replace(/[^\d]/g, "") })} disabled={dis} placeholder="Contoh: 12345" data-testid="settings-kodepos-input" /></Field>
            </div>
            <div><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={() => save({ nama_koperasi: f.nama_koperasi, alamat: f.alamat, telepon: f.telepon, izin_usaha: f.izin_usaha || "", kode_pos: f.kode_pos || "" })} disabled={dis} data-testid="settings-save-btn"><Save className="h-4 w-4 mr-1" />Simpan</Button></div>
          </div>
        </div>
      </Panel>
      <Panel title="Nilai Standar Biaya Pinjaman">
        <p className="text-sm text-slate-500 mb-4">Bunga, biaya administrasi dan potongan tabungan terisi otomatis di form Pinjaman Baru, dihitung dari pokok pinjaman. Petugas tetap bisa mengubahnya di setiap pengajuan.</p>
        <div className="grid sm:grid-cols-2 gap-5">
          <Field label="Bunga Flat Standar (%)"><Input type="number" step="0.1" min={0} max={100} value={f.def_bunga_pct ?? 0} disabled={dis} onChange={(e) => setF((s) => ({ ...s, def_bunga_pct: e.target.value }))} data-testid="settings-def-bunga" /></Field>
          {[["adm", "Biaya Administrasi"], ["tab", "Potongan Tabungan"]].map(([k, label]) => (
            <FeeInput key={k} label={`${label} Standar`} mode={f[`def_${k}_mode`] || "persen"} value={f[`def_${k}_value`] || 0} disabled={dis} testid={`settings-def-${k}`}
              onMode={(v) => setF((s) => ({ ...s, [`def_${k}_mode`]: v }))} onValue={(v) => setF((s) => ({ ...s, [`def_${k}_value`]: v }))} />
          ))}
        </div>
        <Button className="mt-4 bg-emerald-700 hover:bg-emerald-800" disabled={dis} data-testid="settings-def-save-btn" onClick={() => save({ def_adm_mode: f.def_adm_mode || "persen", def_adm_value: Number(f.def_adm_value) || 0, def_tab_mode: f.def_tab_mode || "persen", def_tab_value: Number(f.def_tab_value) || 0, def_bunga_pct: Number(f.def_bunga_pct) || 0 })}><Save className="h-4 w-4 mr-1" />Simpan Nilai Standar</Button>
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
        <div className="mt-6 pt-5 border-t border-slate-100">
          <h3 className="text-sm font-semibold text-slate-800 mb-1">Hari Libur</h3>
          <p className="text-sm text-slate-500 mb-3">Pada tanggal libur, transaksi petugas dan admin (pencairan, pembayaran, tabungan) ditutup. Admin Utama tetap bisa bertransaksi. Jatuh tempo angsuran harian otomatis melewati hari libur (tidak ditagih dan tidak digabung ke hari berikutnya), jadwal bergeser satu hari tanpa menambah jumlah cicilan. Untuk angsuran mingguan, 2 minggu sekali, 3 minggu sekali, dan bulanan, jatuh tempo di hari libur dipindah ke hari kerja berikutnya.</p>
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Pilih tanggal libur"><Input type="date" value={hol} onChange={(e) => setHol(e.target.value)} disabled={dis} data-testid="settings-holiday-date" /></Field>
            <Button variant="outline" disabled={dis || !hol} data-testid="settings-holiday-add" onClick={() => { const h = [...new Set([...(f.holidays || []), hol])].sort(); setF({ ...f, holidays: h }); setHol(""); save({ holidays: h }); }}><Plus className="h-4 w-4 mr-1" />Tambah Libur</Button>
          </div>
          <div className="flex flex-wrap gap-2 mt-3" data-testid="settings-holiday-list">
            {(f.holidays || []).length === 0 && <span className="text-xs text-slate-400">Belum ada hari libur.</span>}
            {(f.holidays || []).map((h) => (
              <span key={h} className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${h < todayStr() ? "border-slate-200 text-slate-400" : "border-amber-300 bg-amber-50 text-amber-800"}`} data-testid={`settings-holiday-${h}`}>
                {new Date(`${h}T00:00:00`).toLocaleDateString("id-ID", { weekday: "short", day: "numeric", month: "short", year: "numeric" })}
                {!dis && <button type="button" onClick={() => { const x = f.holidays.filter((y) => y !== h); setF({ ...f, holidays: x }); save({ holidays: x }); }} className="hover:text-red-600" data-testid={`settings-holiday-remove-${h}`}><X className="h-3 w-3" /></button>}
              </span>
            ))}
          </div>
        </div>
      </Panel>
      {workspace && (
        <Panel title="Kode Akses Salinan Ini">
          <div className="flex items-end gap-3">
            <Field label="Kode Akses"><Input value={code} onChange={(e) => setCode(e.target.value)} className="font-mono w-56" disabled={dis} data-testid="settings-ws-code-input" /></Field>
            <Button variant="outline" onClick={saveCode} disabled={dis} data-testid="settings-ws-code-save">Simpan Kode</Button>
          </div>
        </Panel>
      )}
      <ResetUserPanel />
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
