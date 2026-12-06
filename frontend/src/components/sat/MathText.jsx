import React, { useMemo } from "react";
import katex from "katex";
import "katex/dist/katex.min.css";

// "$...$" içindeki parçaları LaTeX olarak çizer; geri kalan düz metindir.
export default function MathText({ text, className = "" }) {
  const html = useMemo(() => {
    const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    return String(text || "")
      .split(/(\$(?:\\.|[^$\\])+\$)/g)
      .map((part) => {
        if (part.length > 2 && part.startsWith("$") && part.endsWith("$")) {
          try {
            return katex.renderToString(part.slice(1, -1), { throwOnError: false });
          } catch (e) {
            return esc(part);
          }
        }
        return esc(part).replace(/\n/g, "<br/>");
      })
      .join("");
  }, [text]);
  // eslint-disable-next-line react/no-danger
  return <span className={className} dangerouslySetInnerHTML={{ __html: html }} />;
}
