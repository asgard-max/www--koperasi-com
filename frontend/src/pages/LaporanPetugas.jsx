import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { Input } from "../components/ui/input";
import { PageHeader, DataTable, DateRange, Field, NSelect, ExportBar, Panel, Stat } from "../components/common";
import { api, errMsg, rp, monthStartStr, todayStr, ROLE_LABEL } from "../lib/api";
import { ledgerColumns, ledgerFooter } from "../lib/ledger";

export default function LaporanPetugas() {
  const [range, setRange] = useState([monthStartStr(), todayStr()]);
  const [pid, setPid] = useState("");
  const [q, setQ] = useState("");
  const [wil, setWil] = useState("");
  const [wilList, setWilList] = useState([]);
  const [d, setD] = useState({ summary: [], detail: null });
  useEffect(() => {
    api.get("/wilayah").then((r) => setWilList(r.data));
  }, []);
  useEffect(() => {
    api.get("/reports/petugas", { params: { start: range[0], end: range[1], petugas_id: pid || undefined, wilayah: wil || undefined } })
      .then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  }, [range, pid, wil]);

  const summary = d.summary.filter((u) => u.name.toLowerCase().includes(q.toLowerCase()));
  const sel = d.summary.find((u) => u.id === pid);
  const sCols = [
    { key: "_no", label: "No" }, { key: "name", label: "Nama", cls: "font-semibold" }, { key: "role", label: "Peran", text: (r) => ROLE_LABEL[r.role], render: (r) => ROLE_LABEL[r.role] },
    { key: "wilayah", label: "Wilayah Kerja", text: (r) => (r.wilayahs || []).join(", "), render: (r) => (r.wilayahs?.length ? r.wilayahs.join(", ") : "-") }, { key: "total_nasabah", label: "Total Nasabah", right: true },
    { key: "periode_transaksi", label: "Jml Transaksi", right: true },
    { key: "periode_masuk", label: "Masuk (periode)", money: true }, { key: "periode_keluar", label: "Keluar (periode)", money: true },
    { key: "saldo", label: "Saldo Modal", money: true, cls: "font-bold" },
  ];
  const s = (k) => summary.reduce((a, r) => a + r[k], 0);
  const sFooter = [{ label: "Total", cells: { periode_masuk: s("periode_masuk"), periode_keluar: s("periode_keluar"), saldo: s("saldo") } }];

  return (
    <div>
      <PageHeader title="Laporan Petugas" subtitle="Lacak semua entri transaksi per petugas atau admin: angsuran, pelunasan cepat, top up, pencairan, dan lainnya." />
      <div className="flex flex-wrap items-end gap-3 mb-4">
        <DateRange start={range[0]} end={range[1]} onChange={(a, b) => setRange([a, b])} testid="lp-range" />
        <Field label="Cari Nama Petugas"><Input value={q} onChange={(e) => setQ(e.target.value)} className="w-48 bg-white" data-testid="lp-search-input" /></Field>
        <Field label="Wilayah Kerja"><NSelect value={wil} onChange={setWil} testid="lp-wilayah-filter" className="w-44"><option value="">Semua wilayah</option>{wilList.map((w) => <option key={w} value={w}>{w}</option>)}</NSelect></Field>
        <Field label="Pilih Petugas untuk Rincian"><NSelect value={pid} onChange={setPid} testid="lp-petugas-select" className="w-56"><option value="">— Pilih petugas —</option>{d.summary.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></Field>
      </div>
      <Panel title="Ringkasan Petugas" className="mb-5" actions={<ExportBar title="Ringkasan Petugas" subtitle={`${range[0]} s/d ${range[1]}`} columns={sCols} rows={summary} footer={sFooter} testid="lp-summary-export" />}>
        <DataTable testid="lp-summary-table" columns={sCols} rows={summary} footer={sFooter} />
      </Panel>
      {sel && d.detail && (
        <Panel title={`Rincian Transaksi — ${sel.name}`} actions={<ExportBar title={`Laporan Petugas ${sel.name}`} subtitle={`${range[0]} s/d ${range[1]} · Wilayah ${wil || (sel.wilayahs || []).join(", ") || "-"} · ${sel.total_nasabah} nasabah`} columns={ledgerColumns} rows={d.detail.rows} footer={ledgerFooter(d.detail)} testid="lp-detail-export" />}>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
            <Stat label="Wilayah Kerja" value={wil || (sel.wilayahs || []).join(", ") || "-"} testid="lp-wilayah" />
            <Stat label="Total Nasabah" value={sel.total_nasabah} testid="lp-total-nasabah" />
            <Stat label="Total Masuk" value={rp(d.detail.total_masuk)} testid="lp-total-masuk" />
            <Stat label="Balance Saldo" value={rp(d.detail.saldo_akhir)} testid="lp-saldo" />
          </div>
          <DataTable testid="lp-detail-table" columns={ledgerColumns} rows={d.detail.rows} footer={ledgerFooter(d.detail)} />
        </Panel>
      )}
    </div>
  );
}
