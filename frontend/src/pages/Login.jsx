import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { KeyRound } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Field } from "../components/common";
import { useAuth } from "../context/AuthContext";
import { api, errMsg } from "../lib/api";

export default function Login() {
  const { login } = useAuth();
  const [brand, setBrand] = useState({ nama_koperasi: "Koperasi", logo: "" });
  const [f, setF] = useState({ email: "", password: "", code: "" });
  const [showCode, setShowCode] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/public/branding").then((r) => setBrand(r.data)).catch(() => {});
  }, []);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await login(f.email, f.password, showCode ? f.code : "");
    } catch (er) {
      toast.error(errMsg(er));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-[1.1fr_1fr] bg-[#F4F6F3]">
      <div className="hidden lg:flex flex-col justify-between bg-[#0B1A14] text-white p-12 relative overflow-hidden">
        <div className="absolute -right-32 -top-32 h-96 w-96 rounded-full border-[60px] border-emerald-700/30" />
        <div className="absolute -left-20 bottom-10 h-64 w-64 rounded-full border-[40px] border-amber-500/10" />
        <div className="flex items-center gap-3 relative">
          {brand.logo ? <img src={brand.logo} alt="logo" className="h-12 w-12 rounded bg-white p-1 object-contain" /> : <div className="h-12 w-12 rounded bg-emerald-600 grid place-items-center font-heading font-black text-xl">K</div>}
          <span className="font-heading text-xl font-bold">{brand.nama_koperasi}</span>
        </div>
        <div className="relative">
          <h1 className="font-heading text-5xl font-black leading-[1.05] tracking-tight">Catat setiap rupiah.<br /><span className="text-emerald-400">Pantau setiap petugas.</span></h1>
          <p className="mt-5 text-slate-400 max-w-md">Pinjaman, angsuran harian–mingguan–bulanan, cashbond, tabungan, dan laporan keuangan dalam satu sistem yang tersinkron.</p>
        </div>
        <div className="text-xs text-slate-500 relative">Akses hanya untuk pengguna yang didaftarkan Admin Utama.</div>
      </div>
      <div className="flex items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm space-y-5 fade-up" data-testid="login-form">
          <div className="lg:hidden flex items-center gap-2 mb-4">
            {brand.logo && <img src={brand.logo} alt="logo" className="h-10 w-10 object-contain" />}
            <span className="font-heading text-lg font-bold">{brand.nama_koperasi}</span>
          </div>
          <div>
            <h2 className="font-heading text-3xl font-bold text-slate-900">Masuk</h2>
            <p className="text-sm text-slate-500 mt-1">Gunakan email dan sandi yang didaftarkan Admin Utama.</p>
          </div>
          <Field label="Email"><Input type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} data-testid="login-email-input" className="h-11 bg-white" /></Field>
          <Field label="Sandi"><Input type="password" required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} data-testid="login-password-input" className="h-11 bg-white" /></Field>
          {showCode ? (
            <Field label="Kode Akses Salinan Proyek"><Input value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} data-testid="login-access-code-input" className="h-11 bg-white font-mono" placeholder="Kosongkan untuk proyek utama" /></Field>
          ) : (
            <button type="button" onClick={() => setShowCode(true)} className="text-xs font-semibold text-emerald-700 flex items-center gap-1 hover:underline" data-testid="login-show-code-btn"><KeyRound className="h-3.5 w-3.5" />Masuk ke salinan proyek</button>
          )}
          <Button type="submit" disabled={busy} className="w-full h-11 bg-emerald-700 hover:bg-emerald-800 text-base" data-testid="login-submit-button">{busy ? "Memproses..." : "Masuk"}</Button>
        </form>
      </div>
    </div>
  );
}
