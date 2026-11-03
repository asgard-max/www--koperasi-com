import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Plus } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { PageHeader, DataTable, Field, NSelect, MoneyInput, Panel, ExportBar } from "../components/common";
import { api, errMsg, rp, fmtDate, todayStr } from "../lib/api";
import { useAuth } from "../context/AuthContext";

export default function CashbondPetugas() {
  const { isRoot } = useAuth();
  const nav = useNavigate();
  const [rows, setRows] = useState([]);
  const [users, setUsers] = useState([]);
  const [pid, setPid] = useState("");
  const [f, setF] = useState({ petugas_id: "", amount: 0, note: "", date: todayStr() });
  const load = useCallback(() => api.get("/cashbond/periods", { params: { petugas_id: pid || undefined } }).then((r) => setRows(r.data)), [pid]);
  useEffect(() => {
    load();
    api.get("/users/lite").then((r) => setUsers(r.data));
  }, [load]);

  const add = async () => {
    if (!f.petugas_id || !f.amount) return toast.error("Pilih petugas dan isi jumlah");
    try {
      await api.post("/cashbond/setoran", f);
      toast.success("Modal cashbond ditambahkan");
      setF({ petugas_id: "", amount: 0, note: "", date: todayStr() });
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };

  const columns = [
    { key: "_no", label: "No" },
    { key: "start_date", label: "Mulai", date: true },
    { key: "petugas_name", label: "Petugas", cls: "font-semibold" },
    { key: "period_no", label: "Periode", text: (r) => `#${r.period_no}`, render: (r) => `#${r.period_no}` },
    { key: "modal", label: "Modal Cashbond", money: true },
    { key: "used", label: "Terpakai", money: true },
    { key: "sisa", label: "Sisa Saldo", money: true, cls: "font-bold text-emerald-800" },
    { key: "status", label: "Status", text: (r) => (r.status === "open" ? "Berjalan" : "Dikonfirmasi"), render: (r) => <span className={`text-xs font-semibold ${r.status === "open" ? "text-amber-700" : "text-emerald-700"}`}>{r.status === "open" ? "Berjalan" : `Dikonfirmasi ${fmtDate(r.confirmed_at)}`}</span> },
    { key: "aksi", label: "", noExport: true, render: (r, i) => <Button size="sm" variant="outline" onClick={() => nav(`/cashbond-petugas/${r.id}`)} data-testid={`cashbond-detail-btn-${i}`}>Rincian</Button> },
  ];
  const sum = (k) => rows.reduce((s, r) => s + r[k], 0);

  return (
    <div>
      <PageHeader title="Cashbond Petugas" subtitle="Modal cashbond per petugas, dicatat per periode terpisah. Setelah periode dikonfirmasi, setoran berikutnya otomatis membuka periode baru dari nol."
        actions={<ExportBar title="Cashbond Petugas" columns={columns} rows={rows} footer={[{ label: "Total", cells: { modal: sum("modal"), used: sum("used"), sisa: sum("sisa") } }]} testid="cashbond-export" />} />
      {isRoot && (
        <Panel title="Tambah Modal Cashbond" className="mb-5">
          <div className="grid sm:grid-cols-5 gap-3 items-end">
            <Field label="Petugas"><NSelect value={f.petugas_id} onChange={(v) => setF({ ...f, petugas_id: v })} testid="cashbond-petugas-select"><option value="">— Pilih —</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></Field>
            <Field label="Jumlah"><MoneyInput value={f.amount} onChange={(v) => setF({ ...f, amount: v })} testid="cashbond-amount-input" /></Field>
            <Field label="Tanggal"><Input type="date" max={todayStr()} value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} data-testid="cashbond-date-input" /></Field>
            <Field label="Catatan"><Input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} data-testid="cashbond-note-input" /></Field>
            <Button className="bg-emerald-700 hover:bg-emerald-800" onClick={add} data-testid="cashbond-add-btn"><Plus className="h-4 w-4 mr-1" />Tambah Modal</Button>
          </div>
        </Panel>
      )}
      {isRoot && (
        <div className="w-56 mb-3"><NSelect value={pid} onChange={setPid} testid="cashbond-filter-petugas"><option value="">Semua petugas</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></div>
      )}
      <DataTable testid="cashbond-periods-table" columns={columns} rows={rows} footer={[{ label: "Total", cells: { modal: sum("modal"), used: sum("used"), sisa: sum("sisa") } }]} />
      <p className="text-xs text-slate-500 mt-2">Sisa saldo = modal cashbond − total dana yang dicairkan ke nasabah. Total sisa periode berjalan: {rp(rows.filter((r) => r.status === "open").reduce((s, r) => s + r.sisa, 0))}</p>
    </div>
  );
}
