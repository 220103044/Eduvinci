"""SAT motoru + API uçtan uca testi (sahte bellek içi veritabanı, ağ yok)."""
import io
import json
import types
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import APIRouter, FastAPI, Header, HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sat import engine  # noqa: E402
from sat.api import build_router  # noqa: E402
from sat.validate_questions import validate  # noqa: E402


def _cond(val, cond):
    if isinstance(cond, dict):
        for op, x in cond.items():
            if op == "$ne" and val == x:
                return False
            if op == "$nin" and val in x:
                return False
        return True
    return val == cond


def _match(doc, q):
    return all(_cond(doc.get(k), v) for k, v in q.items())


class Cur:
    def __init__(self, rows): self.rows = rows
    def sort(self, key, direction=1):
        if isinstance(key, list):
            key, direction = key[0]
        self.rows.sort(key=lambda d: d.get(key) or 0, reverse=direction < 0)
        return self
    async def to_list(self, n): return self.rows[:n]


class Col:
    def __init__(self): self.docs = []
    def find(self, q=None, proj=None):
        rows = [dict(d) for d in self.docs if _match(d, q or {})]
        if proj and any(v == 0 for k, v in proj.items() if k != "_id"):
            for r in rows:
                for k, v in proj.items():
                    if v == 0:
                        r.pop(k, None)
        return Cur(rows)
    async def find_one(self, q, proj=None, sort=None):
        rows = [dict(d) for d in self.docs if _match(d, q)]
        if sort:
            rows.sort(key=lambda d: d.get(sort[0][0]) or 0, reverse=sort[0][1] < 0)
        return rows[0] if rows else None
    async def insert_one(self, d): self.docs.append(dict(d))
    async def update_one(self, q, upd, upsert=False):
        for d in self.docs:
            if _match(d, q):
                d.update(upd["$set"]); return
        if upsert:
            base = {k: v for k, v in q.items() if not isinstance(v, dict)}
            self.docs.append({**base, **upd["$set"]})
    async def update_many(self, q, upd):
        for d in self.docs:
            if _match(d, q):
                d.update(upd["$set"])
    async def delete_many(self, q):
        self.docs = [d for d in self.docs if not _match(d, q)]
    async def delete_one(self, q):
        for i, d in enumerate(self.docs):
            if _match(d, q):
                del self.docs[i]
                return types.SimpleNamespace(deleted_count=1)
        return types.SimpleNamespace(deleted_count=0)


class DB:
    def __init__(self):
        self.sat_items, self.sat_tests, self.sat_attempts = Col(), Col(), Col()


def admin(x_admin_token: str = Header(default="")):
    if x_admin_token != "tok":
        raise HTTPException(401, "Unauthorized")


H = {"X-Admin-Token": "tok"}
RW_DOM = ["craft_and_structure", "information_and_ideas", "standard_english_conventions", "expression_of_ideas"]


def mk_item(section, mod, pos, diff=None):
    t = "mcq" if section == "rw" or pos <= 17 else "spr"
    it = {"id": f"{section}-{mod}-{pos}", "section": section, "module": mod, "position": pos, "type": t,
          "domain": RW_DOM[pos % 4] if section == "rw" else "algebra", "skill": "x",
          "teacher_difficulty": diff or ("easy" if pos <= 8 else "medium" if pos <= 15 else "hard"),
          "is_pretest": False, "stem": f"Soru {pos}", "answer": "A" if t == "mcq" else "5"}
    if section == "rw":
        it["passage"] = f"Metin {pos}"
    if t == "mcq":
        it["choices"] = {"A": "1", "B": "2", "C": "3", "D": "4"}
    return it


def make_full(test_id="T1"):
    items = []
    for mod, diff in (("m1", None), ("m2_easy", "easy"), ("m2_hard", "hard")):
        items += [mk_item("rw", mod, p, diff) for p in range(1, 28)]
    items += [mk_item("math", "m1", p) for p in range(1, 23)]
    items += [mk_item("math", "m2", p) for p in range(1, 23)]
    return {"schema_version": "1.1", "test_id": test_id, "author": "t", "break_minutes": 10,
            "sections": {"rw": {"minutes": 32, "route": {"hard_min_correct": 18}}, "math": {"minutes": 35}},
            "items": items}


def make_math_only(test_id="M1ONLY"):
    items = []
    for mod in ("m1", "m2_easy", "m2_hard"):
        for p in range(1, 23):
            it = mk_item("math", mod, p)
            it.pop("section")  # 1.0 biçimi: section yok
            items.append(it)
    return {"schema_version": "1.0", "test_id": test_id, "author": "t", "duration_minutes": 35, "items": items}


def client():
    db = DB()
    app = FastAPI()
    api = APIRouter(prefix="/api")
    api.include_router(build_router(db, admin))
    app.include_router(api)
    return TestClient(app), db


def upload(c, bank, **extra):
    return c.post("/api/sat/admin/import", headers=H, data=extra,
                  files={"questions": ("q.json", json.dumps(bank))})


LEAD = {"name": "Ali Veli", "email": "a@b.co", "phone": "5551234567", "consent": True}
_N = [0]


def nl(**kw):
    """Her çağrıda farklı kimlik (tekrar deneme engeli testlerden etkilenmesin)."""
    _N[0] += 1
    return {**LEAD, "email": f"ogr{_N[0]}@gmail.com", "phone": f"555{_N[0]:07d}", **kw}


def ans_for(items, n_right):
    """İlk n_right soruya doğru, kalanına yanlış cevap."""
    out = {}
    for k, it in enumerate(items):
        right = k < n_right
        if it["type"] == "mcq":
            out[it["id"]] = "A" if right else "B"
        else:
            out[it["id"]] = "5" if right else "6"
    return out


def play_module(c, aid, n_right):
    """Mevcut modülü getirir (gerekirse başlatır), n_right doğru ile teslim eder; sunucu cevabını döner."""
    m = c.get(f"/api/sat/attempts/{aid}/module").json()
    if m.get("waiting"):
        assert c.post(f"/api/sat/attempts/{aid}/begin").status_code == 200
        m = c.get(f"/api/sat/attempts/{aid}/module").json()
    assert not m.get("waiting") and m["items"]
    s = c.post(f"/api/sat/attempts/{aid}/submit",
               json={"answers": ans_for(m["items"], n_right), "stage": m["stage"]}).json()
    return m, s


# ---------------- motor ----------------
def test_engine_monotonic_and_routing():
    mk = lambda d: {"type": "mcq", "teacher_difficulty": d, "domain": "algebra", "answer": "A"}
    items = [mk("easy")] * 8 + [mk("medium")] * 8 + [mk("hard")] * 6
    allright = engine.score_summary([(i, True) for i in items])
    half = engine.score_summary([(i, k % 2 == 0) for k, i in enumerate(items)])
    none = engine.score_summary([(i, False) for i in items])
    assert allright["score"] > half["score"] > none["score"]
    assert 200 <= none["score"] and allright["score"] <= 800
    assert engine.route_module2(allright["theta"]) == "m2_hard"
    assert engine.route_module2(none["theta"]) == "m2_easy"


def test_perfect_and_zero_hit_the_limits():
    mk = lambda d: {"type": "mcq", "teacher_difficulty": d, "domain": "algebra", "answer": "A"}
    items = [mk("easy")] * 10 + [mk("medium")] * 20 + [mk("hard")] * 14
    perfect = engine.score_summary([(i, True) for i in items])
    zero = engine.score_summary([(i, False) for i in items])
    one_wrong = engine.score_summary([(i, k != 0) for k, i in enumerate(items)])
    assert perfect["score"] == 800 and zero["score"] == 200
    assert perfect["low"] >= 200 and perfect["high"] == 800 and zero["low"] == 200
    assert one_wrong["score"] < 800


def test_route_by_teacher_cutoff():
    # öğretmen eşiği: 18 ve üstü zor, 17 ve altı kolay (theta ne olursa olsun)
    assert engine.route_module2(-3.0, 18, 18) == "m2_hard"
    assert engine.route_module2(3.0, 17, 18) == "m2_easy"


def test_hard_module_gives_higher_ceiling():
    mk = lambda d: {"type": "mcq", "teacher_difficulty": d, "domain": "algebra", "answer": "A"}
    # tek yanlışla (800 tavan kuralına takılmadan) kolay modül daha düşük tavan verir
    def top(m2):
        its = [mk("medium")] * 22 + [mk(m2)] * 22
        return engine.score_summary([(i, k != 0) for k, i in enumerate(its)])["score"]
    assert top("hard") > top("easy")


def test_combine_sections():
    assert engine.combine_sections({"rw": {"score": 600, "low": 560, "high": 640},
                                    "math": {"score": 700, "low": 660, "high": 740}}) == {
        "total_score": 1300, "total_low": 1220, "total_high": 1380, "max_score": 1600}


# ---------------- doğrulayıcı ----------------
def test_validator_rules():
    bank = make_full()
    assert [p for p in validate(bank, {"x"}) if p.startswith("HATA")] == []
    bad = make_full()
    bad["items"][0].pop("passage")
    bad["items"][1]["domain"] = "algebra"            # rw için geçersiz alan
    bad["items"][2]["type"] = "spr"; bad["items"][2]["choices"] = None; bad["items"][2]["answer"] = "5"
    errs = " ".join(validate(bad, {"x"}))
    assert "passage" in errs and "geçersiz" in errs and "spr" in errs
    clash = make_full()
    clash["items"][1]["position"] = 1
    assert any("çakışıyor" in p for p in validate(clash, {"x"}))
    mix = make_full()
    mix["items"].append(mk_item("math", "m2_hard", 1))
    assert any("birlikte" in p for p in validate(mix, {"x"}))
    short = make_full()
    short["items"] = [i for i in short["items"] if not (i["section"] == "rw" and i["module"] == "m1" and i["position"] == 27)]
    assert any("26 soru var" in p for p in validate(short, {"x"}))


# ---------------- API: tam sınav ----------------
def test_full_exam_flow_and_scoring():
    c, db = client()
    assert upload(c, make_full(), replace_all="true").status_code == 200  # 401 olmamalı (başlık var)
    assert c.post("/api/sat/admin/import", files={"questions": ("q.json", json.dumps(make_full()))}).status_code == 401
    r = upload(c, make_full())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["imported"] == 27 * 3 + 44
    assert body["counts"] == {"rw:m1": 27, "rw:m2_easy": 27, "rw:m2_hard": 27, "math:m1": 22, "math:m2": 22}

    assert c.post("/api/sat/attempts", json={**LEAD, "consent": False}).status_code == 400
    aid = c.post("/api/sat/attempts", json=nl()).json()["attempt_id"]

    m = c.get(f"/api/sat/attempts/{aid}/module").json()
    assert m["stage"] == "rw:m1" and m["section"] == "rw" and len(m["items"]) == 27 and not m["waiting"]
    assert m["minutes"] == 32 and 0 < m["remaining_s"] <= 32 * 60
    assert "answer" not in m["items"][0] and "teacher_difficulty" not in m["items"][0]
    assert m["items"][0]["passage"] == "Metin 1"

    # RW M1: hepsi doğru -> zor M2
    _, s = play_module(c, aid, 27)
    assert s["stage"] == "rw:m2_hard" and not s["section_done"]
    # Modül 2 süresi öğrenci başlatana kadar işlemez
    w = c.get(f"/api/sat/attempts/{aid}/module").json()
    assert w["waiting"] is True and "items" not in w and w["minutes"] == 32
    # RW M2 -> bölüm biter, Matematik M1 beklemede ve mola bilgisi var
    _, s = play_module(c, aid, 27)
    assert s["stage"] == "math:m1" and s["section_done"] is True
    w = c.get(f"/api/sat/attempts/{aid}/module").json()
    assert w["waiting"] and w["after_break"] and w["break_minutes"] == 10 and w["minutes"] == 35
    _, s = play_module(c, aid, 22)
    assert s["stage"] == "math:m2" and not s["section_done"]
    m, s = play_module(c, aid, 22)
    assert m["stage"] == "math:m2" and s["stage"] == "done"
    res = s["result"]
    assert set(res["sections"]) == {"rw", "math"} and res["max_score"] == 1600
    assert res["total_score"] == res["sections"]["rw"]["score"] + res["sections"]["math"]["score"]
    assert res["sections"]["rw"]["route"] == "hard" and res["sections"]["rw"]["correct"] == 54
    assert res["sections"]["math"]["route"] is None and res["sections"]["math"]["total"] == 44
    assert res["total_score"] >= 1400
    top = res["total_score"]

    # sonuç sorgusu ve tamamlanmış denemede tekrar gönderim
    assert c.get(f"/api/sat/attempts/{aid}/module").json()["result"]["total_score"] == top
    again = c.post(f"/api/sat/attempts/{aid}/submit", json={"answers": {}}).json()
    assert again["stage"] == "done" and again["result"]["total_score"] == top

    # zayıf öğrenci -> kolay M2, düşük toplam
    aid2 = c.post("/api/sat/attempts", json=nl()).json()["attempt_id"]
    _, s = play_module(c, aid2, 0)
    assert s["stage"] == "rw:m2_easy"
    play_module(c, aid2, 0); play_module(c, aid2, 0)
    _, s = play_module(c, aid2, 0)
    assert s["stage"] == "done" and s["result"]["sections"]["rw"]["route"] == "easy"
    assert s["result"]["total_score"] < top - 400

    rows = c.get("/api/sat/admin/attempts", headers=H).json()
    assert len(rows) == 2 and "modules" not in rows[0]
    assert c.get("/api/sat/admin/attempts").status_code == 401
    tests = c.get("/api/sat/admin/tests", headers=H).json()
    assert tests[0]["counts"]["rw:m1"] == 27 and tests[0]["counts"]["math:m2"] == 22


def test_rw_cutoff_boundary():
    c, _ = client()
    assert upload(c, make_full()).status_code == 200
    a17 = c.post("/api/sat/attempts", json=nl()).json()["attempt_id"]
    assert play_module(c, a17, 17)[1]["stage"] == "rw:m2_easy"
    a18 = c.post("/api/sat/attempts", json=nl()).json()["attempt_id"]
    assert play_module(c, a18, 18)[1]["stage"] == "rw:m2_hard"


def test_duplicate_submit_is_ignored():
    c, _ = client()
    assert upload(c, make_full()).status_code == 200
    aid = c.post("/api/sat/attempts", json=nl()).json()["attempt_id"]
    m, s = play_module(c, aid, 27)
    assert s["stage"] == "rw:m2_hard"
    # aynı (artık bitmiş) modül tekrar gönderilirse sonraki modül notlanmaz
    dup = c.post(f"/api/sat/attempts/{aid}/submit", json={"answers": {}, "stage": "rw:m1"}).json()
    assert dup["stage"] == "rw:m2_hard" and dup.get("duplicate") is True
    assert c.get(f"/api/sat/attempts/{aid}/module").json()["waiting"] is True


def test_math_only_legacy_file():
    c, _ = client()
    r = upload(c, make_math_only())
    assert r.status_code == 200, r.text
    aid = c.post("/api/sat/attempts", json=nl()).json()["attempt_id"]
    m, s = play_module(c, aid, 22)
    assert m["stage"] == "math:m1" and s["stage"] == "math:m2_hard"
    _, s = play_module(c, aid, 22)
    assert s["stage"] == "done" and s["result"]["max_score"] == 800 and set(s["result"]["sections"]) == {"math"}


# ---------------- admin: değiştirme, silme, zip ----------------
def test_replace_all_removes_old_questions_but_keeps_attempts():
    c, db = client()
    assert upload(c, make_math_only("OLD")).status_code == 200
    old_aid = c.post("/api/sat/attempts", json=nl()).json()["attempt_id"]
    assert len(db.sat_items.docs) == 66

    r = upload(c, make_full("NEW"), replace_all="true")
    assert r.status_code == 200 and r.json()["removed_other_tests"] == 1
    assert {d["test_id"] for d in db.sat_items.docs} == {"NEW"}
    assert [t["test_id"] for t in db.sat_tests.docs] == ["NEW"]
    assert len(db.sat_attempts.docs) == 1                      # aday kaydı durur
    # eski testin yarım kalan denemesi nazikçe reddedilir, yeni deneme yeni testi alır
    assert c.get(f"/api/sat/attempts/{old_aid}/module").status_code == 410
    assert c.post("/api/sat/attempts", json=nl()).status_code == 200
    # aynı test yeniden yüklenince dosyada olmayan eski sorular silinir
    smaller = make_full("NEW")
    smaller["items"] = [i for i in smaller["items"] if not (i["section"] == "math" and i["module"] == "m2" and i["position"] == 22)]
    assert upload(c, smaller).status_code == 200
    assert len([d for d in db.sat_items.docs if d["section"] == "math" and d["module"] == "m2"]) == 21


def test_without_replace_old_tests_are_deactivated():
    c, db = client()
    upload(c, make_math_only("OLD"))
    upload(c, make_full("NEW"))
    act = {t["test_id"]: t["active"] for t in db.sat_tests.docs}
    assert act == {"OLD": False, "NEW": True}
    aid = c.post("/api/sat/attempts", json=nl()).json()["attempt_id"]
    assert c.get(f"/api/sat/attempts/{aid}/module").json()["section"] == "rw"


def test_purge_requires_confirmation():
    c, db = client()
    upload(c, make_full())
    c.post("/api/sat/attempts", json=nl())
    assert c.post("/api/sat/admin/purge", headers=H).status_code == 400
    assert c.post("/api/sat/admin/purge").status_code == 401
    r = c.post("/api/sat/admin/purge?confirm=SIL", headers=H)
    assert r.status_code == 200 and r.json()["deleted_items"] == 27 * 3 + 44
    assert db.sat_items.docs == [] and db.sat_tests.docs == [] and len(db.sat_attempts.docs) == 1
    assert c.post("/api/sat/attempts", json=nl()).status_code == 503


def test_zip_import_with_figure():
    c, db = client()
    bank = make_full()
    bank["items"][12]["figure"] = "f1.png"
    bank["items"][12]["figure_alt"] = "tablo"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("paket/q.json", json.dumps(bank))
        z.writestr("paket/figures/f1.png", b"\x89PNG")
    r = c.post("/api/sat/admin/import", headers=H, files={"questions": ("paket.zip", buf.getvalue())})
    assert r.status_code == 200, r.text
    assert r.json()["imported"] == 27 * 3 + 44
    assert any(d.get("figure_data", "").startswith("data:image/png;base64,") for d in db.sat_items.docs)
    # şekil eksikse hata
    r = c.post("/api/sat/admin/import", headers=H, files={"questions": ("q.json", json.dumps(bank))})
    assert r.status_code == 422


def finish_exam(c, aid):
    """Tüm modülleri boş cevaplarla bitirir (kimlik testleri için)."""
    for _ in range(10):
        m = c.get(f"/api/sat/attempts/{aid}/module").json()
        if m.get("stage") == "done":
            return m
        if m.get("waiting"):
            c.post(f"/api/sat/attempts/{aid}/begin")
        r = c.post(f"/api/sat/attempts/{aid}/submit", json={"answers": {}, "stage": m["stage"]}).json()
        if r.get("stage") == "done":
            return r
    raise AssertionError("sınav bitmedi")


def test_repeat_block_by_identity_not_cookie():
    c, db = client()
    c.post("/api/sat/admin/import", headers=H, files={"questions": ("t.json", json.dumps(make_full()), "application/json")})
    lead = {**LEAD, "email": "Tan.Ali+x@gmail.com", "phone": "0555 111 22 33"}
    aid = c.post("/api/sat/attempts", json=lead).json()["attempt_id"]
    # yarım kalan sınav: aynı bilgilerle devam eder
    again = c.post("/api/sat/attempts", json=lead).json()
    assert again["attempt_id"] == aid and again["resumed"] is True
    # yalnız e-posta aynı, telefon farklı -> devam eden sınav var, yeni başlatılamaz
    r = c.post("/api/sat/attempts", json={**lead, "phone": "5559998877"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "in_progress"
    finish_exam(c, aid)
    # tamamlandıktan sonra: gmail noktası/+etiket ve telefon biçimi değişse de engellenir
    for variant in ({"email": "tanali@GMAIL.com"}, {"phone": "+90 555 111 22 33"},
                    {"email": "baska@x.com", "phone": "905551112233"}):
        r = c.post("/api/sat/attempts", json={**lead, **variant})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "already_taken", variant
    # tamamen farklı kişi başlayabilir
    assert c.post("/api/sat/attempts", json=nl()).status_code == 200
    # admin sıfırlarsa hak geri gelir
    assert c.post(f"/api/sat/admin/attempts/{aid}/reset", headers=H).status_code == 200
    assert c.post("/api/sat/attempts", json=lead).status_code == 200


def test_ip_limit_and_phone_validation():
    c, db = client()
    c.post("/api/sat/admin/import", headers=H, files={"questions": ("t.json", json.dumps(make_full()), "application/json")})
    hdr = {"X-Forwarded-For": "203.0.113.7, 10.0.0.1"}
    codes = [c.post("/api/sat/attempts", json=nl(), headers=hdr).status_code for _ in range(9)]
    assert codes[:8] == [200] * 8 and codes[8] == 429
    assert c.post("/api/sat/attempts", json=nl(), headers={"X-Forwarded-For": "198.51.100.9"}).status_code == 200
    assert c.post("/api/sat/attempts", json=nl(phone="12345678")).status_code == 400
    assert all("ip_h" not in a and "email_n" not in a for a in c.get("/api/sat/admin/attempts", headers=H).json())


def test_abandoned_limit():
    c, db = client()
    c.post("/api/sat/admin/import", headers=H, files={"questions": ("t.json", json.dumps(make_full()), "application/json")})
    lead = nl()
    a1 = c.post("/api/sat/attempts", json=lead).json()["attempt_id"]
    # 12 saatten eski yarım deneme -> yeni hak (en fazla 2 toplam)
    for d in db.sat_attempts.docs:
        d["created_at"] = d["created_at"].replace(year=2020)
    a2 = c.post("/api/sat/attempts", json=lead).json()["attempt_id"]
    assert a2 != a1
    for d in db.sat_attempts.docs:
        d["created_at"] = d["created_at"].replace(year=2020)
    r = c.post("/api/sat/attempts", json=lead)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "limit"


def test_result_email_html_and_status(monkeypatch):
    from sat import mailer
    c, db = client()
    c.post("/api/sat/admin/import", headers=H, files={"questions": ("t.json", json.dumps(make_full()), "application/json")})
    sent = []
    monkeypatch.setenv("EMAIL_PROVIDER", "brevo")
    monkeypatch.setenv("EMAIL_API_KEY", "k")
    monkeypatch.setenv("EMAIL_FROM", "x@y.com")
    monkeypatch.setattr(mailer, "_send_sync", lambda *a: sent.append(a))
    aid = c.post("/api/sat/attempts", json=nl(name="Ayşe <b>Y</b>")).json()["attempt_id"]
    finish_exam(c, aid)
    assert len(sent) == 1 and sent[0][0].endswith("@gmail.com")
    subject, html_body, text_body = sent[0][2:5]
    assert "<b>Y</b>" not in html_body and "SONUCUMU DANIŞMANLA" in html_body and "kvkk" in html_body
    assert db.sat_attempts.docs[0]["email"]["status"] == "sent"
    # hata durumunda kaydedilir, istemci yanıtı bozulmaz
    def boom(*a): raise RuntimeError("x")
    monkeypatch.setattr(mailer, "_send_sync", boom)
    aid2 = c.post("/api/sat/attempts", json=nl()).json()["attempt_id"]
    finish_exam(c, aid2)
    assert [d for d in db.sat_attempts.docs if d["id"] == aid2][0]["email"]["status"] == "failed"
    # sağlayıcı yoksa durum 'disabled'
    monkeypatch.delenv("EMAIL_PROVIDER")
    aid3 = c.post("/api/sat/attempts", json=nl()).json()["attempt_id"]
    finish_exam(c, aid3)
    assert [d for d in db.sat_attempts.docs if d["id"] == aid3][0]["email"]["status"] == "disabled"
