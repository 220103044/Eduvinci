"""Soru dosyası doğrulayıcı.
Kullanım:  python -I backend/sat/validate_questions.py dosya.json [figures_klasoru]
Hata varsa listeler ve çıkış kodu 1 döner."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from grading import parse_number  # noqa: E402

MODULE_SIZE = 22
DOMAINS = {"algebra", "advanced_math", "problem_solving_data_analysis", "geometry_trigonometry"}
MODULES = {"m1", "m2_easy", "m2_hard"}


def validate(data: dict, fig_dir=None) -> list[str]:
    """fig_dir: klasör (Path) ya da mevcut şekil dosya adları kümesi."""
    errs, warns = [], []
    if data.get("schema_version") != "1.0":
        errs.append("schema_version '1.0' olmalı")
    items = data.get("items") or []
    ids, pos = set(), {}
    for it in items:
        i = it.get("id", "?")
        for k in ("id", "module", "position", "type", "domain", "teacher_difficulty", "stem", "answer"):
            if it.get(k) in (None, ""):
                errs.append(f"{i}: '{k}' eksik")
        if i in ids:
            errs.append(f"{i}: id tekrar ediyor")
        ids.add(i)
        if it.get("module") not in MODULES:
            errs.append(f"{i}: module geçersiz")
        if it.get("domain") not in DOMAINS:
            errs.append(f"{i}: domain geçersiz")
        key = (it.get("module"), it.get("position"))
        if key in pos:
            errs.append(f"{i}: {key[0]} içinde {key[1]}. sıra {pos[key]} ile çakışıyor")
        pos[key] = i
        if it.get("type") == "mcq":
            ch = it.get("choices") or {}
            if sorted(ch) != ["A", "B", "C", "D"]:
                errs.append(f"{i}: mcq için A,B,C,D şıkları gerekli")
            if str(it.get("answer", "")).upper() not in ch:
                errs.append(f"{i}: cevap şıklar arasında değil")
            if len({str(v).strip() for v in ch.values()}) < len(ch):
                errs.append(f"{i}: aynı metne sahip şıklar var")
        elif it.get("type") == "spr":
            if it.get("choices"):
                errs.append(f"{i}: spr sorusunda şık olmamalı")
            if parse_number(it.get("answer")) is None:
                errs.append(f"{i}: spr cevabı sayı olmalı (tamsayı, ondalık veya a/b)")
        else:
            errs.append(f"{i}: type 'mcq' veya 'spr' olmalı")
        fig = it.get("figure")
        if fig:
            if not it.get("figure_alt"):
                warns.append(f"{i}: figure_alt (şekil açıklaması) yok")
            if fig_dir is not None:
                found = fig in fig_dir if isinstance(fig_dir, (set, frozenset)) else (fig_dir / fig).exists()
                if not found:
                    errs.append(f"{i}: şekil dosyası bulunamadı: {fig}")
        if not it.get("explanation"):
            warns.append(f"{i}: explanation (çözüm) yok")
    # Modül bazlı sayım
    for m in sorted({it.get("module") for it in items if it.get("module") in MODULES}):
        n = sum(1 for it in items if it.get("module") == m)
        if n != MODULE_SIZE:
            warns.append(f"{m}: {n} soru var, tam modül için {MODULE_SIZE} gerekli")
        p = sorted(it["position"] for it in items if it.get("module") == m and isinstance(it.get("position"), int))
        if p and p != list(range(1, len(p) + 1)):
            warns.append(f"{m}: sıra numaraları 1..{len(p)} kesintisiz değil")
    return [f"HATA: {e}" for e in errs] + [f"UYARI: {w}" for w in warns]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    path = Path(sys.argv[1])
    figs = Path(sys.argv[2]) if len(sys.argv) > 2 else path.parent / "figures"
    problems = validate(json.loads(path.read_text(encoding="utf-8")), figs)
    print("\n".join(problems) or "Sorun yok.")
    sys.exit(1 if any(p.startswith("HATA") for p in problems) else 0)
