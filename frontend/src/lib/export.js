import * as XLSX from "xlsx";
import jsPDF from "jspdf";
import autoTable from "jspdf-autotable";
import { Document, Packer, Paragraph, Table, TableRow, TableCell, TextRun, WidthType, PageOrientation } from "docx";
import { saveAs } from "file-saver";
import { rp } from "./api";

const cellText = (c, r, i) => {
  if (c.key === "_no") return String(i + 1);
  if (c.text) return String(c.text(r) ?? "");
  const v = r[c.key];
  if (c.money) return rp(v);
  return v == null ? "" : String(v);
};

export function buildMatrix({ columns, rows, footer }) {
  const cols = columns.filter((c) => !c.noExport);
  const head = cols.map((c) => c.label);
  const body = rows.map((r, i) => cols.map((c) => cellText(c, r, i)));
  const foot = (footer || []).map((f) =>
    cols.map((c, i) => {
      if (i === 0) return f.label;
      const v = f.cells?.[c.key];
      if (v == null) return "";
      return c.money || f.money ? rp(v) : String(v);
    })
  );
  return { head, body, foot };
}

const fileName = (title, ext) => `${title.replace(/[^a-z0-9]+/gi, "_")}_${new Date().toISOString().slice(0, 10)}.${ext}`;

export async function exportReport(fmt, { title, subtitle = "", koperasi = "", sections, ...rest }) {
  const secs = (sections || [rest]).map((s) => ({ title: s.title, ...buildMatrix(s) }));
  if (fmt === "excel") {
    const aoa = [[koperasi], [title], [subtitle], []];
    secs.forEach((s) => {
      if (s.title) aoa.push([s.title]);
      aoa.push(s.head, ...s.body, ...s.foot, []);
    });
    const ws = XLSX.utils.aoa_to_sheet(aoa);
    ws["!cols"] = Array.from({ length: Math.max(...secs.map((s) => s.head.length)) }, () => ({ wch: 20 }));
    const wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, "Laporan");
    XLSX.writeFile(wb, fileName(title, "xlsx"));
  } else if (fmt === "pdf") {
    const doc = new jsPDF({ orientation: "landscape", unit: "mm", format: "a4" });
    doc.setFontSize(13);
    doc.text(koperasi, 14, 13);
    doc.setFontSize(10);
    doc.text(title, 14, 19);
    doc.setFontSize(8);
    const sub = doc.splitTextToSize(subtitle, 268);
    doc.text(sub, 14, 24);
    let y = 26 + sub.length * 3.5;
    secs.forEach((s) => {
      if (s.title) {
        doc.setFontSize(10);
        doc.text(s.title, 14, y + 2);
        y += 4;
      }
      autoTable(doc, {
        head: [s.head], body: s.body, foot: s.foot.length ? s.foot : undefined, startY: y,
        styles: { fontSize: 7, cellPadding: 1.5 }, headStyles: { fillColor: [6, 78, 59] },
        footStyles: { fillColor: [241, 245, 249], textColor: [15, 23, 42], fontStyle: "bold" },
      });
      y = doc.lastAutoTable.finalY + 8;
    });
    doc.save(fileName(title, "pdf"));
  } else {
    const mkRow = (cells, bold) =>
      new TableRow({
        children: cells.map((t) => new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: t, bold, size: 16 })] })] })),
      });
    const doc = new Document({
      sections: [{
        properties: { page: { size: { orientation: PageOrientation.LANDSCAPE } } },
        children: [
          new Paragraph({ children: [new TextRun({ text: koperasi, bold: true, size: 28 })] }),
          new Paragraph({ children: [new TextRun({ text: title, bold: true, size: 22 })] }),
          new Paragraph({ children: [new TextRun({ text: subtitle, size: 18 })] }),
          ...secs.flatMap((s) => [
            new Paragraph({ children: [new TextRun({ text: s.title || "", bold: true, size: 20 })] }),
            new Table({ width: { size: 100, type: WidthType.PERCENTAGE }, rows: [mkRow(s.head, true), ...s.body.map((r) => mkRow(r)), ...s.foot.map((r) => mkRow(r, true))] }),
          ]),
        ],
      }],
    });
    saveAs(await Packer.toBlob(doc), fileName(title, "docx"));
  }
}
