"""SAT SPR/MCQ değerlendirme ve soru dosyası doğrulama testleri (ağ gerektirmez)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sat"))
from grading import spr_correct, mcq_correct, parse_number  # noqa: E402
from validate_questions import validate  # noqa: E402

SABLON = Path(__file__).resolve().parents[1] / "sat" / "sablon"


def test_spr_equivalent_forms():
    assert spr_correct("1.5", "3/2")
    assert spr_correct("3/2", "1.5")
    assert spr_correct("1,5", "1.5")
    assert spr_correct("-49", "-49")
    assert spr_correct("−49", "-49")
    assert spr_correct("10.0", "10")
    assert not spr_correct("1.4", "1.5")
    assert not spr_correct("", "1.5")
    assert not spr_correct("abc", "1.5")
    assert not spr_correct("1/0", "1.5")


def test_parse_number_rejects_garbage():
    for bad in [None, "", "-", ".", "1/", "1e3", "5%", "12 kg"]:
        assert parse_number(bad) is None


def test_mcq():
    assert mcq_correct("c", "C")
    assert not mcq_correct("A", "C")


def test_template_is_valid():
    data = json.loads((SABLON / "soru_sablonu.json").read_text(encoding="utf-8"))
    problems = validate(data, SABLON / "figures")
    assert not [p for p in problems if p.startswith("HATA")]


def test_validator_catches_errors():
    data = json.loads((SABLON / "soru_sablonu.json").read_text(encoding="utf-8"))
    data["items"][0]["answer"] = "E"          # şık yok
    data["items"][1]["answer"] = "abc"        # sayı değil
    data["items"][2]["position"] = 1          # sıra çakışması
    errs = [p for p in validate(data, SABLON / "figures") if p.startswith("HATA")]
    assert len(errs) >= 3
