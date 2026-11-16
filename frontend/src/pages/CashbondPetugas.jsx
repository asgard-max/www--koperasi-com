import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Plus } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { PageHeader, DataTable, Field, NSelect, MoneyInput, Panel, ExportBar, DateRange } from "../components/common";
import { api, errMsg, rp, fmtDate, todayStr, monthStartStr } from "../lib/api";
import { ledgerColumns, ledgerFooter } from "../lib/ledger";
import { useAuth } from "../context/AuthContext";

const SaldoCards = ({ staff }) => (
  <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6" data-testid="cashbond-saldo-cards">
    {staff.map((s, i) => (
      <div key={s.id} className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-4" data-testid={`cashbond-saldo-card-${i}`}>
        <div className="text-xs font-semibold text-slate-600 uppercase">{s.name}</div>
        <div className={`font-mono text-xl font-bold mt-1 ${s.saldo < 0 ? "text-red-600" : "text-emerald-800"}`} data-testid={`cashbond-saldo-${i}`}>{rp(s.saldo)}</div>
        <div className="text-[11px] text-slate-500 mt-1">Periode berjalan · Setoran {rp(s.modal)} · Masuk {rp(s.masuk)} · Keluar {rp(s.keluar)}</div>
      </div>
    ))}
  </div>
);

const periodCols = (nav) => [
  { key: "_no", label: "No" },
  { key: "start_date", label: "Mulai", date: true },
  { key: "petugas_name", label: "Petugas", cls: "font-semibold" },
  { key: "period_no", label: "Periode", text: (r) => `#${r.period_no}`, render: (r) => `#${r.period_no}` },
  { key: "end_date", label: "Ditutup", text: (r) => (r.end_date ? fmtDate(r.end_date) : "-"), render: (r) => (r.end_date ? fmtDate(r.end_date) : "-") },
  { key: "modal", label: "Setoran", money: true },
  { key: "masuk", label: "Total Masuk", money: true },
  { key: "keluar", label: "Total Keluar", money: true },
  { key: "saldo", label: "Saldo Akhir", money: true, cls: "font-bold" },
  { key: "status", label: "Status", text: (r) => (r.status === "open" ? "Berjalan" : "Diarsipkan"), render: (r) => <span className={`text-xs font-semibold ${r.status === "open" ? "text-amber-700" : "text-emerald-700"}`}>{r.status === "open" ? "Berjalan" : "Dikonfirmasi & diarsipkan"}</span> },
  { key: "aksi", label: "", noExport: true, render: (r, i) => <Button size="sm" variant="outline" onClick={() => nav(`/cashbond-petugas/${r.id}`)} data-testid={`cashbond-detail-btn-${i}`}>Rincian</Button> },
];

export default function CashbondPetugas() {
  const { isRoot, user } = useAuth();
  const nav = useNavigate();
  const [rows, setRows] = useState([]);
  const [staff, setStaff] = useState([]);
  const [users, setUsers] = useState([]);
  const [pid, setPid] = useState("");
  const [range, setRange] = useState({ start: monthStartStr(), end: todayStr() });
  const [mut, setMut] = useState(null);
  const [f, setF] = useState({ petugas_id: "", amount: 0, note: "", date: todayStr() });
  const load = useCallback(() => {
    api.get("/cashbond/periods", { params: { petugas_id: pid || undefined } }).then((r) => setRows(r.data));
    api.get("/staff-balances").then((r) => setStaff(r.data.filter((s) => !pid || s.id === pid)));
    api.get("/cashbond/mutasi", { params: { ...range, petugas_id: pid || undefined } }).then((r) => setMut(r.data)).catch((e) => toast.error(errMsg(e)));
  }, [pid, range]);
  useEffect(() => {
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, [load]);
  useEffect(() => {
    api.get("/users/lite").then((r) => setUsers(r.data));
  }, []);

  const add = async () => {
    if ((isRoot && !f.petugas_id) || !f.amount) return toast.error("Pilih petugas dan isi jumlah");
    try {
      await api.post("/cashbond/setoran", { ...f, petugas_id: isRoot ? f.petugas_id : user?.id });
      toast.success("Setoran cashbond ditambahkan, saldo bertambah");
      setF({ petugas_id: "", amount: 0, note: "", date: todayStr() });
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const cols = periodCols(nav);

  return (
    <div>
      <PageHeader title="Cashbond" subtitle="Modal berjalan petugas per periode: setoran cashbond, pencairan, angsuran, pelunasan, top up, biaya adm, denda, tabungan dan biaya operasional memperbarui saldo real-time. Konfirmasi periode menutup & mengarsipkan data, saldo kembali nol sampai setoran periode baru." />
      <SaldoCards staff={staff} />
      {(
        <Panel title="Tambah Setoran Cashbond" className="mb-5">
          <div className="grid sm:grid-cols-5 gap-3 items-end">
            {isRoot ? <Field label="Petugas"><NSelect value={f.petugas_id} onChange={(v) => setF({ ...f, petugas_id: v })} testid="cashbond-petugas-select"><option value="">— Pilih —</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></Field> : <Field label="Petugas"><Input value={user?.name || ""} disabled data-testid="cashbond-petugas-self" /></Field>}
            <Field label="Jumlah"><MoneyInput value={f.amount} onChange={(v) => setF({ ...f, amount: v })} testid="cashbond-amount-input" /></Field>
            <Field label="Tanggal"><Input type="date" max={todayStr()} value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} data-testid="cashbond-date-input" /></Field>
            <Field label="Catatan"><Input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} data-testid="cashbond-note-input" /></Field>
            <Button className="bg-emerald-700 hover:bg-emerald-800" onClick={add} data-testid="cashbond-add-btn"><Plus className="h-4 w-4 mr-1" />Tambah Setoran</Button>
          </div>
        </Panel>
      )}
      <Panel title="Mutasi Rekening Cashbond" className="mb-5" actions={mut && <ExportBar title="Mutasi Cashbond" subtitle={`${fmtDate(range.start)} – ${fmtDate(range.end)}`} columns={ledgerColumns} rows={mut.rows} footer={ledgerFooter(mut)} testid="cashbond-mutasi-export" />}>
        <div className="flex flex-wrap gap-4 items-end mb-4">
          <DateRange start={range.start} end={range.end} onChange={(s, e) => setRange({ start: s, end: e })} testid="cashbond-range" />
          {isRoot && <Field label="Petugas"><NSelect value={pid} onChange={setPid} testid="cashbond-filter-petugas"><option value="">Semua petugas</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></Field>}
        </div>
        {mut && <DataTable testid="cashbond-mutasi-table" columns={ledgerColumns} rows={mut.rows} footer={ledgerFooter(mut)} />}
      </Panel>
      <Panel title="Periode Cashbond" actions={<ExportBar title="Periode Cashbond" columns={cols} rows={rows} testid="cashbond-export" />}>
        <DataTable testid="cashbond-periods-table" columns={cols} rows={rows} />
        <p className="text-xs text-slate-500 mt-2">Konfirmasi periode menutup periode, mengarsipkan seluruh mutasinya, dan mengosongkan Saldo Cashbond & Saldo Kas di dasbor. Saldo terisi lagi saat setoran cashbond periode baru dimasukkan.</p>
      </Panel>
    </div>
  );
}
