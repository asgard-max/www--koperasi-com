import React, { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { UserPlus, Users } from "lucide-react";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "./ui/dialog";
import { Field, NSelect, MoneyInput, ColorSelect, ColorBadge } from "./common";
import { api, errMsg, rp, todayStr, FREQ_LABEL, KIND_LABEL } from "../lib/api";
import { useAuth } from "../context/AuthContext";

const calcAmt = (mode, v, base) => (mode === "persen" ? Math.round((base * (Number(v) || 0)) / 100) : Math.round(Number(v) || 0));

const FeeInput = ({ label, mode, value, onMode, onValue, testid }) => (
  <Field label={label}>
    <div className="flex gap-2">
      <NSelect value={mode} onChange={onMode} testid={`${testid}-mode`} className="w-32 shrink-0">
        <option value="persen">Persen %</option>
        <option value="nominal">Nominal Rp</option>
      </NSelect>
      {mode === "persen" ? (
        <Input type="number" step="0.1" value={value} onChange={(e) => onValue(e.target.value)} data-testid={`${testid}-value`} />
      ) : (
        <MoneyInput value={value} onChange={onValue} testid={`${testid}-value`} />
      )}
    </div>
  </Field>
);

const NewNasabahFields = ({ nb, setNb, users, isRoot }) => (
  <div className="grid sm:grid-cols-2 gap-x-5 gap-y-4 rounded-lg border border-emerald-200 bg-emerald-50/40 p-4 md:p-5">
    <Field label="Nama Nasabah *"><Input value={nb.name} onChange={(e) => setNb({ ...nb, name: e.target.value })} data-testid="new-nasabah-name" /></Field>
    <Field label="No. WhatsApp"><Input value={nb.phone} onChange={(e) => setNb({ ...nb, phone: e.target.value })} placeholder="08xxxxxxxxxx" data-testid="new-nasabah-phone" /></Field>
    <Field label="NIK"><Input value={nb.nik} onChange={(e) => setNb({ ...nb, nik: e.target.value })} data-testid="new-nasabah-nik" /></Field>
    <Field label="Wilayah"><Input value={nb.wilayah} onChange={(e) => setNb({ ...nb, wilayah: e.target.value })} data-testid="new-nasabah-wilayah" /></Field>
    <Field label="Alamat" className="sm:col-span-2"><Input value={nb.address} onChange={(e) => setNb({ ...nb, address: e.target.value })} data-testid="new-nasabah-address" /></Field>
    {isRoot && (
      <Field label="Petugas Pengelola" className="sm:col-span-2">
        <NSelect value={nb.petugas_id} onChange={(v) => setNb({ ...nb, petugas_id: v })} testid="new-nasabah-petugas">
          <option value="">Saya sendiri</option>
          {users.map((u) => <option key={u.id} value={u.id}>{u.name}{u.wilayah ? ` — ${u.wilayah}` : ""}</option>)}
        </NSelect>
      </Field>
    )}
  </div>
);

const Preview = ({ c, prev }) => (
  <div className="rounded-lg bg-[#0B1A14] text-slate-200 p-5 space-y-2.5 text-sm" data-testid="loan-preview">
    <div className="text-[11px] uppercase tracking-widest text-emerald-400 font-bold mb-2">Rincian Perhitungan</div>
    {[
      ["Pokok Pinjaman", c.P],
      ["Total Bunga", c.bunga],
      ["Total Utang", c.total],
      [prev ? "Adm (dari pokok baru)" : "Biaya Administrasi", -c.adm],
      [prev ? "Tabungan (dari pokok baru)" : "Potongan Tabungan", -c.tab],
      ...(prev ? [["Pelunasan Sisa Utang Lama", -c.sisaLama]] : []),
    ].map(([k, v]) => (
      <div key={k} className="flex justify-between gap-3"><span>{k}</span><span className="font-mono whitespace-nowrap">{rp(v)}</span></div>
    ))}
    <div className="flex justify-between border-t border-white/10 pt-2"><span>Angsuran / periode</span><span className="font-mono text-amber-300 font-bold" data-testid="preview-angsuran">{rp(c.angsuran)}</span></div>
    <div className="flex justify-between text-base"><span className="font-semibold">Dana Diterima Nasabah</span><span className="font-mono text-emerald-300 font-bold" data-testid="preview-cair">{rp(c.cair)}</span></div>
  </div>
);

const blank = (mode, uid, s = {}) => ({
  nasabah_id: "", pokok: 0, bunga_pct: 0, tenor: 1, frequency: "harian", adm_mode: s.def_adm_mode || "persen", adm_value: s.def_adm_value || 0,
  tab_mode: s.def_tab_mode || "persen", tab_value: s.def_tab_value || 0, denda_per_hari: 0, start_date: todayStr(), color: "", source: mode === "cashbond" ? "cashbond" : "kas",
  cashbond_petugas_id: uid, note: "",
});
const blankNb = { name: "", nik: "", phone: "", address: "", wilayah: "", petugas_id: "" };

export default function LoanForm({ mode = "pinjaman", prev, onDone }) {
  const { user, isRoot, settings } = useAuth();
  const [nasabah, setNasabah] = useState([]);
  const [users, setUsers] = useState([]);
  const [periods, setPeriods] = useState([]);
  const [isNew, setIsNew] = useState(true);
  const [nb, setNb] = useState(blankNb);
  const [f, setF] = useState(() => (prev ? { ...blank(mode, user.id), bunga_pct: prev.bunga_pct, frequency: prev.frequency, tenor: prev.tenor, adm_mode: prev.adm_mode, adm_value: prev.adm_value, tab_mode: prev.tab_mode, tab_value: prev.tab_value, denda_per_hari: prev.denda_per_hari } : blank(mode, user.id, settings || {})));
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v }));

  useEffect(() => {
    if (!prev) api.get("/nasabah").then((r) => setNasabah(r.data));
    api.get("/users/lite").then((r) => setUsers(r.data));
    api.get("/cashbond/periods").then((r) => setPeriods(r.data.filter((p) => p.status === "open"))).catch(() => {});
  }, [prev]);

  const c = useMemo(() => {
    const P = Math.round(f.pokok || 0);
    const sisaLama = prev ? prev.sisa : 0;
    const bunga = Math.round((P * (Number(f.bunga_pct) || 0)) / 100);
    const total = P + bunga;
    const tenor = Math.max(1, Number(f.tenor) || 1);
    const base = Math.max(0, P - sisaLama);
    const adm = calcAmt(f.adm_mode, f.adm_value, P);
    const tab = calcAmt(f.tab_mode, f.tab_value, P);
    return { P, sisaLama, bunga, total, angsuran: Math.ceil(total / tenor), base, adm, tab, cair: base - adm - tab };
  }, [f, prev]);

  const cbPeriod = periods.find((p) => p.petugas_id === f.cashbond_petugas_id);
  const needColor = mode !== "pinjaman";

  const validate = () => {
    if (mode !== "topup" && isNew && !nb.name.trim()) return "Nama nasabah wajib diisi";
    if (mode !== "topup" && !isNew && !f.nasabah_id) return "Pilih nasabah";
    if (!c.P) return "Isi jumlah pinjaman";
    if (prev && c.P <= prev.sisa) return "Pinjaman top up harus lebih besar dari sisa utang lama";
    if (c.cair < 0) return "Biaya melebihi dana yang dicairkan";
    if (needColor && !f.color) return "Pilih kode warna terlebih dahulu";
    if (f.source === "cashbond" && !cbPeriod) return "Petugas belum memiliki periode cashbond aktif";
    return null;
  };

  const submit = async () => {
    setBusy(true);
    try {
      const body = { ...f, kind: mode === "cashbond" ? "cashbond" : "pinjaman", tenor: Number(f.tenor), bunga_pct: Number(f.bunga_pct), adm_value: Number(f.adm_value), tab_value: Number(f.tab_value) };
      if (mode !== "topup") {
        if (isNew) {
          body.new_nasabah = { ...nb, petugas_id: nb.petugas_id || null };
          body.nasabah_id = null;
        }
      }
      const { data } = prev ? await api.post(`/loans/${prev.id}/topup`, body) : await api.post("/loans", body);
      toast.success(`${KIND_LABEL[data.kind]} berhasil dicairkan: ${rp(data.cair)}`);
      setConfirm(false);
      setF(blank(mode, user.id, settings || {}));
      setNb(blankNb);
      onDone && onDone(data);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid lg:grid-cols-[1fr_360px] gap-6 lg:gap-8" data-testid={`loan-form-${mode}`}>
      <div className="space-y-6">
        {mode !== "topup" && (
          <div className="space-y-4">
            <div className="inline-flex rounded-md border border-slate-200 p-0.5 bg-slate-50">
              <button type="button" onClick={() => setIsNew(true)} data-testid="toggle-new-nasabah" className={`px-4 py-2 text-xs font-semibold rounded flex items-center gap-1.5 transition-colors ${isNew ? "bg-emerald-700 text-white" : "text-slate-600"}`}><UserPlus className="h-3.5 w-3.5" />Nasabah Baru</button>
              <button type="button" onClick={() => setIsNew(false)} data-testid="toggle-existing-nasabah" className={`px-4 py-2 text-xs font-semibold rounded flex items-center gap-1.5 transition-colors ${!isNew ? "bg-emerald-700 text-white" : "text-slate-600"}`}><Users className="h-3.5 w-3.5" />Nasabah Terdaftar</button>
            </div>
            {isNew ? (
              <NewNasabahFields nb={nb} setNb={setNb} users={users} isRoot={isRoot} />
            ) : (
              <Field label="Pilih Nasabah">
                <NSelect value={f.nasabah_id} onChange={set("nasabah_id")} testid="loan-nasabah-select">
                  <option value="">— Pilih nasabah —</option>
                  {nasabah.map((n) => <option key={n.id} value={n.id}>{n.name}{n.pinjaman_aktif ? ` (sisa ${rp(n.sisa_utang)})` : ""}</option>)}
                </NSelect>
              </Field>
            )}
          </div>
        )}
        {prev && (
          <div className="rounded-md bg-amber-50 border border-amber-200 p-3 text-sm" data-testid="topup-prev-info">
            Top up untuk <b>{prev.nasabah_name}</b> — sisa utang lama <b className="font-mono">{rp(prev.sisa)}</b> akan otomatis dilunasi.
          </div>
        )}
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-x-5 gap-y-5">
          <Field label="Jumlah Pinjaman"><MoneyInput value={f.pokok} onChange={set("pokok")} testid="loan-pokok" /></Field>
          <Field label="Bunga Flat (%)"><Input type="number" step="0.1" value={f.bunga_pct} onChange={(e) => set("bunga_pct")(e.target.value)} data-testid="loan-bunga" /></Field>
          <Field label="Jenis Angsuran">
            <NSelect value={f.frequency} onChange={set("frequency")} testid="loan-frequency">
              {Object.entries(FREQ_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </NSelect>
          </Field>
          <Field label="Tenor (x angsuran)"><Input type="number" min="1" value={f.tenor} onChange={(e) => set("tenor")(e.target.value)} data-testid="loan-tenor" /></Field>
          <Field label="Tanggal Transaksi / Peminjaman"><Input type="date" max={todayStr()} value={f.start_date} onChange={(e) => set("start_date")(e.target.value)} data-testid="loan-start-date" /></Field>
          <Field label="Denda / Hari Terlambat"><MoneyInput value={f.denda_per_hari} onChange={set("denda_per_hari")} testid="loan-denda" /></Field>
          <FeeInput label="Biaya Administrasi" mode={f.adm_mode} value={f.adm_value} onMode={set("adm_mode")} onValue={set("adm_value")} testid="loan-adm" />
          <FeeInput label="Potongan Tabungan" mode={f.tab_mode} value={f.tab_value} onMode={set("tab_mode")} onValue={set("tab_value")} testid="loan-tab" />
          {needColor && <Field label="Kode Warna *"><ColorSelect value={f.color} onChange={set("color")} testid="loan-color" /></Field>}
          {mode !== "cashbond" && (
            <Field label="Sumber Dana">
              <NSelect value={f.source} onChange={set("source")} testid="loan-source">
                <option value="kas">Kas / Modal Petugas</option>
                <option value="cashbond">Potong Cashbond Petugas</option>
              </NSelect>
            </Field>
          )}
          {f.source === "cashbond" && (
            <Field label="Cashbond Petugas">
              <NSelect value={f.cashbond_petugas_id} onChange={set("cashbond_petugas_id")} testid="loan-cashbond-petugas" disabled={!isRoot}>
                {(isRoot ? users : [user]).map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
              </NSelect>
              <div className="text-[11px] text-slate-500 mt-1" data-testid="cashbond-sisa-info">{cbPeriod ? `Periode #${cbPeriod.period_no} — sisa ${rp(cbPeriod.sisa)}` : "Tidak ada periode cashbond aktif"}</div>
            </Field>
          )}
          <Field label="Catatan" className="sm:col-span-2 lg:col-span-3"><Input value={f.note} onChange={(e) => set("note")(e.target.value)} data-testid="loan-note" /></Field>
        </div>
      </div>
      <div className="space-y-4 lg:sticky lg:top-4 self-start">
        <Preview c={c} prev={prev} />
        <Button className="w-full bg-emerald-700 hover:bg-emerald-800 h-11" onClick={() => { const er = validate(); if (er) return toast.error(er); setConfirm(true); }} data-testid="loan-submit-btn">
          {mode === "topup" ? "Ajukan Top Up" : mode === "cashbond" ? "Ajukan Cashbond" : "Ajukan Pinjaman"}
        </Button>
      </div>
      <Dialog open={confirm} onOpenChange={setConfirm}>
        <DialogContent className="bg-white max-w-md" data-testid="loan-confirm-dialog">
          <DialogHeader><DialogTitle className="font-heading">Konfirmasi Pencairan</DialogTitle></DialogHeader>
          <div className="text-sm space-y-1">
            <div>Nasabah: <b>{prev ? prev.nasabah_name : isNew ? nb.name : nasabah.find((n) => n.id === f.nasabah_id)?.name}</b></div>
            {needColor && <div className="flex items-center gap-2">Kode warna: <ColorBadge v={f.color} /></div>}
            <div>Angsuran: <b className="font-mono">{rp(c.angsuran)}</b> × {f.tenor} ({FREQ_LABEL[f.frequency]})</div>
            <div>Dana diterima: <b className="font-mono text-emerald-700">{rp(c.cair)}</b></div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirm(false)} data-testid="loan-confirm-cancel">Batal</Button>
            <Button className="bg-emerald-700 hover:bg-emerald-800" disabled={busy} onClick={submit} data-testid="loan-confirm-btn">{busy ? "Memproses..." : "Konfirmasi"}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
