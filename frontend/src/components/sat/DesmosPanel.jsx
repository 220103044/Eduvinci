import React, { useEffect, useRef, useState } from "react";

import BasicCalc from "./BasicCalc";

// Desmos API anahtarı: REACT_APP_DESMOS_KEY tanımlıysa o kullanılır (ticari kullanım için Desmos'tan
// kendi anahtarımız gerekir). Tanımlı değilse Desmos'un herkese açık demo anahtarı kullanılır.
const KEY = process.env.REACT_APP_DESMOS_KEY || "dcb31709b452b1cf9dc26972add0fda6";
const NAVY = "#0F1B2D";
const TERRA = "#C75B39";

let loader;
const loadDesmos = () => {
  if (window.Desmos) return Promise.resolve(window.Desmos);
  if (!loader) {
    loader = new Promise((res, rej) => {
      const s = document.createElement("script");
      s.src = `https://www.desmos.com/api/v1.9/calculator.js?apiKey=${KEY}`;
      s.async = true;
      s.onload = () => res(window.Desmos);
      s.onerror = () => {
        loader = null;
        rej(new Error("Grafik hesap makinesi yüklenemedi"));
      };
      document.body.appendChild(s);
    });
  }
  return loader;
};

function Graph() {
  const box = useRef(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(true);

  useEffect(() => {
    let calc;
    let dead = false;
    loadDesmos()
      .then((D) => {
        if (dead || !box.current) return;
        calc = D.GraphingCalculator(box.current, {
          keypad: true,
          expressions: true,
          settingsMenu: false,
          zoomButtons: true,
          expressionsTopbar: true,
          border: false,
          lockViewport: false,
        });
        calc.setExpression({ id: "f1", latex: "", color: TERRA });
        setBusy(false);
      })
      .catch((e) => {
        setErr(e.message);
        setBusy(false);
      });
    return () => {
      dead = true;
      if (calc) calc.destroy();
    };
  }, []);

  if (err) return <p className="p-4 text-sm text-red-600">{err}. Bilimsel sekmesini kullanabilirsin.</p>;
  return (
    <div className="relative min-h-0 flex-1">
      {busy && <p className="absolute inset-0 grid place-items-center text-sm text-slate-500">Yükleniyor…</p>}
      <div ref={box} className="absolute inset-0" />
    </div>
  );
}

export default function DesmosPanel({ onClose }) {
  const [tab, setTab] = useState("graph");
  const [pos, setPos] = useState({ x: 40, y: 90 });
  const drag = useRef(null);

  const down = (e) => {
    if (e.target.closest("button")) return;
    drag.current = { dx: e.clientX - pos.x, dy: e.clientY - pos.y };
    const move = (ev) => setPos({ x: ev.clientX - drag.current.dx, y: Math.max(0, ev.clientY - drag.current.dy) });
    const up = () => {
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
    };
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
  };

  const Tab = ({ id, children }) => (
    <button
      onClick={() => setTab(id)}
      className={`rounded-full px-3 py-0.5 text-xs font-semibold transition ${
        tab === id ? "text-white" : "text-slate-300 hover:text-white"
      }`}
      style={tab === id ? { background: TERRA } : undefined}
    >
      {children}
    </button>
  );

  return (
    <div
      className="fixed z-[105] flex flex-col rounded-xl border bg-white shadow-2xl"
      style={{ left: pos.x, top: pos.y, width: 480, height: 560, minWidth: 340, minHeight: 360, resize: "both", overflow: "hidden", borderColor: NAVY }}
    >
      <div onMouseDown={down} className="flex cursor-move items-center justify-between px-3 py-2 text-sm text-white" style={{ background: NAVY }}>
        <div className="flex items-center gap-2">
          <span className="font-semibold">Hesap makinesi</span>
          <Tab id="graph">Grafik</Tab>
          <Tab id="sci">Bilimsel</Tab>
        </div>
        <button onClick={onClose} className="rounded px-2 hover:bg-white/20" aria-label="Kapat">✕</button>
      </div>
      <div className="flex min-h-0 flex-1 flex-col" style={{ display: tab === "graph" ? "flex" : "none" }}>
        <Graph />
      </div>
      {tab === "sci" && <div className="min-h-0 flex-1"><BasicCalc /></div>}
    </div>
  );
}
