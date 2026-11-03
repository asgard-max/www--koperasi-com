import React, { useCallback, useEffect, useState } from "react";
import { PageHeader, Panel, ExportBar } from "../components/common";
import LoanForm from "../components/LoanForm";
import LoanTable, { loanColumns, loanFooter } from "../components/LoanTable";
import { api } from "../lib/api";

export default function CashbondNasabah() {
  const [rows, setRows] = useState([]);
  const load = useCallback(() => api.get("/loans", { params: { kind: "cashbond" } }).then((r) => setRows(r.data)), []);
  useEffect(() => {
    load();
  }, [load]);
  return (
    <div>
      <PageHeader title="Cashbond Nasabah" subtitle="Pencairan dana untuk nasabah di luar pembiayaan pinjaman — dana dipotong dari cashbond petugas." />
      <Panel title="Ajukan Cashbond Nasabah" className="mb-6"><LoanForm mode="cashbond" onDone={load} /></Panel>
      <div className="flex justify-between items-end mb-3">
        <h2 className="font-heading text-lg font-semibold">Daftar Cashbond Nasabah</h2>
        <ExportBar title="Cashbond Nasabah" columns={loanColumns} rows={rows} footer={loanFooter(rows)} testid="cbn-export" />
      </div>
      <LoanTable rows={rows} reload={load} testid="cbn-table" allowTopup={false} />
    </div>
  );
}
