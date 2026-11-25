# PRD — Sistem Koperasi Simpan Pinjam

## Original problem statement
Buatkan rancangan sistem aplikasi dan struktur basis data untuk koperasi yang mencatat transaksi keuangan harian, mingguan serta bulanan (peminjam, pinjaman, biaya adm, potongan tabungan, angsuran harian/mingguan/bulanan, denda, bunga), pinjaman baru langsung tanpa menu nasabah, pembayaran per wilayah petugas (lunas pindah ke bawah), modal staff + wilayah, saldo modal real-time, pelunasan cepat, top up, cashbond petugas per periode dengan konfirmasi, cashbond nasabah, kode warna, kwitansi cetak + WhatsApp, dasbor kartu klik, laporan keuangan lengkap, penarikan tabungan, menu ADM, salinan proyek dengan kode akses, format Rupiah, ekspor Excel/PDF/Word, rentang tanggal maks 4 bulan, laporan petugas, storting, owner (aktif/lunas/macet/nonaktif/cashbond/top up), riwayat login, satu database, login email+sandi, manajemen user & akses menu (maks 20), logo & nama koperasi, jadwal operasional, reset data. Urutan menu: DASBOR, NASABAH, PENGAJUAN PINJAMAN, PEMBAYARAN, CASHBOND PETUGAS, CASHBOND NASABAH, TABUNGAN NASABAH, ADM, MODAL STAFF, STORTING, LAPORAN PETUGAS, LAPORAN KEUANGAN, USER, SALINAN PROYEK, OWNER, PENGATURAN.

User choices: bunga flat dari pokok; denda nominal tetap/hari; kwitansi WA = unduh PDF lalu lampirkan manual; admin utama "asgardbarata" (sarahhafia16@gmail.com).

## Architecture
- FastAPI (/app/backend/server.py) + MongoDB, JWT Bearer auth (bcrypt). All docs carry `ws` (workspace) for Salinan Proyek isolation; main ws = "main".
- Collections: users, login_history, settings, workspaces, nasabah, loans (kind pinjaman/topup/cashbond), payments, ledger (single source of truth for all money movement, direction in/out/info), savings_tx, staff_modal, cashbond_periods, cashbond_usage.
- React frontend, 16 pages, export via xlsx/jspdf/docx, receipts via jspdf.

## User personas
Admin Utama (all access, all petugas), Admin / Petugas (menus assigned, see own/wilayah nasabah), Owner view.

## Implemented (2026-11-03)
- All 16 menus & flows above; nasabah status auto (macet = underpaid, nonaktif = ≥20 missed installments)
- Ledger rows attributed to nasabah's petugas (saldo petugas), with input_by + time on each entry
- Loan scope checks for non-admin-utama; denda validation; storting counts angsuran only
- Tested E2E by testing agent (iteration_1): backend 20/20, frontend ~95%; follow-up fixes applied

## Iteration 2 (2026-11-03)
- Admin Utama full access in Pembayaran: mode "Semua nasabah" (no due/status limits), pay anytime/repeat, riwayat & pelunasan cepat buttons, bypass op schedule
- Per-account isolation for non-root: dashboard, ledger, ADM, owner, storting, laporan petugas, staff balances/modal, login history, savings, payments, nasabah edit/delete, loan create & savings by scope
- Owner cards: Nasabah Pelunasan Cepat, Nasabah Baru Daftar (bulan ini)
- Tested iteration_2: 31/31 backend, frontend 100%; IDOR follow-ups fixed afterwards

## Iteration 3 (2026-11-03)
- Dashboard cashbond petugas counts only open periods (resets to 0 after confirm)
- Multi-wilayah per petugas (from Modal Staff entries); dashboard per-wilayah modal/masuk/keluar/saldo table; scope uses all wilayahs
- Wilayah filter in Laporan Keuangan & Laporan Petugas (per-wilayah saldo/nasabah); /api/wilayah
- Ledger type filter PROFIT (adm + bunga_part + denda)
- Tested iteration_3: 41/41 backend, frontend 100%; minor follow-ups fixed

## Iteration 4 (2026-11-03)
- Wilayah filter options auto-refresh (useWilayah hook, every 20s + on focus) in Storting, Laporan Keuangan, Laporan Petugas; Storting wilayah from Modal Staff entries, per-wilayah totals
- Loan detail dialog: Excel/PDF/Word export for jadwal angsuran & riwayat pembayaran (with loan summary header)

## Iteration 5 (2026-11-04)
- Manual transaction date (tx_time contextvar) for loans, payments, payoff, savings, cashbond setoran, modal staff; future dates rejected; payments not before loan date
- Pembayaran: all users see all active loans in scope, pay anytime/repeatedly, date range filter, kwitansi list with "angsuran ke X dari N"
- Login without access code (auto workspace; chooser if same credentials in multiple)
- Laporan Keuangan multi-select jenis transaksi
- Loan detail full export (ringkasan + jadwal + pembayaran) Excel/PDF/Word
- Tested iteration_4 (backend 18/19 → orphan nasabah fixed after; frontend overflow fixed)

## Iteration 6 (2026-11-04)
- Clean login page (email + sandi only)
- Pembayaran Massal (bulk preview by date range + bulk confirm)
- Storting row click -> detail dialog with export
- Tabungan manual tx edit/delete with balance recompute + top date range
- File storage (Emergent object storage): nasabah documents/photos upload, view, soft delete
- Tested iteration_5: backend 23/23, frontend 95% -> race bug in bulk preview fixed

## Iteration 7 (2026-11-04)
- Top up: biaya adm & potongan tabungan dihitung dari pokok pinjaman baru (cair = pokok - sisa lama - adm - tab)
- Daftar Pinjaman: filter nama nasabah, petugas, wilayah (+status, reset, count; export follows filter)
- Spacing lebih lapang di form Pinjaman Baru & Daftar Pinjaman
- Storting kinerja dikunci maks 100% (baris + total)
- Tested iteration_6: backend 27/27, frontend 100%; bulk preview race fix verified

## Iteration 8 (2026-11-04)
- Pengaturan: Nilai Standar Biaya Pinjaman (def_adm_mode/value, def_tab_mode/value) auto-fill form Pinjaman Baru & Cashbond Nasabah; editable per pengajuan; top up keeps previous loan values
- Self-tested (curl + screenshot)

## Iteration 9 (2026-11-05)
- FeeInput shared (common.jsx): %/Rp toggle + free typing (persen accepts comma decimals, max 100; Rp auto thousand separator); used in LoanForm & Pengaturan
- Self-tested via screenshot

## Iteration 10 (2026-11-05)
- Salinan Proyek: list/create/delete only for Admin Utama of main project (backend `main_root` dep + frontend `can("salinan")`); copy admins lose menu & route; copy admin can still change own access code in Pengaturan
- Self-tested (curl 403 for copy admin, 200 main; screenshot menu hidden)

## Iteration 11 (2026-11-06)
- New menu Buku Cicilan (below Pembayaran, key buku_cicilan; also accessible to users with pembayaran): paper-book grid No|Tgl|Nama Nasabah|PJM|Ags|Saldo|1..30|Ket, single sticky header, sticky left cols, Jumlah footer (real-time totals incl. per column)
- All active loans (old + new) auto-listed; Saldo = pokok x 20% fixed; columns 1-30 = cicilan ke-N in order (payments)
- Input: click next (amber) cell or Input Cicilan button (pilih nasabah → tanggal + nominal); creates real payment (POST /payments allows buku_cicilan) + kwitansi
- Ket editable (PUT /api/buku-cicilan/{lid}/ket); filters petugas (root), wilayah, status, name; export Excel/PDF/Word
- Tested iteration_7: backend 10/11 (payments 403 for buku-only user → fixed), frontend 100%; UI polish fixed (next-cell only clickable, sticky borders, mobile sticky, zero totals)

## Iteration 12 (2026-11-06)
- Buku Cicilan: Saldo = total_utang (pokok + bunga), fixed; columns 1-30 = calendar day of payment date in selected month (month picker, validated YYYY-MM, range query); same-day payments summed; day-31 shown in Ket + export column; loans disbursed after selected month hidden; cell click presets that date; filled cell lists payments + receipts + add
- Tested iteration_8: backend 9/10 (month validation → fixed), frontend 100%

## Iteration 13 (2026-11-06)
- Buku Cicilan: color dot + TOP UP / CB badge on name; Jumlah column after 30 (row setoran incl. day 31) + footer; click name → loan detail riwayat (also lunas & lunas via top up, Ket shows LUNAS (TOP UP)); flexible date range (max 123 days) → one 1–30 table per month stacked; cells outside range disabled; status Aktif keeps loans in months before their lunas month; stale-response guard
- Tested iteration_9: backend 8/8, frontend 95% (race → fixed)

## Iteration 14 (2026-11-06)
- Storting replaced with paper-book replica (per month, per petugas/wilayah): header NAMA/BULAN/TAHUN/SALDO (month-end balance); columns Tgl | Jumlah Anggota M,K,Jumlah | Jumlah Target M,K,Jumlah | Dropan | Administrasi | Tabungan Keluar | Storting (Harian+Jumlah) | Kasbon (cashbond petugas) | Tunai | TF (manual per petugas/day, collection storting_manual); old kinerja table & /reports/storting/detail removed
- Tested iteration_10: backend 9/9, frontend 100%; minor fixes applied after (manual keyed per petugas, saldo month-end, petugas existence check, export footer)

## Iteration 15 (2026-11-06)
- Storting Harian = all payments (angsuran + pelunasan cepat) + sisa lama paid via top up disbursed that day
- Tunai auto = Kasbon + Storting + Administrasi − Dropan − Tabungan Keluar (daily, red if negative); TF stays manual
- Self-tested (curl formula check + screenshot)

## Iteration 16 (2026-11-06)
- Pengaturan: Hari Libur (settings.holidays) blocks transactions for non-root (check_op; Admin Utama exempt everywhere); Nomor Izin Usaha + Kode Pos (digits validated) in identitas; kode pos on receipt
- Profit RBAC: dashboard profit card + ledger profit filter only for admin_utama (main & copies); non-root /ledger?type=profit 403, dashboard profit=0
- Tested iteration_11: backend 18/20 (root bypass inconsistency + kode_pos validation → fixed), frontend 100%

## Iteration 17 (2026-11-06)
- Holiday-aware schedule: due dates on holidays shift to next non-holiday day (tenor unchanged; may stack with existing due date) via HOLIDAYS cache (get_settings/startup/settings update/ws create & delete)
- Storting SALDO = sisa utang (total_utang − payments up to month end) of loans in scope; decreases with every payment
- Tested iteration_12: backend 100%, frontend 100%

## Iteration 18 (2026-11-06)
- Harian schedule skips holidays (no stacking; tenor same, end date later); mingguan/bulanan shift to next workday
- LIBUR labels: Buku Cicilan day header + cells (disabled), Storting rows, loan Jadwal Angsuran (harian loans, libur rows)
- Tested iteration_13: backend 100%, frontend 100%

## Iteration 19 (2026-11-09)
- Loan frequency options: harian, mingguan, 2mingguan (14 hari), 3mingguan (21 hari), bulanan; auto due dates (holiday-shifted)
- Receipt (dialog + PDF) shows full identity: nama, alamat + kode pos, telepon, no. izin usaha
- Tested iteration_14: backend 100%, frontend 100%

## Iteration 20 (2026-11-09)
- Buku Cicilan transaction modal: Edit nominal / Hapus per payment (PUT/DELETE /api/payments/{pid}); ledger synced; loan + all payment snapshots (paid_total, sisa_after, angsuran_ke, lunas, ledger desc) recalculated; blocked for loans lunas via top up
- Tested iteration_15: backend 100%, frontend 100% (snapshot recalc fixed after)

## Iteration 21 (2026-11-09)
- New menu Operasional (below Owner): record operational expenses (tanggal, petugas, wilayah, kategori, nominal, keterangan) with confirm dialog; ledger type 'operasional' out reduces saldo kas & staff saldo; shows in Laporan Keuangan/Petugas; filters date range/petugas/wilayah, edit, delete, export
- Tested iteration_16: backend 100%, frontend 100%; wilayah prefill for petugas added after

## Iteration 22 (2026-11-16)
- Storting Administrasi Harian = 10% × Dropan Harian (storting menu only; Jumlah & Tunai follow)
- Self-tested via curl

## Iteration 23 (2026-11-16)
- Modal Staff menu/page/endpoints removed; Modal Awal dashboard card removed; old 'modal' ledger rows ignored (start from zero, not deleted)
- 'Cashbond Petugas' → 'Cashbond' = main account per petugas: saldo = all ledger in − out (setoran now 'in', startup migration of old 'info'); period confirm keeps saldo running; cashbond-source loans check saldo
- Cashbond page: saldo cards per petugas, setoran form, mutasi (GET /api/cashbond/mutasi), periods
- Tested iteration_17: backend 100%, frontend 100%; dead staff-modal API removed + confirm description fixed after

## Iteration 24 (2026-11-16)
- User: "setoran cashbond dan saldo kas di hitung sebagai modal berjalan. saat cashbond di konfirmasi oleh petugas sistem akan menutup periode cashbond tersebut, mengosongkan saldo kas di dashboard dan cashbond dan mengarsipkan datanya... hapus menu cashbond nasabah di sistem"
- Saldo Cashbond/Saldo Kas = unarchived ledger in−out (CUR filter). Confirm (Admin Utama or owning petugas) archives ledger rows (archived, archive_period_id), stores final_masuk/keluar/saldo → saldo 0 until new setoran opens next period
- Petugas can input own setoran; CashbondDetail shows period mutations/archive + confirm dialog
- Archived transactions cannot be edited/deleted (guard_archived on payments, savings, operasional, loan delete)
- Cashbond Nasabah menu/page/dashboard card removed; kind=cashbond loans rejected
- Tested iteration_18: backend 10/10, frontend 100%; archive guard added after

## Iteration 25 (2026-11-17)
- Storting: Tabungan group gets "Masuk" column (tab_m = daily tabungan_setor ledger: setoran + potongan pinjaman); Tunai = Kasbon + Storting + Adm + Tabungan Masuk − Dropan − Tabungan Keluar
- Self-tested: curl + screenshot

## Iteration 26 (2026-11-18)
- Loan edit (PUT /loans/{id}): nominal (pokok, bunga, tenor, frekuensi, adm, tabungan, denda), tanggal transaksi, data nasabah; ledger/savings/payments recalculated; petugas can edit/delete own loans (check_op, archive guard, savings negative guard, cashbond saldo re-check)
- Cashbond open period: edit/delete setoran (PUT/DELETE /cashbond/setoran/{sid}) by owning petugas or Admin Utama; saldo-negative guard; keeps time if date unchanged; empty period auto-deleted
- Tested iteration_19 (100%), iteration_20 (backend 93% → saldo guard + time keep fixed after)

## Iteration 27 (2026-11-18)
- Cashbond setoran editable/deletable in open AND confirmed periods by owning petugas/Admin Utama, no saldo guard (may go negative)
- Archived transactions (loan, payment, savings, operasional) no longer blocked; reposted rows keep archive_period_id (restamp); confirmed period totals computed live from archived rows
- Tested iteration_21: backend 27/27, frontend 100%; minor follow-ups fixed (ops petugas change, archived cashbond loan check)

## Iteration 28 (2026-11-18)
- Pengaturan: "Hapus Data per Pengguna" — pick a user (Admin Utama: any; others: self only), type HAPUS + browser confirm → POST /settings/reset-user deletes only that user's nasabah/loans/payments/ledger/tabungan/cashbond/storting/operasional/login history; account & workspace settings kept
- Tested iteration_22: 100%; ledger ref matching added after

## Iteration 29 (2026-11-18)
- Pembayaran: cancel button (Undo) on billing rows with payment in range (incl. LUNAS) and on every kwitansi row → DELETE /payments/{id}; LUNAS loan returns to AKTIF, sisa/ledger/cashbond recalculated; top-up-lunas excluded
- Tested iteration_23: 100%

## Iteration 30 (2026-11-18)
- Pengaturan > Nilai Standar Biaya Pinjaman: added "Bunga Flat Standar (%)" (def_bunga_pct, 0–100) saved with adm/tabungan defaults; prefilled into Pinjaman Baru form (top up keeps previous loan's bunga)
- Self-tested: curl save/validate/restore + screenshot

## Iteration 31 (2026-11-25)
- Tabungan Nasabah: filter Nama Nasabah (search), Wilayah Kerja, Petugas — applied to Saldo per Nasabah & Riwayat Transaksi tables, totals and exports; Wilayah column added
- Self-tested: screenshot (desktop + mobile), name filter verified

## Backlog
- P1: Cashbond-funded disbursement accounting option (currently reduces kas at disbursement; setoran is info-only)
- P1: Dashboard card dialog date filter (currently current month)
- P2: shadcn calendar date pickers, holiday skip for daily schedules
