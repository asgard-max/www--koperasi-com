import React, { useCallback, useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, CheckCircle2 } from "lucide-react";
import { Button } from "../components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { PageHeader, DataTable, Stat, Panel, ExportBar } from "../components/common";
import { api, errMsg, rp, fmtDate, fmtTs, KIND_LABEL } from "../lib/api";
import { useAuth } from "../context/AuthContext";

export default function CashbondDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const { isRoot } = useAuth();
  const [p, setP] = useState(null);
  const [ask, setAsk] = useState(false);
  const load = useCallback(() => api.get(`/cashbond/periods/${id}`).then((r) => setP(r.data)), [id]);
  useEffect(() => {
    load();
  }, [load]);

  const confirm = async () => {
    try {
      await api.post(`/cashbond/periods/${id}/confirm`);
      toast.success("Laporan cashbond dikonfirmasi sesuai");
      setAsk(false);
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };

  if (!p) return <div className="text-slate-500">Memuat...</div>;
  const columns = [
    { key: "_no", label: "No" },
    { key: "date", label: "Tanggal", text: (r) => `${fmtDate(r.date)} ${r.time}`, render: (r) => `${fmtDate(r.date)} ${r.time}` },
    { key: "nasabah_name", label: "Nama Nasabah", cls: "font-semibold" },
    { key: "kind", label: "Jenis", text: (r) => KIND_LABEL[r.kind], render: (r) => KIND_LABEL[r.kind] },
    { key: "input_by", label: "Input oleh" },
    { key: "amount", label: "Jumlah Dicairkan", money: true },
    { key: "sisa", label: "Sisa Saldo", money: true, cls: "font-bold" },
  ];
  const footer = [
    { label: "Modal Cashbond", cells: { sisa: p.modal }, money: true },
    { label: "Total Dicairkan", cells: { amount: p.used }, money: true },
    { label: "Sisa Saldo Terakhir", cells: { sisa: p.sisa }, money: true },
  ];
  return (
    <div>
      <Button variant="ghost" onClick={() => nav("/cashbond-petugas")} className="mb-2" data-testid="cashbond-back-btn"><ArrowLeft className="h-4 w-4 mr-1" />Kembali</Button>
      <PageHeader title={`Cashbond ${p.petugas_name} — Periode #${p.period_no}`} subtitle={`Mulai ${fmtDate(p.start_date)} · ${p.status === "open" ? "Berjalan" : `Dikonfirmasi oleh ${p.confirmed_by} pada ${fmtTs(p.confirmed_at)}`}`}
        actions={<>
          <ExportBar title={`Rincian Cashbond ${p.petugas_name} Periode ${p.period_no}`} columns={columns} rows={p.usage} footer={footer} testid="cashbond-detail-export" />
          {isRoot && p.status === "open" && <Button className="bg-emerald-700 hover:bg-emerald-800" onClick={() => setAsk(true)} data-testid="cashbond-confirm-btn"><CheckCircle2 className="h-4 w-4 mr-1" />Konfirmasi Laporan Sesuai</Button>}
        </>} />
      <div className="grid sm:grid-cols-3 gap-4 mb-5">
        <Stat label="Modal Cashbond" value={rp(p.modal)} testid="cb-modal" />
        <Stat label="Total Dicairkan" value={rp(p.used)} testid="cb-used" />
        <Stat label="Sisa Saldo" value={rp(p.sisa)} testid="cb-sisa" />
      </div>
      <Panel title="Rincian Penggunaan Cashbond" className="mb-5">
        <DataTable testid="cashbond-usage-table" columns={columns} rows={p.usage} footer={footer} empty="Belum ada pencairan dari cashbond ini" />
      </Panel>
      <Panel title="Riwayat Setoran Modal">
        <DataTable testid="cashbond-setoran-table" rows={p.setoran || []} columns={[
          { key: "_no", label: "No" }, { key: "date", label: "Tanggal", render: (r) => `${fmtDate(r.date)} ${r.time}` },
          { key: "input_by", label: "Input oleh" }, { key: "note", label: "Catatan" }, { key: "amount", label: "Jumlah", money: true },
        ]} footer={[{ label: "Total", cells: { amount: p.modal } }]} />
      </Panel>
      <Dialog open={ask} onOpenChange={setAsk}>
        <DialogContent className="bg-white max-w-sm">
          <DialogHeader><DialogTitle>Konfirmasi laporan cashbond?</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-600">Periode ini akan ditutup sebagai catatan. Saldo cashbond {p.petugas_name} tetap berjalan; setoran berikutnya membuka periode baru.</p>
          <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={confirm} data-testid="cashbond-confirm-yes-btn">Ya, Sesuai</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
