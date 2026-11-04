import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { PageHeader, DataTable, DateRange, Field, NSelect, ExportBar, Panel } from "../components/common";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "../components/ui/dialog";
import { api, errMsg, monthStartStr, todayStr, fmtDate, KIND_LABEL } from "../lib/api";
import useWilayah from "../lib/useWilayah";

const StortingDetail = ({ det, range, onClose }) => {
  const lCols = [
    { key: "_no", label: "No" }, { key: "nasabah_name", label: "Nasabah", cls: "font-semibold" }, { key: "wilayah", label: "Wilayah" },
    { key: "kind", label: "Jenis", text: (r) => KIND_LABEL[r.kind], render: (r) => KIND_LABEL[r.kind] },
    { key: "pokok", label: "Pokok", money: true }, { key: "sisa", label: "Sisa Utang", money: true },
    { key: "target", label: "Target", money: true }, { key: "storting", label: "Storting", money: true },
    { key: "kurang", label: "Kekurangan", money: true, cls: "text-red-600" },
  ];
  const pCols = [
    { key: "_no", label: "No" }, { key: "date", label: "Tanggal", text: (r) => `${fmtDate(r.date)} ${r.time}`, render: (r) => `${fmtDate(r.date)} ${r.time}` },
    { key: "receipt_no", label: "No Kwitansi" }, { key: "nasabah_name", label: "Nasabah" },
    { key: "angsuran_ke", label: "Angsuran Ke", text: (r) => (r.angsuran_ke ? `${r.angsuran_ke} dari ${r.tenor}` : "-"), render: (r) => (r.angsuran_ke ? `${r.angsuran_ke} dari ${r.tenor}` : "-") },
    { key: "petugas_name", label: "Input oleh" }, { key: "amount", label: "Jumlah", money: true },
  ];
  const s = (arr, k) => arr.reduce((a, r) => a + r[k], 0);
  const lFoot = [{ label: "Total", cells: { pokok: s(det.loans, "pokok"), sisa: s(det.loans, "sisa"), target: s(det.loans, "target"), storting: s(det.loans, "storting"), kurang: s(det.loans, "kurang") } }];
  const pFoot = [{ label: "Total", cells: { amount: s(det.payments, "amount") } }];
  const sub = `${range[0]} s/d ${range[1]} · Wilayah ${det.row.wilayah || "-"} · Kinerja ${det.row.kinerja}%`;
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-5xl max-h-[90vh] overflow-y-auto" data-testid="storting-detail-dialog">
        <DialogHeader><DialogTitle className="font-heading">Detail Storting — {det.row.petugas_name}</DialogTitle></DialogHeader>
        <div className="min-w-0 space-y-4">
          <div className="flex flex-wrap justify-between items-center gap-2"><span className="text-sm text-slate-500">{sub}</span>
            <ExportBar title={`Detail Storting ${det.row.petugas_name}`} subtitle={sub} sections={[{ title: "Per Nasabah", columns: lCols, rows: det.loans, footer: lFoot }, { title: "Pembayaran Angsuran", columns: pCols, rows: det.payments, footer: pFoot }]} testid="storting-detail-export" />
          </div>
          <Panel title="Per Nasabah"><DataTable testid="storting-detail-loans" columns={lCols} rows={det.loans} footer={lFoot} /></Panel>
          <Panel title="Pembayaran Angsuran di Periode"><DataTable testid="storting-detail-payments" columns={pCols} rows={det.payments} footer={pFoot} /></Panel>
        </div>
      </DialogContent>
    </Dialog>
  );
};

export default function Storting() {
  const [range, setRange] = useState([monthStartStr(), todayStr()]);
  const [pid, setPid] = useState("");
  const [wil, setWil] = useState("");
  const [users, setUsers] = useState([]);
  const [d, setD] = useState({ rows: [] });
  const [det, setDet] = useState(null);
  const openDetail = (r) => api.get("/reports/storting/detail", { params: { start: range[0], end: range[1], petugas_id: r.petugas_id, wilayah: wil || undefined } })
    .then((x) => setDet({ ...x.data, row: r })).catch((e) => toast.error(errMsg(e)));
  const wilList = useWilayah();
  useEffect(() => {
    api.get("/users/lite").then((r) => setUsers(r.data));
  }, []);
  useEffect(() => {
    api.get("/reports/storting", { params: { start: range[0], end: range[1], petugas_id: pid || undefined, wilayah: wil || undefined } })
      .then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  }, [range, pid, wil]);

  const columns = [
    { key: "_no", label: "No" }, { key: "tanggal", label: "Tanggal" }, { key: "petugas_name", label: "Nama Petugas", cls: "font-semibold" },
    { key: "wilayah", label: "Wilayah" }, { key: "total_nasabah", label: "Total Nasabah", right: true },
    { key: "total_pinjaman", label: "Total Pinjaman", money: true }, { key: "total_sisa", label: "Total Saldo Terutang", money: true },
    { key: "target", label: "Target Storting", money: true }, { key: "storting", label: "Storting Masuk", money: true },
    { key: "kinerja", label: "Kinerja", right: true, text: (r) => `${r.kinerja}%`, render: (r) => (
      <div className="flex items-center gap-2 justify-end min-w-[120px]">
        <div className="h-1.5 w-16 bg-slate-200 rounded overflow-hidden"><div className={`h-full ${r.kinerja >= 90 ? "bg-emerald-600" : r.kinerja >= 60 ? "bg-amber-500" : "bg-red-500"}`} style={{ width: `${Math.min(100, r.kinerja)}%` }} /></div>
        <span className="font-mono font-bold">{r.kinerja}%</span>
      </div>
    ) },
  ];
  const s = (k) => d.rows.reduce((a, r) => a + r[k], 0);
  const tgt = s("target");
  const footer = [{ label: "Total", cells: { total_nasabah: s("total_nasabah"), total_pinjaman: s("total_pinjaman"), total_sisa: s("total_sisa"), target: tgt, storting: s("storting"), kinerja: `${tgt ? Math.min(100, (s("storting") / tgt) * 100).toFixed(1) : 0}%` } }];
  footer[0].cells.total_nasabah = String(footer[0].cells.total_nasabah);

  return (
    <div>
      <PageHeader title="Storting" subtitle="Rekapitulasi kinerja seluruh petugas: kinerja = storting masuk ÷ target angsuran jatuh tempo pada periode."
        actions={<ExportBar title="Rekap Storting Petugas" subtitle={`${range[0]} s/d ${range[1]}`} columns={columns} rows={d.rows} footer={footer} testid="storting-export" />} />
      <div className="flex flex-wrap items-end gap-3 mb-4">
        <DateRange start={range[0]} end={range[1]} onChange={(a, b) => setRange([a, b])} testid="storting-range" />
        <Field label="Petugas"><NSelect value={pid} onChange={setPid} testid="storting-petugas-filter" className="w-52"><option value="">Semua</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></Field>
        <Field label="Wilayah"><NSelect value={wil} onChange={setWil} testid="storting-wilayah-filter" className="w-44"><option value="">Semua</option>{wilList.map((w) => <option key={w} value={w}>{w}</option>)}</NSelect></Field>
      </div>
      <DataTable testid="storting-table" columns={columns} rows={d.rows} footer={footer} onRowClick={openDetail} />
      <p className="text-xs text-slate-500 mt-2">Klik baris petugas untuk melihat detail storting.</p>
      {det && <StortingDetail det={det} range={range} onClose={() => setDet(null)} />}
    </div>
  );
}
