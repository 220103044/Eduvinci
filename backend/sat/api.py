"""SAT simülasyonu API uçları (/api/sat/...).

Akış (tam sınav): Okuma-Yazma M1 -> Okuma-Yazma M2 (kolay/zor) -> mola -> Matematik M1 -> Matematik M2.
Her aşama "bölüm:modül" biçiminde adlandırılır (örn. "rw:m1", "math:m2_hard")."""
import base64
import io
import json
import uuid
import zipfile
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, EmailStr, Field, field_validator

from . import engine, identity, mailer
from .validate_questions import SECTION_ORDER, SECTIONS, validate

GRACE_SECONDS = 15
MAX_FIGURE_BYTES = 700_000
RESUME_HOURS = 12  # yarım kalan sınava bu süre içinde devam edilebilir
MAX_ABANDONED = 2  # bırakılıp yeniden başlanabilecek toplam deneme sayısı
MAX_PER_IP_DAY = 8  # aynı ağdan 24 saatte başlatılabilecek sınav (okul/yurt ağları için cömert)
CONSENT_VERSION = "kvkk-2026-12"
SECTION_NAME = {"rw": "Okuma ve Yazma", "math": "Matematik"}


class StartPayload(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(min_length=5, max_length=40)
    consent: bool  # aydınlatma metnini okudum ve anladım (açık rıza değildir)
    marketing_consent: bool = False  # isteğe bağlı: ticari elektronik ileti/arama izni (ayrı onay)
    test_id: Optional[str] = None


class SubmitPayload(BaseModel):
    answers: dict = {}

    @field_validator("answers")
    @classmethod
    def _small(cls, v):
        if len(v) > 80:
            raise ValueError("Çok fazla cevap")
        for k, x in v.items():
            if len(str(k)) > 40 or (x is not None and (not isinstance(x, str) or len(x) > 40)):
                raise ValueError("Geçersiz cevap")
        return v

    stage: Optional[str] = None  # istemcinin teslim ettiği aşama; çift gönderimi engeller


def _now():
    return datetime.now(timezone.utc)


def _aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def _public_item(it: dict) -> dict:
    """İstemciye cevap/zorluk/açıklama bilgisi göndermeyiz."""
    return {
        "id": it["id"], "position": it["position"], "type": it["type"], "section": it.get("section", "math"),
        "passage": it.get("passage"), "stem": it["stem"], "choices": it.get("choices"),
        "figure_data": it.get("figure_data"), "figure_alt": it.get("figure_alt"),
    }


def _split(stage: str):
    if ":" not in stage:  # eski (yalnız Matematik) sürümden kalan oturum
        raise HTTPException(410, "Bu deneme için soru seti güncellendi. Lütfen yeni bir deneme başlat.")
    section, module = stage.split(":", 1)
    return section, module


def build_layout(data: dict) -> dict:
    """Yüklenen dosyadan bölüm düzeni: hangi bölümde hangi modüller var, süre ve yönlendirme ayarı."""
    cfg = data.get("sections") or {}
    legacy_minutes = data.get("duration_minutes")
    layout = {}
    for sec in SECTION_ORDER:
        mods = sorted({it["module"] for it in data["items"] if it.get("section", "math") == sec})
        if not mods:
            continue
        c = cfg.get(sec) or {}
        minutes = c.get("minutes") or (legacy_minutes if sec == "math" and legacy_minutes else SECTIONS[sec]["minutes"])
        layout[sec] = {"modules": mods, "minutes": int(minutes), "route": c.get("route") or {}}
    return layout


def build_router(db, require_admin) -> APIRouter:
    r = APIRouter(prefix="/sat", tags=["sat"])

    async def get_test(test_id: str) -> dict:
        t = await db.sat_tests.find_one({"test_id": test_id}, {"_id": 0})
        if not t or not t.get("layout"):
            raise HTTPException(410, "Bu deneme için soru seti güncellendi. Lütfen yeni bir deneme başlat.")
        return t

    async def module_items(test_id: str, section: str, module: str) -> List[dict]:
        rows = await db.sat_items.find({"test_id": test_id, "section": section, "module": module}, {"_id": 0}).to_list(200)
        return sorted(rows, key=lambda x: x["position"])

    def remaining(attempt: dict, minutes: int) -> int:
        started = _aware(attempt["module_started_at"])
        left = minutes * 60 - (_now() - started).total_seconds()
        return max(0, int(left))

    async def load_attempt(aid: str) -> dict:
        a = await db.sat_attempts.find_one({"id": aid}, {"_id": 0})
        if not a:
            raise HTTPException(404, "Oturum bulunamadı")
        return a

    def first_stage(layout: dict) -> str:
        sec = next(s for s in SECTION_ORDER if s in layout)
        return f"{sec}:m1"

    # ---------- Öğrenci uçları ----------
    @r.post("/attempts")
    async def start_attempt(p: StartPayload, request: Request):
        if not p.consent:
            raise HTTPException(400, {"code": "consent", "message": "Aydınlatma metnini okuduğunu onaylaman gerekiyor."})
        if not identity.phone_ok(p.phone):
            raise HTTPException(400, {"code": "phone", "message": "Lütfen geçerli bir telefon numarası gir."})
        test_id = p.test_id
        if not test_id:
            t = await db.sat_tests.find_one({"active": True}, {"_id": 0}, sort=[("imported_at", -1)])
            test_id = (t or {}).get("test_id")
        t = await db.sat_tests.find_one({"test_id": test_id}, {"_id": 0}) if test_id else None
        if not t or not t.get("layout"):
            raise HTTPException(503, {"code": "no_test", "message": "Şu an aktif bir test yok"})
        stage = first_stage(t["layout"])
        sec, mod = _split(stage)
        if not await module_items(test_id, sec, mod):
            raise HTTPException(503, {"code": "no_test", "message": "Şu an aktif bir test yok"})

        # Tekrar deneme kontrolü: çerezden bağımsız, e-posta + telefon kimliğiyle sunucuda yapılır.
        email_n, phone_n = identity.norm_email(str(p.email)), identity.norm_phone(p.phone)
        ip_h = identity.ip_hash(identity.client_ip(request))
        seen = {}
        for field, val in (("email_n", email_n), ("phone_n", phone_n)):
            for a in await db.sat_attempts.find({field: val}, {"_id": 0, "modules": 0}).to_list(50):
                seen[a["id"]] = a
        prior = [a for a in seen.values() if a.get("test_id") == test_id or a.get("stage") == "done"]
        if any(a.get("stage") == "done" for a in prior):
            raise HTTPException(409, {"code": "already_taken", "message":
                "Bu e-posta veya telefon numarasıyla ücretsiz seviye belirleme sınavı daha önce tamamlanmış. "
                "Sonuç analizin kayıtlı e-posta adresine iletilir. Yeniden hak için bizimle iletişime geçebilirsin."})
        live_cut = _now().timestamp() - RESUME_HOURS * 3600
        live = [a for a in prior if _aware(a["created_at"]).timestamp() >= live_cut]
        for a in live:
            if a.get("email_n") == email_n and a.get("phone_n") == phone_n:
                return {"attempt_id": a["id"], "resumed": True}  # yarım kalan sınava devam
        if live:
            raise HTTPException(409, {"code": "in_progress", "message":
                "Bu e-posta veya telefon numarasıyla devam eden bir sınav var. Aynı bilgilerle giriş yaparak devam et."})
        if len(prior) >= MAX_ABANDONED:
            raise HTTPException(409, {"code": "limit", "message":
                "Bu bilgilerle izin verilen deneme hakkı doldu. Lütfen bizimle iletişime geç."})
        since = _now().timestamp() - 24 * 3600
        recent_ip = [a for a in await db.sat_attempts.find({"ip_h": ip_h}, {"_id": 0, "modules": 0}).to_list(100)
                     if _aware(a["created_at"]).timestamp() >= since]
        if len(recent_ip) >= MAX_PER_IP_DAY:
            raise HTTPException(429, {"code": "ip_limit", "message":
                "Bu ağdan kısa sürede çok fazla sınav başlatıldı. Lütfen daha sonra tekrar dene veya bizimle iletişime geç."})

        attempt = {
            "id": uuid.uuid4().hex, "test_id": test_id,
            "lead": {"name": p.name.strip(), "email": str(p.email).strip(), "phone": p.phone.strip(),
                     "marketing_consent": bool(p.marketing_consent)},
            "email_n": email_n, "phone_n": phone_n, "ip_h": ip_h,
            "consent_at": _now(), "consent_version": CONSENT_VERSION,
            "stage": stage, "module_started_at": _now(), "created_at": _now(),
            "modules": {}, "result": None,
        }
        await db.sat_attempts.insert_one(dict(attempt))
        return {"attempt_id": attempt["id"]}

    @r.get("/attempts/{aid}/module")
    async def get_module(aid: str):
        a = await load_attempt(aid)
        if a["stage"] == "done":
            return {"stage": "done", "result": a["result"]}
        test = await get_test(a["test_id"])
        section, module = _split(a["stage"])
        minutes = test["layout"][section]["minutes"]
        items = await module_items(a["test_id"], section, module)
        if not items:
            raise HTTPException(410, "Bu deneme için soru seti güncellendi. Lütfen yeni bir deneme başlat.")
        base = {"stage": a["stage"], "section": section, "section_name": SECTION_NAME[section],
                "module_no": 1 if module == "m1" else 2, "minutes": minutes, "n_items": len(items)}
        if a.get("module_started_at") is None:  # sıradaki modül: süre öğrenci "başlat" deyince işler
            first_sec = next(s for s in SECTION_ORDER if s in test["layout"])
            return {**base, "waiting": True,
                    "after_break": module == "m1" and section != first_sec,
                    "break_minutes": test.get("break_minutes", 10)}
        return {**base, "waiting": False, "remaining_s": remaining(a, minutes),
                "student": a["lead"]["name"], "items": [_public_item(i) for i in items]}

    @r.post("/attempts/{aid}/begin")
    async def begin_module(aid: str):
        a = await load_attempt(aid)
        if a["stage"] != "done" and a.get("module_started_at") is None:
            await db.sat_attempts.update_one({"id": aid, "module_started_at": None},
                                             {"$set": {"module_started_at": _now()}})
        return {"ok": True}

    def next_stage(layout: dict, section: str, module: str, route: Optional[str]) -> Optional[str]:
        """Bu modülden sonra gelen aşama; sınav bittiyse None."""
        if module == "m1":
            mods = layout[section]["modules"]
            if "m2" in mods:
                return f"{section}:m2"
            cands = [m for m in ("m2_easy", "m2_hard") if m in mods]
            if cands:
                return f"{section}:{route if route in cands else cands[0]}"
        idx = SECTION_ORDER.index(section)
        for s in SECTION_ORDER[idx + 1:]:
            if s in layout:
                return f"{s}:m1"
        return None

    @r.post("/attempts/{aid}/submit")
    async def submit_module(aid: str, p: SubmitPayload, bg: BackgroundTasks):
        a = await load_attempt(aid)
        stage = a["stage"]
        if stage == "done":
            return {"stage": "done", "result": a["result"]}
        if p.stage and p.stage != stage:  # aynı modül ikinci kez gönderildi: sonraki modülü yanlışlıkla notlama
            return {"stage": stage, "section_done": False, "duplicate": True}
        test = await get_test(a["test_id"])
        layout = test["layout"]
        section, module = _split(stage)
        items = await module_items(a["test_id"], section, module)
        minutes = layout[section]["minutes"]
        started = _aware(a.get("module_started_at"))
        late = bool(started is not None and (_now() - started).total_seconds() > minutes * 60 + GRACE_SECONDS)
        graded = [(it, engine.is_correct(it, p.answers.get(it["id"]))) for it in items]
        record = {"answers": p.answers, "correct": sum(1 for _, ok in graded if ok),
                  "total": len(graded), "late": late, "submitted_at": _now()}
        modules = dict(a.get("modules") or {})
        modules[stage.replace(":", "_")] = record

        route = None
        if module == "m1":
            theta, _ = engine.estimate_theta(graded)
            record["theta"] = round(theta, 3)
            hard_min = (layout[section].get("route") or {}).get("hard_min_correct")
            route = engine.route_module2(theta, record["correct"], hard_min)
        nxt = next_stage(layout, section, module, route)

        if nxt:
            await db.sat_attempts.update_one({"id": aid}, {"$set": {
                "modules": modules, "stage": nxt, "module_started_at": None}})
            nsec, _ = _split(nxt)
            return {"stage": nxt, "section_done": nsec != section}

        # Sınav bitti: her bölüm için puan hesapla
        sections_out = {}
        for sec in [s for s in SECTION_ORDER if s in layout]:
            responses = []
            used = []
            for mod in layout[sec]["modules"]:
                rec = modules.get(f"{sec}_{mod}")
                if rec is None:
                    continue
                its = await module_items(a["test_id"], sec, mod)
                responses += [(it, engine.is_correct(it, rec["answers"].get(it["id"]))) for it in its]
                used.append(mod)
            summary = engine.score_summary(responses)
            m2 = next((m for m in used if m != "m1"), None)
            sections_out[sec] = {
                **summary, "name": SECTION_NAME[sec], "domains": engine.domain_breakdown(responses),
                "correct": sum(1 for _, ok in responses if ok), "total": len(responses),
                "route": {"m2_hard": "hard", "m2_easy": "easy"}.get(m2),
            }
        result = {**engine.combine_sections(sections_out), "sections": sections_out,
                  "section_order": [s for s in SECTION_ORDER if s in sections_out]}
        await db.sat_attempts.update_one({"id": aid}, {"$set": {
            "modules": modules, "stage": "done", "result": result, "completed_at": _now()}})
        bg.add_task(mailer.deliver_result, db, aid)  # sonuç e-postası arka planda gönderilir
        return {"stage": "done", "result": result}

    # ---------- Admin uçları ----------
    @r.post("/admin/import", dependencies=[Depends(require_admin)])
    async def import_bank(questions: UploadFile = File(...), figures: List[UploadFile] = File(default=[]),
                          replace_all: bool = Form(False)):
        raw_q = await questions.read()
        figs = {}
        try:
            if (questions.filename or "").lower().endswith(".zip"):
                zf = zipfile.ZipFile(io.BytesIO(raw_q))
                if sum(i.file_size for i in zf.infolist()) > 60_000_000 or len(zf.infolist()) > 400:
                    raise HTTPException(400, "ZIP çok büyük")
                jsons = [n for n in zf.namelist() if n.lower().endswith(".json") and not n.startswith("__MACOSX")]
                if len(jsons) != 1:
                    raise HTTPException(400, "ZIP içinde tam olarak bir .json dosyası olmalı")
                data = json.loads(zf.read(jsons[0]).decode("utf-8"))
                for n in zf.namelist():
                    if n.lower().endswith(".png") and not n.startswith("__MACOSX"):
                        figs[n.rsplit("/", 1)[-1]] = zf.read(n)
            else:
                data = json.loads(raw_q.decode("utf-8"))
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(400, "Soru dosyası geçerli bir JSON/ZIP değil")
        for f in figures:
            figs[f.filename] = await f.read()
        for name, raw in figs.items():
            if len(raw) > MAX_FIGURE_BYTES:
                raise HTTPException(400, f"Şekil çok büyük (en fazla 700 KB): {name}")
        problems = validate(data, set(figs))
        errors = [p for p in problems if p.startswith("HATA")]
        if errors:
            raise HTTPException(422, {"errors": errors})

        test_id = data["test_id"]
        ids = []
        for it in data["items"]:
            doc = {k: v for k, v in it.items() if k != "figure"}
            doc.update({"test_id": test_id, "section": it.get("section", "math"),
                        "is_pretest": bool(it.get("is_pretest"))})
            if it.get("figure"):
                doc["figure_data"] = "data:image/png;base64," + base64.b64encode(figs[it["figure"]]).decode()
            await db.sat_items.update_one({"test_id": test_id, "id": it["id"]}, {"$set": doc}, upsert=True)
            ids.append(it["id"])
        # Aynı test yeniden yüklenirse dosyada olmayan eski sorular silinir (temiz değişim)
        await db.sat_items.delete_many({"test_id": test_id, "id": {"$nin": ids}})
        layout = build_layout(data)
        await db.sat_tests.update_one({"test_id": test_id}, {"$set": {
            "test_id": test_id, "title": data.get("title") or test_id, "author": data.get("author"),
            "active": True, "layout": layout, "break_minutes": int(data.get("break_minutes", 10)),
            "imported_at": _now()}}, upsert=True)
        removed = 0
        if replace_all:
            removed = len(await db.sat_tests.find({"test_id": {"$ne": test_id}}, {"_id": 0, "test_id": 1}).to_list(1000))
            await db.sat_items.delete_many({"test_id": {"$ne": test_id}})
            await db.sat_tests.delete_many({"test_id": {"$ne": test_id}})
        else:
            await db.sat_tests.update_many({"test_id": {"$ne": test_id}}, {"$set": {"active": False}})
        counts = {f"{s}:{m}": sum(1 for it in data["items"] if it.get("section", "math") == s and it["module"] == m)
                  for s in layout for m in layout[s]["modules"]}
        return {"imported": len(data["items"]), "test_id": test_id, "counts": counts,
                "removed_other_tests": removed, "warnings": [p for p in problems if p.startswith("UYARI")]}

    @r.post("/admin/purge", dependencies=[Depends(require_admin)])
    async def purge_questions(confirm: str = ""):
        """Tüm soru setlerini siler. Aday kayıtları (sat_attempts) SİLİNMEZ."""
        if confirm != "SIL":
            raise HTTPException(400, "Onay için confirm=SIL gerekli")
        n_items = len(await db.sat_items.find({}, {"_id": 0, "id": 1}).to_list(100000))
        await db.sat_items.delete_many({})
        await db.sat_tests.delete_many({})
        return {"deleted_items": n_items}

    @r.get("/admin/attempts", dependencies=[Depends(require_admin)])
    async def list_attempts():
        rows = await db.sat_attempts.find({}, {"_id": 0, "modules": 0, "ip_h": 0, "email_n": 0, "phone_n": 0}).sort("created_at", -1).to_list(500)
        return rows

    @r.post("/admin/attempts/{aid}/reset", dependencies=[Depends(require_admin)])
    async def reset_attempt(aid: str):
        """Öğrenciye yeniden hak vermek için denemeyi siler (kimlik kaydı da silinir)."""
        res = await db.sat_attempts.delete_one({"id": aid})
        if not res.deleted_count:
            raise HTTPException(404, "Deneme bulunamadı")
        return {"ok": True}

    @r.post("/admin/attempts/{aid}/resend-email", dependencies=[Depends(require_admin)])
    async def resend_email(aid: str, bg: BackgroundTasks):
        a = await load_attempt(aid)
        if a.get("stage") != "done":
            raise HTTPException(400, "Bu deneme henüz tamamlanmadı")
        if not mailer.enabled():
            raise HTTPException(503, "E-posta sağlayıcısı ayarlı değil (EMAIL_PROVIDER, EMAIL_API_KEY, EMAIL_FROM)")
        bg.add_task(mailer.deliver_result, db, aid)
        return {"ok": True}

    @r.get("/admin/tests", dependencies=[Depends(require_admin)])
    async def list_tests():
        tests = await db.sat_tests.find({}, {"_id": 0}).sort("imported_at", -1).to_list(50)
        for t in tests:
            rows = await db.sat_items.find({"test_id": t["test_id"]}, {"_id": 0, "section": 1, "module": 1}).to_list(2000)
            counts = {}
            for x in rows:
                k = f"{x.get('section', 'math')}:{x['module']}"
                counts[k] = counts.get(k, 0) + 1
            t["counts"] = counts
        return tests

    return r
