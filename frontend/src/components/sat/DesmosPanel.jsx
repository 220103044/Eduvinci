import React, { useEffect, useRef, useState } from "react";

import BasicCalc from "./BasicCalc";

// Desmos API anahtarı: REACT_APP_DESMOS_KEY (ticari kullanım için Desmos'tan kendi anahtarımız gerekir).
// Anahtar tanımlı değilse lisans ihlali olmaması için yerleşik bilimsel hesap makinesi gösterilir.
const KEY = process.env.REACT_APP_DESMOS_KEY || "";
let loader;
const loadDesmos = () => {
  if (window.Desmos) return Promise.resolve(window.Desmos);
  if (!loader) {
    loader = new Promise((res, rej) => {
      const s = document.createElement("script");
      s.src = `https://www.desmos.com/api/v1.9/calculator.js?apiKey=${KEY}`;
      s.async = true;
      s.onload = () => res(window.Desmos);
      s.onerror = () => rej(new Error("Desmos yüklenemedi"));
      document.body.appendChild(s);
    });
  }
  return loader;
};

export default function DesmosPanel({ onClose }) {
  const box = useRef(null);
  const [err, setErr] = useState("");
  const [pos, setPos] = useState({ x: 40, y: 90 });
  const drag = useRef(null);

  useEffect(() => {
    if (!KEY) return undefined;
    let calc;
    loadDesmos()
      .then((D) => {
        if (box.current) calc = D.GraphingCalculator(box.current, { keypad: true, expressions: true, settingsMenu: false });
      })
      .catch((e) => setErr(e.message));
    return () => calc && calc.destroy();
  }, []);

  const down = (e) => {
    drag.current = { dx: e.clientX - pos.x, dy: e.clientY - pos.y };
    const move = (ev) => setPos({ x: ev.clientX - drag.current.dx, y: Math.max(0, ev.clientY - drag.current.dy) });
    const up = () => {
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
    };
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
  };

  return (
    <div
      className="fixed z-[105] flex flex-col rounded-lg border border-slate-300 bg-white shadow-2xl"
      style={{ left: pos.x, top: pos.y, width: 420, height: 520, resize: "both", overflow: "hidden" }}
    >
      <div onMouseDown={down} className="flex cursor-move items-center justify-between bg-slate-800 px-3 py-2 text-sm text-white">
        <span>{KEY ? "Hesap makinesi (Desmos)" : "Hesap makinesi"}</span>
        <button onClick={onClose} className="rounded px-2 hover:bg-slate-600" aria-label="Kapat">✕</button>
      </div>
      {!KEY ? <BasicCalc /> : err ? <p className="p-4 text-sm text-red-600">{err}</p> : <div ref={box} className="flex-1" />}
    </div>
  );
}
