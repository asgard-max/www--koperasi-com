import React from "react";
import { Printer, Download, MessageCircle } from "lucide-react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "./ui/dialog";
import { Button } from "./ui/button";
import { useAuth } from "../context/AuthContext";
import { downloadReceipt, printReceipt, shareWhatsApp } from "../lib/receipt";

export default function ReceiptDialog({ receipt, onClose }) {
  const { settings } = useAuth();
  if (!receipt) return null;
  return (
    <Dialog open={!!receipt} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-sm" data-testid="receipt-dialog">
        <DialogHeader><DialogTitle className="font-heading">Kwitansi</DialogTitle></DialogHeader>
        <div className="rounded-md border border-dashed border-slate-300 p-4 bg-slate-50">
          <div className="text-center">
            {settings?.logo && <img src={settings.logo} alt="logo" className="h-10 w-10 object-contain mx-auto mb-1" />}
            <div className="font-heading font-bold" data-testid="receipt-koperasi">{settings?.nama_koperasi}</div>
            <div className="text-[11px] text-slate-600 leading-snug mt-0.5" data-testid="receipt-identity">
              {(settings?.alamat || settings?.kode_pos) && <div>{[settings?.alamat, settings?.kode_pos && `Kode Pos ${settings.kode_pos}`].filter(Boolean).join(", ")}</div>}
              {settings?.telepon && <div>Telp: {settings.telepon}</div>}
              {settings?.izin_usaha && <div>No. Izin Usaha: {settings.izin_usaha}</div>}
            </div>
            <div className="text-xs font-semibold mt-2">{receipt.title}</div>
            <div className="text-[11px] text-slate-500" data-testid="receipt-no">No: {receipt.no}</div>
          </div>
          <div className="mt-3 space-y-1 text-sm">
            {receipt.rows.map(([k, v]) => (
              <div key={k} className="flex justify-between gap-4"><span className="text-slate-500">{k}</span><span className="font-mono font-semibold text-right">{v}</span></div>
            ))}
          </div>
          {receipt.stamp && <div className="mt-3 text-center font-heading text-2xl font-black text-emerald-600 tracking-widest" data-testid="receipt-stamp">{receipt.stamp}</div>}
        </div>
        <div className="grid grid-cols-3 gap-2">
          <Button variant="outline" onClick={() => printReceipt(receipt, settings)} data-testid="receipt-print-btn"><Printer className="h-4 w-4 mr-1" />Cetak</Button>
          <Button variant="outline" onClick={() => downloadReceipt(receipt, settings)} data-testid="receipt-download-btn"><Download className="h-4 w-4 mr-1" />PDF</Button>
          <Button className="bg-[#25D366] hover:bg-[#1ebe5a] text-white" onClick={() => shareWhatsApp(receipt, settings)} data-testid="receipt-whatsapp-btn"><MessageCircle className="h-4 w-4 mr-1" />WA</Button>
        </div>
        <p className="text-[11px] text-slate-500">Tombol WA mengunduh PDF kwitansi lalu membuka chat WhatsApp nasabah — lampirkan file PDF tersebut di chat.</p>
      </DialogContent>
    </Dialog>
  );
}
