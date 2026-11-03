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

export async function exportReport(fmt, { title, subtitle = "", koperasi = "", ...rest }) {
  const { head, body, foot } = buildMatrix(rest);
  if (fmt === "excel") {
    const aoa = [[koperasi], [title], [subtitle], [], head, ...body, ...foot];
    const ws = XLSX.utils.aoa_to_sheet(aoa);
    ws["!cols"] = head.map(() => ({ wch: 18 }));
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
    autoTable(doc, {
      head: [head], body, foot: foot.length ? foot : undefined, startY: 26 + sub.length * 3.5,
      styles: { fontSize: 7, cellPadding: 1.5 }, headStyles: { fillColor: [6, 78, 59] },
      footStyles: { fillColor: [241, 245, 249], textColor: [15, 23, 42], fontStyle: "bold" },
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
          new Table({ width: { size: 100, type: WidthType.PERCENTAGE }, rows: [mkRow(head, true), ...body.map((r) => mkRow(r)), ...foot.map((r) => mkRow(r, true))] }),
        ],
      }],
    });
    saveAs(await Packer.toBlob(doc), fileName(title, "docx"));
  }
}
