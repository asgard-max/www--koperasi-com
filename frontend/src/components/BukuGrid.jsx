import React from "react";
import { fmtDate, todayStr, COLORS } from "../lib/api";

export const DAYS = Array.from({ length: 30 }, (_, i) => i + 1);
const num = (v) => (v ? Number(v).toLocaleString("id-ID") : "");
const tot = (v) => Number(v || 0).toLocaleString("id-ID");
const wide = () => typeof window !== "undefined" && window.innerWidth >= 768;
const th = "border border-slate-400 bg-emerald-50 px-1.5 py-2 text-[11px] font-bold uppercase text-slate-700 whitespace-nowrap";
const td = "border border-slate-300 px-1.5 py-1.5 text-[11px] whitespace-nowrap";
const stick = (left, w, on = true) => ({ ...(on ? { position: "sticky", left, zIndex: 2, boxShadow: "inset -1px 0 0 #94a3b8" } : {}), ...(w ? { width: w, minWidth: w, maxWidth: w } : {}) });
const cellSum = (c) => c.reduce((s, p) => s + p.amount, 0);
const NW = () => (wide() ? 170 : 140);

const Cell = ({ r, i, onCell, month, from, to, hol }) => {
  const ps = r.cells[i];
  const amt = cellSum(ps);
  const d = `${month}-${String(i + 1).padStart(2, "0")}`;
  const libur = hol.has(d);
  const inRange = d >= from && d <= to && new Date(`${d}T00:00:00`).getDate() === i + 1;
  const open = !libur && r.status === "aktif" && inRange && d >= r.date.slice(0, 10) && d <= todayStr();
  return (
    <td className={`${td} p-0 text-right font-mono ${libur ? "bg-rose-50" : d === todayStr() ? "bg-amber-50" : !ps.length && !open ? "bg-slate-50" : ""}`} data-testid={`buku-cell-${month}-${r.loan_id}-${i + 1}`}>
      <button type="button" onClick={() => onCell(r, i, d)} disabled={!ps.length && !open}
        title={libur ? "Hari libur" : ps.length ? ps.map((p) => p.receipt_no).join(", ") : open ? `Input cicilan tgl ${fmtDate(d)}` : ""}
        className={`w-full h-full min-h-[30px] px-1 transition-colors ${ps.length ? "text-emerald-800 font-semibold hover:bg-emerald-100" : open ? "hover:bg-amber-100 cursor-pointer" : "cursor-default"}`}>
        {amt ? num(amt) : libur ? <span className="block text-center text-[8px] font-bold text-rose-600" data-testid="buku-libur">LIBUR</span> : ""}{ps.length > 1 && <sup className="text-[8px] text-slate-400 ml-0.5">{ps.length}</sup>}
      </button>
    </td>
  );
};

const Tags = ({ r, idx }) => {
  const c = COLORS.find((x) => x.v === r.color);
  return (
    <span className="inline-flex items-center gap-1 shrink-0">
      {c && <span className="h-2.5 w-2.5 rounded-full ring-1 ring-black/10" style={{ background: c.dot }} title={`Kode warna ${c.label}`} data-testid={`buku-color-${idx}`} />}
      {r.kind === "topup" && <span className="rounded bg-blue-600 text-white px-1 text-[8px] font-bold leading-[14px]" data-testid={`buku-topup-${idx}`}>TOP UP</span>}
      {r.kind === "cashbond" && <span className="rounded bg-violet-600 text-white px-1 text-[8px] font-bold leading-[14px]">CB</span>}
    </span>
  );
};

const Row = ({ r, idx, onCell, onKet, onName, month, from, to, hol }) => (
  <tr className={`bg-white ${r.status !== "aktif" ? "opacity-70" : ""}`} data-testid={`buku-row-${month}-${idx}`}>
    <td className={`${td} text-center bg-white`} style={stick(0, 36)}>{idx + 1}</td>
    <td className={`${td} bg-white`} style={stick(36, 88, wide())}>{fmtDate(r.date)}</td>
    <td className={`${td} bg-white p-0`} style={stick(wide() ? 124 : 36, NW())}>
      <button type="button" onClick={() => onName(r)} className="w-full text-left px-1.5 py-1.5 hover:bg-emerald-50" title="Lihat riwayat transaksi" data-testid={`buku-name-${month}-${idx}`}>
        <div className="flex items-center gap-1 font-semibold"><Tags r={r} idx={idx} /><span className="truncate underline decoration-dotted decoration-slate-300 underline-offset-2">{r.nasabah_name}</span></div>
        <div className="text-[9px] text-slate-400 truncate">{r.petugas_name}{r.wilayah ? ` · ${r.wilayah}` : ""}</div>
      </button>
    </td>
    <td className={`${td} text-right font-mono`}>{num(r.pokok)}</td>
    <td className={`${td} text-right font-mono`}>{num(r.angsuran)}</td>
    <td className={`${td} text-right font-mono font-semibold`}>{num(r.saldo)}</td>
    {DAYS.map((d, i) => <Cell key={d} r={r} i={i} onCell={onCell} month={month} from={from} to={to} hol={hol} />)}
    <td className={`${td} text-right font-mono font-bold bg-emerald-50/60`} data-testid={`buku-jumlah-${month}-${idx}`}>{tot(r.jumlah)}</td>
    <td className={`${td} min-w-[140px] p-0`}>
      <button type="button" onClick={() => onKet(r)} className="w-full text-left px-1.5 py-1.5 hover:bg-slate-100" data-testid={`buku-ket-${month}-${idx}`}>
        {r.status === "lunas" && <b className="text-emerald-700 mr-1">{r.lunas_via === "topup" ? "LUNAS (TOP UP)" : "LUNAS"}</b>}
        {r.extra.length > 0 && <b className="text-amber-700 mr-1">Tgl 31: {num(cellSum(r.extra))}</b>}
        {r.ket || (!r.extra.length && r.status !== "lunas" && <span className="text-slate-300">tambah ket</span>)}
      </button>
    </td>
  </tr>
);

export default function BukuGrid({ rows, onCell, onKet, onName, month, from, to, holidays = [] }) {
  const hol = new Set(holidays);
  const sum = (f) => rows.reduce((s, r) => s + (f(r) || 0), 0);
  const p = { onCell, onKet, onName, month, from, to, hol };
  return (
    <div className="overflow-auto max-h-[70vh] rounded-lg border border-slate-300 bg-white shadow-sm" data-testid={`buku-grid-${month}`}>
      <table className="border-collapse w-max min-w-full">
        <thead className="sticky top-0 z-10">
          <tr>
            <th className={th} style={stick(0, 36)}>No</th>
            <th className={th} style={stick(36, 88, wide())}>Tgl</th>
            <th className={th} style={stick(wide() ? 124 : 36, NW())}>Nama Nasabah</th>
            <th className={th}>PJM</th>
            <th className={th}>Ags</th>
            <th className={th}>Saldo</th>
            {DAYS.map((d) => {
              const lib = hol.has(`${month}-${String(d).padStart(2, "0")}`);
              return <th key={d} className={`${th} min-w-[58px] ${lib ? "!bg-rose-100 !text-rose-700" : ""}`} title={lib ? "Hari libur" : ""}>{d}{lib && <div className="text-[8px] leading-none">LIBUR</div>}</th>;
            })}
            <th className={`${th} min-w-[80px] bg-emerald-100`}>Jumlah</th>
            <th className={th}>Ket</th>
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && <tr><td colSpan={38} className="p-8 text-center text-sm text-slate-400">Belum ada pinjaman di periode ini</td></tr>}
          {rows.map((r, i) => <Row key={r.loan_id} r={r} idx={i} {...p} />)}
        </tbody>
        <tfoot className="sticky bottom-0 z-10">
          <tr className="bg-slate-100 font-bold" data-testid={`buku-total-row-${month}`}>
            <td colSpan={3} className={`${td} bg-slate-100 uppercase`} style={wide() ? stick(0, 294) : {}}>Jumlah ({rows.length})</td>
            <td className={`${td} text-right font-mono`} data-testid={`buku-total-pjm-${month}`}>{tot(sum((r) => r.pokok))}</td>
            <td className={`${td} text-right font-mono`} data-testid={`buku-total-ags-${month}`}>{tot(sum((r) => r.angsuran))}</td>
            <td className={`${td} text-right font-mono`} data-testid={`buku-total-saldo-${month}`}>{tot(sum((r) => r.saldo))}</td>
            {DAYS.map((d, i) => <td key={d} className={`${td} text-right font-mono`}>{num(sum((r) => cellSum(r.cells[i])))}</td>)}
            <td className={`${td} text-right font-mono bg-emerald-100`} data-testid={`buku-total-jumlah-${month}`}>{tot(sum((r) => r.jumlah))}</td>
            <td className={td} />
          </tr>
        </tfoot>
      </table>
    </div>
  );
}
