import React, { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  LayoutDashboard, Users, FilePlus2, Wallet, Briefcase, HandCoins, PiggyBank, Receipt, Landmark, BarChart3,
  ClipboardList, BookOpen, BookMarked, UserCog, ReceiptText, Copy, Crown, Settings, LogOut, Menu, X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { MENU_LIST, ROLE_LABEL } from "../lib/api";

const ICONS = {
  dasbor: LayoutDashboard, nasabah: Users, pinjaman: FilePlus2, pembayaran: Wallet, buku_cicilan: BookMarked, cashbond_petugas: Briefcase,
  cashbond_nasabah: HandCoins, tabungan: PiggyBank, adm: Receipt, modal_staff: Landmark, storting: BarChart3,
  laporan_petugas: ClipboardList, laporan_keuangan: BookOpen, user: UserCog, salinan: Copy, owner: Crown, operasional: ReceiptText, pengaturan: Settings,
};

const Sidebar = ({ onNav }) => {
  const { can, settings, workspace } = useAuth();
  return (
    <div className="h-full flex flex-col bg-[#0B1A14] text-slate-200">
      <div className="px-5 py-5 flex items-center gap-3 border-b border-white/5">
        {settings?.logo ? (
          <img src={settings.logo} alt="logo" className="h-10 w-10 rounded-md object-contain bg-white p-0.5" data-testid="sidebar-logo" />
        ) : (
          <div className="h-10 w-10 rounded-md bg-emerald-600 grid place-items-center font-heading font-black text-white">K</div>
        )}
        <div className="min-w-0">
          <div className="font-heading font-bold text-white leading-tight truncate" data-testid="sidebar-koperasi-name">{settings?.nama_koperasi}</div>
          <div className="text-[10px] uppercase tracking-widest text-emerald-400 truncate">{workspace ? `Salinan: ${workspace.name}` : "Proyek Utama"}</div>
        </div>
      </div>
      <nav className="flex-1 overflow-y-auto py-3 px-3 space-y-0.5">
        {MENU_LIST.filter((m) => can(m.key)).map((m) => {
          const Icon = ICONS[m.key];
          return (
            <React.Fragment key={m.key}>
              {m.gap && <div className="my-3 border-t border-white/10" />}
              <NavLink
                to={m.path}
                end={m.path === "/"}
                onClick={onNav}
                data-testid={`nav-${m.key}`}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-md px-3 py-2 text-[12.5px] font-semibold uppercase tracking-wide transition-colors ${isActive ? "bg-emerald-600 text-white" : "text-slate-300 hover:bg-white/5 hover:text-white"}`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                {m.label}
              </NavLink>
            </React.Fragment>
          );
        })}
      </nav>
    </div>
  );
};

export default function Layout() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const loc = useLocation();
  const current = MENU_LIST.find((m) => (m.path === "/" ? loc.pathname === "/" : loc.pathname.startsWith(m.path)));
  return (
    <div className="min-h-screen bg-[#F4F6F3]">
      <aside className="hidden lg:block fixed inset-y-0 left-0 w-64 z-40"><Sidebar /></aside>
      {open && (
        <div className="lg:hidden fixed inset-0 z-50 flex">
          <div className="w-72 h-full shadow-xl"><Sidebar onNav={() => setOpen(false)} /></div>
          <button className="flex-1 bg-black/40" onClick={() => setOpen(false)} data-testid="mobile-menu-close" aria-label="tutup"><X className="text-white ml-2" /></button>
        </div>
      )}
      <header className="fixed top-0 right-0 left-0 lg:left-64 h-16 z-30 bg-white border-b border-slate-200 px-4 md:px-6 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <button className="lg:hidden" onClick={() => setOpen(true)} data-testid="mobile-menu-btn" aria-label="menu"><Menu /></button>
          <span className="text-xs font-bold uppercase tracking-widest text-slate-400">{current?.label}</span>
        </div>
        <div className="flex items-center gap-3">
          <div className="text-right">
            <div className="text-sm font-semibold text-slate-900" data-testid="header-user-name">{user?.name}</div>
            <div className="text-[11px] text-emerald-700 font-semibold">{ROLE_LABEL[user?.role]}{user?.wilayah ? ` · ${user.wilayah}` : ""}</div>
          </div>
          <button onClick={logout} className="h-9 w-9 grid place-items-center rounded-md border border-slate-200 hover:bg-red-50 hover:text-red-600 transition-colors" data-testid="logout-btn" title="Keluar"><LogOut className="h-4 w-4" /></button>
        </div>
      </header>
      <main className="lg:pl-64 pt-16">
        <div className="p-4 md:p-6 lg:p-8 max-w-[1600px]"><Outlet /></div>
      </main>
    </div>
  );
}
