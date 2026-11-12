import jsPDF from "jspdf";
import { rp, fmtDate, FREQ_LABEL, KIND_LABEL } from "./api";

export function paymentReceipt(p) {
  const title = p.lunas ? "KWITANSI PELUNASAN" : p.kind === "pelunasan_cepat" ? "KWITANSI PELUNASAN CEPAT" : "KWITANSI ANGSURAN";
  return {
    title, no: p.receipt_no, phone: p.phone, nama: p.nasabah_name,
    rows: [
      ["Tanggal", `${fmtDate(p.date)} ${p.time}`],
      ["Nasabah", p.nasabah_name],
      ["Jenis", `${KIND_LABEL[p.loan_kind] || "Pinjaman"} - ${FREQ_LABEL[p.frequency] || ""}`],
      ["Pembayaran", p.kind === "pelunasan_cepat" ? "Pelunasan Cepat" : "Angsuran"],
      ...(p.angsuran_ke ? [["Angsuran Ke", `${p.angsuran_ke} dari ${p.tenor}`]] : []),
      ["Jumlah Bayar", rp(p.amount)],
      ["Denda", rp(p.denda)],
      ["Total Diterima", rp(p.total)],
      ["Total Terbayar", rp(p.paid_total)],
      ["Sisa Utang", rp(p.sisa_after)],
      ["Petugas", p.petugas_name],
    ],
    stamp: p.lunas ? "LUNAS" : "",
  };
}

export function savingReceipt(t) {
  return {
    title: t.type === "tarik" ? "KWITANSI PENARIKAN TABUNGAN" : "KWITANSI SETORAN TABUNGAN",
    no: t.receipt_no || t.id, phone: t.phone, nama: t.nasabah_name,
    rows: [
      ["Tanggal", `${fmtDate(t.date)} ${t.time}`],
      ["Nasabah", t.nasabah_name],
      ["Jumlah", rp(t.amount)],
      ["Sisa Saldo", rp(t.balance)],
      ["Petugas", t.petugas_name],
    ],
    stamp: "",
  };
}

export function buildReceiptPdf(r, settings) {
  const doc = new jsPDF({ unit: "mm", format: [80, 70 + r.rows.length * 7] });
  let y = 8;
  if (settings?.logo) {
    try {
      doc.addImage(settings.logo, 34, y, 12, 12);
      y += 14;
    } catch (e) {
      y += 0;
    }
  }
  doc.setFont("helvetica", "bold");
  doc.setFontSize(11);
  doc.text(settings?.nama_koperasi || "Koperasi", 40, y + 2, { align: "center" });
  doc.setFont("helvetica", "normal");
  doc.setFontSize(7);
  const idLines = [
    settings?.alamat && `${settings.alamat}${settings.kode_pos ? `, Kode Pos ${settings.kode_pos}` : ""}`,
    !settings?.alamat && settings?.kode_pos && `Kode Pos ${settings.kode_pos}`,
    settings?.telepon && `Telp: ${settings.telepon}`,
    settings?.izin_usaha && `No. Izin Usaha: ${settings.izin_usaha}`,
  ].filter(Boolean);
  let iy = y + 6;
  idLines.forEach((t) => {
    const parts = doc.splitTextToSize(t, 70);
    doc.text(parts, 40, iy, { align: "center" });
    iy += parts.length * 3.2;
  });
  y = Math.max(y + 8, iy) + 2;
  doc.line(5, y, 75, y);
  doc.setFont("helvetica", "bold");
  doc.setFontSize(9);
  doc.text(r.title, 40, y + 5, { align: "center" });
  doc.setFont("helvetica", "normal");
  doc.setFontSize(7);
  doc.text(`No: ${r.no}`, 40, y + 9, { align: "center" });
  y += 15;
  doc.setFontSize(8);
  r.rows.forEach(([k, v]) => {
    doc.text(k, 6, y);
    doc.text(String(v), 74, y, { align: "right" });
    y += 6;
  });
  doc.line(5, y - 2, 75, y - 2);
  if (r.stamp) {
    doc.setFont("helvetica", "bold");
    doc.setFontSize(16);
    doc.setTextColor(5, 150, 105);
    doc.text(r.stamp, 40, y + 7, { align: "center" });
    doc.setTextColor(0, 0, 0);
    y += 10;
  }
  doc.setFont("helvetica", "normal");
  doc.setFontSize(7);
  doc.text("Terima kasih. Simpan kwitansi ini sebagai bukti sah.", 40, y + 6, { align: "center" });
  return doc;
}

export const downloadReceipt = (r, s) => buildReceiptPdf(r, s).save(`${r.no}.pdf`);

export const printReceipt = (r, s) => {
  const doc = buildReceiptPdf(r, s);
  doc.autoPrint();
  window.open(doc.output("bloburl"), "_blank");
};

export function shareWhatsApp(r, s) {
  downloadReceipt(r, s);
  let ph = String(r.phone || "").replace(/\D/g, "");
  if (ph.startsWith("0")) ph = "62" + ph.slice(1);
  const text = encodeURIComponent(`${s?.nama_koperasi || "Koperasi"}\n${r.title} ${r.no}\nYth. ${r.nama}, kwitansi terlampir (PDF).`);
  window.open(ph ? `https://wa.me/${ph}?text=${text}` : `https://wa.me/?text=${text}`, "_blank");
}
