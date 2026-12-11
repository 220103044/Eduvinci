import React from "react";

// Okuma-Yazma metinleri için güvenli (HTML kullanmayan) biçimlendirici.
// Desteklenen işaretler: ______ (boşluk), <u>altı çizili</u>, **kalın**, "• " madde işareti, boş satır = paragraf.
const TOKEN = /(<u>[\s\S]*?<\/u>|\*\*[\s\S]*?\*\*|_{3,})/g;

export function RichInline({ text }) {
  const parts = String(text || "").split(TOKEN).filter((p) => p !== "");
  return (
    <>
      {parts.map((p, i) => {
        if (/^_{3,}$/.test(p)) {
          return <span key={i} role="img" aria-label="boşluk" className="mx-1 inline-block w-20 border-b-2 border-slate-900 align-baseline">&nbsp;</span>;
        }
        if (p.startsWith("<u>") && p.endsWith("</u>")) return <u key={i}>{p.slice(3, -4)}</u>;
        if (p.startsWith("**") && p.endsWith("**") && p.length > 4) return <strong key={i}>{p.slice(2, -2)}</strong>;
        return <React.Fragment key={i}>{p}</React.Fragment>;
      })}
    </>
  );
}

export default function RichText({ text, className = "" }) {
  const paras = String(text || "").split(/\n\n+/);
  return (
    <div className={className}>
      {paras.map((para, i) => {
        const lines = para.split("\n");
        if (lines.every((l) => l.startsWith("• "))) {
          return (
            <ul key={i} className="my-3 list-disc space-y-1 pl-6">
              {lines.map((l, j) => <li key={j}><RichInline text={l.slice(2)} /></li>)}
            </ul>
          );
        }
        return <p key={i} className="my-3 first:mt-0 whitespace-pre-line"><RichInline text={para} /></p>;
      })}
    </div>
  );
}
