"""SQLite persistence (aiosqlite).

Lesson Packs are stored as JSON documents. Learner events and teacher reviews are stored row-wise so
the reports can be computed with SQL and exported as CSV. No names, emails or device identifiers
exist anywhere in this schema; `participant` is an anonymous code.
"""
from __future__ import annotations

import asyncio
import logging
import csv
import io
import json
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import aiosqlite
from pydantic import ValidationError

from .schemas import LessonPack, LessonSummary, ReviewRequest, SubmitEventsRequest

log = logging.getLogger(__name__)


def parse_lesson(lesson_id: str, doc: str) -> LessonPack | None:
    """Parse a stored lesson. A row written by an older version of the app that no longer
    matches the schema is skipped with a warning instead of taking the whole server down."""
    try:
        return LessonPack.model_validate_json(doc)
    except ValidationError as exc:
        log.warning(
            "lesson %s in the database was written by an older version and does not match the current schema "
            "(%d field errors); it is hidden. DELETE /api/lessons/%s removes it.",
            lesson_id, exc.error_count(), lesson_id,
        )
        return None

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
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL,
    lesson_id TEXT NOT NULL,
    participant TEXT NOT NULL DEFAULT '',
    phase TEXT NOT NULL,
    concept TEXT NOT NULL DEFAULT '',
    item_id TEXT NOT NULL DEFAULT '',
    paragraph_id TEXT NOT NULL DEFAULT '',
    lang TEXT NOT NULL,
    correct INTEGER NOT NULL,
    ms INTEGER NOT NULL DEFAULT 0,
    rung_before INTEGER,
    rung_after INTEGER,
    diagnosis TEXT NOT NULL DEFAULT '',
    arm TEXT NOT NULL DEFAULT '',
    unknown INTEGER NOT NULL DEFAULT 0,
    detail TEXT NOT NULL DEFAULT '',
    ts TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(lesson_id, event_id)
);
CREATE INDEX IF NOT EXISTS idx_events_lesson ON events(lesson_id, participant);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id TEXT NOT NULL,
    paragraph_id TEXT NOT NULL,
    rung INTEGER NOT NULL,
    reviewer TEXT NOT NULL DEFAULT '',
    verdict TEXT NOT NULL,
    correction TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS spend (
    day TEXT PRIMARY KEY,
    calls INTEGER NOT NULL DEFAULT 0,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    usd REAL NOT NULL DEFAULT 0,
    inr REAL NOT NULL DEFAULT 0
);
"""

EVENT_COLUMNS = ["event_id", "lesson_id", "participant", "phase", "concept", "item_id", "paragraph_id", "lang", "correct", "ms", "rung_before", "rung_after", "diagnosis", "arm", "unknown", "detail", "ts", "created_at"]
_EVENT_ADDED = {"unknown": "INTEGER NOT NULL DEFAULT 0", "detail": "TEXT NOT NULL DEFAULT ''"}  # columns added after the first release


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class Store:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self._lock = asyncio.Lock()

    async def init(self) -> None:
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.path) as db:
            await db.executescript(_SCHEMA)
            async with db.execute("PRAGMA table_info(events)") as cur:
                present = {row[1] for row in await cur.fetchall()}
            for column, ddl in _EVENT_ADDED.items():
                if column not in present:
                    await db.execute(f"ALTER TABLE events ADD COLUMN {column} {ddl}")
            await db.commit()

    # ------------------------------------------------------------------ spend
    async def add_spend(self, *, calls: int, input_tokens: int, output_tokens: int, usd: float, inr: float) -> None:
        """Adds one run's model usage to today's total (UTC day). Estimates, from list prices."""
        async with self._lock:
            async with aiosqlite.connect(self.path) as db:
                await db.execute(
                    "INSERT INTO spend (day, calls, input_tokens, output_tokens, usd, inr) VALUES (?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(day) DO UPDATE SET calls = calls + excluded.calls, input_tokens = input_tokens + excluded.input_tokens, "
                    "output_tokens = output_tokens + excluded.output_tokens, usd = usd + excluded.usd, inr = inr + excluded.inr",
                    (today(), calls, input_tokens, output_tokens, usd, inr),
                )
                await db.commit()

    async def spend_today(self) -> dict:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM spend WHERE day = ?", (today(),)) as cur:
                row = await cur.fetchone()
        if row is None:
            return {"day": today(), "calls": 0, "input_tokens": 0, "output_tokens": 0, "usd": 0.0, "inr": 0.0}
        return dict(row)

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
        return parse_lesson(lesson_id, row[0]) if row else None

    async def list_lessons(self) -> list[LessonSummary]:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute("SELECT id, doc FROM lessons ORDER BY is_sample ASC, created_at DESC") as cur:
                rows = await cur.fetchall()
        out = []
        for lesson_id, doc in rows:
            pack = parse_lesson(lesson_id, doc)
            if pack is None:
                continue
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

    async def is_sample(self, lesson_id: str) -> bool | None:
        """The stored sample flag, readable even for a row the current schema cannot parse; None if absent."""
        async with aiosqlite.connect(self.path) as db:
            async with db.execute("SELECT is_sample FROM lessons WHERE id = ?", (lesson_id,)) as cur:
                row = await cur.fetchone()
        return bool(row[0]) if row else None

    async def delete_lesson(self, lesson_id: str) -> bool:
        async with self._lock:
            async with aiosqlite.connect(self.path) as db:
                cur = await db.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
                await db.execute("DELETE FROM events WHERE lesson_id = ?", (lesson_id,))
                await db.execute("DELETE FROM reviews WHERE lesson_id = ?", (lesson_id,))
                await db.commit()
                return cur.rowcount > 0

    # ----------------------------------------------------------------- events
    async def add_events(self, lesson_id: str, req: SubmitEventsRequest) -> int:
        """Stores the batch; an event id seen before for this lesson is ignored, so a retry after a
        lost response never double-counts. Returns the number of new rows."""
        ts = now_iso()
        participant = req.participant.strip()[:32]
        rows = [
            (e.id[:64], lesson_id, participant, e.phase[:16], e.concept[:80], e.item_id[:16], e.paragraph_id[:16], e.lang[:4], int(e.correct), max(0, e.ms), e.rung_before, e.rung_after, e.diagnosis[:16], e.arm[:16], int(e.unknown), e.detail[:80], e.ts[:40], ts)
            for e in req.events
            if e.id.strip()
        ]
        if not rows:
            return 0
        async with self._lock:
            async with aiosqlite.connect(self.path) as db:
                before = (await (await db.execute("SELECT COUNT(*) FROM events WHERE lesson_id = ?", (lesson_id,))).fetchone())[0]
                await db.executemany(f"INSERT OR IGNORE INTO events ({', '.join(EVENT_COLUMNS)}) VALUES ({', '.join('?' * len(EVENT_COLUMNS))})", rows)
                await db.commit()
                after = (await (await db.execute("SELECT COUNT(*) FROM events WHERE lesson_id = ?", (lesson_id,))).fetchone())[0]
        return after - before

    async def _events(self, lesson_id: str | None) -> list[dict]:
        where, params = ("WHERE lesson_id = ?", (lesson_id,)) if lesson_id else ("", ())
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(f"SELECT {', '.join(EVENT_COLUMNS)} FROM events {where} ORDER BY id", params) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def weak_concepts(self, lesson_id: str, participant: str = "", limit: int = 6) -> list[str]:
        """Concepts most recently diagnosed as a concept gap, for the tutor prompt."""
        where = "lesson_id = ? AND diagnosis = 'concept'"
        params: tuple = (lesson_id,)
        if participant:
            where += " AND participant = ?"
            params += (participant[:32],)
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(f"SELECT concept, MAX(id) AS last FROM events WHERE {where} GROUP BY concept ORDER BY last DESC LIMIT ?", params + (limit,)) as cur:
                rows = await cur.fetchall()
        return [r[0] for r in rows if r[0]]

    async def report(self, lesson_id: str | None = None) -> dict:
        """Counts a teacher or the pilot analysis needs. No names anywhere."""
        events = await self._events(lesson_id)
        participants = sorted({e["participant"] for e in events})
        by_lang: dict[str, dict] = {}
        diagnoses = {"language": 0, "concept": 0, "unknown": 0}
        unknown_answers = 0
        blockers: dict[str, int] = defaultdict(int)
        concepts: dict[str, dict] = defaultdict(lambda: {"en_asked": 0, "en_correct": 0, "hi_asked": 0, "hi_correct": 0, "language": 0, "concept": 0, "unknown": 0})
        arms: dict[str, dict] = defaultdict(lambda: {"participants": set(), "asked": 0, "correct": 0, "ms": 0, "reading_n": 0, "reading_ms": 0})
        latest_rung: dict[tuple[str, str], int] = {}
        for e in events:
            lang = e["lang"] or "en"
            if e["phase"] == "blocker":  # a tapped English word, not an answer
                if e["detail"]:
                    blockers[e["detail"].strip().lower()] += 1
                continue
            if e["phase"] == "pilot_reading":  # time on the section, not an answer
                if e["arm"]:
                    a = arms[e["arm"]]
                    a["participants"].add(e["participant"])
                    a["reading_n"] += 1
                    a["reading_ms"] += e["ms"]
                continue
            slot = by_lang.setdefault(lang, {"asked": 0, "correct": 0, "ms": 0})
            slot["asked"] += 1
            slot["correct"] += e["correct"]
            slot["ms"] += e["ms"]
            unknown_answers += int(e.get("unknown") or 0)
            if e["diagnosis"] in diagnoses:
                diagnoses[e["diagnosis"]] += 1
            if e["concept"]:
                c = concepts[e["concept"]]
                c[f"{lang}_asked"] = c.get(f"{lang}_asked", 0) + 1
                c[f"{lang}_correct"] = c.get(f"{lang}_correct", 0) + e["correct"]
                if e["diagnosis"] in diagnoses:
                    c[e["diagnosis"]] += 1
            if e["arm"]:
                a = arms[e["arm"]]
                a["participants"].add(e["participant"])
                a["asked"] += 1
                a["correct"] += e["correct"]
                a["ms"] += e["ms"]
            if e["paragraph_id"] and e["rung_after"] is not None:
                latest_rung[(e["participant"], e["paragraph_id"])] = int(e["rung_after"])
        rungs = {"1": 0, "2": 0, "3": 0}
        for r in latest_rung.values():
            rungs[str(min(max(r, 1), 3))] += 1
        for slot in by_lang.values():
            slot["accuracy_pct"] = round(slot["correct"] / slot["asked"] * 100, 1) if slot["asked"] else 0.0
            slot["avg_s"] = round(slot["ms"] / slot["asked"] / 1000, 1) if slot["asked"] else 0.0
            slot.pop("ms")
        arm_out = {}
        for name, a in arms.items():
            arm_out[name] = {
                "participants": len(a["participants"]),
                "asked": a["asked"],
                "correct": a["correct"],
                "accuracy_pct": round(a["correct"] / a["asked"] * 100, 1) if a["asked"] else 0.0,
                "avg_s": round(a["ms"] / a["asked"] / 1000, 1) if a["asked"] else 0.0,
                "reading_n": a["reading_n"],
                "reading_avg_s": round(a["reading_ms"] / a["reading_n"] / 1000, 1) if a["reading_n"] else 0.0,
            }
        reviews = await self.review_counts(lesson_id)
        return {
            "lesson_id": lesson_id,
            "participants": len(participants),
            "events": len(events),
            "by_lang": by_lang,
            "diagnoses": diagnoses,
            "unknown_answers": unknown_answers,
            "blockers": [{"word": w, "count": c} for w, c in sorted(blockers.items(), key=lambda kv: (-kv[1], kv[0]))[:20]],
            "rungs": rungs,
            "concepts": dict(sorted(concepts.items())),
            "arms": arm_out,
            "reviews": reviews,
        }

    async def events_csv(self, lesson_id: str | None = None) -> str:
        events = await self._events(lesson_id)
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=EVENT_COLUMNS)
        writer.writeheader()
        writer.writerows(events)
        return buf.getvalue()

    # ---------------------------------------------------------------- reviews
    async def add_review(self, lesson_id: str, req: ReviewRequest) -> int:
        async with self._lock:
            async with aiosqlite.connect(self.path) as db:
                cur = await db.execute(
                    "INSERT INTO reviews (lesson_id, paragraph_id, rung, reviewer, verdict, correction, created_at) VALUES (?,?,?,?,?,?,?)",
                    (lesson_id, req.paragraph_id[:16], req.rung, req.reviewer.strip()[:32], req.verdict, req.correction.strip()[:4000], now_iso()),
                )
                await db.commit()
                return cur.lastrowid or 0

    async def list_reviews(self, lesson_id: str) -> list[dict]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT id, paragraph_id, rung, reviewer, verdict, correction, created_at FROM reviews WHERE lesson_id = ? ORDER BY id", (lesson_id,)) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def review_counts(self, lesson_id: str | None = None) -> dict:
        """Latest verdict per (paragraph, rung), counted: the correction-rate figure for the deck."""
        where, params = ("WHERE lesson_id = ?", (lesson_id,)) if lesson_id else ("", ())
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(f"SELECT paragraph_id, rung, verdict, id FROM reviews {where} ORDER BY id", params) as cur:
                rows = await cur.fetchall()
        latest: dict[tuple[str, int], str] = {}
        for pid, rung, verdict, _ in rows:
            latest[(pid, rung)] = verdict
        counts = {"ok": 0, "minor": 0, "wrong": 0}
        for verdict in latest.values():
            counts[verdict] = counts.get(verdict, 0) + 1
        counts["reviewed"] = len(latest)
        return counts


def new_lesson_id() -> str:
    return uuid.uuid4().hex[:10]


def load_lesson_json(path: Path) -> LessonPack:
    return LessonPack.model_validate(json.loads(path.read_text(encoding="utf-8")))
