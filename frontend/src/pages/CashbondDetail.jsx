import React, { useCallback, useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, CheckCircle2, Pencil, Trash2 } from "lucide-react";
import { Button } from "../components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { PageHeader, DataTable, Stat, Panel, ExportBar } from "../components/common";
import { api, errMsg, rp, fmtDate, fmtTs } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { SetoranEditDialog } from "../components/SetoranEditDialog";

const columns = [
  { key: "_no", label: "No" },
  { key: "date", label: "Tanggal", text: (r) => `${fmtDate(r.date)} ${r.time}`, render: (r) => `${fmtDate(r.date)} ${r.time}` },
  { key: "type_label", label: "Jenis" },
  { key: "description", label: "Keterangan" },
  { key: "nasabah_name", label: "Nasabah" },
  { key: "masuk", label: "Masuk", money: true, text: (r) => (r.direction === "in" ? r.amount : 0), render: (r) => (r.direction === "in" ? rp(r.amount) : "-") },
  { key: "keluar", label: "Keluar", money: true, text: (r) => (r.direction === "out" ? r.amount : 0), render: (r) => (r.direction === "out" ? rp(r.amount) : "-") },
  { key: "saldo", label: "Saldo", money: true, cls: "font-bold" },
];

export default function CashbondDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const { isRoot, user } = useAuth();
  const [p, setP] = useState(null);
  const [ask, setAsk] = useState(false);
  const [sel, setSel] = useState(null);
  const load = useCallback(() => api.get(`/cashbond/periods/${id}`).then((r) => setP(r.data)).catch((e) => toast.error(errMsg(e))), [id]);
  useEffect(() => {
    load();
  }, [load]);

  const confirm = async () => {
    try {
      await api.post(`/cashbond/periods/${id}/confirm`);
      toast.success("Periode cashbond ditutup & diarsipkan, saldo kembali nol");
      setAsk(false);
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };

  if (!p) return <div className="text-slate-500">Memuat...</div>;
  const open = p.status === "open";
  const canEdit = isRoot || p.petugas_id === user?.id;
  const canConfirm = open && canEdit;
  const footer = [{ label: "Total", cells: { masuk: p.masuk, keluar: p.keluar, saldo: p.saldo }, money: true }];
  return (
    <div>
      <Button variant="ghost" onClick={() => nav("/cashbond-petugas")} className="mb-2" data-testid="cashbond-back-btn"><ArrowLeft className="h-4 w-4 mr-1" />Kembali</Button>
      <PageHeader title={`Cashbond ${p.petugas_name} — Periode #${p.period_no}`} subtitle={`Mulai ${fmtDate(p.start_date)} · ${open ? "Berjalan" : `Dikonfirmasi & diarsipkan oleh ${p.confirmed_by} pada ${fmtTs(p.confirmed_at)}`}`}
        actions={<>
          <ExportBar title={`Arsip Cashbond ${p.petugas_name} Periode ${p.period_no}`} columns={columns} rows={p.rows} footer={footer} testid="cashbond-detail-export" />
          {canConfirm && <Button className="bg-emerald-700 hover:bg-emerald-800" onClick={() => setAsk(true)} data-testid="cashbond-confirm-btn"><CheckCircle2 className="h-4 w-4 mr-1" />Konfirmasi & Tutup Periode</Button>}
        </>} />
      <div className="grid sm:grid-cols-4 gap-4 mb-5">
        <Stat label="Setoran Cashbond" value={rp(p.modal)} testid="cb-modal" />
        <Stat label="Total Masuk" value={rp(p.masuk)} testid="cb-masuk" />
        <Stat label="Total Keluar" value={rp(p.keluar)} testid="cb-keluar" />
        <Stat label={open ? "Saldo Berjalan" : "Saldo Akhir"} value={rp(p.saldo)} testid="cb-saldo" />
      </div>
      <Panel title={open ? "Mutasi Periode Berjalan" : "Arsip Mutasi Periode"} className="mb-5">
        <DataTable testid="cashbond-period-rows" columns={columns} rows={p.rows} footer={footer} empty="Belum ada mutasi pada periode ini" />
      </Panel>
      <Panel title="Riwayat Setoran Cashbond">
        <DataTable testid="cashbond-setoran-table" rows={p.setoran || []} columns={[
          { key: "_no", label: "No" }, { key: "date", label: "Tanggal", render: (r) => `${fmtDate(r.date)} ${r.time}` },
          { key: "input_by", label: "Input oleh", render: (r) => <>{r.input_by}{r.edited_by && <div className="text-[10px] text-amber-700">diedit {r.edited_by}</div>}</> }, { key: "note", label: "Catatan" }, { key: "amount", label: "Jumlah", money: true },
          ...(canEdit ? [{ key: "act", label: "Aksi", render: (r, i) => (
            <div className="flex gap-1">
              <Button size="sm" variant="ghost" title="Edit" onClick={() => setSel({ row: r, mode: "edit" })} data-testid={`setoran-edit-btn-${i}`}><Pencil className="h-4 w-4" /></Button>
              <Button size="sm" variant="ghost" title="Hapus" onClick={() => setSel({ row: r, mode: "delete" })} data-testid={`setoran-delete-btn-${i}`}><Trash2 className="h-4 w-4 text-red-600" /></Button>
            </div>
          ) }] : []),
        ]} footer={[{ label: "Total", cells: { amount: p.modal } }]} />
      </Panel>
      <SetoranEditDialog row={sel?.row} mode={sel?.mode} onClose={() => setSel(null)} onDone={(d) => { setSel(null); if (d?.period_deleted) { nav("/cashbond-petugas"); } else { load(); } }} />
      <Dialog open={ask} onOpenChange={setAsk}>
        <DialogContent className="bg-white max-w-sm">
          <DialogHeader><DialogTitle>Konfirmasi & tutup periode?</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-600">Periode #{p.period_no} akan ditutup dan seluruh mutasinya diarsipkan (saldo akhir {rp(p.saldo)}). Saldo Cashbond & Saldo Kas {p.petugas_name} di dasbor kembali nol sampai setoran cashbond periode baru dimasukkan.</p>
          <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={confirm} data-testid="cashbond-confirm-yes-btn">Ya, Tutup Periode</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
