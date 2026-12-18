"""SQLite persistence (aiosqlite). Lesson Packs are stored as JSON documents."""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import aiosqlite

from .schemas import LessonPack, LessonSummary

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
                    status=pack.status,
                    stage=pack.stage,
                    created_at=pack.created_at,
                    sections=len(pack.sections),
                    paragraphs=pack.stats.paragraphs,
                    items=len(pack.items),
                    needs_review=pack.stats.needs_review,
                    is_sample=pack.is_sample,
                )
            )
        return out

    async def delete_lesson(self, lesson_id: str) -> bool:
        async with self._lock:
            async with aiosqlite.connect(self.path) as db:
                cur = await db.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
                await db.commit()
                return cur.rowcount > 0


def new_lesson_id() -> str:
    return uuid.uuid4().hex[:10]


def load_lesson_json(path: Path) -> LessonPack:
    return LessonPack.model_validate(json.loads(path.read_text(encoding="utf-8")))
