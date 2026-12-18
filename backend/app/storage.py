"""SQLite persistence (aiosqlite). Lesson Packs are stored as JSON documents; quiz results are
stored row-wise so the before/after report can be computed with SQL."""
from __future__ import annotations

import asyncio
import csv
import io
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import aiosqlite

from .schemas import LessonPack, LessonSummary, SubmitResultsRequest

_SCHEMA = """
CREATE TABLE IF NOT EXISTS lessons (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    language TEXT NOT NULL,
    status TEXT NOT NULL,
    is_sample INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    doc TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id TEXT NOT NULL,
    lesson_id TEXT NOT NULL,
    participant TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL,
    question_id TEXT NOT NULL,
    concept TEXT NOT NULL,
    correct INTEGER NOT NULL,
    time_ms INTEGER NOT NULL DEFAULT 0,
    confidence INTEGER,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_results_lesson ON quiz_results(lesson_id, mode);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self._lock = asyncio.Lock()

    async def init(self) -> None:
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.path) as db:
            await db.executescript(_SCHEMA)
            await db.commit()

    # ---------------------------------------------------------------- lessons
    async def save_lesson(self, pack: LessonPack) -> None:
        doc = pack.model_dump_json()
        async with self._lock:
            async with aiosqlite.connect(self.path) as db:
                await db.execute(
                    "INSERT OR REPLACE INTO lessons (id, title, language, status, is_sample, created_at, doc) VALUES (?,?,?,?,?,?,?)",
                    (pack.id, pack.title, pack.language, pack.status, int(pack.is_sample), pack.created_at, doc),
                )
                await db.commit()

    async def get_lesson(self, lesson_id: str) -> LessonPack | None:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute("SELECT doc FROM lessons WHERE id = ?", (lesson_id,)) as cur:
                row = await cur.fetchone()
        return LessonPack.model_validate_json(row[0]) if row else None

    async def list_lessons(self) -> list[LessonSummary]:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute("SELECT doc FROM lessons ORDER BY is_sample ASC, created_at DESC") as cur:
                rows = await cur.fetchall()
        out = []
        for (doc,) in rows:
            pack = LessonPack.model_validate_json(doc)
            out.append(
                LessonSummary(
                    id=pack.id,
                    title=pack.title,
                    language=pack.language,
                    language_native=pack.language_native,
                    reading_level=pack.reading_level,
                    status=pack.status,
                    stage=pack.stage,
                    created_at=pack.created_at,
                    sections=len(pack.sections),
                    is_sample=pack.is_sample,
                )
            )
        return out

    async def delete_lesson(self, lesson_id: str) -> bool:
        async with self._lock:
            async with aiosqlite.connect(self.path) as db:
                cur = await db.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
                await db.execute("DELETE FROM quiz_results WHERE lesson_id = ?", (lesson_id,))
                await db.commit()
                return cur.rowcount > 0

    # ---------------------------------------------------------------- results
    async def add_results(self, lesson_id: str, req: SubmitResultsRequest) -> str:
        attempt_id = uuid.uuid4().hex[:12]
        ts = now_iso()
        rows = [
            (attempt_id, lesson_id, req.participant[:32], req.mode, a.question_id, a.concept, int(a.correct), a.time_ms, req.confidence, ts)
            for a in req.answers
        ]
        async with self._lock:
            async with aiosqlite.connect(self.path) as db:
                await db.executemany(
                    "INSERT INTO quiz_results (attempt_id, lesson_id, participant, mode, question_id, concept, correct, time_ms, confidence, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    rows,
                )
                await db.commit()
        return attempt_id

    async def weak_concepts(self, lesson_id: str, limit: int = 6) -> list[str]:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT concept, MAX(created_at) AS last FROM quiz_results WHERE lesson_id = ? AND correct = 0 GROUP BY concept ORDER BY last DESC LIMIT ?",
                (lesson_id, limit),
            ) as cur:
                rows = await cur.fetchall()
        return [r[0] for r in rows if r[0]]

    async def report(self, lesson_id: str | None = None) -> dict:
        where, params = ("WHERE lesson_id = ?", (lesson_id,)) if lesson_id else ("", ())
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                f"""
                SELECT mode,
                       COUNT(DISTINCT attempt_id) AS attempts,
                       COUNT(*) AS questions,
                       SUM(correct) AS correct,
                       AVG(time_ms) AS avg_time_ms,
                       AVG(confidence) AS avg_confidence
                FROM quiz_results {where}
                GROUP BY mode
                """,
                params,
            ) as cur:
                rows = await cur.fetchall()
        modes: dict[str, dict] = {}
        for mode, attempts, questions, correct, avg_time, avg_conf in rows:
            accuracy = (correct / questions * 100) if questions else 0.0
            modes[mode] = {
                "attempts": attempts,
                "questions": questions,
                "correct": correct or 0,
                "accuracy_pct": round(accuracy, 1),
                "avg_time_s": round((avg_time or 0) / 1000, 1),
                "avg_confidence": round(avg_conf, 2) if avg_conf is not None else None,
            }
        before = modes.get("before")
        after = modes.get("after")
        delta = None
        if before and after:
            delta = {
                "accuracy_pp": round(after["accuracy_pct"] - before["accuracy_pct"], 1),
                "time_s": round(after["avg_time_s"] - before["avg_time_s"], 1),
                "confidence": (
                    round(after["avg_confidence"] - before["avg_confidence"], 2)
                    if before["avg_confidence"] is not None and after["avg_confidence"] is not None
                    else None
                ),
            }
        return {"lesson_id": lesson_id, "modes": modes, "delta": delta}

    async def results_csv(self) -> str:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT attempt_id, lesson_id, participant, mode, question_id, concept, correct, time_ms, confidence, created_at FROM quiz_results ORDER BY created_at"
            ) as cur:
                rows = await cur.fetchall()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["attempt_id", "lesson_id", "participant", "mode", "question_id", "concept", "correct", "time_ms", "confidence", "created_at"])
        writer.writerows(rows)
        return buf.getvalue()


def new_lesson_id() -> str:
    return uuid.uuid4().hex[:10]


def load_lesson_json(path: Path) -> LessonPack:
    return LessonPack.model_validate(json.loads(path.read_text(encoding="utf-8")))
