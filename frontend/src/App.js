import React from "react";
import "./App.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Toaster } from "./components/ui/sonner";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Nasabah from "./pages/Nasabah";
import Pinjaman from "./pages/Pinjaman";
import Pembayaran from "./pages/Pembayaran";
import BukuCicilan from "./pages/BukuCicilan";
import CashbondPetugas from "./pages/CashbondPetugas";
import CashbondDetail from "./pages/CashbondDetail";
import CashbondNasabah from "./pages/CashbondNasabah";
import Tabungan from "./pages/Tabungan";
import Adm from "./pages/Adm";
import ModalStaff from "./pages/ModalStaff";
import Storting from "./pages/Storting";
import LaporanPetugas from "./pages/LaporanPetugas";
import LaporanKeuangan from "./pages/LaporanKeuangan";
import Users from "./pages/Users";
import Salinan from "./pages/Salinan";
import Owner from "./pages/Owner";
import Operasional from "./pages/Operasional";
import Pengaturan from "./pages/Pengaturan";
import { MENU_LIST } from "./lib/api";

const Guard = ({ menu, children }) => {
  const { can } = useAuth();
  if (!can(menu)) {
    const first = MENU_LIST.find((m) => can(m.key));
    if (first && first.key !== menu) return <Navigate to={first.path} replace />;
    return <div className="p-10 text-center text-slate-500" data-testid="no-access">Anda belum memiliki akses menu. Hubungi Admin Utama.</div>;
  }
  return children;
};

const Protected = () => {
  const { ready, authed } = useAuth();
  if (!ready) return <div className="min-h-screen grid place-items-center text-slate-500">Memuat...</div>;
  if (!authed) return <Navigate to="/login" replace />;
  return <Layout />;
};

const PAGES = [
  ["/", "dasbor", Dashboard], ["/nasabah", "nasabah", Nasabah], ["/pinjaman", "pinjaman", Pinjaman],
  ["/pembayaran", "pembayaran", Pembayaran], ["/buku-cicilan", "buku_cicilan", BukuCicilan], ["/cashbond-petugas", "cashbond_petugas", CashbondPetugas],
  ["/cashbond-petugas/:id", "cashbond_petugas", CashbondDetail], ["/cashbond-nasabah", "cashbond_nasabah", CashbondNasabah],
  ["/tabungan", "tabungan", Tabungan], ["/adm", "adm", Adm], ["/modal-staff", "modal_staff", ModalStaff],
  ["/storting", "storting", Storting], ["/laporan-petugas", "laporan_petugas", LaporanPetugas],
  ["/laporan-keuangan", "laporan_keuangan", LaporanKeuangan], ["/user", "user", Users], ["/salinan", "salinan", Salinan],
  ["/owner", "owner", Owner], ["/operasional", "operasional", Operasional], ["/pengaturan", "pengaturan", Pengaturan],
];

const LoginRoute = () => {
  const { ready, authed } = useAuth();
  if (ready && authed) return <Navigate to="/" replace />;
  return <Login />;
};

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginRoute />} />
          <Route element={<Protected />}>
            {PAGES.map(([p, m, C]) => <Route key={p} path={p} element={<Guard menu={m}><C /></Guard>} />)}
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
      <Toaster position="top-right" richColors />
    </AuthProvider>
  );
}
