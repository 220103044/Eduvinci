import React, { useState } from "react";

// Güvenli ifade çözümleyici (eval yok): + - * / ^ ( ) , sqrt sin cos tan log ln abs, pi, e
function evaluate(src, deg) {
  const toks = [];
  const re = /\s*(\d+\.?\d*|\.\d+|[a-zπ]+|[-+*/^()%])/gy;
  let m, last = 0;
  src = src.replace(/×/g, "*").replace(/÷/g, "/").replace(/−/g, "-").replace(/√/g, "sqrt");
  while ((m = re.exec(src))) { toks.push(m[1]); last = re.lastIndex; }
  if (src.slice(last).trim()) throw new Error("x");
  let i = 0;
  const peek = () => toks[i];
  const next = () => toks[i++];
  const fn = {
    sqrt: Math.sqrt, abs: Math.abs, ln: Math.log, log: Math.log10,
    sin: (x) => Math.sin(deg ? (x * Math.PI) / 180 : x),
    cos: (x) => Math.cos(deg ? (x * Math.PI) / 180 : x),
    tan: (x) => Math.tan(deg ? (x * Math.PI) / 180 : x),
  };
  function expr() {
    let v = term();
    while (peek() === "+" || peek() === "-") v = next() === "+" ? v + term() : v - term();
    return v;
  }
  function term() {
    let v = power();
    while (peek() === "*" || peek() === "/" || (peek() && (/^[a-zπ(]|^\d|^\./.test(peek())))) {
      if (peek() === "*") { next(); v *= power(); }
      else if (peek() === "/") { next(); v /= power(); }
      else v *= power(); // 2pi, 3(4+1)
    }
    return v;
  }
  function power() {
    const b = unary();
    if (peek() === "^") { next(); return Math.pow(b, power()); }
    return b;
  }
  function unary() {
    if (peek() === "-") { next(); return -unary(); }
    if (peek() === "+") { next(); return unary(); }
    return postfix();
  }
  function postfix() {
    let v = atom();
    while (peek() === "%") { next(); v /= 100; }
    return v;
  }
  function atom() {
    const t = next();
    if (t === undefined) throw new Error("x");
    if (t === "(") { const v = expr(); if (next() !== ")") throw new Error("x"); return v; }
    if (/^\d|^\./.test(t)) return parseFloat(t);
    if (t === "pi" || t === "π") return Math.PI;
    if (t === "e") return Math.E;
    if (fn[t]) {
      if (next() !== "(") throw new Error("x");
      const v = expr();
      if (next() !== ")") throw new Error("x");
      return fn[t](v);
    }
    throw new Error("x");
  }
  const v = expr();
  if (i < toks.length) throw new Error("x");
  if (!Number.isFinite(v)) throw new Error("x");
  return v;
}

const KEYS = [
  ["sin(", "cos(", "tan(", "√(", "^"],
  ["log(", "ln(", "π", "(", ")"],
  ["7", "8", "9", "÷", "C"],
  ["4", "5", "6", "×", "⌫"],
  ["1", "2", "3", "−", "%"],
  ["0", ".", "ans", "+", "="],
];

export default function BasicCalc() {
  const [expr, setExpr] = useState("");
  const [out, setOut] = useState("");
  const [ans, setAns] = useState(0);
  const [deg, setDeg] = useState(true);

  const calc = () => {
    try {
      const v = evaluate(expr, deg);
      const r = String(Math.round(v * 1e10) / 1e10);
      setOut(r); setAns(v);
    } catch (e) { setOut("Hata"); }
  };
  const press = (k) => {
    if (k === "C") { setExpr(""); setOut(""); }
    else if (k === "⌫") setExpr((x) => x.slice(0, -1));
    else if (k === "=") calc();
    else if (k === "ans") setExpr((x) => x + String(ans));
    else setExpr((x) => x + k);
  };
  return (
    <div className="flex h-full flex-col bg-white p-3">
      <input
        value={expr}
        onChange={(e) => setExpr(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && calc()}
        placeholder="ifade yaz, ör. 3(4+1)^2"
        className="rounded-lg border border-slate-300 px-3 py-2 text-right text-lg outline-none focus:border-[#C75B39]"
        aria-label="Hesap makinesi ifadesi"
      />
      <div className="mt-1 h-8 text-right text-2xl font-semibold text-[#0F1B2D]" aria-live="polite">{out}</div>
      <div className="mb-2 flex justify-end">
        <button onClick={() => setDeg((d) => !d)} className="rounded-full border px-3 text-xs">{deg ? "Derece" : "Radyan"}</button>
      </div>
      <div className="grid flex-1 grid-cols-5 gap-1.5">
        {KEYS.flat().map((k) => (
          <button
            key={k}
            onClick={() => press(k)}
            className={`rounded-lg text-sm font-semibold transition ${
              k === "=" ? "bg-[#C75B39] text-white hover:bg-[#A84A2D]" : /^\d$|^\.$/.test(k) ? "bg-[#F7F5F0] hover:bg-[#ebe7dc]" : "bg-slate-100 hover:bg-slate-200"
            }`}
          >
            {k}
          </button>
        ))}
      </div>
    </div>
  );
}
