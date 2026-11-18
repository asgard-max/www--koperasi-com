import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "./ui/dialog";
import { Field, ColorSelect, MoneyInput, NSelect, FeeInput } from "./common";
import { api, errMsg, rp, todayStr, FREQ_LABEL } from "../lib/api";

const calcAmt = (mode, v, base) => (mode === "persen" ? Math.round((base * (Number(v) || 0)) / 100) : Math.round(Number(v) || 0));
const NUM = ["pokok", "bunga_pct", "tenor", "frequency", "adm_mode", "adm_value", "tab_mode", "tab_value", "denda_per_hari"];

const Summary = ({ f, loan }) => {
  const P = Math.round(f.pokok || 0);
  const total = P + Math.round((P * (Number(f.bunga_pct) || 0)) / 100);
  const cair = P - (loan.sisa_lama || 0) - calcAmt(f.adm_mode, f.adm_value, P) - calcAmt(f.tab_mode, f.tab_value, P);
  return (
    <div className="sm:col-span-2 rounded-md bg-slate-50 border p-3 text-xs grid grid-cols-3 gap-2" data-testid="loan-edit-summary">
      <div>Total Utang<div className="font-mono font-bold text-sm">{rp(total)}</div></div>
      <div>Angsuran<div className="font-mono font-bold text-sm">{rp(Math.ceil(total / Math.max(1, Number(f.tenor) || 1)))}</div></div>
      <div>Dana Diterima<div className="font-mono font-bold text-sm">{rp(cair)}</div></div>
    </div>
  );
};

export const LoanEditDialog = ({ loan, onClose, onDone }) => {
  const [f, setF] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!loan) {
      setF(null);
      return;
    }
    api.get("/nasabah").then((r) => {
      const n = r.data.find((x) => x.id === loan.nasabah_id) || {};
      setF({ name: n.name || loan.nasabah_name, nik: n.nik || "", phone: n.phone || loan.phone || "", address: n.address || "", wilayah: n.wilayah || loan.wilayah || "",
        color: loan.color || "", note: loan.note || "", start_date: loan.date, ...Object.fromEntries(NUM.map((k) => [k, loan[k] ?? ""])) });
    });
  }, [loan]);
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e?.target ? e.target.value : e }));
  const save = async () => {
    setBusy(true);
    try {
      await api.put(`/loans/${loan.id}`, { ...f, pokok: Number(f.pokok), bunga_pct: Number(f.bunga_pct), tenor: Number(f.tenor), adm_value: Number(f.adm_value), tab_value: Number(f.tab_value), denda_per_hari: Number(f.denda_per_hari) });
      toast.success("Data pinjaman diperbarui");
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open={!!loan} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-2xl max-h-[92vh] overflow-y-auto" data-testid="loan-edit-dialog">
        <DialogHeader><DialogTitle>Edit Pinjaman</DialogTitle></DialogHeader>
        {f && loan && (
          <div className="grid sm:grid-cols-2 gap-3">
            <Field label="Tanggal Transaksi"><Input type="date" max={todayStr()} value={f.start_date} onChange={set("start_date")} data-testid="loan-edit-date" /></Field>
            <Field label={loan.sisa_lama ? `Pokok Pinjaman (sisa lama ${rp(loan.sisa_lama)})` : "Pokok Pinjaman"}><MoneyInput value={f.pokok} onChange={set("pokok")} testid="loan-edit-pokok" /></Field>
            <Field label="Bunga (%)"><Input type="number" value={f.bunga_pct} onChange={set("bunga_pct")} data-testid="loan-edit-bunga" /></Field>
            <Field label="Tenor (x angsuran)"><Input type="number" min={1} value={f.tenor} onChange={set("tenor")} data-testid="loan-edit-tenor" /></Field>
            <Field label="Frekuensi"><NSelect value={f.frequency} onChange={set("frequency")} testid="loan-edit-frequency">{Object.entries(FREQ_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</NSelect></Field>
            <Field label="Denda / hari"><MoneyInput value={f.denda_per_hari} onChange={set("denda_per_hari")} testid="loan-edit-denda" /></Field>
            <FeeInput label="Biaya Administrasi" mode={f.adm_mode} value={f.adm_value} onMode={set("adm_mode")} onValue={set("adm_value")} testid="loan-edit-adm" />
            <FeeInput label="Potongan Tabungan" mode={f.tab_mode} value={f.tab_value} onMode={set("tab_mode")} onValue={set("tab_value")} testid="loan-edit-tab" />
            <Summary f={f} loan={loan} />
            <Field label="Nama Nasabah"><Input value={f.name} onChange={set("name")} data-testid="loan-edit-name" /></Field>
            <Field label="No. HP"><Input value={f.phone} onChange={set("phone")} data-testid="loan-edit-phone" /></Field>
            <Field label="NIK"><Input value={f.nik} onChange={set("nik")} data-testid="loan-edit-nik" /></Field>
            <Field label="Wilayah"><Input value={f.wilayah} onChange={set("wilayah")} data-testid="loan-edit-wilayah" /></Field>
            <Field label="Alamat" className="sm:col-span-2"><Input value={f.address} onChange={set("address")} data-testid="loan-edit-address" /></Field>
            <Field label="Kode Warna"><ColorSelect value={f.color} onChange={set("color")} testid="loan-edit-color" /></Field>
            <Field label="Catatan"><Input value={f.note} onChange={set("note")} data-testid="loan-edit-note" /></Field>
            <p className="sm:col-span-2 text-[11px] text-slate-500">Pencairan, biaya adm, potongan tabungan, jadwal angsuran dan laporan keuangan dihitung ulang otomatis. Angsuran yang sudah dibayar tetap tercatat.</p>
          </div>
        )}
        <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" disabled={busy || !f} onClick={save} data-testid="loan-edit-save-btn">Simpan Perubahan</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
