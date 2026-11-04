import React, { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Upload, Trash2, FileText, Download } from "lucide-react";
import { Button } from "./ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "./ui/dialog";
import { NSelect } from "./common";
import { api, errMsg, fmtTs } from "../lib/api";

const LABELS = ["KTP", "KK", "Foto Nasabah", "Jaminan", "Bukti Transaksi", "Lainnya"];

const Thumb = ({ f, onOpen }) => {
  const [url, setUrl] = useState(null);
  useEffect(() => {
    let u;
    if (f.content_type.startsWith("image/")) {
      api.get(`/files/${f.id}`, { responseType: "blob" }).then((r) => { u = URL.createObjectURL(r.data); setUrl(u); }).catch(() => {});
    }
    return () => { if (u) URL.revokeObjectURL(u); };
  }, [f]);
  return (
    <button onClick={() => onOpen(f)} className="h-28 w-full rounded border border-slate-200 bg-slate-50 grid place-items-center overflow-hidden hover:border-emerald-500 transition-colors" data-testid={`file-thumb-${f.id}`}>
      {url ? <img src={url} alt={f.label} className="h-full w-full object-cover" /> : <FileText className="h-8 w-8 text-slate-400" />}
    </button>
  );
};

export default function NasabahFiles({ nasabah, onClose }) {
  const [files, setFiles] = useState([]);
  const [label, setLabel] = useState("KTP");
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => api.get(`/nasabah/${nasabah.id}/files`).then((r) => setFiles(r.data)), [nasabah]);
  useEffect(() => {
    load();
  }, [load]);

  const upload = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) return toast.error("Ukuran file maksimal 10 MB");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("label", label);
    setBusy(true);
    try {
      await api.post(`/nasabah/${nasabah.id}/files`, fd);
      toast.success("File diunggah");
      load();
    } catch (er) {
      toast.error(errMsg(er));
    } finally {
      setBusy(false);
    }
  };
  const open = async (f) => {
    try {
      const r = await api.get(`/files/${f.id}`, { responseType: "blob" });
      window.open(URL.createObjectURL(r.data), "_blank");
    } catch (er) {
      toast.error("Gagal membuka file");
    }
  };
  const remove = async (f) => {
    if (!window.confirm(`Hapus file ${f.label} (${f.original_filename})?`)) return;
    try {
      await api.delete(`/files/${f.id}`);
      toast.success("File dihapus");
      load();
    } catch (er) {
      toast.error(errMsg(er));
    }
  };

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-white max-w-3xl max-h-[90vh] overflow-y-auto" data-testid="nasabah-files-dialog">
        <DialogHeader><DialogTitle className="font-heading">Dokumen & Foto — {nasabah.name}</DialogTitle></DialogHeader>
        <div className="flex flex-wrap items-end gap-2">
          <div className="w-44"><NSelect value={label} onChange={setLabel} testid="file-label-select">{LABELS.map((l) => <option key={l} value={l}>{l}</option>)}</NSelect></div>
          <label className={`inline-flex items-center gap-1 h-9 px-3 rounded-md text-sm font-semibold text-white bg-emerald-700 hover:bg-emerald-800 cursor-pointer ${busy ? "opacity-60 pointer-events-none" : ""}`}>
            <Upload className="h-4 w-4" />{busy ? "Mengunggah..." : "Unggah File"}
            <input type="file" accept="image/jpeg,image/png,image/webp,application/pdf" className="hidden" onChange={upload} data-testid="file-upload-input" />
          </label>
          <span className="text-xs text-slate-500">JPG, PNG, WEBP atau PDF, maks 10 MB</span>
        </div>
        {files.length === 0 && <div className="text-center text-sm text-slate-400 py-8" data-testid="files-empty">Belum ada dokumen</div>}
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
          {files.map((f) => (
            <div key={f.id} className="space-y-1" data-testid={`file-item-${f.id}`}>
              <Thumb f={f} onOpen={open} />
              <div className="flex items-start justify-between gap-1">
                <div className="min-w-0">
                  <div className="text-xs font-bold text-slate-800">{f.label}</div>
                  <div className="text-[10px] text-slate-500 truncate">{f.original_filename}</div>
                  <div className="text-[10px] text-slate-400">{fmtTs(f.created_at)} · {f.uploaded_by}</div>
                </div>
                <div className="flex">
                  <Button size="sm" variant="ghost" onClick={() => open(f)} data-testid={`file-open-${f.id}`}><Download className="h-3.5 w-3.5" /></Button>
                  <Button size="sm" variant="ghost" onClick={() => remove(f)} data-testid={`file-delete-${f.id}`}><Trash2 className="h-3.5 w-3.5 text-red-600" /></Button>
                </div>
              </div>
            </div>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  );
}
