"""SAT simülasyonu (Okuma-Yazma + Matematik): puanlama ve Modül 2 yönlendirme motoru.

Model: 3PL IRT (D=1.7), EAP tahmini, N(0,1) önsel dağılım.
Soru parametreleri: başlangıçta hocanın zorluk etiketinden türetilir
(easy=-1, medium=0, hard=+1); gerçek öğrenci verisiyle kalibre edildikçe
sorudaki irt_a / irt_b alanları bunların yerine geçer.
Sonuç "tahmini skor"dur; College Board'un gerçek ölçeklemesi herkese açık değildir.
"""
import math
import os
from .grading import spr_correct, mcq_correct

DEFAULT_B = {"easy": -1.0, "medium": 0.0, "hard": 1.0}
D = 1.7
GRID = [i / 20 for i in range(-80, 81)]          # -4.0 ... +4.0
ROUTE_THETA = float(os.environ.get("SAT_ROUTE_THETA", "0.0"))
SCALE_CENTER, SCALE_SLOPE = 500, 110             # 500 + 110*theta -> 200..800


def item_params(item: dict):
    a = float(item.get("irt_a", 1.0))
    b = float(item.get("irt_b", DEFAULT_B.get(item.get("teacher_difficulty"), 0.0)))
    c = 0.25 if item.get("type") == "mcq" else 0.0
    return a, b, c


def p_correct(theta: float, a: float, b: float, c: float) -> float:
    return c + (1 - c) / (1 + math.exp(-D * a * (theta - b)))


def is_correct(item: dict, student_answer) -> bool:
    if student_answer in (None, ""):
        return False
    if item["type"] == "mcq":
        return mcq_correct(str(student_answer), item["answer"])
    return spr_correct(str(student_answer), item["answer"], item.get("extra_accepted"))


def estimate_theta(responses):
    """responses: [(item, correct_bool)] -> (theta_EAP, posterior_sd). Deneme (pretest) soruları dışlanır."""
    scored = [(it, ok) for it, ok in responses if not it.get("is_pretest")]
    weights = []
    for t in GRID:
        w = math.exp(-0.5 * t * t)
        for it, ok in scored:
            a, b, c = item_params(it)
            p = p_correct(t, a, b, c)
            w *= p if ok else (1 - p)
        weights.append(w)
    z = sum(weights) or 1.0
    mean = sum(t * w for t, w in zip(GRID, weights)) / z
    var = sum((t - mean) ** 2 * w for t, w in zip(GRID, weights)) / z
    return mean, math.sqrt(var)


def route_module2(theta_m1: float, correct_m1=None, hard_min_correct=None) -> str:
    """Modül 2 sürümü. Öğretmenin eşiği varsa (ör. RW: 27 sorudan >=18 doğru -> zor) o kullanılır,
    yoksa Modül 1 sonrası IRT tahminine (theta) bakılır."""
    if hard_min_correct is not None and correct_m1 is not None:
        return "m2_hard" if correct_m1 >= hard_min_correct else "m2_easy"
    return "m2_hard" if theta_m1 >= ROUTE_THETA else "m2_easy"


def to_scaled(theta: float) -> int:
    s = SCALE_CENTER + SCALE_SLOPE * theta
    return int(min(800, max(200, round(s / 10) * 10)))


def score_summary(responses):
    theta, sd = estimate_theta(responses)
    score = to_scaled(theta)
    margin = max(20, int(round(SCALE_SLOPE * sd / 10) * 10))
    scored = [ok for it, ok in responses if not it.get("is_pretest")]
    if scored and all(scored):      # hiç yanlış yok: gerçek sınavdaki gibi tavan puan
        score = 800
    elif scored and not any(scored):  # hiç doğru yok: taban puan
        score = 200
    return {"theta": round(theta, 3), "score": score,
            "low": max(200, score - margin), "high": min(800, score + margin)}


def domain_breakdown(responses):
    out = {}
    for it, ok in responses:
        if it.get("is_pretest"):
            continue
        d = out.setdefault(it["domain"], {"correct": 0, "total": 0})
        d["total"] += 1
        d["correct"] += 1 if ok else 0
    return out


def combine_sections(section_results: dict):
    """Bölüm puanlarını (her biri 200-800) toplar. Tek bölüm varsa 200-800, iki bölümde 400-1600."""
    if not section_results:
        return {"total_score": None, "total_low": None, "total_high": None, "max_score": None}
    vals = list(section_results.values())
    return {
        "total_score": sum(v["score"] for v in vals),
        "total_low": sum(v["low"] for v in vals),
        "total_high": sum(v["high"] for v in vals),
        "max_score": 800 * len(vals),
    }
