import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Search } from "lucide-react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../components/ui/tabs";
import { Input } from "../components/ui/input";
import { Button } from "../components/ui/button";
import { PageHeader, Panel, NSelect, ExportBar, Field } from "../components/common";
import LoanForm from "../components/LoanForm";
import LoanTable, { loanColumns, loanFooter } from "../components/LoanTable";
import { api } from "../lib/api";
import useWilayah from "../lib/useWilayah";

const Filters = ({ q, setQ, pet, setPet, wil, setWil, status, setStatus, petList, wilList }) => (
  <div className="grid sm:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr_160px_auto] gap-4 items-end" data-testid="loan-filters">
    <Field label="Nama Nasabah">
      <div className="relative">
        <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
        <Input className="pl-9" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Cari nama nasabah..." data-testid="loan-filter-nasabah" />
      </div>
    </Field>
    <Field label="Petugas">
      <NSelect value={pet} onChange={setPet} testid="loan-filter-petugas"><option value="">Semua petugas</option>{petList.map((p) => <option key={p} value={p}>{p}</option>)}</NSelect>
    </Field>
    <Field label="Wilayah">
      <NSelect value={wil} onChange={setWil} testid="loan-filter-wilayah"><option value="">Semua wilayah</option>{wilList.map((w) => <option key={w} value={w}>{w}</option>)}</NSelect>
    </Field>
    <Field label="Status">
      <NSelect value={status} onChange={setStatus} testid="loan-status-filter">
        <option value="aktif">Aktif</option>
        <option value="lunas">Lunas</option>
        <option value="">Semua</option>
      </NSelect>
    </Field>
    <Button variant="outline" onClick={() => { setQ(""); setPet(""); setWil(""); }} data-testid="loan-filter-reset">Reset</Button>
  </div>
);

export default function Pinjaman() {
  const [tab, setTab] = useState("baru");
  const [rows, setRows] = useState([]);
  const [status, setStatus] = useState("aktif");
  const [q, setQ] = useState("");
  const [pet, setPet] = useState("");
  const [wil, setWil] = useState("");
  const wilApi = useWilayah();
  const load = useCallback(() => api.get("/loans", { params: { kind: "pinjaman,topup", status: status || undefined } }).then((r) => setRows(r.data)), [status]);
  useEffect(() => {
    load();
  }, [load]);

  const petList = useMemo(() => [...new Set(rows.map((r) => r.petugas_name).filter(Boolean))].sort(), [rows]);
  const wilList = useMemo(() => [...new Set([...wilApi, ...rows.map((r) => r.wilayah).filter(Boolean)])].sort(), [wilApi, rows]);
  const shown = useMemo(() => rows.filter((r) => (!q || r.nasabah_name.toLowerCase().includes(q.trim().toLowerCase())) && (!pet || r.petugas_name === pet) && (!wil || r.wilayah === wil)), [rows, q, pet, wil]);

  return (
    <div>
      <PageHeader title="Pengajuan Pinjaman" subtitle="Ajukan pinjaman baru langsung (tanpa harus menambah nasabah dulu), pelunasan cepat, dan top up." />
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="mb-6 h-11">
          <TabsTrigger value="baru" className="px-5" data-testid="tab-pinjaman-baru">Pinjaman Baru</TabsTrigger>
          <TabsTrigger value="daftar" className="px-5" data-testid="tab-daftar-pinjaman">Daftar Pinjaman</TabsTrigger>
        </TabsList>
        <TabsContent value="baru">
          <Panel className="md:p-7"><LoanForm mode="pinjaman" onDone={() => { load(); setTab("daftar"); }} /></Panel>
        </TabsContent>
        <TabsContent value="daftar" className="space-y-5">
          <Panel className="md:p-6">
            <Filters {...{ q, setQ, pet, setPet, wil, setWil, status, setStatus, petList, wilList }} />
          </Panel>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="text-sm text-slate-500" data-testid="loan-filter-count">Menampilkan <b className="text-slate-800">{shown.length}</b> dari {rows.length} pinjaman</span>
            <ExportBar title="Daftar Pinjaman" columns={loanColumns} rows={shown} footer={loanFooter(shown)} testid="loans-export" />
          </div>
          <LoanTable rows={shown} reload={load} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
