import React, { useState } from "react";
import { adminImport, adminAttempts, adminTests } from "../lib/satApi";

export default function SatAdmin() {
  const [token, setToken] = useState("");
  const [q, setQ] = useState(null);
  const [figs, setFigs] = useState([]);
  const [msg, setMsg] = useState("");
  const [rows, setRows] = useState([]);
  const [tests, setTests] = useState([]);

  const fail = (e) => {
    const d = e?.response?.data?.detail;
    setMsg(d?.errors ? d.errors.join("\n") : typeof d === "string" ? d : "İstek başarısız");
  };
  const upload = async () => {
    setMsg("Yükleniyor…");
    try {
      const r = await adminImport(token, q, Array.from(figs));
      setMsg(`Yüklendi: ${r.test_id} · ${r.imported} soru${r.warnings?.length ? "\n" + r.warnings.join("\n") : ""}`);
      refresh();
    } catch (e) { fail(e); }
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
        <button disabled={!q || !token} onClick={upload} className="mt-3 rounded bg-blue-700 px-4 py-1 text-white disabled:opacity-40">Yükle</button>
        <pre className="mt-2 whitespace-pre-wrap text-sm text-red-700">{msg}</pre>
      </div>
      <button disabled={!token} onClick={refresh} className="mt-6 rounded border px-4 py-1">Listeyi yenile</button>
      <h3 className="mt-4 font-semibold">Testler ({tests.length})</h3>
      <ul className="text-sm">{tests.map((t) => <li key={t.test_id}>{t.test_id} · {t.duration_minutes} dk · {t.author}</li>)}</ul>
      <h3 className="mt-4 font-semibold">Denemeler / adaylar ({rows.length})</h3>
      <div className="overflow-auto">
        <table className="mt-2 w-full text-left text-sm">
          <thead><tr><th>Ad</th><th>E-posta</th><th>Telefon</th><th>Durum</th><th>Skor</th><th>Tarih</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className="border-t">
                <td>{r.lead.name}</td><td>{r.lead.email}</td><td>{r.lead.phone}</td><td>{r.stage}</td>
                <td>{r.result ? r.result.score : "—"}</td><td>{String(r.created_at).slice(0, 16)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
