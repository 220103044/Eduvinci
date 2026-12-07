"""SAT motoru + API uçtan uca testi (sahte bellek içi veritabanı, ağ yok)."""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI, Header, HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sat import engine  # noqa: E402
from sat.api import build_router  # noqa: E402


def _match(doc, q):
    return all(doc.get(k) == v for k, v in q.items())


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
        return Cur([dict(d) for d in self.docs if _match(d, q or {})])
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
            self.docs.append({**q, **upd["$set"]})


class DB:
    def __init__(self):
        self.sat_items, self.sat_tests, self.sat_attempts = Col(), Col(), Col()


def admin(x_admin_token: str = Header(default="")):
    if x_admin_token != "tok":
        raise HTTPException(401, "Unauthorized")


def make_bank():
    items = []
    for mod in ("m1", "m2_easy", "m2_hard"):
        for pos in range(1, 23):
            t = "mcq" if pos <= 17 else "spr"
            it = {"id": f"{mod}-{pos}", "module": mod, "position": pos, "type": t,
                  "domain": "algebra", "skill": "x",
                  "teacher_difficulty": "easy" if pos <= 8 else "medium" if pos <= 15 else "hard",
                  "is_pretest": pos > 20, "stem": f"Soru {pos}", "answer": "A" if t == "mcq" else "5"}
            if t == "mcq":
                it["choices"] = {"A": "1", "B": "2", "C": "3", "D": "4"}
            items.append(it)
    return {"schema_version": "1.0", "test_id": "T1", "author": "t", "duration_minutes": 35, "items": items}


def client():
    db = DB()
    app = FastAPI()
    from fastapi import APIRouter
    api = APIRouter(prefix="/api")
    api.include_router(build_router(db, admin))
    app.include_router(api)
    return TestClient(app), db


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


def test_hard_module_gives_higher_ceiling():
    mk = lambda d: {"type": "mcq", "teacher_difficulty": d, "domain": "algebra", "answer": "A"}
    easy = [mk("easy")] * 22
    hard = [mk("hard")] * 22
    m1 = [mk("medium")] * 22
    top_easy = engine.score_summary([(i, True) for i in m1 + easy])["score"]
    top_hard = engine.score_summary([(i, True) for i in m1 + hard])["score"]
    assert top_hard > top_easy


def test_full_flow():
    c, db = client()
    bank = make_bank()
    h = {"X-Admin-Token": "tok"}
    assert c.post("/api/sat/admin/import", files={"questions": ("q.json", json.dumps(bank))}).status_code == 401
    r = c.post("/api/sat/admin/import", headers=h, files={"questions": ("q.json", json.dumps(bank))})
    assert r.status_code == 200, r.text
    assert r.json()["imported"] == 66

    lead = {"name": "Ali Veli", "email": "a@b.co", "phone": "5551234567", "consent": True}
    assert c.post("/api/sat/attempts", json={**lead, "consent": False}).status_code == 400
    aid = c.post("/api/sat/attempts", json=lead).json()["attempt_id"]

    m = c.get(f"/api/sat/attempts/{aid}/module").json()
    assert m["stage"] == "m1" and len(m["items"]) == 22
    assert "answer" not in m["items"][0] and "teacher_difficulty" not in m["items"][0]
    assert 0 < m["remaining_s"] <= 35 * 60

    ans = {f"m1-{p}": ("A" if p <= 17 else "5") for p in range(1, 23)}
    s = c.post(f"/api/sat/attempts/{aid}/submit", json={"answers": ans}).json()
    assert s["stage"] == "m2_hard"
    ans2 = {f"m2_hard-{p}": ("A" if p <= 17 else "5") for p in range(1, 23)}
    s = c.post(f"/api/sat/attempts/{aid}/submit", json={"answers": ans2}).json()
    assert s["stage"] == "done" and s["result"]["route"] == "hard"
    hi = s["result"]["score"]
    assert hi >= 700

    # düşük performans -> easy modül
    aid2 = c.post("/api/sat/attempts", json=lead).json()["attempt_id"]
    s = c.post(f"/api/sat/attempts/{aid2}/submit", json={"answers": {}}).json()
    assert s["stage"] == "m2_easy"
    s = c.post(f"/api/sat/attempts/{aid2}/submit", json={"answers": {}}).json()
    assert s["result"]["score"] < hi and s["result"]["route"] == "easy"

    assert c.get("/api/sat/admin/attempts").status_code == 401
    rows = c.get("/api/sat/admin/attempts", headers=h).json()
    assert len(rows) == 2


def test_zip_import():
    import io, zipfile
    c, db = client()
    bank = make_bank()
    bank["items"][0]["figure"] = "f1.png"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("paket/q.json", json.dumps(bank))
        z.writestr("paket/figures/f1.png", b"\x89PNG")
    r = c.post("/api/sat/admin/import", headers={"X-Admin-Token": "tok"},
               files={"questions": ("paket.zip", buf.getvalue())})
    assert r.status_code == 200, r.text
    assert r.json()["imported"] == 66
