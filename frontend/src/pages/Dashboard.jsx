import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Landmark, Wallet, TrendingDown, Receipt, PiggyBank, HandCoins, Briefcase, TrendingUp } from "lucide-react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "../components/ui/dialog";
import { Button } from "../components/ui/button";
import { PageHeader, Stat, DataTable, Panel } from "../components/common";
import { api, rp, fmtDate, monthStartStr, todayStr, ROLE_LABEL } from "../lib/api";

const CARDS = [
  { k: "modal", label: "Modal Awal", icon: Landmark, val: (d) => d.modal_awal, sub: (d) => `${d.wilayah.filter((w) => w.modal).length} wilayah kerja · rincian di bawah`, types: "modal", to: "/modal-staff" },
  { k: "kas", label: "Saldo Kas", icon: Wallet, val: (d) => d.saldo_kas, sub: (d) => `Masuk ${rp(d.arus_masuk)} · Keluar ${rp(d.arus_keluar)}`, types: "", to: "/laporan-keuangan" },
  { k: "piutang", label: "Sisa Piutang", icon: TrendingDown, val: (d) => d.sisa_piutang, sub: (d) => `${d.pinjaman_aktif} pinjaman aktif`, types: "pencairan,pencairan_topup,pencairan_cashbond,angsuran,pelunasan_cepat,pelunasan_topup", to: "/pinjaman" },
  { k: "adm", label: "Biaya Adm", icon: Receipt, val: (d) => d.biaya_adm, sub: () => "Total biaya administrasi", types: "adm", to: "/adm" },
  { k: "tab", label: "Tabungan", icon: PiggyBank, val: (d) => d.tabungan, sub: (d) => `Ditarik ${rp(d.tabungan_tarik)}`, types: "tabungan_setor,penarikan_tabungan", to: "/tabungan" },
  { k: "cbn", label: "Cashbond Nasabah", icon: HandCoins, val: (d) => d.cashbond_nasabah, sub: (d) => `Sisa tagihan ${rp(d.cashbond_nasabah_sisa)}`, types: "pencairan_cashbond", to: "/cashbond-nasabah" },
  { k: "cbp", label: "Cashbond Petugas", icon: Briefcase, val: (d) => d.cashbond_petugas_modal, sub: (d) => `Periode berjalan · terpakai ${rp(d.cashbond_petugas_used)} · sisa ${rp(d.cashbond_petugas_sisa)}`, types: "cashbond_petugas,cashbond_konfirmasi", to: "/cashbond-petugas" },
  { k: "profit", label: "Profit Arus Kas", icon: TrendingUp, val: (d) => d.profit, sub: (d) => `Adm ${rp(d.biaya_adm)} · Bunga ${rp(d.bunga)} · Denda ${rp(d.denda)}`, types: "adm,angsuran,pelunasan_cepat,pelunasan_topup,denda", to: "/laporan-keuangan" },
];

const txCols = [
  { key: "date", label: "Tanggal", render: (r) => `${fmtDate(r.date)} ${r.time}` },
  { key: "type_label", label: "Jenis" },
  { key: "nasabah_name", label: "Nasabah" },
  { key: "petugas_name", label: "Petugas" },
  { key: "in", label: "Masuk", money: true, render: (r) => (r.direction === "in" ? rp(r.amount) : "") },
  { key: "out", label: "Keluar", money: true, render: (r) => (r.direction === "out" ? rp(r.amount) : r.direction === "info" ? <span className="text-slate-400">{rp(r.amount)}</span> : "") },
];

export default function Dashboard() {
  const [d, setD] = useState(null);
  const [card, setCard] = useState(null);
  const [tx, setTx] = useState([]);
  const nav = useNavigate();

  const load = useCallback(() => api.get("/dashboard").then((r) => setD(r.data)), []);
  useEffect(() => {
    load();
    const t = setInterval(load, 15000);
    return () => clearInterval(t);
  }, [load]);

  const open = async (c) => {
    setCard(c);
    setTx([]);
    const { data } = await api.get("/ledger", { params: { start: monthStartStr(), end: todayStr(), type: c.types || undefined } });
    setTx(data.rows);
  };

  if (!d) return <div className="text-slate-500">Memuat dasbor...</div>;
  return (
    <div>
      <PageHeader title="Dasbor" subtitle={`${d.scope === "all" ? "Seluruh data koperasi" : "Hanya data akun & wilayah kerja Anda"} — diperbarui otomatis setiap 15 detik. Klik kartu untuk melihat transaksinya.`} />
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-8 stagger">
        {CARDS.filter((c) => c.k !== "profit" || d.can_profit).map((c) => <Stat key={c.k} label={c.label} icon={c.icon} value={rp(c.val(d))} sub={c.sub(d)} onClick={() => open(c)} testid={`dash-card-${c.k}`} />)}
      </div>
      <Panel title="Saldo Modal Petugas (Real-time)">
        <DataTable testid="dash-staff-table" rows={d.staff} columns={[
          { key: "_no", label: "No" }, { key: "name", label: "Nama", cls: "font-semibold" }, { key: "role", label: "Peran", render: (r) => ROLE_LABEL[r.role] },
          { key: "wilayah", label: "Wilayah", render: (r) => (r.wilayahs?.length ? r.wilayahs.join(", ") : r.wilayah || "-") }, { key: "total_nasabah", label: "Nasabah", right: true },
          { key: "modal", label: "Modal", money: true }, { key: "masuk", label: "Uang Masuk", money: true }, { key: "keluar", label: "Uang Keluar", money: true },
          { key: "saldo", label: "Saldo", money: true, cls: "font-bold text-emerald-800" },
        ]} footer={[{ label: "Total", cells: { modal: d.staff.reduce((s, x) => s + x.modal, 0), masuk: d.staff.reduce((s, x) => s + x.masuk, 0), keluar: d.staff.reduce((s, x) => s + x.keluar, 0), saldo: d.staff.reduce((s, x) => s + x.saldo, 0) } }]} />
      </Panel>
      <Panel title="Modal & Saldo per Wilayah Kerja (Real-time)" className="mt-6">
        <DataTable testid="dash-wilayah-table" rows={d.wilayah} columns={[
          { key: "_no", label: "No" }, { key: "petugas_name", label: "Petugas", cls: "font-semibold" }, { key: "wilayah", label: "Wilayah Kerja" },
          { key: "modal", label: "Modal Awal", money: true }, { key: "masuk", label: "Uang Masuk", money: true }, { key: "keluar", label: "Uang Keluar", money: true },
          { key: "saldo", label: "Saldo", money: true, cls: "font-bold text-emerald-800" },
        ]} footer={[{ label: "Total", cells: ["modal", "masuk", "keluar", "saldo"].reduce((a, k) => ({ ...a, [k]: d.wilayah.reduce((s, x) => s + x[k], 0) }), {}) }]} />
      </Panel>
      <Dialog open={!!card} onOpenChange={(o) => !o && setCard(null)}>
        <DialogContent className="bg-white max-w-4xl max-h-[88vh] overflow-y-auto" data-testid="dash-card-dialog">
          <DialogHeader><DialogTitle className="font-heading">{card?.label} — transaksi bulan ini</DialogTitle></DialogHeader>
          <DataTable testid="dash-card-tx-table" rows={tx} columns={txCols} />
          <div className="flex justify-end"><Button onClick={() => nav(card.to)} className="bg-emerald-700 hover:bg-emerald-800" data-testid="dash-card-goto-btn">Buka menu lengkap</Button></div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
