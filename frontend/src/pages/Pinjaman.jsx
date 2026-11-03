import React, { useCallback, useEffect, useState } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../components/ui/tabs";
import { PageHeader, Panel, NSelect, ExportBar } from "../components/common";
import LoanForm from "../components/LoanForm";
import LoanTable, { loanColumns, loanFooter } from "../components/LoanTable";
import { api } from "../lib/api";

export default function Pinjaman() {
  const [tab, setTab] = useState("baru");
  const [rows, setRows] = useState([]);
  const [status, setStatus] = useState("aktif");
  const load = useCallback(() => api.get("/loans", { params: { kind: "pinjaman,topup", status: status || undefined } }).then((r) => setRows(r.data)), [status]);
  useEffect(() => {
    load();
  }, [load]);

  return (
    <div>
      <PageHeader title="Pengajuan Pinjaman" subtitle="Ajukan pinjaman baru langsung (tanpa harus menambah nasabah dulu), pelunasan cepat, dan top up." />
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="mb-4">
          <TabsTrigger value="baru" data-testid="tab-pinjaman-baru">Pinjaman Baru</TabsTrigger>
          <TabsTrigger value="daftar" data-testid="tab-daftar-pinjaman">Daftar Pinjaman</TabsTrigger>
        </TabsList>
        <TabsContent value="baru">
          <Panel><LoanForm mode="pinjaman" onDone={() => { load(); setTab("daftar"); }} /></Panel>
        </TabsContent>
        <TabsContent value="daftar">
          <div className="flex flex-wrap items-end justify-between gap-3 mb-3">
            <div className="w-48">
              <NSelect value={status} onChange={setStatus} testid="loan-status-filter">
                <option value="aktif">Aktif</option>
                <option value="lunas">Lunas</option>
                <option value="">Semua</option>
              </NSelect>
            </div>
            <ExportBar title="Daftar Pinjaman" columns={loanColumns} rows={rows} footer={loanFooter(rows)} testid="loans-export" />
          </div>
          <LoanTable rows={rows} reload={load} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
