import React, { useState } from "react";
import { adminImport, adminAttempts, adminTests, adminPurge, adminResetAttempt, adminResendEmail } from "../lib/satApi";

export default function SatAdmin() {
  const [token, setToken] = useState("");
  const [q, setQ] = useState(null);
  const [figs, setFigs] = useState([]);
  const [msg, setMsg] = useState("");
  const [rows, setRows] = useState([]);
  const [tests, setTests] = useState([]);
  const [replaceAll, setReplaceAll] = useState(true);

  const fail = (e) => {
    const d = e?.response?.data?.detail;
    setMsg(d?.errors ? d.errors.join("\n") : typeof d === "string" ? d : "İstek başarısız");
  };
  const upload = async () => {
    setMsg("Yükleniyor…");
    try {
      const r = await adminImport(token, q, Array.from(figs), replaceAll);
      const counts = Object.entries(r.counts || {}).map(([k, v]) => `${k}: ${v}`).join(" · ");
      setMsg(`Yüklendi: ${r.test_id} · ${r.imported} soru\n${counts}${r.removed_other_tests ? `\nSilinen eski test sayısı: ${r.removed_other_tests}` : ""}${r.warnings?.length ? "\n" + r.warnings.join("\n") : ""}`);
      refresh();
    } catch (e) { fail(e); }
  };
  const purge = async () => {
    if (!window.confirm("TÜM soru setleri silinecek (aday kayıtları silinmez). Emin misin?")) return;
    try {
      const r = await adminPurge(token);
      setMsg(`${r.deleted_items} soru silindi.`);
      refresh();
    } catch (e) { fail(e); }
  };
  const reset = async (r) => {
    if (!window.confirm(`${r.lead.name} için deneme kaydı silinecek ve yeniden sınav hakkı verilecek. Emin misin?`)) return;
    try { await adminResetAttempt(token, r.id); refresh(); } catch (e) { fail(e); }
  };
  const resend = async (r) => {
    try { await adminResendEmail(token, r.id); setMsg(`${r.lead.email} adresine yeniden gönderim sıraya alındı.`); setTimeout(refresh, 4000); } catch (e) { fail(e); }
  };
  const refresh = async () => {
    try {
      setRows(await adminAttempts(token));
      setTests(await adminTests(token));
    } catch (e) { fail(e); }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-10">
      <h1 className="text-2xl font-bold">SAT Yönetim</h1>
      <input type="password" placeholder="Admin token" value={token} onChange={(e) => setToken(e.target.value)} className="mt-4 w-full rounded border px-3 py-2" />
      <div className="mt-6 rounded border p-4">
        <h2 className="font-semibold">Soru yükle</h2>
        <p className="text-xs text-slate-500">Tek bir .zip yükleyebilirsin (içinde soru .json + şekil PNG’leri), ya da .json ve PNG’leri ayrı seç.</p>
        <input type="file" accept=".json,.zip" onChange={(e) => setQ(e.target.files[0])} className="mt-2 block" />
        <input type="file" accept="image/png" multiple onChange={(e) => setFigs(e.target.files)} className="mt-2 block" />
        <label className="mt-3 flex items-center gap-2 text-sm">
          <input type="checkbox" checked={replaceAll} onChange={(e) => setReplaceAll(e.target.checked)} />
          Yüklemeden önce eski tüm soru setlerini sil (aday kayıtları silinmez)
        </label>
        <button disabled={!q || !token} onClick={upload} className="mt-3 rounded bg-blue-700 px-4 py-1 text-white disabled:opacity-40">Yükle</button>
        <button disabled={!token} onClick={purge} className="ml-3 mt-3 rounded border border-red-600 px-4 py-1 text-red-700 disabled:opacity-40">Tüm soruları sil</button>
        <pre className="mt-2 whitespace-pre-wrap text-sm text-red-700">{msg}</pre>
      </div>
      <button disabled={!token} onClick={refresh} className="mt-6 rounded border px-4 py-1">Listeyi yenile</button>
      <h3 className="mt-4 font-semibold">Testler ({tests.length})</h3>
      <ul className="text-sm">{tests.map((t) => (
        <li key={t.test_id}>{t.test_id} · {t.active ? "AKTİF" : "pasif"} · {Object.entries(t.counts || {}).map(([k, v]) => `${k}=${v}`).join(", ")}</li>
      ))}</ul>
      <h3 className="mt-4 font-semibold">Denemeler / adaylar ({rows.length})</h3>
      <div className="overflow-auto">
        <table className="mt-2 w-full text-left text-sm">
          <thead><tr><th>Ad</th><th>E-posta</th><th>Telefon</th><th>Durum</th><th>Toplam</th><th>RW</th><th>Math</th><th>Tarih</th><th>E-posta</th><th></th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className="border-t">
                <td>{r.lead.name}</td><td>{r.lead.email}</td><td>{r.lead.phone}</td><td>{r.stage}</td>
                <td>{r.result ? r.result.total_score : "—"}</td>
                <td>{r.result?.sections?.rw ? r.result.sections.rw.score : "—"}</td>
                <td>{r.result?.sections?.math ? r.result.sections.math.score : "—"}</td><td>{String(r.created_at).slice(0, 16)}</td>
                <td>{r.email?.status || "—"}</td>
                <td className="whitespace-nowrap">
                  {r.stage === "done" && <button onClick={() => resend(r)} className="mr-2 underline">Yeniden gönder</button>}
                  <button onClick={() => reset(r)} className="text-red-700 underline">Hakkı sıfırla</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
