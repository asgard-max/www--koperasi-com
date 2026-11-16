import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Input } from "../components/ui/input";
import { Button } from "../components/ui/button";
import { Checkbox } from "../components/ui/checkbox";
import { Popover, PopoverContent, PopoverTrigger } from "../components/ui/popover";
import { ChevronDown } from "lucide-react";
import { PageHeader, DataTable, DateRange, Field, NSelect, ExportBar, Stat } from "../components/common";
import { api, errMsg, rp, monthStartStr, todayStr } from "../lib/api";
import useWilayah from "../lib/useWilayah";
import { useAuth } from "../context/AuthContext";
import { ledgerColumns, ledgerFooter } from "../lib/ledger";

const TYPES = {
  profit: "PROFIT (Adm + Bunga + Denda)",
  modal: "Modal Staff", pencairan: "Pencairan Pinjaman", pencairan_topup: "Pencairan Top Up", pencairan_cashbond: "Pencairan Cashbond Nasabah",
  adm: "Biaya Administrasi", tabungan_setor: "Setoran / Potongan Tabungan", angsuran: "Pembayaran Angsuran", denda: "Denda Keterlambatan",
  pelunasan_cepat: "Pelunasan Cepat", pelunasan_topup: "Pelunasan via Top Up", penarikan_tabungan: "Penarikan Tabungan",
  cashbond_petugas: "Setoran Cashbond Petugas", cashbond_konfirmasi: "Konfirmasi Cashbond Petugas", operasional: "Biaya Operasional",
};

export default function LaporanKeuangan() {
  const { isRoot } = useAuth();
  const [sp] = useSearchParams();
  const [range, setRange] = useState([monthStartStr(), todayStr()]);
  const [types, setTypes] = useState((sp.get("type") || "").split(",").filter((t) => t && (isRoot || t !== "profit")));
  const type = types.join(",");
  const [pid, setPid] = useState("");
  const [q, setQ] = useState("");
  const [wil, setWil] = useState("");
  const wilList = useWilayah();
  const [users, setUsers] = useState([]);
  const [d, setD] = useState({ rows: [], saldo_awal: 0, total_masuk: 0, total_keluar: 0, saldo_akhir: 0 });
  useEffect(() => {
    api.get("/users/lite").then((r) => setUsers(r.data));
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
  const subtitle = `${range[0]} s/d ${range[1]}${pname ? ` · Petugas: ${pname}` : ""}${wil ? ` · Wilayah: ${wil}` : ""}${type ? ` · ${types.map((t) => TYPES[t]).join(", ")}` : ""}`;

  return (
    <div>
      <PageHeader title="Laporan Keuangan" subtitle="Seluruh transaksi tercatat berurutan (terlama di atas, terbaru di bawah) dengan balance saldo otomatis."
        actions={<ExportBar title="Laporan Keuangan" subtitle={subtitle} columns={ledgerColumns} rows={d.rows} footer={ledgerFooter(d)} testid="ledger-export" />} />
      <div className="flex flex-wrap items-end gap-3 mb-4">
        <DateRange start={range[0]} end={range[1]} onChange={(a, b) => setRange([a, b])} testid="ledger-range" />
        <Field label="Jenis Transaksi">
          <Popover>
            <div>
            <PopoverTrigger asChild>
              <Button variant="outline" className="w-64 justify-between bg-white font-normal" data-testid="ledger-type-filter">
                <span className="truncate">{types.length ? `${types.length} jenis dipilih` : "Semua jenis"}</span><ChevronDown className="h-4 w-4" />
              </Button>
            </PopoverTrigger>
            </div>
            <PopoverContent className="w-72 bg-white p-2 max-h-96 overflow-y-auto" align="start">
              <button className="text-xs text-emerald-700 font-semibold px-2 py-1 hover:underline" onClick={() => setTypes([])} data-testid="ledger-type-clear">Semua jenis (hapus pilihan)</button>
              {Object.entries(TYPES).filter(([k]) => isRoot || k !== "profit").map(([k, v]) => (
                <label key={k} className="flex items-center gap-2 px-2 py-1.5 text-sm rounded hover:bg-slate-50 cursor-pointer">
                  <Checkbox checked={types.includes(k)} onCheckedChange={() => setTypes((s) => (s.includes(k) ? s.filter((x) => x !== k) : [...s, k]))} data-testid={`ledger-type-${k}`} />{v}
                </label>
              ))}
            </PopoverContent>
          </Popover>
        </Field>
        <Field label="Nama Petugas"><NSelect value={pid} onChange={setPid} testid="ledger-petugas-filter" className="w-52"><option value="">Semua petugas</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></Field>
        <Field label="Wilayah Kerja"><NSelect value={wil} onChange={setWil} testid="ledger-wilayah-filter" className="w-44"><option value="">Semua wilayah</option>{wilList.map((w) => <option key={w} value={w}>{w}</option>)}</NSelect></Field>
        <Field label="Cari Nasabah"><Input value={q} onChange={(e) => setQ(e.target.value)} className="w-48 bg-white" data-testid="ledger-search-input" /></Field>
      </div>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
        <Stat label="Saldo Awal" value={rp(d.saldo_awal)} testid="ledger-saldo-awal" />
        <Stat label={types.includes("profit") && types.length === 1 ? "Total Profit" : "Total Masuk (termasuk modal)"} value={rp(d.total_masuk)} testid="ledger-total-masuk" />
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
