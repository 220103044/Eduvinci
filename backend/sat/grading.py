"""SPR (sayı yazılan) cevapların karşılaştırılması: 1.5 = 3/2 = 1,5 = 1.50 gibi eşdeğer biçimler kabul edilir."""
from fractions import Fraction
import re


def parse_number(text: str):
    """Öğrenci cevabını Fraction'a çevirir; çevrilemezse None döner."""
    if text is None:
        return None
    s = str(text).strip().replace(" ", "").replace(",", ".").replace("−", "-")
    if not s or s in {"-", ".", "/"}:
        return None
    if re.fullmatch(r"-?\d+/\d+", s):
        num, den = s.split("/")
        if int(den) == 0:
            return None
        return Fraction(int(num), int(den))
    if re.fullmatch(r"-?\d*\.?\d+", s):
        return Fraction(s)
    return None


def spr_correct(student: str, answer: str, extra_accepted=None) -> bool:
    s = parse_number(student)
    if s is None:
        return False
    for ref in [answer] + list(extra_accepted or []):
        r = parse_number(ref)
        if r is not None and s == r:
            return True
    return False


def mcq_correct(student: str, answer: str) -> bool:
    return (student or "").strip().upper() == answer.strip().upper()
