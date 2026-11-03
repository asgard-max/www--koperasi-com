import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { PageHeader, DataTable, DateRange, ExportBar } from "../components/common";
import { api, errMsg, fmtDate, KIND_LABEL, monthStartStr, todayStr } from "../lib/api";

export default function Adm() {
  const [range, setRange] = useState([monthStartStr(), todayStr()]);
  const [d, setD] = useState({ rows: [], total: 0 });
  useEffect(() => {
    api.get("/reports/adm", { params: { start: range[0], end: range[1] } }).then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  }, [range]);
  const columns = [
    { key: "_no", label: "No" },
    { key: "date", label: "Tanggal", text: (r) => `${fmtDate(r.date)} ${r.time}`, render: (r) => `${fmtDate(r.date)} ${r.time}` },
    { key: "nasabah_name", label: "Nama Nasabah", cls: "font-semibold" },
    { key: "kind", label: "Jenis", text: (r) => KIND_LABEL[r.kind] || "-", render: (r) => KIND_LABEL[r.kind] || "-" },
    { key: "pokok", label: "Besar Pinjaman", money: true },
    { key: "base", label: "Dasar Perhitungan", money: true },
    { key: "rate", label: "Tarif" },
    { key: "petugas_name", label: "Petugas" },
    { key: "amount", label: "Biaya Adm", money: true },
    { key: "saldo", label: "Saldo", money: true, cls: "font-bold" },
  ];
  const footer = [{ label: `Total Balance (${d.rows.length} transaksi)`, cells: { amount: d.total, saldo: d.total } }];
  return (
    <div>
      <PageHeader title="ADM — Biaya Administrasi" subtitle="Biaya administrasi yang dipotong dari besaran pinjaman nasabah."
        actions={<ExportBar title="Laporan Biaya Administrasi" subtitle={`${range[0]} s/d ${range[1]}`} columns={columns} rows={d.rows} footer={footer} testid="adm-export" />} />
      <div className="mb-4"><DateRange start={range[0]} end={range[1]} onChange={(a, b) => setRange([a, b])} testid="adm-range" /></div>
      <DataTable testid="adm-table" columns={columns} rows={d.rows} footer={footer} />
    </div>
  );
}
