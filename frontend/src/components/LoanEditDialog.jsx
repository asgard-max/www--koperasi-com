import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "./ui/dialog";
import { Field, ColorSelect } from "./common";
import { api, errMsg } from "../lib/api";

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
      setF({ name: n.name || loan.nasabah_name, nik: n.nik || "", phone: n.phone || loan.phone || "", address: n.address || "", wilayah: n.wilayah || loan.wilayah || "", color: loan.color || "", note: loan.note || "" });
    });
  }, [loan]);
  const set = (k) => (e) => setF({ ...f, [k]: e.target ? e.target.value : e });
  const save = async () => {
    setBusy(true);
    try {
      await api.put(`/loans/${loan.id}/info`, f);
      toast.success("Data nasabah & pinjaman diperbarui");
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open={!!loan} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-lg" data-testid="loan-edit-dialog">
        <DialogHeader><DialogTitle>Edit Data Nasabah & Pinjaman</DialogTitle></DialogHeader>
        {f && (
          <div className="grid sm:grid-cols-2 gap-3">
            <Field label="Nama Nasabah"><Input value={f.name} onChange={set("name")} data-testid="loan-edit-name" /></Field>
            <Field label="NIK"><Input value={f.nik} onChange={set("nik")} data-testid="loan-edit-nik" /></Field>
            <Field label="No. HP"><Input value={f.phone} onChange={set("phone")} data-testid="loan-edit-phone" /></Field>
            <Field label="Wilayah"><Input value={f.wilayah} onChange={set("wilayah")} data-testid="loan-edit-wilayah" /></Field>
            <Field label="Alamat" className="sm:col-span-2"><Input value={f.address} onChange={set("address")} data-testid="loan-edit-address" /></Field>
            <Field label="Kode Warna"><ColorSelect value={f.color} onChange={set("color")} testid="loan-edit-color" /></Field>
            <Field label="Catatan"><Input value={f.note} onChange={set("note")} data-testid="loan-edit-note" /></Field>
            <p className="sm:col-span-2 text-[11px] text-slate-500">Nominal pinjaman (pokok, bunga, tenor) tidak bisa diubah. Jika salah, hapus pinjaman lalu ajukan ulang.</p>
          </div>
        )}
        <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" disabled={busy || !f} onClick={save} data-testid="loan-edit-save-btn">Simpan</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
