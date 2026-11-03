import { rp, fmtDate } from "./api";

export const ledgerColumns = [
  { key: "_no", label: "No" },
  { key: "date", label: "Tanggal", text: (r) => fmtDate(r.date), render: (r) => <span className="whitespace-nowrap">{fmtDate(r.date)}</span> },
  { key: "time", label: "Jam" },
  { key: "type_label", label: "Jenis Transaksi", cls: "font-semibold whitespace-nowrap" },
  { key: "description", label: "Keterangan" },
  { key: "nasabah_name", label: "Nasabah" },
  { key: "petugas_name", label: "Petugas" },
  { key: "input_by", label: "Input oleh" },
  { key: "masuk", label: "Uang Masuk", money: true, text: (r) => (r.direction === "in" ? rp(r.amount) : ""), render: (r) => (r.direction === "in" ? <span className="text-emerald-700">{rp(r.amount)}</span> : "") },
  { key: "keluar", label: "Uang Keluar", money: true, text: (r) => (r.direction === "out" ? rp(r.amount) : r.direction === "info" ? `(${rp(r.amount)})` : ""), render: (r) => (r.direction === "out" ? <span className="text-red-600">{rp(r.amount)}</span> : r.direction === "info" ? <span className="text-slate-400" title="Catatan, tidak memengaruhi kas">({rp(r.amount)})</span> : "") },
  { key: "saldo", label: "Saldo", money: true, cls: "font-bold" },
];

export const ledgerFooter = (d) => [
  { label: "Saldo Awal", cells: { saldo: d.saldo_awal }, money: true },
  { label: "Total", cells: { masuk: d.total_masuk, keluar: d.total_keluar }, money: true },
  { label: "Balance Saldo Akhir", cells: { saldo: d.saldo_akhir }, money: true },
];
