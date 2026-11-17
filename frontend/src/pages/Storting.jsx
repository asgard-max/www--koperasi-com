import React, { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Input } from "../components/ui/input";
import { Button } from "../components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { PageHeader, Field, NSelect, ExportBar, Panel, MoneyInput } from "../components/common";
import { api, errMsg, todayStr, fmtDate, rp } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import useWilayah from "../lib/useWilayah";

const num = (v) => (v ? Number(v).toLocaleString("id-ID") : "");
const th = "border border-slate-400 bg-emerald-50 px-1.5 py-1.5 text-[11px] font-bold uppercase text-slate-700 whitespace-nowrap text-center";
const td = "border border-slate-300 px-1.5 py-1.5 text-[11px] whitespace-nowrap text-right font-mono";
const GROUPS = [
  ["Jumlah Anggota", [["ang_m", "M"], ["ang_k", "K"], ["ang_j", "Jumlah"]]],
  ["Jumlah Target", [["tg_m", "M"], ["tg_k", "K"], ["tg_j", "Jumlah"]]],
  ["Dropan", [["drop_h", "Harian"], ["drop_j", "Jumlah"]]],
  ["Administrasi", [["adm_h", "Harian"], ["adm_j", "Jumlah"]]],
  ["Tabungan", [["tab_m", "Masuk"], ["tab_k", "Keluar"], ["tab_j", "Jumlah"]]],
  ["Storting", [["st_h", "Harian"], ["st_j", "Jumlah"]]],
];
const SINGLE = [["kasbon", "Kasbon"], ["tunai", "Tunai"], ["tf", "TF"]];
const COUNT = new Set(["ang_m", "ang_k", "ang_j"]);
const SUM_KEYS = ["ang_m", "ang_k", "tg_m", "tg_k", "drop_h", "adm_h", "tab_m", "tab_k", "st_h", "kasbon", "tunai", "tf"];
const LAST_KEYS = ["ang_j", "tg_j", "drop_j", "adm_j", "tab_j", "st_j"];
const exportCols = [{ key: "day", label: "Tgl" }, ...GROUPS.flatMap(([g, cs]) => cs.map(([k, l]) => ({ key: k, label: `${g} ${l}`, money: !COUNT.has(k) }))), ...SINGLE.map(([k, l]) => ({ key: k, label: l, money: true }))];

const ManualDialog = ({ row, onClose, onSave }) => {
  const [v, setV] = useState({ tunai: 0, tf: 0 });
  useEffect(() => { if (row) setV({ tf: row.tf }); }, [row]);
  return (
    <Dialog open={!!row} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-sm" data-testid="storting-manual-dialog">
        <DialogHeader><DialogTitle className="font-heading">TF — {row && fmtDate(row.date)}</DialogTitle></DialogHeader>
        <div className="space-y-4">
          <Field label="TF (Transfer)"><MoneyInput value={v.tf} onChange={(x) => setV({ ...v, tf: x })} testid="storting-manual-tf" /></Field>
        </div>
        <DialogFooter><Button className="bg-emerald-700 hover:bg-emerald-800" onClick={() => onSave(v)} data-testid="storting-manual-save">Simpan</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

const BookHead = ({ d, logo, nama }) => {
  const m = new Date(`${d.month}-01T00:00:00`);
  const item = (k, v, id) => <span className="whitespace-nowrap"><b className="uppercase">{k}</b> <span className="border-b border-dotted border-slate-500 px-2 font-semibold" data-testid={id}>{v}</span></span>;
  return (
    <div className="space-y-3 mb-3">
      <div className="flex items-center justify-center gap-4">
        {logo && <img src={logo} alt="" className="h-10 w-10 md:h-14 md:w-14 object-contain" />}
        <h2 className="font-heading font-black text-lg md:text-3xl uppercase tracking-wide text-slate-900 text-center" data-testid="storting-title">{nama}</h2>
        {logo && <img src={logo} alt="" className="h-10 w-10 md:h-14 md:w-14 object-contain hidden sm:block" />}
      </div>
      <div className="flex flex-wrap gap-x-8 gap-y-2 text-xs md:text-sm text-slate-800">
        {item("Nama", `${d.nama}${d.wilayah ? ` · ${d.wilayah}` : ""}`, "storting-head-nama")}
        {item("Bulan", m.toLocaleDateString("id-ID", { month: "long" }), "storting-head-bulan")}
        {item("Tahun", m.getFullYear(), "storting-head-tahun")}
        {item("Saldo (Sisa Utang)", rp(d.saldo), "storting-head-saldo")}
      </div>
    </div>
  );
};

const BookTable = ({ d, onManual }) => {
  const rows = d.rows.filter((r) => !r.future);
  const last = rows[rows.length - 1] || {};
  const tot = Object.fromEntries([...SUM_KEYS.map((k) => [k, rows.reduce((s, r) => s + r[k], 0)]), ...LAST_KEYS.map((k) => [k, last[k] || 0])]);
  const cell = (r, k) => (COUNT.has(k) ? (r[k] || "") : num(r[k]));
  return (
    <div className="overflow-auto max-h-[72vh] rounded-lg border border-slate-300 bg-white shadow-sm" data-testid="storting-table">
      <table className="border-collapse w-max min-w-full">
        <thead className="sticky top-0 z-10">
          <tr>
            <th rowSpan={2} className={`${th} sticky left-0 z-20 min-w-[44px]`}>Tgl</th>
            {GROUPS.map(([g, cs]) => <th key={g} colSpan={cs.length} className={th}>{g}</th>)}
            {SINGLE.map(([k, l]) => <th key={k} rowSpan={2} className={`${th} min-w-[86px]`}>{l}</th>)}
          </tr>
          <tr>{GROUPS.flatMap(([g, cs]) => cs.map(([k, l]) => <th key={k} className={`${th} font-semibold normal-case`} style={{ minWidth: COUNT.has(k) ? 48 : 86 }}>{l}</th>))}</tr>
        </thead>
        <tbody>
          {d.rows.map((r) => (
            <tr key={r.date} className={r.libur ? "bg-rose-50" : r.future ? "bg-slate-50 text-slate-300" : r.date === todayStr() ? "bg-amber-50" : "bg-white"} data-testid={`storting-row-${r.day}`}>
              <td className={`${td} text-center font-bold sticky left-0 bg-inherit`} style={{ boxShadow: "inset -1px 0 0 #94a3b8" }}>{r.day}{r.libur && <div className="text-[8px] leading-none text-rose-600" data-testid={`storting-libur-${r.day}`}>LIBUR</div>}</td>
              {GROUPS.flatMap(([, cs]) => cs.map(([k]) => <td key={k} className={`${td} ${k.endsWith("_j") ? "bg-emerald-50/40 font-semibold" : ""}`}>{r.future ? "" : cell(r, k)}</td>))}
              <td className={td}>{num(r.kasbon)}</td>
              <td className={`${td} font-semibold ${r.tunai < 0 ? "text-red-600" : ""}`} data-testid={`storting-tunai-${r.day}`}>{r.future ? "" : num(r.tunai)}</td>
              {["tf"].map((k) => (
                <td key={k} className={`${td} p-0`}>
                  <button type="button" disabled={!d.editable || r.future} onClick={() => onManual(r)} data-testid={`storting-${k}-${r.day}`}
                    className={`w-full min-h-[28px] px-1.5 text-right ${d.editable && !r.future ? "hover:bg-amber-100 cursor-pointer" : "cursor-default"}`}>{num(r[k])}</button>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
        <tfoot className="sticky bottom-0 z-10">
          <tr className="bg-slate-100 font-bold" data-testid="storting-total-row">
            <td className={`${td} text-center sticky left-0 bg-slate-100 uppercase`}>Jml</td>
            {GROUPS.flatMap(([, cs]) => cs.map(([k]) => <td key={k} className={td} data-testid={`storting-total-${k}`}>{COUNT.has(k) ? tot[k] : Number(tot[k]).toLocaleString("id-ID")}</td>))}
            {SINGLE.map(([k]) => <td key={k} className={td} data-testid={`storting-total-${k}`}>{Number(tot[k]).toLocaleString("id-ID")}</td>)}
          </tr>
        </tfoot>
      </table>
    </div>
  );
};

export default function Storting() {
  const { isRoot, user, settings } = useAuth();
  const [month, setMonth] = useState(todayStr().slice(0, 7));
  const [pid, setPid] = useState("");
  const [wil, setWil] = useState("");
  const [users, setUsers] = useState([]);
  const [d, setD] = useState(null);
  const [manual, setManual] = useState(null);
  const wilList = useWilayah();
  const reqId = useRef(0);
  useEffect(() => {
    if (isRoot) api.get("/users/lite").then((r) => setUsers(r.data));
  }, [isRoot]);
  const load = useCallback(() => {
    const id = ++reqId.current;
    api.get("/reports/storting", { params: { month, petugas_id: pid || undefined, wilayah: wil || undefined } })
      .then((r) => { if (id === reqId.current) setD(r.data); }).catch((e) => toast.error(errMsg(e)));
  }, [month, pid, wil]);
  useEffect(() => {
    load();
  }, [load]);
  const save = async (v) => {
    try {
      await api.put("/reports/storting/manual", { petugas_id: pid || user.id, wilayah: wil, date: manual.date, ...v });
      toast.success("TF disimpan");
      setManual(null);
      load();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const live = d ? d.rows.filter((r) => !r.future) : [];
  const lastRow = live[live.length - 1] || {};
  const foot = [{ label: "Jml", cells: Object.fromEntries([...SUM_KEYS.map((k) => [k, live.reduce((s, r) => s + r[k], 0)]), ...LAST_KEYS.map((k) => [k, lastRow[k] || 0])]) }];
  const sub = d ? `Nama ${d.nama}${d.wilayah ? ` (${d.wilayah})` : ""} · Bulan ${d.month} · Saldo ${rp(d.saldo)}` : "";

  return (
    <div className="space-y-5">
      <PageHeader title="Storting" subtitle="Buku storting harian per petugas: anggota, target, dropan, administrasi, tabungan, storting, kasbon, tunai dan TF."
        actions={d && <ExportBar title={`Storting ${settings?.nama_koperasi || ""}`} subtitle={sub} columns={exportCols} rows={live} footer={foot} testid="storting-export" />} />
      <Panel className="md:p-6">
        <div className="grid grid-cols-2 lg:grid-cols-[180px_1fr_1fr] gap-4 items-end max-w-3xl">
          <Field label="Bulan"><Input type="month" value={month} max={todayStr().slice(0, 7)} onChange={(e) => e.target.value && setMonth(e.target.value)} data-testid="storting-month" /></Field>
          {isRoot && <Field label="Petugas"><NSelect value={pid} onChange={setPid} testid="storting-petugas-filter"><option value="">Semua petugas</option>{users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</NSelect></Field>}
          <Field label="Wilayah"><NSelect value={wil} onChange={setWil} testid="storting-wilayah-filter"><option value="">Semua wilayah</option>{wilList.map((w) => <option key={w} value={w}>{w}</option>)}</NSelect></Field>
        </div>
      </Panel>
      {d && (
        <Panel className="md:p-6">
          <BookHead d={d} logo={settings?.logo} nama={settings?.nama_koperasi} />
          <BookTable d={d} onManual={setManual} />
          <p className="text-xs text-slate-500 mt-2">{d.editable ? "Administrasi = 10% dari Dropan harian. Storting = angsuran + pelunasan + pelunasan via top up. Tunai = Kasbon + Storting + Administrasi + Tabungan Masuk − Dropan − Tabungan Keluar. Klik sel TF untuk mengisi transfer." : "Administrasi = 10% dari Dropan harian. Storting = angsuran + pelunasan + pelunasan via top up. Tunai = Kasbon + Storting + Administrasi + Tabungan Masuk − Dropan − Tabungan Keluar. Pilih satu petugas untuk mengisi TF."}</p>
        </Panel>
      )}
      <ManualDialog row={manual} onClose={() => setManual(null)} onSave={save} />
    </div>
  );
}
