"""Persistence for lessons, learner events, teacher reviews, glossary approvals and the day's spend.

Two backends behind one class. SQLite (aiosqlite) is the default: a file under backend/data on a
laptop or any long-lived server. Postgres (psycopg) is used when SAMAJH_DATABASE_URL or DATABASE_URL
is set, which a serverless host such as Vercel needs because its disk does not survive between
requests. Both run the same SQL; the few dialect differences live in _Dialect below.

Lesson Packs are stored as JSON documents. Learner events and teacher reviews are stored row-wise so
the reports can be computed with SQL and exported as CSV. No names, emails or device identifiers
exist anywhere in this schema; `participant` is an anonymous code.
"""
from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import time
import uuid
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Iterable, Sequence

import aiosqlite
from pydantic import ValidationError

from .schemas import LessonPack, LessonSummary, ReviewRequest, SubmitEventsRequest

log = logging.getLogger(__name__)

POSTGRES_PREFIXES = ("postgres://", "postgresql://")


def is_postgres_url(value: object) -> bool:
    return isinstance(value, str) and value.strip().lower().startswith(POSTGRES_PREFIXES)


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


# {serial} and {real} are filled in per dialect (see _Dialect).
_TABLES = [
    """CREATE TABLE IF NOT EXISTS lessons (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    language TEXT NOT NULL,
    status TEXT NOT NULL,
    is_sample INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    doc TEXT NOT NULL,
    lease_until {real},
    lease_owner TEXT NOT NULL DEFAULT ''
)""",
    """CREATE TABLE IF NOT EXISTS events (
    id {serial},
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
)""",
    "CREATE INDEX IF NOT EXISTS idx_events_lesson ON events(lesson_id, participant)",
    """CREATE TABLE IF NOT EXISTS reviews (
    id {serial},
    lesson_id TEXT NOT NULL,
    paragraph_id TEXT NOT NULL,
    rung INTEGER NOT NULL,
    reviewer TEXT NOT NULL DEFAULT '',
    verdict TEXT NOT NULL,
    correction TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
)""",
    """CREATE TABLE IF NOT EXISTS spend (
    day TEXT PRIMARY KEY,
    calls INTEGER NOT NULL DEFAULT 0,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    usd {real} NOT NULL DEFAULT 0,
    inr {real} NOT NULL DEFAULT 0
)""",
    """CREATE TABLE IF NOT EXISTS approvals (
    id {serial},
    lang TEXT NOT NULL,
    en TEXT NOT NULL,
    hi TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(lang, en)
)""",
]

EVENT_COLUMNS = ["event_id", "lesson_id", "participant", "phase", "concept", "item_id", "paragraph_id", "lang", "correct", "ms", "rung_before", "rung_after", "diagnosis", "arm", "unknown", "detail", "ts", "created_at"]
# Columns added after a table's first release; a database from an older version gains them on start.
_ADDED: dict[str, dict[str, str]] = {
    "events": {"unknown": "INTEGER NOT NULL DEFAULT 0", "detail": "TEXT NOT NULL DEFAULT ''"},
    "lessons": {"lease_until": "{real}", "lease_owner": "TEXT NOT NULL DEFAULT ''"},
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class _Dialect:
    """The handful of places where SQLite and Postgres differ."""

    def __init__(self, pg: bool) -> None:
        self.pg = pg
        self.serial = "BIGSERIAL PRIMARY KEY" if pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
        self.real = "DOUBLE PRECISION" if pg else "REAL"

    def ddl(self, text: str) -> str:
        return text.replace("{serial}", self.serial).replace("{real}", self.real)

    def sql(self, text: str) -> str:
        return text.replace("?", "%s") if self.pg else text


class _Conn:
    """One open connection of either kind, with the few calls the store needs."""

    def __init__(self, raw: Any, dialect: _Dialect) -> None:
        self.raw = raw
        self.d = dialect

    async def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        cur = await self.raw.execute(self.d.sql(sql), tuple(params))
        return cur.rowcount

    async def executemany(self, sql: str, rows: Iterable[Sequence[Any]]) -> None:
        if self.d.pg:
            async with self.raw.cursor() as cur:
                await cur.executemany(self.d.sql(sql), [tuple(r) for r in rows])
        else:
            await self.raw.executemany(sql, [tuple(r) for r in rows])

    async def fetchone(self, sql: str, params: Sequence[Any] = ()) -> tuple | None:
        cur = await self.raw.execute(self.d.sql(sql), tuple(params))
        row = await cur.fetchone()
        return tuple(row) if row is not None else None

    async def fetchall(self, sql: str, params: Sequence[Any] = ()) -> list[tuple]:
        cur = await self.raw.execute(self.d.sql(sql), tuple(params))
        return [tuple(r) for r in await cur.fetchall()]

    async def fetchdicts(self, sql: str, params: Sequence[Any] = ()) -> list[dict]:
        cur = await self.raw.execute(self.d.sql(sql), tuple(params))
        names = [getattr(c, "name", None) or c[0] for c in cur.description]
        return [dict(zip(names, r)) for r in await cur.fetchall()]

    async def insert_id(self, sql: str, params: Sequence[Any]) -> int:
        """Runs an INSERT and returns the new row's id."""
        if self.d.pg:
            cur = await self.raw.execute(self.d.sql(sql + " RETURNING id"), tuple(params))
            row = await cur.fetchone()
            return int(row[0]) if row else 0
        cur = await self.raw.execute(sql, tuple(params))
        return int(cur.lastrowid or 0)

    async def commit(self) -> None:
        await self.raw.commit()


class Store:
    def __init__(self, target: Path | str) -> None:
        self.url = target.strip() if is_postgres_url(target) else ""
        self.path: Path | None = None if self.url else Path(target)
        self.kind = "postgres" if self.url else "sqlite"
        self._d = _Dialect(pg=bool(self.url))
        self._lock = asyncio.Lock()

    @asynccontextmanager
    async def _db(self) -> AsyncIterator[_Conn]:
        if self.url:
            import psycopg  # only needed with Postgres; SQLite setups need not install it

            async with await psycopg.AsyncConnection.connect(self.url) as raw:
                yield _Conn(raw, self._d)
        else:
            async with aiosqlite.connect(self.path) as raw:
                yield _Conn(raw, self._d)

    async def _columns(self, db: _Conn, table: str) -> set[str]:
        if self.url:
            rows = await db.fetchall("SELECT column_name FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = ?", (table,))
            return {r[0] for r in rows}
        rows = await db.fetchall(f"PRAGMA table_info({table})")
        return {r[1] for r in rows}

    async def init(self) -> None:
        if self.path is not None and str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        async with self._db() as db:
            for ddl in _TABLES:
                await db.execute(self._d.ddl(ddl))
            for table, columns in _ADDED.items():
                present = await self._columns(db, table)
                for column, ddl in columns.items():
                    if column not in present:
                        await db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {self._d.ddl(ddl)}")
            await db.commit()

    # ------------------------------------------------------------------ spend
    async def add_spend(self, *, calls: int, input_tokens: int, output_tokens: int, usd: float, inr: float) -> None:
        """Adds one run's model usage to today's total (UTC day). Estimates, from list prices."""
        async with self._lock:
            async with self._db() as db:
                await db.execute(
                    "INSERT INTO spend (day, calls, input_tokens, output_tokens, usd, inr) VALUES (?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(day) DO UPDATE SET calls = spend.calls + excluded.calls, input_tokens = spend.input_tokens + excluded.input_tokens, "
                    "output_tokens = spend.output_tokens + excluded.output_tokens, usd = spend.usd + excluded.usd, inr = spend.inr + excluded.inr",
                    (today(), calls, input_tokens, output_tokens, usd, inr),
                )
                await db.commit()

    async def spend_today(self) -> dict:
        async with self._db() as db:
            rows = await db.fetchdicts("SELECT day, calls, input_tokens, output_tokens, usd, inr FROM spend WHERE day = ?", (today(),))
        if not rows:
            return {"day": today(), "calls": 0, "input_tokens": 0, "output_tokens": 0, "usd": 0.0, "inr": 0.0}
        return rows[0]

    # ---------------------------------------------------------------- lessons
    async def save_lesson(self, pack: LessonPack) -> None:
        doc = pack.model_dump_json()
        async with self._lock:
            async with self._db() as db:
                await db.execute(
                    "INSERT INTO lessons (id, title, language, status, is_sample, created_at, doc) VALUES (?,?,?,?,?,?,?) "
                    "ON CONFLICT(id) DO UPDATE SET title = excluded.title, language = excluded.language, status = excluded.status, "
                    "is_sample = excluded.is_sample, created_at = excluded.created_at, doc = excluded.doc",
                    (pack.id, pack.title, pack.language, pack.status, int(pack.is_sample), pack.created_at, doc),
                )
                await db.commit()

    async def get_lesson(self, lesson_id: str) -> LessonPack | None:
        async with self._db() as db:
            row = await db.fetchone("SELECT doc FROM lessons WHERE id = ?", (lesson_id,))
        return parse_lesson(lesson_id, row[0]) if row else None

    async def list_lessons(self) -> list[LessonSummary]:
        async with self._db() as db:
            rows = await db.fetchall("SELECT id, doc FROM lessons ORDER BY is_sample ASC, created_at DESC")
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
        async with self._db() as db:
            row = await db.fetchone("SELECT is_sample FROM lessons WHERE id = ?", (lesson_id,))
        return bool(row[0]) if row else None

    async def delete_lesson(self, lesson_id: str) -> bool:
        async with self._lock:
            async with self._db() as db:
                deleted = await db.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
                await db.execute("DELETE FROM events WHERE lesson_id = ?", (lesson_id,))
                await db.execute("DELETE FROM reviews WHERE lesson_id = ?", (lesson_id,))
                await db.commit()
                return deleted > 0

    # ----------------------------------------------------------------- leases
    async def acquire_lease(self, lesson_id: str, owner: str, seconds: float) -> bool:
        """Claims the right to work on a lesson for `seconds`. True when this owner holds it now.
        A lease that has expired, or that this owner already holds, can be taken; another owner's
        live lease cannot, so two processes never write the same chapter at once."""
        now = time.time()
        async with self._lock:
            async with self._db() as db:
                n = await db.execute(
                    "UPDATE lessons SET lease_until = ?, lease_owner = ? WHERE id = ? AND (lease_until IS NULL OR lease_until < ? OR lease_owner = ?)",
                    (now + seconds, owner, lesson_id, now, owner),
                )
                await db.commit()
        return n > 0

    async def release_lease(self, lesson_id: str, owner: str) -> None:
        async with self._lock:
            async with self._db() as db:
                await db.execute("UPDATE lessons SET lease_until = NULL, lease_owner = '' WHERE id = ? AND lease_owner = ?", (lesson_id, owner))
                await db.commit()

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
            async with self._db() as db:
                before = (await db.fetchone("SELECT COUNT(*) FROM events WHERE lesson_id = ?", (lesson_id,)))[0]
                await db.executemany(f"INSERT INTO events ({', '.join(EVENT_COLUMNS)}) VALUES ({', '.join('?' * len(EVENT_COLUMNS))}) ON CONFLICT DO NOTHING", rows)
                await db.commit()
                after = (await db.fetchone("SELECT COUNT(*) FROM events WHERE lesson_id = ?", (lesson_id,)))[0]
        return int(after - before)

    async def _events(self, lesson_id: str | None) -> list[dict]:
        where, params = ("WHERE lesson_id = ?", (lesson_id,)) if lesson_id else ("", ())
        async with self._db() as db:
            return await db.fetchdicts(f"SELECT {', '.join(EVENT_COLUMNS)} FROM events {where} ORDER BY id", params)

    async def weak_concepts(self, lesson_id: str, participant: str = "", limit: int = 6) -> list[str]:
        """Concepts most recently diagnosed as a concept gap, for the tutor prompt."""
        where = "lesson_id = ? AND diagnosis = 'concept'"
        params: tuple = (lesson_id,)
        if participant:
            where += " AND participant = ?"
            params += (participant[:32],)
        async with self._db() as db:
            rows = await db.fetchall(f"SELECT concept, MAX(id) AS last FROM events WHERE {where} GROUP BY concept ORDER BY last DESC LIMIT ?", params + (limit,))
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
            async with self._db() as db:
                review_id = await db.insert_id(
                    "INSERT INTO reviews (lesson_id, paragraph_id, rung, reviewer, verdict, correction, created_at) VALUES (?,?,?,?,?,?,?)",
                    (lesson_id, req.paragraph_id[:16], req.rung, req.reviewer.strip()[:32], req.verdict, req.correction.strip()[:4000], now_iso()),
                )
                await db.commit()
                return review_id

    async def list_reviews(self, lesson_id: str) -> list[dict]:
        async with self._db() as db:
            return await db.fetchdicts("SELECT id, paragraph_id, rung, reviewer, verdict, correction, created_at FROM reviews WHERE lesson_id = ? ORDER BY id", (lesson_id,))

    async def review_counts(self, lesson_id: str | None = None) -> dict:
        """Latest verdict per (paragraph, rung), counted: the correction-rate figure for the deck."""
        where, params = ("WHERE lesson_id = ?", (lesson_id,)) if lesson_id else ("", ())
        async with self._db() as db:
            rows = await db.fetchall(f"SELECT paragraph_id, rung, verdict, id FROM reviews {where} ORDER BY id", params)
        latest: dict[tuple[str, int], str] = {}
        for pid, rung, verdict, _ in rows:
            latest[(pid, rung)] = verdict
        counts = {"ok": 0, "minor": 0, "wrong": 0}
        for verdict in latest.values():
            counts[verdict] = counts.get(verdict, 0) + 1
        counts["reviewed"] = len(latest)
        return counts

    # -------------------------------------------------------------- approvals
    async def add_approval(self, lang: str, en: str, hi: str, source: str = "", notes: str = "") -> None:
        """A teacher-approved term pair. Kept here as well as in the approved CSV so it survives a
        redeploy on a host whose disk does not."""
        async with self._lock:
            async with self._db() as db:
                await db.execute(
                    "INSERT INTO approvals (lang, en, hi, source, notes, created_at) VALUES (?,?,?,?,?,?) "
                    "ON CONFLICT(lang, en) DO UPDATE SET hi = excluded.hi, source = excluded.source, notes = excluded.notes, created_at = excluded.created_at",
                    (lang[:8], en[:120], hi[:200], source[:200], notes[:200], now_iso()),
                )
                await db.commit()

    async def list_approvals(self, lang: str) -> list[dict]:
        async with self._db() as db:
            return await db.fetchdicts("SELECT en, hi, source, notes FROM approvals WHERE lang = ? ORDER BY id", (lang,))


def new_lesson_id() -> str:
    return uuid.uuid4().hex[:10]


def load_lesson_json(path: Path) -> LessonPack:
    return LessonPack.model_validate(json.loads(path.read_text(encoding="utf-8")))
