"""Soru dosyası doğrulayıcı.
Kullanım:  python -I backend/sat/validate_questions.py dosya.json [figures_klasoru]
Hata varsa listeler ve çıkış kodu 1 döner.

Şema 1.1: tam SAT (Okuma-Yazma "rw" + Matematik "math"). Şema 1.0 (yalnız Matematik) hâlâ kabul edilir;
"section" alanı olmayan sorular Matematik sayılır."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from grading import parse_number  # noqa: E402

MATH_DOMAINS = {"algebra", "advanced_math", "problem_solving_data_analysis", "geometry_trigonometry"}
RW_DOMAINS = {"craft_and_structure", "information_and_ideas", "standard_english_conventions", "expression_of_ideas"}
SECTIONS = {
    "rw": {"module_size": 27, "domains": RW_DOMAINS, "minutes": 32},
    "math": {"module_size": 22, "domains": MATH_DOMAINS, "minutes": 35},
}
SECTION_ORDER = ["rw", "math"]
MODULES = {"m1", "m2", "m2_easy", "m2_hard"}
SCHEMA_VERSIONS = {"1.0", "1.1"}


def validate(data: dict, fig_dir=None) -> list[str]:
    """fig_dir: klasör (Path) ya da mevcut şekil dosya adları kümesi."""
    errs, warns = [], []
    if data.get("schema_version") not in SCHEMA_VERSIONS:
        errs.append("schema_version '1.0' veya '1.1' olmalı")
    if not data.get("test_id"):
        errs.append("test_id eksik")
    items = data.get("items") or []
    if not items:
        errs.append("items boş")
    ids, pos = set(), {}
    for it in items:
        i = it.get("id", "?")
        sec = it.get("section", "math")
        for k in ("id", "module", "position", "type", "domain", "teacher_difficulty", "stem", "answer"):
            if it.get(k) in (None, ""):
                errs.append(f"{i}: '{k}' eksik")
        if i in ids:
            errs.append(f"{i}: id tekrar ediyor")
        ids.add(i)
        if sec not in SECTIONS:
            errs.append(f"{i}: section 'rw' veya 'math' olmalı")
            continue
        if it.get("module") not in MODULES:
            errs.append(f"{i}: module geçersiz")
        if it.get("domain") not in SECTIONS[sec]["domains"]:
            errs.append(f"{i}: domain '{it.get('domain')}' {sec} bölümü için geçersiz")
        if it.get("teacher_difficulty") not in ("easy", "medium", "hard"):
            errs.append(f"{i}: teacher_difficulty easy/medium/hard olmalı")
        if not isinstance(it.get("position"), int) or it["position"] < 1:
            errs.append(f"{i}: position pozitif tamsayı olmalı")
        key = (sec, it.get("module"), it.get("position"))
        if key in pos:
            errs.append(f"{i}: {sec}/{key[1]} içinde {key[2]}. sıra {pos[key]} ile çakışıyor")
        pos[key] = i
        if it.get("passage") is not None and not isinstance(it.get("passage"), str):
            errs.append(f"{i}: passage metin olmalı")
        if sec == "rw" and not it.get("passage"):
            errs.append(f"{i}: rw sorusunda passage (metin) gerekli")
        if it.get("type") == "mcq":
            ch = it.get("choices") or {}
            if sorted(ch) != ["A", "B", "C", "D"]:
                errs.append(f"{i}: mcq için A,B,C,D şıkları gerekli")
            if str(it.get("answer", "")).upper() not in ch:
                errs.append(f"{i}: cevap şıklar arasında değil")
            if len({str(v).strip() for v in ch.values()}) < len(ch):
                errs.append(f"{i}: aynı metne sahip şıklar var")
        elif it.get("type") == "spr":
            if sec == "rw":
                errs.append(f"{i}: rw bölümünde sayı yazılan (spr) soru olamaz")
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

    # Bölüm ayarları
    cfg = data.get("sections") or {}
    if not isinstance(cfg, dict):
        errs.append("sections nesne olmalı")
        cfg = {}
    for s, c in cfg.items():
        if s not in SECTIONS:
            errs.append(f"sections.{s}: bilinmeyen bölüm")
            continue
        m = (c or {}).get("minutes")
        if m is not None and not (isinstance(m, int) and 1 <= m <= 120):
            errs.append(f"sections.{s}.minutes 1-120 arası tamsayı olmalı")
        hm = ((c or {}).get("route") or {}).get("hard_min_correct")
        if hm is not None and not (isinstance(hm, int) and 1 <= hm <= SECTIONS[s]["module_size"]):
            errs.append(f"sections.{s}.route.hard_min_correct 1-{SECTIONS[s]['module_size']} arası tamsayı olmalı")
    bm = data.get("break_minutes")
    if bm is not None and not (isinstance(bm, int) and 0 <= bm <= 30):
        errs.append("break_minutes 0-30 arası tamsayı olmalı")

    # Bölüm / modül bazlı sayım
    present = {(it.get("section", "math"), it.get("module")) for it in items
               if it.get("section", "math") in SECTIONS and it.get("module") in MODULES}
    for sec in SECTION_ORDER:
        mods = {m for s, m in present if s == sec}
        if not mods:
            continue
        if "m1" not in mods:
            errs.append(f"{sec}: m1 modülü yok")
        if "m2" in mods and ({"m2_easy", "m2_hard"} & mods):
            errs.append(f"{sec}: 'm2' (sabit) ile m2_easy/m2_hard birlikte kullanılamaz")
        if ("m2_easy" in mods) != ("m2_hard" in mods):
            warns.append(f"{sec}: yalnız bir m2 sürümü var; tüm öğrenciler ona yönlendirilir")
        if not ({"m2", "m2_easy", "m2_hard"} & mods):
            warns.append(f"{sec}: Modül 2 yok; bölüm tek modülle bitecek")
        size = SECTIONS[sec]["module_size"]
        for m in sorted(mods):
            rows = [it for it in items if it.get("section", "math") == sec and it.get("module") == m]
            if len(rows) != size:
                warns.append(f"{sec}/{m}: {len(rows)} soru var, tam modül için {size} gerekli")
            p = sorted(it["position"] for it in rows if isinstance(it.get("position"), int))
            if p and p != list(range(1, len(p) + 1)):
                warns.append(f"{sec}/{m}: sıra numaraları 1..{len(p)} kesintisiz değil")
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
