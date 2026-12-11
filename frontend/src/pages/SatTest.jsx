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

const TERRA = "#C75B39";

function Field({ label, children }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-[11px] font-semibold uppercase tracking-[0.16em] text-[#5A5A5A]">{label}</span>
      {children}
    </label>
  );
}
const inputCls =
  "w-full rounded-xl border border-[#0F1B2D]/15 bg-white px-4 py-3 text-[15px] text-[#0F1B2D] outline-none transition placeholder:text-[#0F1B2D]/35 focus:border-[#C75B39] focus:ring-4 focus:ring-[#C75B39]/15";

function Intro({ onStart, busy, error }) {
  const [f, setF] = useState({ name: "", email: "", phone: "", consent: false, marketing_consent: false });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const facts = [
    ["2 bölüm", "Okuma ve Yazma + Matematik"],
    ["4 modül", "Toplam yaklaşık 2 saat"],
    ["400–1600", "Tahmini SAT puanı"],
  ];
  return (
    <div className="bg-[#F7F5F0]">
      <div className="mx-auto grid max-w-6xl gap-10 px-5 py-12 md:grid-cols-12 md:py-20">
        <div className="md:col-span-6">
          <div className="overline">Ücretsiz · Dijital SAT formatında</div>
          <h1 className="mt-4 font-serif text-4xl leading-[1.08] tracking-tight text-[#0F1B2D] md:text-5xl">
            SAT seviyeni 2 saatte öğren.
          </h1>
          <p className="mt-5 max-w-lg text-[16px] leading-relaxed text-[#5A5A5A]">
            Gerçek dijital SAT yapısında iki bölüm: <b className="text-[#0F1B2D]">Okuma ve Yazma</b> (2 modül, her biri 27 soru, 32 dk)
            ve <b className="text-[#0F1B2D]">Matematik</b> (2 modül, her biri 22 soru, 35 dk). Okuma ve Yazma’nın ikinci modülü,
            birinci modüldeki başarına göre belirlenir. Sonunda tahmini puanını, bölüm puanlarını ve konu analizini görürsün;
            sonucun e-postana da gönderilir.
          </p>
          <div className="mt-8 grid grid-cols-3 gap-3">
            {facts.map(([big, small]) => (
              <div key={big} className="rounded-2xl border border-[#0F1B2D]/10 bg-white p-4">
                <div className="font-serif text-xl text-[#0F1B2D] md:text-2xl">{big}</div>
                <div className="mt-1 text-xs leading-snug text-[#5A5A5A]">{small}</div>
              </div>
            ))}
          </div>
          <ul className="mt-8 space-y-3 text-sm text-[#5A5A5A]">
            {[
              "Sessiz bir yerde, kesintisiz oturabileceğin bir zamanda başla.",
              "Bir modülün süresi başladıktan sonra durmaz; sayfayı yenilesen bile devam eder.",
              "İki bölüm arasında mola verebilirsin; sonraki modülün süresi sen “Başlat” deyince işler.",
              "Her öğrenci bu ücretsiz sınavı yalnızca bir kez çözebilir.",
            ].map((t) => (
              <li key={t} className="flex gap-3">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#C75B39]" />
                <span>{t}</span>
              </li>
            ))}
          </ul>
        </div>

        <form
          className="space-y-4 rounded-3xl border border-[#0F1B2D]/10 bg-white p-6 shadow-[0_20px_60px_-30px_rgba(15,27,45,0.35)] md:col-span-6 md:p-8"
          onSubmit={(e) => { e.preventDefault(); onStart(f); }}
        >
          <h2 className="font-serif text-2xl text-[#0F1B2D]">Teste başla</h2>
          <Field label="Ad Soyad">
            <input required minLength={2} autoComplete="name" placeholder="Adın ve soyadın" value={f.name} onChange={set("name")} className={inputCls} />
          </Field>
          <Field label="E-posta (sonucun buraya gelecek)">
            <input required type="email" autoComplete="email" placeholder="ornek@gmail.com" value={f.email} onChange={set("email")} className={inputCls} />
          </Field>
          <Field label="Telefon (WhatsApp)">
            <input required type="tel" minLength={10} autoComplete="tel" placeholder="05xx xxx xx xx" value={f.phone} onChange={set("phone")} className={inputCls} />
          </Field>

          <div className="space-y-3 rounded-2xl bg-[#F7F5F0] p-4 text-[13px] leading-relaxed text-[#5A5A5A]">
            <label className="flex cursor-pointer items-start gap-3">
              <input type="checkbox" required checked={f.consent} onChange={set("consent")} className="mt-1 h-4 w-4 shrink-0 accent-[#C75B39]" />
              <span>
                <a href="/kvkk" target="_blank" rel="noreferrer" className="font-semibold text-[#0F1B2D] underline decoration-[#C75B39] underline-offset-2">Aydınlatma Metni</a>’ni
                okudum ve anladım.
              </span>
            </label>
            <label className="flex cursor-pointer items-start gap-3">
              <input type="checkbox" checked={f.marketing_consent} onChange={set("marketing_consent")} className="mt-1 h-4 w-4 shrink-0 accent-[#C75B39]" />
              <span>
                <i>(İsteğe bağlı; 18 yaşından küçüksen veli onayıyla)</i> EduVinci’nin bana yurt dışı eğitim danışmanlığı hakkında ticari elektronik ileti (e-posta, SMS, arama,
                WhatsApp) göndermesine izin veriyorum. İzin vermesen de sınavı çözebilir ve sonucunu alabilirsin.
              </span>
            </label>
          </div>

          {error && (
            <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
              {error}
            </div>
          )}
          <button disabled={busy} className="group flex w-full items-center justify-center gap-2 rounded-full bg-[#0F1B2D] px-8 py-4 text-sm font-semibold uppercase tracking-[0.14em] text-[#F7F5F0] transition hover:bg-[#C75B39] disabled:opacity-60">
            {busy ? "Hazırlanıyor…" : "Sınava başla"} <span className="transition group-hover:translate-x-1">→</span>
          </button>
          <p className="text-[11px] leading-relaxed text-[#5A5A5A]">
            Bu deneme EduVinci tarafından hazırlanmış bağımsız bir çalışmadır; College Board ile bağlantılı değildir. Gösterilen puan
            tahmini değerdir. SAT, College Board’un tescilli markasıdır.
          </p>
        </form>
      </div>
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
                  i === current ? "border-[#C75B39] ring-2 ring-[#C75B39]/30" : done ? "border-[#0F1B2D] bg-[#0F1B2D] text-white" : "border-dashed border-slate-400 text-[#0F1B2D]"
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
      <header className="flex items-center justify-between border-b border-[#0F1B2D]/15 bg-[#F7F5F0] px-5 py-3">
        <div>
          <div className="font-serif text-lg text-[#0F1B2D]">Bölüm: {data.section_name}, Modül {data.module_no}</div>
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
            <div className="mb-4 flex items-center justify-between rounded-xl bg-[#F7F5F0] px-3 py-2">
              <div className="flex items-center gap-3">
                <span className="rounded-md bg-[#0F1B2D] px-2.5 py-1 text-sm font-bold text-white">{it.position}</span>
                <button onClick={() => setMarked((m) => ({ ...m, [it.id]: !m[it.id] }))} className="text-sm">
                  {marked[it.id] ? "⚑" : "⚐"} İncelemek için işaretle
                </button>
              </div>
              {it.type === "mcq" && (
                <button onClick={() => setStrikeMode((s) => !s)} className={`rounded border px-2 text-sm line-through ${strikeMode ? "bg-[#C75B39]/15" : ""}`} title="Şıkkı ele">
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
                        className={`flex flex-1 items-center gap-3 rounded-xl border-2 px-4 py-3 text-left transition ${sel ? "border-[#C75B39] bg-[#C75B39]/10" : "border-[#0F1B2D]/25 hover:border-[#0F1B2D]/60"} ${cut ? "opacity-50" : ""}`}
                      >
                        <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full border-2 text-sm font-bold ${sel ? "border-[#C75B39] bg-[#C75B39] text-white" : "border-[#0F1B2D]/50"}`}>{L}</span>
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

      <footer className="flex items-center justify-between border-t border-[#0F1B2D]/15 bg-[#F7F5F0] px-5 py-3">
        <span className="text-sm font-semibold">{data.student}</span>
        <button onClick={() => setShowNav(true)} className="rounded-full bg-[#0F1B2D] px-5 py-1.5 text-sm font-semibold text-white transition hover:bg-[#C75B39]">
          Soru {it.position} / {items.length} ▴
        </button>
        <div className="flex gap-2">
          <button disabled={idx === 0} onClick={() => setIdx(idx - 1)} className="rounded-full border border-[#0F1B2D]/30 px-6 py-1.5 font-semibold text-[#0F1B2D] transition hover:border-[#0F1B2D] disabled:opacity-30">Geri</button>
          {idx < items.length - 1 ? (
            <button onClick={() => setIdx(idx + 1)} className="rounded-full bg-[#0F1B2D] px-6 py-1.5 font-semibold text-white transition hover:bg-[#C75B39]">İleri</button>
          ) : (
            <button onClick={() => setConfirm(true)} className="rounded-full bg-[#0F1B2D] px-6 py-1.5 font-semibold text-white transition hover:bg-[#C75B39]">Modülü bitir</button>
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
            <button onClick={() => setPanel(null)} className="mt-4 rounded-full bg-[#0F1B2D] px-6 py-1.5 text-white">Kapat</button>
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
              <button onClick={() => setConfirm(false)} className="rounded-full border border-[#0F1B2D]/30 px-6 py-1.5">Vazgeç</button>
              <button disabled={busy} onClick={submit} className="rounded-full bg-[#C75B39] px-6 py-1.5 text-white">{busy ? "Gönderiliyor…" : "Bitir"}</button>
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

function barColor(pct) {
  return pct >= 70 ? "#2F7D5B" : pct >= 45 ? "#C9962E" : TERRA;
}

function Result({ result, email, onAnother }) {
  const wa = `https://wa.me/${(process.env.REACT_APP_WHATSAPP || "").replace(/\D/g, "")}`;
  const order = result.section_order || Object.keys(result.sections || {});
  const multi = order.length > 1;
  return (
    <div className="bg-[#F7F5F0] px-5 py-12 md:py-16">
      <div className="mx-auto max-w-2xl">
        <div className="rounded-3xl border border-[#0F1B2D]/10 bg-white p-8 text-center shadow-[0_20px_60px_-30px_rgba(15,27,45,0.35)] md:p-10">
          <div className="overline">
            {multi ? "Tahmini toplam SAT puanın (400–1600)" : `Tahmini SAT ${result.sections[order[0]].name} puanın (200–800)`}
          </div>
          <div className="mt-3 font-serif text-[88px] leading-none text-[#C75B39] md:text-[110px]">{result.total_score}</div>
          <p className="mt-3 text-[#5A5A5A]">olası aralık {result.total_low}–{result.total_high}</p>
          {multi && (
            <div className="mt-8 grid grid-cols-2 gap-3">
              {order.map((k) => {
                const sec = result.sections[k];
                return (
                  <div key={k} className="rounded-2xl border border-[#0F1B2D]/10 bg-[#F7F5F0] p-4">
                    <div className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#5A5A5A]">{sec.name}</div>
                    <div className="mt-1 font-serif text-4xl text-[#0F1B2D]">{sec.score}</div>
                    <div className="mt-1 text-xs text-[#5A5A5A]">{sec.correct}/{sec.total} doğru · aralık {sec.low}–{sec.high}</div>
                    {sec.route && <div className="mt-1 text-xs text-[#5A5A5A]">{ROUTE_TR[sec.route] && `${ROUTE_TR[sec.route]} yönlendirildin`}</div>}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {order.map((k) => {
          const sec = result.sections[k];
          return (
            <div key={k} className="mt-6 rounded-3xl border border-[#0F1B2D]/10 bg-white p-6 md:p-8">
              <h3 className="overline">{sec.name} · konu analizi</h3>
              <div className="mt-4 space-y-4">
                {Object.entries(sec.domains || {}).map(([d, v]) => {
                  const pct = v.total ? Math.round((100 * v.correct) / v.total) : 0;
                  return (
                    <div key={d}>
                      <div className="flex justify-between text-sm text-[#0F1B2D]"><span>{DOMAIN_TR[d] || d}</span><b>{v.correct}/{v.total}</b></div>
                      <div className="mt-1.5 h-2.5 rounded-full bg-[#0F1B2D]/10">
                        <div className="h-2.5 rounded-full" style={{ width: `${Math.max(pct, 3)}%`, background: barColor(pct) }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}

        <div className="mt-6 rounded-3xl bg-[#0F1B2D] p-8 text-center text-[#F7F5F0]">
          <h3 className="font-serif text-2xl">Hedef puanına giden yolu birlikte planlayalım.</h3>
          <p className="mx-auto mt-2 max-w-md text-sm text-[#F7F5F0]/70">
            Sonucunu bir EduVinci danışmanıyla konuş; eksik konularına göre çalışma planı çıkaralım.
          </p>
          <a href={wa} className="mt-6 inline-block rounded-full bg-[#C75B39] px-8 py-4 text-sm font-semibold uppercase tracking-[0.14em] text-white transition hover:bg-[#A84A2D]">
            Danışmanla konuş (WhatsApp)
          </a>
        </div>

        <p className="mt-6 text-center text-sm text-[#5A5A5A]">
          {email ? <>Sonuç analizin <b className="text-[#0F1B2D]">{email}</b> adresine e-posta olarak gönderilir.</> : "Sonuç analizin e-postana gönderilir."}{" "}
          Gelmezse spam klasörüne bak.
        </p>
        <p className="mt-4 text-center text-xs leading-relaxed text-[#5A5A5A]">
          Bu puan, EduVinci’nin kendi modeline göre tahmini bir değerdir; gerçek SAT puanıyla aynı olmayabilir. College Board ile bağlantılı değiliz.
          Her öğrenci ücretsiz sınavı bir kez çözebilir.{" "}
          <button onClick={onAnother} className="underline">Başka bir öğrenci için başlat</button>
        </p>
      </div>
    </div>
  );
}

function Waiting({ data, onBegin, busy }) {
  const mod2 = data.module_no === 2;
  const title = data.after_break
    ? "Okuma ve Yazma bölümü tamamlandı"
    : mod2 ? `${data.section_name} · Modül 1 tamamlandı` : "Hazır mısın?";
  return (
    <div className="flex min-h-[70vh] items-center justify-center bg-[#F7F5F0] px-5 py-16">
      <div className="w-full max-w-lg rounded-3xl border border-[#0F1B2D]/10 bg-white p-8 text-center shadow-[0_20px_60px_-30px_rgba(15,27,45,0.35)] md:p-10">
        <div className="overline">{data.after_break ? "Mola zamanı" : `${data.section_name} · Modül ${data.module_no}`}</div>
        <h2 className="mt-3 font-serif text-3xl text-[#0F1B2D]">{title}</h2>
        <p className="mt-4 text-[15px] leading-relaxed text-[#5A5A5A]">
          {data.after_break && <>Gerçek sınavda 10 dakikalık mola verilir; bir şeyler içip dinlenebilirsin. </>}
          {data.section_name} Modül {data.module_no}: <b className="text-[#0F1B2D]">{data.n_items} soru</b>,{" "}
          <b className="text-[#0F1B2D]">{data.minutes} dakika</b>. Süre, sen “Başlat” deyince işlemeye başlar.
        </p>
        <button disabled={busy} onClick={onBegin} className="mt-8 w-full rounded-full bg-[#0F1B2D] px-8 py-4 text-sm font-semibold uppercase tracking-[0.14em] text-[#F7F5F0] transition hover:bg-[#C75B39] disabled:opacity-60">
          {busy ? "Hazırlanıyor…" : `Modül ${data.module_no}’yi başlat`}
        </button>
      </div>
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
      safe.set(LS, id); safe.set(`${LS}_email`, form.email); setAttemptId(id);
      await load(id);
    } catch (e) {
      const d = e?.response?.data?.detail;
      const msg = typeof d === "string" ? d : d && d.message;
      if (e?.response?.status === 422) setError("Lütfen ad, e-posta ve telefon bilgilerini eksiksiz ve geçerli gir.");
      else setError(msg || "Şu an başlatılamadı. Lütfen birazdan tekrar dene (sunucu uyanıyor olabilir).");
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
  if (phase === "result") return <Result result={result} email={safe.get(`${LS}_email`)} onAnother={() => { safe.del(LS); safe.del(`${LS}_email`); setResult(null); setPhase("intro"); }} />;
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
        <button onClick={() => { safe.del(LS); window.location.reload(); }} className="mt-6 rounded-full bg-[#0F1B2D] px-8 py-3 text-sm font-semibold uppercase tracking-[0.14em] text-white">Yeniden başlat</button>
      </div>
    );
  }
}

export default function SatTest() {
  return <Boundary><SatTestInner /></Boundary>;
}
