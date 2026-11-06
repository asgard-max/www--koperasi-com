import React from "react";
import { toast } from "sonner";
import { FileSpreadsheet, FileText, FileType2 } from "lucide-react";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Label } from "./ui/label";
import { rp, COLORS, STATUS_LABEL, STATUS_CLS, fmtDate } from "../lib/api";
import { exportReport } from "../lib/export";
import { useAuth } from "../context/AuthContext";

export const PageHeader = ({ title, subtitle, actions }) => (
  <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-3 mb-6 fade-up">
    <div>
      <h1 className="font-heading text-2xl md:text-3xl font-bold tracking-tight text-slate-900" data-testid="page-title">{title}</h1>
      {subtitle && <p className="text-sm text-slate-500 mt-1">{subtitle}</p>}
    </div>
    {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
  </div>
);

export const Field = ({ label, children, className = "" }) => (
  <div className={`space-y-1.5 ${className}`}>
    <Label className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</Label>
    {children}
  </div>
);

export const NSelect = ({ value, onChange, children, testid, className = "", ...p }) => (
  <select
    data-testid={testid}
    value={value ?? ""}
    onChange={(e) => onChange(e.target.value)}
    className={`h-9 w-full rounded-md border border-slate-300 bg-white px-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-600 ${className}`}
    {...p}
  >
    {children}
  </select>
);

export const MoneyInput = ({ value, onChange, testid, ...p }) => (
  <Input
    data-testid={testid}
    inputMode="numeric"
    value={value ? Number(value).toLocaleString("id-ID") : ""}
    onChange={(e) => onChange(Number(e.target.value.replace(/\D/g, "")) || 0)}
    placeholder="0"
    className="font-mono"
    {...p}
  />
);

export const PercentInput = ({ value, onChange, testid, ...p }) => {
  const [txt, setTxt] = React.useState(value ? String(value).replace(".", ",") : "");
  React.useEffect(() => {
    setTxt((t) => (Number(t.replace(",", ".")) === Number(value) ? t : value ? String(value).replace(".", ",") : ""));
  }, [value]);
  const change = (e) => {
    const t = e.target.value.replace(/[^\d.,]/g, "").replace(/([.,].*)[.,]/, "$1");
    setTxt(t);
    onChange(Math.min(100, Number(t.replace(",", ".")) || 0));
  };
  return (
    <div className="relative flex-1">
      <Input data-testid={testid} inputMode="decimal" value={txt} onChange={change} placeholder="0" className="font-mono pr-8" {...p} />
      <span className="absolute right-3 top-1/2 -translate-y-1/2 text-sm text-slate-400 pointer-events-none">%</span>
    </div>
  );
};

export const FeeInput = ({ label, mode, value, onMode, onValue, testid, disabled }) => (
  <Field label={label}>
    <div className="flex gap-2">
      <div className="inline-flex shrink-0 rounded-md border border-slate-200 p-0.5 bg-slate-50" data-testid={`${testid}-mode`}>
        {[["persen", "%"], ["nominal", "Rp"]].map(([m, t]) => (
          <button key={m} type="button" disabled={disabled} onClick={() => { if (m !== mode) { onMode(m); onValue(0); } }} data-testid={`${testid}-mode-${m}`}
            className={`px-3 text-xs font-bold rounded transition-colors ${mode === m ? "bg-emerald-700 text-white" : "text-slate-600 hover:bg-white"}`}>{t}</button>
        ))}
      </div>
      {mode === "persen" ? (
        <PercentInput value={value} onChange={onValue} testid={`${testid}-value`} disabled={disabled} />
      ) : (
        <div className="relative flex-1">
          <span className="absolute left-3 top-1/2 -translate-y-1/2 text-sm text-slate-400 pointer-events-none">Rp</span>
          <MoneyInput value={value} onChange={onValue} testid={`${testid}-value`} disabled={disabled} className="font-mono pl-9" />
        </div>
      )}
    </div>
  </Field>
);

const MAX_DAYS = 123;
export const DateRange = ({ start, end, onChange, testid = "date-range" }) => {
  const set = (s, e) => {
    const diff = (new Date(e) - new Date(s)) / 86400000;
    if (diff < 0) return toast.error("Tanggal akhir harus setelah tanggal awal");
    if (diff > MAX_DAYS) return toast.error("Rentang tanggal maksimal 4 bulan");
    onChange(s, e);
  };
  return (
    <div className="grid grid-cols-2 sm:flex items-end gap-2 min-w-0" data-testid={testid}>
      <Field label="Dari">
        <Input type="date" value={start} onChange={(e) => set(e.target.value, end)} data-testid={`${testid}-start`} className="w-full sm:w-40 min-w-0" />
      </Field>
      <Field label="Sampai">
        <Input type="date" value={end} onChange={(e) => set(start, e.target.value)} data-testid={`${testid}-end`} className="w-full sm:w-40 min-w-0" />
      </Field>
    </div>
  );
};

export const ColorBadge = ({ v }) => {
  const c = COLORS.find((x) => x.v === v);
  if (!c) return <span className="text-slate-400">-</span>;
  return <span className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-semibold ${c.cls}`}>{c.label}</span>;
};

export const ColorSelect = ({ value, onChange, testid = "color-select" }) => (
  <NSelect value={value} onChange={onChange} testid={testid}>
    <option value="">— Pilih kode warna —</option>
    {COLORS.map((c) => <option key={c.v} value={c.v}>{c.label}</option>)}
  </NSelect>
);

export const StatusBadge = ({ s }) => (
  <span className={`inline-flex rounded border px-2 py-0.5 text-[11px] font-semibold whitespace-nowrap ${STATUS_CLS[s] || STATUS_CLS.baru}`} data-testid={`status-${s}`}>
    {STATUS_LABEL[s] || s}
  </span>
);

export const Stat = ({ label, value, sub, onClick, testid, accent = "emerald", icon: Icon }) => (
  <button
    type="button"
    onClick={onClick}
    data-testid={testid}
    className={`group text-left bg-white rounded-lg border border-slate-200 p-4 shadow-sm transition-[transform,box-shadow,border-color] duration-200 ${onClick ? "hover:-translate-y-0.5 hover:shadow-md hover:border-emerald-400 cursor-pointer" : "cursor-default"}`}
  >
    <div className="flex items-start justify-between">
      <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">{label}</span>
      {Icon && <Icon className={`h-4 w-4 text-${accent}-600`} />}
    </div>
    <div className="mt-2 font-mono text-lg md:text-xl font-bold tracking-tight text-slate-900">{value}</div>
    {sub && <div className="mt-1 text-xs text-slate-500">{sub}</div>}
  </button>
);

const cellVal = (c, r, i) => {
  if (c.key === "_no") return i + 1;
  if (c.render) return c.render(r, i);
  if (c.money) return rp(r[c.key]);
  if (c.date) return fmtDate(r[c.key]);
  return r[c.key] ?? "-";
};

export const DataTable = ({ columns, rows, footer, testid = "data-table", empty = "Belum ada data", rowClass, onRowClick }) => (
  <div className="bg-white rounded-lg border border-slate-200 shadow-sm overflow-x-auto" data-testid={testid}>
    <table className="w-full text-xs md:text-sm">
      <thead className="bg-slate-50 border-b border-slate-200">
        <tr>
          {columns.map((c) => (
            <th key={c.key + c.label} className={`px-3 py-2.5 font-semibold text-slate-600 whitespace-nowrap ${c.money || c.right ? "text-right" : "text-left"}`}>{c.label}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.length === 0 && (
          <tr><td colSpan={columns.length} className="px-3 py-10 text-center text-slate-400">{empty}</td></tr>
        )}
        {rows.map((r, i) => (
          <tr key={r.id || i} onClick={onRowClick ? () => onRowClick(r) : undefined} className={`border-b border-slate-100 hover:bg-emerald-50/40 transition-colors ${onRowClick ? "cursor-pointer" : ""} ${rowClass ? rowClass(r) : ""}`} data-testid={`${testid}-row-${i}`}>
            {columns.map((c) => (
              <td key={c.key + c.label} className={`px-3 py-2 align-middle ${c.money || c.right ? "text-right font-mono whitespace-nowrap" : ""} ${c.cls || ""}`}>{cellVal(c, r, i)}</td>
            ))}
          </tr>
        ))}
      </tbody>
      {footer && footer.length > 0 && (
        <tfoot className="bg-slate-100 border-t-2 border-slate-300">
          {footer.map((f, fi) => (
            <tr key={fi} data-testid={`${testid}-footer-${fi}`}>
              {columns.map((c, i) => (
                <td key={c.key + c.label} className={`px-3 py-2.5 font-bold text-slate-900 ${c.money || c.right ? "text-right font-mono whitespace-nowrap" : ""}`}>
                  {i === 0 ? f.label : f.cells?.[c.key] != null ? (c.money || f.money ? rp(f.cells[c.key]) : f.cells[c.key]) : ""}
                </td>
              ))}
            </tr>
          ))}
        </tfoot>
      )}
    </table>
  </div>
);

export const ExportBar = ({ title, subtitle, columns, rows, footer, sections, testid = "export" }) => {
  const { settings } = useAuth();
  const run = async (fmt) => {
    try {
      await exportReport(fmt, { title, subtitle, columns, rows, footer, sections, koperasi: settings?.nama_koperasi });
      toast.success("Laporan berhasil diunduh");
    } catch (e) {
      toast.error("Gagal mengunduh laporan");
    }
  };
  return (
    <div className="flex gap-2">
      <Button variant="outline" size="sm" onClick={() => run("excel")} data-testid={`${testid}-excel-btn`}><FileSpreadsheet className="h-4 w-4 mr-1 text-emerald-700" />Excel</Button>
      <Button variant="outline" size="sm" onClick={() => run("pdf")} data-testid={`${testid}-pdf-btn`}><FileText className="h-4 w-4 mr-1 text-red-600" />PDF</Button>
      <Button variant="outline" size="sm" onClick={() => run("word")} data-testid={`${testid}-word-btn`}><FileType2 className="h-4 w-4 mr-1 text-blue-600" />Word</Button>
    </div>
  );
};

export const Panel = ({ title, children, actions, className = "" }) => (
  <section className={`bg-white rounded-lg border border-slate-200 shadow-sm p-4 md:p-5 ${className}`}>
    {(title || actions) && (
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        {title && <h2 className="font-heading text-base md:text-lg font-semibold text-slate-900">{title}</h2>}
        {actions}
      </div>
    )}
    {children}
  </section>
);
