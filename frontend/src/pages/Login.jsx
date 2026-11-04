import React, { useState } from "react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Field } from "../components/common";
import { useAuth } from "../context/AuthContext";
import { errMsg } from "../lib/api";

export default function Login() {
  const { login } = useAuth();
  const [f, setF] = useState({ email: "", password: "" });
  const [choose, setChoose] = useState(null);
  const [busy, setBusy] = useState(false);

  const doLogin = async (wsId) => {
    setBusy(true);
    try {
      const opts = await login(f.email, f.password, wsId);
      setChoose(opts);
    } catch (er) {
      toast.error(errMsg(er));
    } finally {
      setBusy(false);
    }
  };
  const submit = (e) => {
    e.preventDefault();
    doLogin();
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#F4F6F3] p-6">
      <div className="w-full max-w-sm bg-white rounded-xl border border-slate-200 shadow-sm p-7">
        <form onSubmit={submit} className="space-y-5 fade-up" data-testid="login-form">
          <h2 className="font-heading text-2xl font-bold text-slate-900">Masuk</h2>
          <Field label="Email"><Input type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} data-testid="login-email-input" className="h-11 bg-white" /></Field>
          <Field label="Sandi"><Input type="password" required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} data-testid="login-password-input" className="h-11 bg-white" /></Field>
          {choose && (
            <div className="space-y-2 rounded-md border border-emerald-200 bg-emerald-50 p-3" data-testid="login-choose-panel">
              <div className="text-xs font-semibold text-emerald-800">Akun ini terdaftar di beberapa proyek. Pilih tujuan:</div>
              {choose.map((c) => (
                <Button key={c.ws_id} type="button" variant="outline" className="w-full justify-start bg-white" onClick={() => doLogin(c.ws_id)} data-testid={`login-choose-${c.ws_id}`}>{c.name}</Button>
              ))}
            </div>
          )}
          <Button type="submit" disabled={busy} className="w-full h-11 bg-emerald-700 hover:bg-emerald-800 text-base" data-testid="login-submit-button">{busy ? "Memproses..." : "Masuk"}</Button>
        </form>
      </div>
    </div>
  );
}
