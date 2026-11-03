import React, { useCallback, useEffect, useState } from "react";
import { UserCheck, CheckCheck, AlertTriangle, UserX, HandCoins, ArrowUpCircle, Zap, UserPlus } from "lucide-react";
import { PageHeader, Stat, DataTable, Panel, NSelect, StatusBadge, ExportBar } from "../components/common";
import { LoginHistoryTable } from "./Users";
import { api, fmtTs } from "../lib/api";

export default function Owner() {
  const [d, setD] = useState(null);
  const [hist, setHist] = useState([]);
  const [filter, setFilter] = useState("");
  const load = useCallback(() => api.get("/owner").then((r) => setD(r.data)), []);
  useEffect(() => {
    load();
    api.get("/login-history").then((r) => setHist(r.data)).catch(() => {});
    const t = setInterval(load, 10000);
    return () => clearInterval(t);
  }, [load]);
  if (!d) return <div className="text-slate-500">Memuat...</div>;

  const shown = d.nasabah.filter((n) => !filter || (filter === "cashbond" ? n.has_cashbond : filter === "topup" ? n.has_topup : filter === "pelunasan_cepat" ? n.has_pelunasan_cepat : filter === "nasabah_baru" ? n.is_new : n.status === filter));
  const latest = Object.values(hist.reduce((a, h) => (a[h.user_id] ? a : { ...a, [h.user_id]: h }), {}));
  const cols = [
    { key: "_no", label: "No" }, { key: "name", label: "Nasabah", cls: "font-semibold" }, { key: "wilayah", label: "Wilayah" },
    { key: "petugas_name", label: "Petugas" }, { key: "pinjaman_aktif", label: "Pinj. Aktif", right: true },
    { key: "sisa_utang", label: "Sisa Utang", money: true },
    { key: "status", label: "Status", text: (r) => r.status, render: (r) => <StatusBadge s={r.status} /> },
    { key: "cb", label: "Cashbond/Top Up", text: (r) => `${r.has_cashbond ? "Cashbond " : ""}${r.has_topup ? "Top Up" : ""}`, render: (r) => <span className="text-xs">{r.has_cashbond && "Cashbond "}{r.has_topup && "Top Up "}{r.has_pelunasan_cepat && "Pelunasan Cepat "}{r.is_new && "Baru"}</span> },
  ];
  const cards = [
    ["aktif", "Nasabah Aktif", d.aktif, UserCheck, "Bayar tepat waktu"], ["lunas", "Nasabah Lunas", d.lunas, CheckCheck, "Semua pinjaman lunas"],
    ["macet", "Macet Berjalan", d.macet, AlertTriangle, "Bayar di bawah kewajiban"], ["nonaktif", "Nasabah Nonaktif", d.nonaktif, UserX, "≥ 20x angsuran tidak dibayar"],
    ["cashbond", "Nasabah Cashbond", d.cashbond, HandCoins, "Pernah cashbond"], ["topup", "Nasabah Top Up", d.topup, ArrowUpCircle, "Pernah top up"],
    ["pelunasan_cepat", "Nasabah Pelunasan Cepat", d.pelunasan_cepat, Zap, "Melunasi lewat pelunasan cepat"], ["nasabah_baru", "Nasabah Baru Daftar", d.nasabah_baru, UserPlus, "Terdaftar bulan ini"],
  ];
  return (
    <div>
      <PageHeader title="Owner" subtitle={`Ringkasan real-time · diperbarui ${fmtTs(d.updated_at)} · total ${d.total} nasabah`} />
      <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4 mb-6 stagger">
        {cards.map(([k, l, v, I, s]) => <Stat key={k} label={l} value={v} icon={I} sub={s} onClick={() => setFilter(filter === k ? "" : k)} testid={`owner-card-${k}`} />)}
      </div>
      <Panel title="Daftar Nasabah per Status" className="mb-6" actions={<div className="flex gap-2"><div className="w-44"><NSelect value={filter} onChange={setFilter} testid="owner-status-filter"><option value="">Semua</option>{cards.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</NSelect></div><ExportBar title="Status Nasabah" columns={cols} rows={shown} testid="owner-export" /></div>}>
        <DataTable testid="owner-nasabah-table" columns={cols} rows={shown} />
      </Panel>
      <Panel title="Login Terakhir Setiap Pengguna" className="mb-6">
        <DataTable testid="owner-last-login-table" rows={latest} columns={[
          { key: "name", label: "Nama", cls: "font-semibold" }, { key: "email", label: "Email" }, { key: "ts", label: "Terakhir Masuk", render: (r) => fmtTs(r.ts) },
          { key: "device", label: "Perangkat" }, { key: "ip", label: "IP" },
        ]} />
      </Panel>
      <Panel title="Riwayat Login Lengkap"><LoginHistoryTable rows={hist} /></Panel>
    </div>
  );
}
