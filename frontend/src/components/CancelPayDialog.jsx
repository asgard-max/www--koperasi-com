import React, { useState } from "react";
import { toast } from "sonner";
import { Button } from "./ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "./ui/dialog";
import { api, errMsg, rp, fmtDate } from "../lib/api";

export const CancelPayDialog = ({ pay, onClose, onDone }) => {
  const [busy, setBusy] = useState(false);
  const go = async () => {
    setBusy(true);
    try {
      await api.delete(`/payments/${pay.id}`);
      toast.success("Pembayaran dibatalkan, sisa utang & status pinjaman dikembalikan");
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open={!!pay} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-sm" data-testid="cancel-pay-dialog">
        <DialogHeader><DialogTitle>Batalkan pembayaran?</DialogTitle></DialogHeader>
        {pay && (
          <p className="text-sm text-slate-600">
            Pembayaran {pay.kind === "pelunasan_cepat" ? "pelunasan cepat" : "angsuran"} <b>{pay.nasabah_name}</b> sebesar <b>{rp(pay.amount + (pay.denda || 0))}</b> tanggal {fmtDate(pay.date)} (kwitansi {pay.receipt_no}) akan dibatalkan.
            {pay.lunas && " Status pinjaman yang sudah LUNAS akan kembali AKTIF."} Sisa utang, cashbond dan laporan dihitung ulang otomatis.
          </p>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={onClose} data-testid="cancel-pay-no-btn">Tidak</Button>
          <Button variant="destructive" disabled={busy} onClick={go} data-testid="cancel-pay-yes-btn">Ya, Batalkan</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
