import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { startAttempt, getModule, beginModule, submitModule } from "../lib/satApi";
import MathText from "../components/sat/MathText";
import RichText, { RichInline } from "../components/sat/RichText";
import DesmosPanel from "../components/sat/DesmosPanel";

const LS = "eduvinci_sat_attempt";
const safe = {
  get: (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* yok say */ } },
  del: (k) => { try { localStorage.removeItem(k); } catch (e) { /* yok say */ } },
};
const fmt = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

function Intro({ onStart, busy, error }) {
  const [f, setF] = useState({ name: "", email: "", phone: "", consent: false });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  return (
    <div className="mx-auto max-w-xl px-4 py-12">
      <h1 className="text-3xl font-bold text-slate-900">Ücretsiz Dijital SAT Deneme Sınavı</h1>
      <p className="mt-3 text-slate-600">
        Gerçek dijital SAT formatında iki bölüm: <b>Okuma ve Yazma</b> (2 modül, her biri 27 soru ve 32 dakika) ve
        <b> Matematik</b> (2 modül, her biri 22 soru ve 35 dakika). Okuma ve Yazma’nın ikinci modülü, birinci modüldeki
        başarına göre belirlenir. Sonunda tahmini SAT puanını (400–1600), bölüm puanlarını ve konu analizini görürsün.
      </p>
      <ul className="mt-4 list-disc pl-5 text-sm text-slate-600">
        <li>Toplam yaklaşık 2 saat sürer; sessiz bir yerde, kesintisiz oturabileceğin bir zamanda başla.</li>
        <li>Bir modülün süresi başladıktan sonra durmaz; sayfayı yenilesen bile devam eder.</li>
        <li>İki bölüm arasında mola verebilirsin; sonraki modülün süresi sen “Başlat” deyince işler.</li>
        <li>Hesap makinesi (Desmos) ve referans sayfası Matematik bölümünde hazır.</li>
      </ul>
      <form
        className="mt-6 space-y-3"
        onSubmit={(e) => { e.preventDefault(); onStart(f); }}
      >
        <input required minLength={2} placeholder="Ad Soyad" value={f.name} onChange={set("name")} className="w-full rounded border border-slate-300 px-3 py-2" />
        <input required type="email" placeholder="E-posta" value={f.email} onChange={set("email")} className="w-full rounded border border-slate-300 px-3 py-2" />
        <input required minLength={5} placeholder="Telefon (WhatsApp)" value={f.phone} onChange={set("phone")} className="w-full rounded border border-slate-300 px-3 py-2" />
        <label className="flex items-start gap-2 text-xs text-slate-600">
          <input type="checkbox" checked={f.consent} onChange={set("consent")} className="mt-0.5" required />
          <span>
            Kişisel verilerimin, deneme sonucumu iletmek ve EduVinci danışmanlık ekibinin benimle iletişime geçmesi amacıyla
            işlenmesine onay veriyorum. (Aydınlatma metni yayına alınmadan önce eklenecektir.)
          </span>
        </label>
        {error && <p className="text-sm text-red-600">{error}</p>}
        <button disabled={busy} className="w-full rounded bg-blue-700 py-3 font-semibold text-white hover:bg-blue-800 disabled:opacity-60">
          {busy ? "Hazırlanıyor…" : "Teste başla"}
        </button>
      </form>
      <p className="mt-6 text-xs text-slate-500">
        Bu deneme EduVinci tarafından hazırlanmış bağımsız bir çalışmadır; College Board ile bağlantılı değildir.
        Gösterilen puan, gerçek sınav puanı olmayıp tahmini değerdir. SAT, College Board’un tescilli markasıdır.
      </p>
    </div>
  );
}

function Navigator({ title, items, answers, marked, current, onGo, onClose }) {
  return (
    <div className="fixed inset-0 z-[110] flex items-end justify-center bg-black/30" onClick={onClose}>
      <div className="mb-16 w-[min(560px,94vw)] rounded-lg bg-white p-5 shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-3 flex items-center justify-between">
          <h3 className="font-semibold">{title} · Soru gezgini</h3>
          <button onClick={onClose} aria-label="Kapat">✕</button>
        </div>
        <div className="grid grid-cols-8 gap-2">
          {items.map((it, i) => {
            const done = answers[it.id] != null && answers[it.id] !== "";
            return (
              <button
                key={it.id}
                onClick={() => { onGo(i); onClose(); }}
                className={`relative h-10 rounded border text-sm font-semibold ${
                  i === current ? "border-blue-700 ring-2 ring-blue-300" : done ? "border-blue-700 bg-blue-700 text-white" : "border-dashed border-slate-400 text-blue-700"
                }`}
              >
                {it.position}
                {marked[it.id] && <span className="absolute -right-1 -top-1 text-xs text-red-600">⚑</span>}
              </button>
            );
          })}
        </div>
        <div className="mt-3 flex gap-4 text-xs text-slate-500">
          <span>⚑ İşaretli</span><span>Kesikli çerçeve: cevapsız</span>
        </div>
      </div>
    </div>
  );
}

function ModuleView({ attemptId, data, onSubmitted }) {
  const { items, minutes } = data;
  const isMath = data.section === "math";
  const key = `${LS}_ans_${attemptId}_${data.stage}`;
  const [answers, setAnswers] = useState(() => { try { return JSON.parse(safe.get(key)) || {}; } catch (e) { return {}; } });
  const [marked, setMarked] = useState({});
  const [struck, setStruck] = useState({});
  const [strikeMode, setStrikeMode] = useState(false);
  const [idx, setIdx] = useState(0);
  const [left, setLeft] = useState(data.remaining_s);
  const [hideTimer, setHideTimer] = useState(false);
  const [showNav, setShowNav] = useState(false);
  const [calc, setCalc] = useState(false);
  const [panel, setPanel] = useState(null); // 'directions' | 'reference'
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const sent = useRef(false);

  const it = items[idx];
  useEffect(() => safe.set(key, JSON.stringify(answers)), [answers, key]);

  const submit = useCallback(async () => {
    if (sent.current) return;
    sent.current = true;
    setBusy(true);
    try {
      const res = await submitModule(attemptId, answers, data.stage);
      safe.del(key);
      onSubmitted(res);
    } catch (e) {
      sent.current = false;
      setBusy(false);
      alert("Gönderilemedi. İnternet bağlantını kontrol edip tekrar dene.");
    }
  }, [attemptId, answers, key, onSubmitted, data.stage]);

  useEffect(() => {
    const t = setInterval(() => setLeft((s) => Math.max(0, s - 1)), 1000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => { if (left === 0) submit(); }, [left, submit]);

  const choose = (letter) => setAnswers((a) => ({ ...a, [it.id]: letter }));
  const toggleStrike = (letter) => setStruck((s) => ({ ...s, [`${it.id}${letter}`]: !s[`${it.id}${letter}`] }));
  const unanswered = useMemo(() => items.filter((x) => !answers[x.id]).length, [items, answers]);
  const showTimer = !hideTimer || left <= 300;

  return (
    <div className="fixed inset-0 z-[100] flex flex-col bg-white text-slate-900">
      <header className="flex items-center justify-between border-b-2 border-dashed border-slate-300 px-4 py-2">
        <div>
          <div className="font-semibold">Bölüm: {data.section_name}, Modül {data.module_no}</div>
          <button onClick={() => setPanel("directions")} className="text-xs text-slate-600 underline">Yönergeler ▾</button>
        </div>
        <div className="text-center">
          <div className={`text-xl font-bold tabular-nums ${left <= 300 ? "text-red-600" : ""}`}>{showTimer ? fmt(left) : "—:—"}</div>
          {left > 300 && (
            <button onClick={() => setHideTimer((h) => !h)} className="rounded-full border px-3 text-xs">
              {hideTimer ? "Göster" : "Gizle"}
            </button>
          )}
        </div>
        <div className="flex items-center gap-4 text-sm">
          {isMath && <button onClick={() => setCalc((c) => !c)} className="flex flex-col items-center">🖩<span className="text-xs">Hesap Mak.</span></button>}
          {isMath && <button onClick={() => setPanel("reference")} className="flex flex-col items-center">📐<span className="text-xs">Referans</span></button>}
        </div>
      </header>

      <main className="grid flex-1 grid-cols-1 overflow-auto md:grid-cols-2">
        <section className="border-b border-slate-300 p-6 md:border-b-0 md:border-r">
          {isMath ? (
            <div className="mx-auto max-w-lg text-lg leading-relaxed">
              <MathText text={it.stem} />
              {it.figure_data && <img src={it.figure_data} alt={it.figure_alt || "Soru şekli"} className="mt-4 max-w-full" />}
            </div>
          ) : (
            <div className="mx-auto max-w-lg text-lg leading-relaxed">
              {it.figure_data && <img src={it.figure_data} alt={it.figure_alt || "Tablo veya grafik"} className="mb-4 max-w-full" />}
              <RichText text={it.passage} />
            </div>
          )}
        </section>
        <section className="p-6">
          <div className="mx-auto max-w-lg">
            <div className="mb-4 flex items-center justify-between bg-slate-100 px-3 py-2">
              <div className="flex items-center gap-3">
                <span className="bg-slate-900 px-2 py-1 text-sm font-bold text-white">{it.position}</span>
                <button onClick={() => setMarked((m) => ({ ...m, [it.id]: !m[it.id] }))} className="text-sm">
                  {marked[it.id] ? "⚑" : "⚐"} İncelemek için işaretle
                </button>
              </div>
              {it.type === "mcq" && (
                <button onClick={() => setStrikeMode((s) => !s)} className={`rounded border px-2 text-sm line-through ${strikeMode ? "bg-blue-100" : ""}`} title="Şıkkı ele">
                  ABC
                </button>
              )}
            </div>
            {!isMath && <RichText text={it.stem} className="mb-5 text-lg font-medium leading-relaxed" />}
            {it.type === "mcq" ? (
              <div className="space-y-3">
                {Object.entries(it.choices).map(([L, txt]) => {
                  const sel = answers[it.id] === L;
                  const cut = struck[`${it.id}${L}`];
                  return (
                    <div key={L} className="flex items-center gap-2">
                      <button
                        onClick={() => (strikeMode ? toggleStrike(L) : choose(L))}
                        className={`flex flex-1 items-center gap-3 rounded-lg border-2 px-3 py-2 text-left ${sel ? "border-blue-700 bg-blue-50" : "border-slate-400"} ${cut ? "opacity-50" : ""}`}
                      >
                        <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full border-2 text-sm font-bold ${sel ? "border-blue-700 bg-blue-700 text-white" : "border-slate-500"}`}>{L}</span>
                        <span className={cut ? "line-through" : ""}>{isMath ? <MathText text={txt} /> : <RichInline text={txt} />}</span>
                      </button>
                      {strikeMode && <button onClick={() => toggleStrike(L)} className="text-xs underline">{cut ? "Geri al" : "Ele"}</button>}
                    </div>
                  );
                })}
              </div>
            ) : (
              <div>
                <label className="text-sm text-slate-600">Cevabını yaz (ör. 12, -3.5, 3/4):</label>
                <input
                  value={answers[it.id] || ""}
                  onChange={(e) => choose(e.target.value.slice(0, 12))}
                  className="mt-2 w-full rounded border-2 border-slate-400 px-3 py-2 text-lg"
                  inputMode="text"
                  autoComplete="off"
                />
                <p className="mt-2 text-xs text-slate-500">Cevabın önizlemesi: <MathText text={answers[it.id] ? `$${answers[it.id]}$` : "—"} /></p>
              </div>
            )}
          </div>
        </section>
      </main>

      <footer className="flex items-center justify-between border-t-2 border-dashed border-slate-300 px-4 py-2">
        <span className="text-sm font-semibold">{data.student}</span>
        <button onClick={() => setShowNav(true)} className="rounded bg-slate-900 px-4 py-1 text-sm font-semibold text-white">
          Soru {it.position} / {items.length} ▴
        </button>
        <div className="flex gap-2">
          <button disabled={idx === 0} onClick={() => setIdx(idx - 1)} className="rounded-full border-2 border-blue-700 px-5 py-1 font-semibold text-blue-700 disabled:opacity-30">Geri</button>
          {idx < items.length - 1 ? (
            <button onClick={() => setIdx(idx + 1)} className="rounded-full bg-blue-700 px-5 py-1 font-semibold text-white">İleri</button>
          ) : (
            <button onClick={() => setConfirm(true)} className="rounded-full bg-blue-700 px-5 py-1 font-semibold text-white">Modülü bitir</button>
          )}
        </div>
      </footer>

      {showNav && <Navigator title={data.section_name} items={items} answers={answers} marked={marked} current={idx} onGo={setIdx} onClose={() => setShowNav(false)} />}
      {isMath && calc && <DesmosPanel onClose={() => setCalc(false)} />}
      {panel && (
        <div className="fixed inset-0 z-[110] flex items-center justify-center bg-black/30" onClick={() => setPanel(null)}>
          <div className="max-h-[80vh] w-[min(640px,94vw)] overflow-auto rounded-lg bg-white p-6 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            {panel === "directions" || !isMath ? (
              <>
                <h3 className="mb-2 font-semibold">Yönergeler</h3>
                <ul className="list-disc space-y-1 pl-5 text-sm">
                  <li>Her sorunun tek doğru cevabı vardır.</li>
                  {isMath
                    ? <li>Öğrenci üretimli sorularda cevabını kutuya yaz; ondalık ve kesir biçimleri kabul edilir.</li>
                    : <li>Metni dikkatlice oku; soru, metindeki boşluğu, altı çizili kısmı veya metnin tamamını sorabilir.</li>}
                  <li>Yanlış cevap puan kaybettirmez; boş bırakma.</li>
                  <li>Bu modüldeki sorular arasında serbestçe gidip gelebilirsin; modülü bitirince geri dönülemez.</li>
                </ul>
              </>
            ) : (
              <>
                <h3 className="mb-2 font-semibold">Referans</h3>
                <div className="space-y-2 text-sm">
                  <p>Daire: <MathText text="$A=\pi r^2$, $C=2\pi r$" /></p>
                  <p>Dikdörtgen: <MathText text="$A=\ell w$" /></p>
                  <p>Üçgen: <MathText text="$A=\tfrac12 bh$" /></p>
                  <p>Pisagor: <MathText text="$c^2=a^2+b^2$" /></p>
                  <p>Özel üçgenler: <MathText text="$30^\circ\text{-}60^\circ\text{-}90^\circ:\ x,\ x\sqrt3,\ 2x$" />; <MathText text="$45^\circ\text{-}45^\circ\text{-}90^\circ:\ s,\ s,\ s\sqrt2$" /></p>
                  <p>Dikdörtgenler prizması: <MathText text="$V=\ell wh$" />; Silindir: <MathText text="$V=\pi r^2h$" />; Küre: <MathText text="$V=\tfrac43\pi r^3$" />; Koni: <MathText text="$V=\tfrac13\pi r^2h$" /></p>
                  <p>Bir dairenin merkez açısı <MathText text="$360^\circ$" /> (<MathText text="$2\pi$" /> radyan); üçgenin iç açıları toplamı <MathText text="$180^\circ$" />.</p>
                </div>
              </>
            )}
            <button onClick={() => setPanel(null)} className="mt-4 rounded bg-slate-900 px-4 py-1 text-white">Kapat</button>
          </div>
        </div>
      )}
      {confirm && (
        <div className="fixed inset-0 z-[110] flex items-center justify-center bg-black/40">
          <div className="w-[min(420px,92vw)] rounded-lg bg-white p-6 shadow-2xl">
            <h3 className="font-semibold">Modülü bitirmek istiyor musun?</h3>
            <p className="mt-2 text-sm text-slate-600">
              {unanswered > 0 ? `${unanswered} soru cevapsız.` : "Tüm sorular cevaplandı."} Bitirdikten sonra bu modüle dönemezsin.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button onClick={() => setConfirm(false)} className="rounded border px-4 py-1">Vazgeç</button>
              <button disabled={busy} onClick={submit} className="rounded bg-blue-700 px-4 py-1 text-white">{busy ? "Gönderiliyor…" : "Bitir"}</button>
            </div>
          </div>
        </div>
      )}
      <span className="sr-only">{minutes} dakika</span>
    </div>
  );
}

const DOMAIN_TR = {
  algebra: "Cebir",
  advanced_math: "İleri Matematik",
  problem_solving_data_analysis: "Problem Çözme ve Veri Analizi",
  geometry_trigonometry: "Geometri ve Trigonometri",
  craft_and_structure: "Anlam ve Yapı (Craft and Structure)",
  information_and_ideas: "Bilgi ve Fikirler (Information and Ideas)",
  standard_english_conventions: "Standart İngilizce Kuralları (Conventions)",
  expression_of_ideas: "Fikirlerin İfadesi (Expression of Ideas)",
};
const ROUTE_TR = { hard: "ikinci modülün zor sürümüne", easy: "ikinci modülün kolay sürümüne" };

function Result({ result }) {
  const wa = `https://wa.me/${(process.env.REACT_APP_WHATSAPP || "").replace(/\D/g, "")}`;
  const order = result.section_order || Object.keys(result.sections || {});
  const multi = order.length > 1;
  return (
    <div className="mx-auto max-w-xl px-4 py-12 text-center">
      <p className="text-sm uppercase tracking-wide text-slate-500">
        {multi ? "Tahmini toplam SAT puanın (400–1600)" : `Tahmini SAT ${result.sections[order[0]].name} puanın (200–800)`}
      </p>
      <div className="mt-2 text-7xl font-bold text-blue-700">{result.total_score}</div>
      <p className="mt-1 text-slate-600">olası aralık {result.total_low}–{result.total_high}</p>
      {multi && (
        <div className="mt-6 grid grid-cols-2 gap-3">
          {order.map((k) => {
            const sec = result.sections[k];
            return (
              <div key={k} className="rounded-lg border p-3">
                <div className="text-xs uppercase tracking-wide text-slate-500">{sec.name}</div>
                <div className="text-3xl font-bold text-slate-900">{sec.score}</div>
                <div className="text-xs text-slate-500">aralık {sec.low}–{sec.high} · {sec.correct}/{sec.total} doğru</div>
                {sec.route && <div className="mt-1 text-xs text-slate-500">{ROUTE_TR[sec.route] && `${ROUTE_TR[sec.route]} yönlendirildin`}</div>}
              </div>
            );
          })}
        </div>
      )}
      {order.map((k) => {
        const sec = result.sections[k];
        return (
          <div key={k} className="mt-8 text-left">
            <h3 className="mb-2 font-semibold">{sec.name} · konu analizi</h3>
            <div className="space-y-2">
              {Object.entries(sec.domains || {}).map(([d, v]) => (
                <div key={d}>
                  <div className="flex justify-between text-sm"><span>{DOMAIN_TR[d] || d}</span><span>{v.correct}/{v.total}</span></div>
                  <div className="h-2 rounded bg-slate-200"><div className="h-2 rounded bg-blue-700" style={{ width: `${(100 * v.correct) / v.total}%` }} /></div>
                </div>
              ))}
            </div>
          </div>
        );
      })}
      <a href={wa} className="mt-8 inline-block rounded bg-green-600 px-6 py-3 font-semibold text-white">Sonucunu danışmanla konuş (WhatsApp)</a>
      <p className="mt-6 text-xs text-slate-500">
        Bu puan, EduVinci’nin kendi modeline göre tahmini bir değerdir; gerçek SAT puanıyla aynı olmayabilir. College Board ile bağlantılı değiliz.
      </p>
    </div>
  );
}

function Waiting({ data, onBegin, busy }) {
  const mod2 = data.module_no === 2;
  return (
    <div className="mx-auto max-w-md px-4 py-20 text-center">
      {data.after_break ? (
        <>
          <h2 className="text-2xl font-bold">Okuma ve Yazma bölümü tamamlandı</h2>
          <p className="mt-2 text-slate-600">
            Mola verebilirsin (gerçek sınavda 10 dakika). Hazır olduğunda Matematik bölümünü başlat.
            Matematik Modül 1: {data.n_items} soru, {data.minutes} dakika. Süre, sen başlatınca işlemeye başlar.
          </p>
        </>
      ) : (
        <>
          <h2 className="text-2xl font-bold">{mod2 ? `${data.section_name} Modül 1 tamamlandı` : "Hazır mısın?"}</h2>
          <p className="mt-2 text-slate-600">
            {data.section_name} Modül {data.module_no}: {data.n_items} soru, {data.minutes} dakika.
            Süre, sen başlatınca işlemeye başlar.
          </p>
        </>
      )}
      <button disabled={busy} onClick={onBegin} className="mt-6 rounded bg-blue-700 px-6 py-3 font-semibold text-white disabled:opacity-60">
        {busy ? "Hazırlanıyor…" : `${data.section_name} Modül ${data.module_no}’yi başlat`}
      </button>
    </div>
  );
}

function SatTestInner() {
  const [phase, setPhase] = useState("loading"); // intro | module | between | result
  const [attemptId, setAttemptId] = useState(null);
  const [data, setData] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async (id) => {
    const d = await getModule(id);
    if (d.stage === "done") {
      // eski sürümden kalan (bölümsüz) sonuç: hatırlanan denemeyi bırakıp baştan başlat
      if (!d.result || !d.result.sections) { safe.del(LS); setPhase("intro"); return; }
      setResult(d.result); setPhase("result"); return;
    }
    if (!d.stage || !String(d.stage).includes(":")) { safe.del(LS); setPhase("intro"); return; }
    setData(d); setPhase(d.waiting ? "between" : "module");
  }, []);

  useEffect(() => {
    const id = safe.get(LS);
    if (!id) { setPhase("intro"); return; }
    setAttemptId(id);
    load(id).catch(() => { safe.del(LS); setPhase("intro"); });
  }, [load]);

  const start = async (form) => {
    setBusy(true); setError("");
    try {
      const { attempt_id: id } = await startAttempt(form);
      safe.set(LS, id); setAttemptId(id);
      await load(id);
    } catch (e) {
      const d = e?.response?.data?.detail;
      setError(typeof d === "string" ? d : "Şu an başlatılamadı. Lütfen birazdan tekrar dene (sunucu uyanıyor olabilir).");
    } finally { setBusy(false); }
  };

  const onSubmitted = useCallback(async (res) => {
    if (res.stage === "done") { setResult(res.result); setPhase("result"); return; }
    try { await load(attemptId); } catch (e) { alert("Bir sorun oluştu. Sayfayı yenilersen kaldığın yerden devam edersin."); }
  }, [attemptId, load]);

  const begin = async () => {
    setBusy(true);
    try { await beginModule(attemptId); await load(attemptId); }
    catch (e) { alert("Başlatılamadı. İnternet bağlantını kontrol edip tekrar dene."); }
    finally { setBusy(false); }
  };

  if (phase === "loading") return <div className="p-12 text-center text-slate-500">Yükleniyor…</div>;
  if (phase === "intro") return <Intro onStart={start} busy={busy} error={error} />;
  if (phase === "between") return <Waiting data={data} onBegin={begin} busy={busy} />;
  if (phase === "result") return <Result result={result} />;
  return <ModuleView key={data.stage} attemptId={attemptId} data={data} onSubmitted={onSubmitted} />;
}

class Boundary extends React.Component {
  constructor(props) { super(props); this.state = { err: false }; }
  static getDerivedStateFromError() { return { err: true }; }
  render() {
    if (!this.state.err) return this.props.children;
    return (
      <div className="mx-auto max-w-md px-4 py-20 text-center">
        <h2 className="text-xl font-bold">Bir sorun oluştu</h2>
        <p className="mt-2 text-slate-600">Sayfayı yeniden başlatalım. Devam eden bir denemen varsa yeni bir deneme başlatman gerekebilir.</p>
        <button onClick={() => { safe.del(LS); window.location.reload(); }} className="mt-6 rounded bg-blue-700 px-6 py-3 font-semibold text-white">Yeniden başlat</button>
      </div>
    );
  }
}

export default function SatTest() {
  return <Boundary><SatTestInner /></Boundary>;
}
