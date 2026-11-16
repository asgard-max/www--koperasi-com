import axios from "axios";

export const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
export const api = axios.create({ baseURL: API });

api.interceptors.request.use((c) => {
  const t = localStorage.getItem("kop_token");
  if (t) c.headers.Authorization = `Bearer ${t}`;
  return c;
});

api.interceptors.response.use(
  (r) => r,
  (e) => {
    if (e.response?.status === 401 && !String(e.config?.url).includes("/auth/login")) {
      localStorage.removeItem("kop_token");
      if (window.location.pathname !== "/login") window.location.href = "/login";
    }
    return Promise.reject(e);
  }
);

export function errMsg(e) {
  const d = e?.response?.data?.detail;
  if (d == null) return e?.message || "Terjadi kesalahan, coba lagi.";
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => x?.msg || JSON.stringify(x)).join(" ");
  return d.msg || String(d);
}

export const rp = (n) => {
  const v = Math.round(Number(n) || 0);
  return (v < 0 ? "-" : "") + "Rp " + Math.abs(v).toLocaleString("id-ID");
};

const pad = (n) => String(n).padStart(2, "0");
export const dateStr = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
export const todayStr = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Jakarta" }).format(new Date());
export const monthStartStr = () => `${todayStr().slice(0, 8)}01`;
export const fmtDate = (s) => (s ? s.slice(0, 10).split("-").reverse().join("/") : "-");
export const fmtTs = (s) => (s ? `${fmtDate(s)} ${s.slice(11, 19)}` : "-");

export const FREQ_LABEL = { harian: "Harian", mingguan: "Mingguan (1 minggu sekali)", "2mingguan": "2 Minggu Sekali", "3mingguan": "3 Minggu Sekali", bulanan: "Bulanan" };
export const KIND_LABEL = { pinjaman: "Pinjaman", topup: "Top Up", cashbond: "Cashbond Nasabah" };
export const ROLE_LABEL = { admin_utama: "Admin Utama", admin: "Admin", petugas: "Petugas" };
export const STATUS_LABEL = {
  aktif: "Aktif", macet: "Macet Berjalan", nonaktif: "Nonaktif", lunas: "Lunas", baru: "Belum Ada Pinjaman",
};
export const STATUS_CLS = {
  aktif: "bg-emerald-100 text-emerald-800 border-emerald-300",
  macet: "bg-amber-100 text-amber-800 border-amber-300",
  nonaktif: "bg-red-100 text-red-800 border-red-300",
  lunas: "bg-slate-100 text-slate-700 border-slate-300",
  baru: "bg-blue-50 text-blue-700 border-blue-200",
};
export const COLORS = [
  { v: "merah", label: "Merah", cls: "bg-red-100 text-red-800 border-red-300", dot: "#dc2626" },
  { v: "kuning", label: "Kuning", cls: "bg-amber-100 text-amber-800 border-amber-300", dot: "#f59e0b" },
  { v: "biru", label: "Biru", cls: "bg-blue-100 text-blue-800 border-blue-300", dot: "#2563eb" },
  { v: "abu-abu", label: "Abu-abu", cls: "bg-slate-100 text-slate-700 border-slate-300", dot: "#94a3b8" },
  { v: "hitam", label: "Hitam", cls: "bg-zinc-800 text-zinc-100 border-zinc-900", dot: "#18181b" },
  { v: "hijau", label: "Hijau", cls: "bg-emerald-100 text-emerald-800 border-emerald-300", dot: "#059669" },
];

export const MENU_LIST = [
  { key: "dasbor", label: "Dasbor", path: "/" },
  { key: "nasabah", label: "Nasabah", path: "/nasabah" },
  { key: "pinjaman", label: "Pengajuan Pinjaman", path: "/pinjaman" },
  { key: "pembayaran", label: "Pembayaran", path: "/pembayaran" },
  { key: "buku_cicilan", label: "Buku Cicilan", path: "/buku-cicilan" },
  { key: "cashbond_petugas", label: "Cashbond Petugas", path: "/cashbond-petugas" },
  { key: "cashbond_nasabah", label: "Cashbond Nasabah", path: "/cashbond-nasabah" },
  { key: "tabungan", label: "Tabungan Nasabah", path: "/tabungan" },
  { key: "adm", label: "ADM", path: "/adm" },
  { key: "modal_staff", label: "Modal Staff", path: "/modal-staff" },
  { key: "storting", label: "Storting", path: "/storting" },
  { key: "laporan_petugas", label: "Laporan Petugas", path: "/laporan-petugas" },
  { key: "laporan_keuangan", label: "Laporan Keuangan", path: "/laporan-keuangan" },
  { key: "user", label: "User", path: "/user" },
  { key: "salinan", label: "Salinan Proyek", path: "/salinan" },
  { key: "owner", label: "Owner", path: "/owner", gap: true },
  { key: "operasional", label: "Operasional", path: "/operasional" },
  { key: "pengaturan", label: "Pengaturan", path: "/pengaturan" },
];
