import React from "react";
import { fmtDate, todayStr } from "../lib/api";

export const DAYS = Array.from({ length: 30 }, (_, i) => i + 1);
const num = (v) => (v ? Number(v).toLocaleString("id-ID") : "");
const tot = (v) => Number(v || 0).toLocaleString("id-ID");
const wide = () => typeof window !== "undefined" && window.innerWidth >= 768;
const th = "border border-slate-400 bg-emerald-50 px-1.5 py-2 text-[11px] font-bold uppercase text-slate-700 whitespace-nowrap";
const td = "border border-slate-300 px-1.5 py-1.5 text-[11px] whitespace-nowrap";
const stick = (left, w, on = true) => ({ ...(on ? { position: "sticky", left, zIndex: 2, boxShadow: "inset -1px 0 0 #94a3b8" } : {}), ...(w ? { width: w, minWidth: w, maxWidth: w } : {}) });

const Cell = ({ r, i, onCell, month }) => {
  const ps = r.cells[i];
  const amt = ps.reduce((s, p) => s + p.amount, 0);
  const d = `${month}-${String(i + 1).padStart(2, "0")}`;
  const open = r.status === "aktif" && d >= r.date.slice(0, 10) && d <= todayStr() && new Date(`${d}T00:00:00`).getDate() === i + 1;
  const today = d === todayStr();
  return (
    <td className={`${td} p-0 text-right font-mono ${today ? "bg-amber-50" : !ps.length && !open ? "bg-slate-50" : ""}`} data-testid={`buku-cell-${r.loan_id}-${i + 1}`}>
      <button type="button" onClick={() => onCell(r, i, d)} disabled={!ps.length && !open}
        title={ps.length ? ps.map((p) => p.receipt_no).join(", ") : open ? `Input cicilan tgl ${fmtDate(d)}` : ""}
        className={`w-full h-full min-h-[30px] px-1 transition-colors ${ps.length ? "text-emerald-800 font-semibold hover:bg-emerald-100" : open ? "hover:bg-amber-100 cursor-pointer" : "cursor-default"}`}>
        {amt ? num(amt) : ""}{ps.length > 1 && <sup className="text-[8px] text-slate-400 ml-0.5">{ps.length}</sup>}
      </button>
    </td>
  );
};

const Row = ({ r, idx, onCell, onKet, month }) => (
  <tr className={`bg-white ${r.status !== "aktif" ? "opacity-60" : ""}`} data-testid={`buku-row-${idx}`}>
    <td className={`${td} text-center bg-white`} style={stick(0, 36)}>{idx + 1}</td>
    <td className={`${td} bg-white`} style={stick(36, 88, wide())}>{fmtDate(r.date)}</td>
    <td className={`${td} bg-white font-semibold`} style={stick(wide() ? 124 : 36, wide() ? 170 : 120)}><div className="truncate">{r.nasabah_name}</div><div className="text-[9px] font-normal text-slate-400 truncate">{r.petugas_name}{r.wilayah ? ` · ${r.wilayah}` : ""}</div></td>
    <td className={`${td} text-right font-mono`}>{num(r.pokok)}</td>
    <td className={`${td} text-right font-mono`}>{num(r.angsuran)}</td>
    <td className={`${td} text-right font-mono font-semibold`}>{num(r.saldo)}</td>
    {DAYS.map((d, i) => <Cell key={d} r={r} i={i} onCell={onCell} month={month} />)}
    <td className={`${td} min-w-[140px] p-0`}>
      <button type="button" onClick={() => onKet(r)} className="w-full text-left px-1.5 py-1.5 hover:bg-slate-100" data-testid={`buku-ket-${idx}`}>
        {r.status === "lunas" && <b className="text-emerald-700 mr-1">LUNAS</b>}{r.extra.length > 0 && <b className="text-amber-700 mr-1" data-testid={`buku-day31-${idx}`}>Tgl 31: {num(r.extra.reduce((s, p) => s + p.amount, 0))}</b>}{r.ket || (!r.extra.length && r.status !== "lunas" && <span className="text-slate-300">tambah ket</span>)}
      </button>
    </td>
  </tr>
);

export default function BukuGrid({ rows, onCell, onKet, month }) {
  const sum = (f) => rows.reduce((s, r) => s + (f(r) || 0), 0);
  return (
    <div className="overflow-auto max-h-[70vh] rounded-lg border border-slate-300 bg-white shadow-sm" data-testid="buku-grid">
      <table className="border-collapse w-max min-w-full">
        <thead className="sticky top-0 z-10">
          <tr>
            <th className={th} style={stick(0, 36)}>No</th>
            <th className={th} style={stick(36, 88, wide())}>Tgl</th>
            <th className={th} style={stick(wide() ? 124 : 36, wide() ? 170 : 120)}>Nama Nasabah</th>
            <th className={th}>PJM</th>
            <th className={th}>Ags</th>
            <th className={th}>Saldo</th>
            {DAYS.map((d) => <th key={d} className={`${th} min-w-[58px]`}>{d}</th>)}
            <th className={th}>Ket</th>
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && <tr><td colSpan={37} className="p-8 text-center text-sm text-slate-400">Belum ada pinjaman di buku cicilan</td></tr>}
          {rows.map((r, i) => <Row key={r.loan_id} r={r} idx={i} onCell={onCell} onKet={onKet} month={month} />)}
        </tbody>
        <tfoot className="sticky bottom-0 z-10">
          <tr className="bg-slate-100 font-bold" data-testid="buku-total-row">
            <td colSpan={3} className={`${td} bg-slate-100 uppercase`} style={wide() ? stick(0, 294) : {}}>Jumlah ({rows.length})</td>
            <td className={`${td} text-right font-mono`} data-testid="buku-total-pjm">{tot(sum((r) => r.pokok))}</td>
            <td className={`${td} text-right font-mono`} data-testid="buku-total-ags">{tot(sum((r) => r.angsuran))}</td>
            <td className={`${td} text-right font-mono`} data-testid="buku-total-saldo">{tot(sum((r) => r.saldo))}</td>
            {DAYS.map((d, i) => <td key={d} className={`${td} text-right font-mono`}>{num(sum((r) => r.cells[i].reduce((s, p) => s + p.amount, 0)))}</td>)}
            <td className={td} />
          </tr>
        </tfoot>
      </table>
    </div>
  );
}
