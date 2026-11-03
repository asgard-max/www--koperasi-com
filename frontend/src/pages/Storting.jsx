import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { PageHeader, DataTable, DateRange, Field, NSelect, ExportBar } from "../components/common";
import { api, errMsg, monthStartStr, todayStr } from "../lib/api";
import useWilayah from "../lib/useWilayah";

export default function Storting() {
  const [range, setRange] = useState([monthStartStr(), todayStr()]);
  const [pid, setPid] = useState("");
  const [wil, setWil] = useState("");
  const [users, setUsers] = useState([]);
  const [d, setD] = useState({ rows: [] });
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
  const footer = [{ label: "Total", cells: { total_nasabah: s("total_nasabah"), total_pinjaman: s("total_pinjaman"), total_sisa: s("total_sisa"), target: tgt, storting: s("storting"), kinerja: `${tgt ? ((s("storting") / tgt) * 100).toFixed(1) : 0}%` } }];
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
      <DataTable testid="storting-table" columns={columns} rows={d.rows} footer={footer} />
    </div>
  );
}
