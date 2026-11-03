import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Input } from "../components/ui/input";
import { PageHeader, DataTable, DateRange, Field, NSelect, ExportBar, Stat } from "../components/common";
import { api, errMsg, rp, monthStartStr, todayStr } from "../lib/api";
import { ledgerColumns, ledgerFooter } from "../lib/ledger";

const TYPES = {
  profit: "PROFIT (Adm + Bunga + Denda)",
  modal: "Modal Staff", pencairan: "Pencairan Pinjaman", pencairan_topup: "Pencairan Top Up", pencairan_cashbond: "Pencairan Cashbond Nasabah",
  adm: "Biaya Administrasi", tabungan_setor: "Setoran / Potongan Tabungan", angsuran: "Pembayaran Angsuran", denda: "Denda Keterlambatan",
  pelunasan_cepat: "Pelunasan Cepat", pelunasan_topup: "Pelunasan via Top Up", penarikan_tabungan: "Penarikan Tabungan",
  cashbond_petugas: "Setoran Cashbond Petugas", cashbond_konfirmasi: "Konfirmasi Cashbond Petugas",
};

export default function LaporanKeuangan() {
  const [sp] = useSearchParams();
  const [range, setRange] = useState([monthStartStr(), todayStr()]);
  const [type, setType] = useState(sp.get("type") || "");
  const [pid, setPid] = useState("");
  const [q, setQ] = useState("");
  const [wil, setWil] = useState("");
  const [wilList, setWilList] = useState([]);
  const [users, setUsers] = useState([]);
  const [d, setD] = useState({ rows: [], saldo_awal: 0, total_masuk: 0, total_keluar: 0, saldo_akhir: 0 });
  useEffect(() => {
    api.get("/users/lite").then((r) => setUsers(r.data));
    api.get("/wilayah").then((r) => setWilList(r.data));
  }, []);
  useEffect(() => {
    const t = setTimeout(() => {
      api.get("/ledger", { params: { start: range[0], end: range[1], type: type || undefined, petugas_id: pid || undefined, q: q || undefined, wilayah: wil || undefined } })
        .then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
    }, 250);
    return () => clearTimeout(t);
  }, [range, type, pid, q, wil]);

  const byType = Object.entries(d.rows.reduce((a, r) => ({ ...a, [r.type_label]: (a[r.type_label] || 0) + r.amount }), {}));
  const pname = users.find((u) => u.id === pid)?.name;
  const subtitle = `${range[0]} s/d ${range[1]}${pname ? ` · Petugas: ${pname}` : ""}${wil ? ` · Wilayah: ${wil}` : ""}${type ? ` · ${TYPES[type]}` : ""}`;

  return (
    <div>
      <PageHeader title="Laporan Keuangan" subtitle="Seluruh transaksi tercatat berurutan (terlama di atas, terbaru di bawah) dengan balance saldo otomatis."
        actions={<ExportBar title="Laporan Keuangan" subtitle={subtitle} columns={ledgerColumns} rows={d.rows} footer={ledgerFooter(d)} testid="ledger-export" />} />
      <div className="flex flex-wrap items-end gap-3 mb-4">
        <DateRange start={range[0]} end={range[1]} onChange={(a, b) => setRange([a, b])} testid="ledger-range" />
        <Field label="Jenis Transaksi"><NSelect value={type} onChange={setType} testid="ledger-type-filter" className="w-56"><option value="">Semua jenis</option>{Object.entries(TYPES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</NSelect></Field>
        <Field label="Nama Petugas"><NSelect value={pid} onChange={setPid} testid="ledger-petugas-filter" className="w-52"><option value="">Semua petugas</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></Field>
        <Field label="Wilayah Kerja"><NSelect value={wil} onChange={setWil} testid="ledger-wilayah-filter" className="w-44"><option value="">Semua wilayah</option>{wilList.map((w) => <option key={w} value={w}>{w}</option>)}</NSelect></Field>
        <Field label="Cari Nasabah"><Input value={q} onChange={(e) => setQ(e.target.value)} className="w-48 bg-white" data-testid="ledger-search-input" /></Field>
      </div>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
        <Stat label="Saldo Awal" value={rp(d.saldo_awal)} testid="ledger-saldo-awal" />
        <Stat label={type === "profit" ? "Total Profit" : "Total Masuk (termasuk modal)"} value={rp(d.total_masuk)} testid="ledger-total-masuk" />
        <Stat label="Total Uang Keluar" value={rp(d.total_keluar)} testid="ledger-total-keluar" />
        <Stat label="Balance Saldo" value={rp(d.saldo_akhir)} testid="ledger-saldo-akhir" />
      </div>
      <DataTable testid="ledger-table" columns={ledgerColumns} rows={d.rows} footer={ledgerFooter(d)} empty="Tidak ada transaksi pada rentang ini" />
      {byType.length > 0 && (
        <div className="mt-5 max-w-xl">
          <DataTable testid="ledger-type-summary" rows={byType.map(([k, v]) => ({ id: k, k, v }))} columns={[{ key: "k", label: "Rekap per Jenis Transaksi" }, { key: "v", label: "Total Nominal", money: true }]} />
        </div>
      )}
    </div>
  );
}
