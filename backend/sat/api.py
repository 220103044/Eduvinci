"""SAT simülasyonu API uçları (/api/sat/...)."""
import base64
import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, EmailStr, Field

from . import engine
from .validate_questions import validate

DEFAULT_MINUTES = 35
GRACE_SECONDS = 15
MAX_FIGURE_BYTES = 700_000


class StartPayload(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(min_length=5, max_length=40)
    consent: bool
    test_id: Optional[str] = None


class SubmitPayload(BaseModel):
    answers: dict = {}


def _now():
    return datetime.now(timezone.utc)


def _public_item(it: dict) -> dict:
    """İstemciye cevap/zorluk bilgisi göndermeyiz."""
    return {
        "id": it["id"], "position": it["position"], "type": it["type"],
        "stem": it["stem"], "choices": it.get("choices"),
        "figure_data": it.get("figure_data"), "figure_alt": it.get("figure_alt"),
    }


def build_router(db, require_admin) -> APIRouter:
    r = APIRouter(prefix="/sat", tags=["sat"])

    async def module_items(test_id: str, module: str) -> List[dict]:
        rows = await db.sat_items.find({"test_id": test_id, "module": module}, {"_id": 0}).to_list(100)
        return sorted(rows, key=lambda x: x["position"])

    async def module_minutes(test_id: str) -> int:
        t = await db.sat_tests.find_one({"test_id": test_id}, {"_id": 0})
        return int((t or {}).get("duration_minutes", DEFAULT_MINUTES))

    def remaining(attempt: dict, minutes: int) -> int:
        started = attempt["module_started_at"]
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        left = minutes * 60 - (_now() - started).total_seconds()
        return max(0, int(left))

    async def load_attempt(aid: str) -> dict:
        a = await db.sat_attempts.find_one({"id": aid}, {"_id": 0})
        if not a:
            raise HTTPException(404, "Oturum bulunamadı")
        return a

    # ---------- Öğrenci uçları ----------
    @r.post("/attempts")
    async def start_attempt(p: StartPayload):
        if not p.consent:
            raise HTTPException(400, "Açık rıza gerekli")
        test_id = p.test_id
        if not test_id:
            t = await db.sat_tests.find_one({"active": True}, {"_id": 0}, sort=[("imported_at", -1)])
            test_id = (t or {}).get("test_id")
        if not test_id or not await module_items(test_id, "m1"):
            raise HTTPException(503, "Şu an aktif bir test yok")
        attempt = {
            "id": uuid.uuid4().hex, "test_id": test_id,
            "lead": {"name": p.name.strip(), "email": str(p.email), "phone": p.phone.strip()},
            "stage": "m1", "module_started_at": _now(), "created_at": _now(),
            "m1": None, "m2": None, "result": None,
        }
        await db.sat_attempts.insert_one(dict(attempt))
        return {"attempt_id": attempt["id"]}

    @r.get("/attempts/{aid}/module")
    async def get_module(aid: str):
        a = await load_attempt(aid)
        if a["stage"] == "done":
            return {"stage": "done", "result": a["result"]}
        minutes = await module_minutes(a["test_id"])
        if a.get("module_started_at") is None:  # Modül 2 süresi, öğrenci başlatınca işler
            a["module_started_at"] = _now()
            await db.sat_attempts.update_one({"id": aid}, {"$set": {"module_started_at": a["module_started_at"]}})
        items = await module_items(a["test_id"], a["stage"])
        return {
            "stage": a["stage"], "minutes": minutes, "remaining_s": remaining(a, minutes),
            "student": a["lead"]["name"], "items": [_public_item(i) for i in items],
        }

    @r.post("/attempts/{aid}/submit")
    async def submit_module(aid: str, p: SubmitPayload):
        a = await load_attempt(aid)
        stage = a["stage"]
        if stage == "done":
            return {"stage": "done", "result": a["result"]}
        items = await module_items(a["test_id"], stage)
        minutes = await module_minutes(a["test_id"])
        started = a.get("module_started_at")
        late = False
        if started is not None:
            if started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            late = (_now() - started).total_seconds() > minutes * 60 + GRACE_SECONDS
        graded = [(it, engine.is_correct(it, p.answers.get(it["id"]))) for it in items]
        record = {"answers": p.answers, "correct": sum(1 for _, ok in graded if ok),
                  "total": len(graded), "late": late, "submitted_at": _now()}

        if stage == "m1":
            theta, _ = engine.estimate_theta(graded)
            record["theta"] = round(theta, 3)
            nxt = engine.route_module2(theta)
            if not await module_items(a["test_id"], nxt):
                alt = "m2_easy" if nxt == "m2_hard" else "m2_hard"
                nxt = alt if await module_items(a["test_id"], alt) else None
            if nxt:
                await db.sat_attempts.update_one({"id": aid}, {"$set": {
                    "m1": record, "stage": nxt, "module_started_at": None}})
                return {"stage": nxt}
            responses = graded
            route = None
        else:
            m1_items = await module_items(a["test_id"], "m1")
            m1_answers = (a.get("m1") or {}).get("answers", {})
            responses = [(it, engine.is_correct(it, m1_answers.get(it["id"]))) for it in m1_items] + graded
            route = "hard" if stage == "m2_hard" else "easy"

        summary = engine.score_summary(responses)
        result = {**summary, "route": route, "domains": engine.domain_breakdown(responses),
                  "correct": sum(1 for _, ok in responses if ok), "total": len(responses)}
        await db.sat_attempts.update_one({"id": aid}, {"$set": {
            "m2": record if stage != "m1" else None, "m1": a["m1"] or record,
            "stage": "done", "result": result, "completed_at": _now()}})
        return {"stage": "done", "result": result}

    # ---------- Admin uçları ----------
    @r.post("/admin/import", dependencies=[Depends(require_admin)])
    async def import_bank(questions: UploadFile = File(...), figures: List[UploadFile] = File(default=[])):
        raw_q = await questions.read()
        figs = {}
        try:
            if (questions.filename or "").lower().endswith(".zip"):
                import io
                import zipfile
                zf = zipfile.ZipFile(io.BytesIO(raw_q))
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
        for it in data["items"]:
            doc = {k: v for k, v in it.items() if k != "figure"}
            doc.update({"test_id": test_id, "is_pretest": bool(it.get("is_pretest"))})
            if it.get("figure"):
                doc["figure_data"] = "data:image/png;base64," + base64.b64encode(figs[it["figure"]]).decode()
            await db.sat_items.update_one({"test_id": test_id, "id": it["id"]}, {"$set": doc}, upsert=True)
        await db.sat_tests.update_one({"test_id": test_id}, {"$set": {
            "test_id": test_id, "author": data.get("author"), "active": True,
            "duration_minutes": int(data.get("duration_minutes", DEFAULT_MINUTES)),
            "imported_at": _now()}}, upsert=True)
        return {"imported": len(data["items"]), "test_id": test_id,
                "warnings": [p for p in problems if p.startswith("UYARI")]}

    @r.get("/admin/attempts", dependencies=[Depends(require_admin)])
    async def list_attempts():
        rows = await db.sat_attempts.find({}, {"_id": 0, "m1.answers": 0, "m2.answers": 0}).sort("created_at", -1).to_list(500)
        return rows

    @r.get("/admin/tests", dependencies=[Depends(require_admin)])
    async def list_tests():
        return await db.sat_tests.find({}, {"_id": 0}).sort("imported_at", -1).to_list(50)

    return r
