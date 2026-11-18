import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { UserX } from "lucide-react";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Panel, Field, NSelect } from "./common";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../context/AuthContext";

export const ResetUserPanel = () => {
  const { isRoot, user, reload } = useAuth();
  const [users, setUsers] = useState([]);
  const [uid, setUid] = useState("");
  const [conf, setConf] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api.get("/users/lite").then((r) => setUsers(r.data)).catch(() => {});
  }, []);
  useEffect(() => {
    if (!isRoot && user?.id) {
      setUid(user.id);
    }
  }, [isRoot, user]);
  const sel = users.find((x) => x.id === uid);
  const run = async () => {
    if (!window.confirm(`Hapus semua data milik ${sel?.name || "pengguna ini"}? Tindakan ini tidak dapat dibatalkan.`)) return;
    setBusy(true);
    try {
      const r = await api.post("/settings/reset-user", { user_id: uid, confirm: conf });
      const n = Object.values(r.data.deleted).reduce((a, b) => a + b, 0);
      toast.success(`Data ${r.data.user} dihapus (${n} catatan)`);
      setConf("");
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Panel title="Hapus Data per Pengguna" className="border-red-200">
      <div className="flex items-start gap-3 text-sm text-red-700 mb-3"><UserX className="h-5 w-5 shrink-0" />Menghapus nasabah, pinjaman, pembayaran, tabungan, cashbond, storting, biaya operasional dan riwayat login milik pengguna yang dipilih saja. Data pengguna lain dan pengaturan sistem tidak berubah. Akun pengguna tetap ada. Tidak dapat dibatalkan.</div>
      <div className="flex flex-wrap items-end gap-3">
        <Field label="Pilih Pengguna">
          <NSelect value={uid} onChange={setUid} disabled={!isRoot} className="w-64" testid="reset-user-select">
            <option value="">— Pilih pengguna —</option>
            {users.map((x) => <option key={x.id} value={x.id}>{x.name}{x.wilayah ? ` — ${x.wilayah}` : ""}</option>)}
          </NSelect>
        </Field>
        <Field label="Ketik HAPUS untuk konfirmasi"><Input value={conf} onChange={(e) => setConf(e.target.value)} className="w-48" data-testid="reset-user-confirm-input" /></Field>
        <Button variant="destructive" disabled={!uid || conf !== "HAPUS" || busy} onClick={run} data-testid="reset-user-btn">Hapus Data {sel ? sel.name : "Pengguna"}</Button>
      </div>
    </Panel>
  );
};
