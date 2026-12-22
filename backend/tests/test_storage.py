"""The store on its own: schema upgrades, both backends' SQL, leases and approvals."""
import sqlite3

import pytest

from app.schemas import LearnerEvent, LessonPack, ReviewRequest, SubmitEventsRequest
from app.storage import Store, now_iso
from tests.support import DB_URL, make_store, prepare


def _pack(lesson_id: str, title: str = "T") -> LessonPack:
    return LessonPack(id=lesson_id, title=title, language="hi", created_at=now_iso(), source_text="x" * 300)


@pytest.mark.asyncio
async def test_lessons_spend_reviews_and_approvals_round_trip(tmp_path):
    store = await prepare(make_store(tmp_path / "s.db"))
    assert store.kind == ("postgres" if DB_URL else "sqlite")
    await store.save_lesson(_pack("a", "First"))
    await store.save_lesson(_pack("b", "Second"))
    renamed = _pack("a", "First, renamed")
    await store.save_lesson(renamed)  # a second save of the same id updates the row
    assert (await store.get_lesson("a")).title == "First, renamed"
    assert {s.id for s in await store.list_lessons()} == {"a", "b"}
    assert await store.is_sample("a") is False and await store.is_sample("zz") is None
    assert await store.delete_lesson("b") is True and await store.delete_lesson("b") is False
    assert await store.get_lesson("b") is None

    await store.add_spend(calls=2, input_tokens=100, output_tokens=10, usd=0.5, inr=42.5)
    await store.add_spend(calls=1, input_tokens=50, output_tokens=5, usd=0.25, inr=21.25)
    spent = await store.spend_today()
    assert (spent["calls"], spent["input_tokens"], spent["output_tokens"], spent["usd"], spent["inr"]) == (3, 150, 15, 0.75, 63.75)

    first = await store.add_review("a", ReviewRequest(paragraph_id="P1", rung=1, reviewer="T1", verdict="minor", correction="wording"))
    second = await store.add_review("a", ReviewRequest(paragraph_id="P1", rung=1, reviewer="T1", verdict="ok"))
    assert second > first > 0, "review ids come from the database"
    assert [r["verdict"] for r in await store.list_reviews("a")] == ["minor", "ok"]
    assert await store.review_counts("a") == {"ok": 1, "minor": 0, "wrong": 0, "reviewed": 1}

    await store.add_approval("hi", "subscript", "अधोलेख", source="approved by T1")
    await store.add_approval("hi", "subscript", "पादांक", source="approved by T2")  # the later approval wins
    await store.add_approval("hi", "catalyst", "उत्प्रेरक")
    rows = await store.list_approvals("hi")
    assert [(r["en"], r["hi"]) for r in rows] == [("subscript", "पादांक"), ("catalyst", "उत्प्रेरक")]
    assert await store.list_approvals("kn") == []


@pytest.mark.asyncio
async def test_events_dedupe_and_report(tmp_path):
    store = await prepare(make_store(tmp_path / "e.db"))
    await store.save_lesson(_pack("a"))
    batch = SubmitEventsRequest(participant="P01", events=[
        LearnerEvent(id="e1", concept="speed", item_id="I1", paragraph_id="P1", lang="en", correct=False, ms=3000, rung_before=1, rung_after=1),
        LearnerEvent(id="e2", concept="speed", item_id="I1", paragraph_id="P1", lang="hi", correct=True, ms=2000, rung_before=1, rung_after=1, diagnosis="language"),
        LearnerEvent(id="e3", phase="blocker", concept="speed", item_id="I1", lang="en", correct=False, detail="Velocity"),
    ])
    assert await store.add_events("a", batch) == 3
    assert await store.add_events("a", batch) == 0, "the same event ids again are not stored twice"
    report = await store.report("a")
    assert report["events"] == 3 and report["participants"] == 1
    assert report["by_lang"]["en"]["asked"] == 1 and report["by_lang"]["hi"]["correct"] == 1
    assert report["diagnoses"]["language"] == 1 and report["blockers"] == [{"word": "velocity", "count": 1}]
    assert await store.weak_concepts("a") == []
    await store.add_events("a", SubmitEventsRequest(participant="P01", events=[
        LearnerEvent(id="e4", concept="acceleration", item_id="I2", paragraph_id="P2", lang="hi", correct=False, diagnosis="concept"),
    ]))
    assert await store.weak_concepts("a", "P01") == ["acceleration"]
    csv_text = await store.events_csv("a")
    assert csv_text.count("\n") == 5 and csv_text.startswith("event_id,lesson_id,participant")
    await store.delete_lesson("a")
    assert (await store.report("a"))["events"] == 0


@pytest.mark.asyncio
async def test_lease_is_exclusive_renewable_and_expires(tmp_path):
    store = await prepare(make_store(tmp_path / "l.db"))
    await store.save_lesson(_pack("a"))
    assert await store.acquire_lease("a", "one", 60) is True
    assert await store.acquire_lease("a", "two", 60) is False, "held by another owner"
    assert await store.acquire_lease("a", "one", 60) is True, "the holder can renew"
    await store.save_lesson(_pack("a", "saved while leased"))
    assert await store.acquire_lease("a", "two", 60) is False, "saving the pack does not drop the lease"
    await store.release_lease("a", "two")
    assert await store.acquire_lease("a", "two", 60) is False, "only the holder can release"
    await store.release_lease("a", "one")
    assert await store.acquire_lease("a", "two", -1) is True, "free again; this lease is born expired"
    assert await store.acquire_lease("a", "one", 60) is True, "an expired lease can be taken"
    assert await store.acquire_lease("missing", "one", 60) is False


@pytest.mark.skipif(bool(DB_URL), reason="builds an old SQLite file directly")
@pytest.mark.asyncio
async def test_old_sqlite_database_gains_the_new_columns(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:  # the first release's shape: no lease columns, no unknown/detail on events
        db.execute("CREATE TABLE lessons (id TEXT PRIMARY KEY, title TEXT NOT NULL, language TEXT NOT NULL, status TEXT NOT NULL, is_sample INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, doc TEXT NOT NULL)")
        db.execute(
            "CREATE TABLE events (id INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT NOT NULL, lesson_id TEXT NOT NULL, participant TEXT NOT NULL DEFAULT '', phase TEXT NOT NULL, "
            "concept TEXT NOT NULL DEFAULT '', item_id TEXT NOT NULL DEFAULT '', paragraph_id TEXT NOT NULL DEFAULT '', lang TEXT NOT NULL, correct INTEGER NOT NULL, ms INTEGER NOT NULL DEFAULT 0, "
            "rung_before INTEGER, rung_after INTEGER, diagnosis TEXT NOT NULL DEFAULT '', arm TEXT NOT NULL DEFAULT '', ts TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, UNIQUE(lesson_id, event_id))"
        )
        db.execute("INSERT INTO lessons VALUES ('old', 'Old', 'hi', 'ready', 0, '2026-01-01T00:00:00+00:00', ?)", (_pack("old", "Old").model_dump_json(),))
    store = Store(path)
    await store.init()
    assert (await store.get_lesson("old")).title == "Old"
    assert await store.acquire_lease("old", "me", 10) is True
    await store.add_events("old", SubmitEventsRequest(participant="P1", events=[LearnerEvent(id="e1", lang="hi", correct=False, unknown=True, detail="x")]))
    assert (await store.report("old"))["unknown_answers"] == 1
