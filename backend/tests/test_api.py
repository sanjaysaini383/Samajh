import time

import shutil
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app
from tests.support import DB_URL, make_store, prepare_sync


@pytest.fixture
def client(tmp_path):
    settings = get_settings()
    assert settings.provider == "mock"
    glossary_dir = tmp_path / "glossary"
    glossary_dir.mkdir()
    shutil.copy(settings.glossary_dir / "hi.csv", glossary_dir / "hi.csv")
    settings = replace(settings, glossary_dir=glossary_dir)  # approvals must never touch the real file
    store = prepare_sync(make_store(tmp_path / "api.db"))
    app = create_app(settings=settings, store=store)
    with TestClient(app) as c:
        yield c


def _wait_ready(client, lesson_id, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        pack = client.get(f"/api/lessons/{lesson_id}").json()
        if pack["status"] in {"ready", "failed"}:
            return pack
        time.sleep(0.1)
    raise AssertionError("lesson did not finish in time")


def test_health_and_config(client):
    assert client.get("/api/health").json()["provider"] == "mock"
    cfg = client.get("/api/config").json()
    hi = next(l for l in cfg["languages"] if l["code"] == "hi")
    assert hi["glossary_terms"] >= 120
    assert cfg["review_model"]


def test_samples_listed(client):
    ids = {s["id"] for s in client.get("/api/samples").json()}
    assert {"chemical_reactions", "motion"} <= ids


def test_sample_pack_seeded(client):
    lessons = client.get("/api/lessons").json()
    sample = next(l for l in lessons if l["is_sample"])
    pack = client.get(f"/api/lessons/{sample['id']}").json()
    assert pack["provider"] == "reference"
    assert all(p["r1"] and p["r2"] for s in pack["sections"] for p in s["paragraphs"])


def test_create_lesson_from_sample_and_ask(client):
    r = client.post("/api/lessons", json={"sample_id": "motion", "language": "hi"})
    assert r.status_code == 202, r.text
    lesson_id = r.json()["id"]
    pack = _wait_ready(client, lesson_id)
    assert pack["status"] == "ready", pack.get("error")
    first = pack["sections"][0]["paragraphs"][0]
    assert first["r1"] and first["r2"] and first["id"] == "P1"
    summary = next(l for l in client.get("/api/lessons").json() if l["id"] == lesson_id)
    assert summary["paragraphs"] == sum(len(s["paragraphs"]) for s in pack["sections"])

    with client.stream("POST", f"/api/lessons/{lesson_id}/ask", json={"question": "What is velocity?", "paragraph_id": "P2", "rung": 2}) as resp:
        assert resp.status_code == 200
        body = "".join(resp.iter_text())
    assert '"delta"' in body and '"done": true' in body

    assert client.delete(f"/api/lessons/{lesson_id}").status_code == 200
    sample = next(l for l in client.get("/api/lessons").json() if l["is_sample"])
    assert client.delete(f"/api/lessons/{sample['id']}").status_code == 400


def _event(i, **kw):
    base = {"id": f"e{i}", "phase": "check", "concept": "state symbols", "item_id": "I5", "paragraph_id": "P6", "lang": "en", "correct": False, "ms": 8000, "rung_before": 1, "rung_after": 1, "diagnosis": "", "ts": "2026-12-28T10:00:00Z"}
    base.update(kw)
    return base


def test_events_report_and_csv(client):
    lesson = next(l for l in client.get("/api/lessons").json() if l["is_sample"])["id"]
    batch = [
        _event(1),  # English wrong
        _event(2, lang="hi", correct=True, diagnosis="language"),  # Hindi twin right: language gap
        _event(3, item_id="I5s", correct=True, rung_after=2),  # sibling right, rung climbs
        _event(4, concept="precipitation", item_id="I7", paragraph_id="P10"),
        _event(5, concept="precipitation", item_id="I7", paragraph_id="P10", lang="hi", diagnosis="concept"),
        _event(7, concept="oxidation", item_id="I8", paragraph_id="P11", lang="hi", unknown=True, diagnosis="unknown"),  # "I don't know" in Hindi too
        _event(8, phase="blocker", concept="state symbols", item_id="I5", detail="evolution", rung_before=None, rung_after=None),  # a tapped word
    ]
    r = client.post(f"/api/lessons/{lesson}/events", json={"participant": "P07", "events": batch})
    assert r.status_code == 201 and r.json() == {"stored": 7, "received": 7}
    # A retried batch (lost response) is not double-counted.
    r = client.post(f"/api/lessons/{lesson}/events", json={"participant": "P07", "events": batch[:2] + [_event(6, phase="placement", correct=True, paragraph_id="", rung_before=None, rung_after=None)]})
    assert r.json() == {"stored": 1, "received": 3}

    report = client.get(f"/api/lessons/{lesson}/report").json()
    assert report["participants"] == 1 and report["events"] == 8
    assert report["diagnoses"] == {"language": 1, "concept": 1, "unknown": 1}
    assert report["unknown_answers"] == 1
    assert report["blockers"] == [{"word": "evolution", "count": 1}]
    assert report["by_lang"]["en"]["asked"] == 4, "a tapped word is not an answer"
    assert report["by_lang"]["hi"]["asked"] == 3 and report["by_lang"]["hi"]["correct"] == 1
    assert report["rungs"] == {"1": 2, "2": 1, "3": 0}
    assert report["concepts"]["state symbols"]["language"] == 1 and report["concepts"]["precipitation"]["concept"] == 1 and report["concepts"]["oxidation"]["unknown"] == 1
    assert client.get("/api/report").json()["events"] == 8

    # Pilot arms: reading-time events count as time on the section, not as answers.
    pilot = [
        _event(10, phase="pilot_reading", item_id="", concept="", paragraph_id="P1", lang="hi", correct=True, ms=90000, arm="samajh", rung_before=None, rung_after=None),
        _event(11, phase="pilot", item_id="T1", concept="teacher", arm="samajh", correct=True, ms=5000, rung_before=None, rung_after=None),
        _event(12, phase="pilot", item_id="T2", concept="teacher", arm="samajh", correct=False, ms=7000, rung_before=None, rung_after=None),
        _event(13, phase="pilot_reading", item_id="", concept="", paragraph_id="P6", lang="en", correct=True, ms=120000, arm="english", rung_before=None, rung_after=None),
        _event(14, phase="pilot", item_id="T3", concept="teacher", arm="english", correct=False, ms=9000, rung_before=None, rung_after=None),
    ]
    client.post(f"/api/lessons/{lesson}/events", json={"participant": "P08", "events": pilot})
    arms = client.get(f"/api/lessons/{lesson}/report").json()["arms"]
    assert arms["samajh"] == {"participants": 1, "asked": 2, "correct": 1, "accuracy_pct": 50.0, "avg_s": 6.0, "reading_n": 1, "reading_avg_s": 90.0}
    assert arms["english"]["asked"] == 1 and arms["english"]["reading_avg_s"] == 120.0
    assert client.get(f"/api/lessons/{lesson}/report").json()["by_lang"]["en"]["asked"] == 7, "reading events are not answers"

    csv_text = client.get(f"/api/report.csv?lesson={lesson}").text
    assert csv_text.startswith("event_id,lesson_id,participant") and csv_text.count("\n") == 14 and ",unknown,detail," in csv_text.split("\n")[0]
    assert "P07" in csv_text and "name" not in csv_text.split("\n")[0]

    assert client.post(f"/api/lessons/{lesson}/events", json={"participant": "P07", "events": []}).status_code == 400
    assert client.post("/api/lessons/nope/events", json={"participant": "P07", "events": batch[:1]}).status_code == 404


def test_reviews_and_glossary(client):
    lesson = next(l for l in client.get("/api/lessons").json() if l["is_sample"])["id"]
    r = client.post(f"/api/lessons/{lesson}/reviews", json={"paragraph_id": "P3", "rung": 1, "reviewer": "T1", "verdict": "minor", "correction": "wording"})
    assert r.status_code == 201 and r.json()["counts"] == {"ok": 0, "minor": 1, "wrong": 0, "reviewed": 1}
    client.post(f"/api/lessons/{lesson}/reviews", json={"paragraph_id": "P3", "rung": 1, "reviewer": "T1", "verdict": "ok"})
    client.post(f"/api/lessons/{lesson}/reviews", json={"paragraph_id": "P4", "rung": 2, "reviewer": "T1", "verdict": "wrong", "correction": "lost negation"})
    listed = client.get(f"/api/lessons/{lesson}/reviews").json()
    assert len(listed["reviews"]) == 3
    assert listed["counts"] == {"ok": 1, "minor": 0, "wrong": 1, "reviewed": 2}, "the latest verdict per paragraph and rung counts"
    assert client.get(f"/api/lessons/{lesson}/report").json()["reviews"]["reviewed"] == 2
    assert client.post(f"/api/lessons/{lesson}/reviews", json={"paragraph_id": "P99", "rung": 1, "verdict": "ok"}).status_code == 400
    assert client.post(f"/api/lessons/{lesson}/reviews", json={"paragraph_id": "P3", "rung": 3, "verdict": "ok"}).status_code == 400
    assert client.post(f"/api/lessons/{lesson}/reviews", json={"paragraph_id": "P3", "rung": 1, "verdict": "great"}).status_code == 422

    g = client.get("/api/glossary?lang=hi").json()
    assert g["language"] == "hi" and len(g["terms"]) >= 120
    assert any(t["en"] == "limiting reagent" and t["status"] == "curated" for t in g["terms"])
    assert client.get("/api/glossary?lang=kn").status_code == 404


def test_teacher_correction_replaces_the_rung(client):
    lesson = next(l for l in client.get("/api/lessons").json() if l["is_sample"])["id"]
    before = client.get(f"/api/lessons/{lesson}").json()
    p4 = next(p for s in before["sections"] for p in s["paragraphs"] if p["id"] == "P4")
    assert p4["masks"], "P4 carries an equation"
    # A verdict without apply records the mark and leaves the text alone.
    r = client.post(f"/api/lessons/{lesson}/reviews", json={"paragraph_id": "P4", "rung": 1, "reviewer": "T1", "verdict": "minor", "correction": "wording only"})
    assert r.status_code == 201 and r.json()["applied"] is False
    after = client.get(f"/api/lessons/{lesson}").json()
    p4b = next(p for s in after["sections"] for p in s["paragraphs"] if p["id"] == "P4")
    assert p4b["r1"] == p4["r1"] and p4b["teacher"]["1"]["verdict"] == "minor" and p4b["teacher"]["1"]["corrected"] is False
    assert after["stats"]["teacher_reviewed"] == 1 and after["stats"]["teacher_corrected"] == 0
    # Applying a correction that drops the equation replaces the text and reports the failed check.
    fixed = "शिक्षक द्वारा सुधारा गया पाठ: chemical formulae (रासायनिक सूत्र) से समीकरण छोटा हो जाता है।"
    r = client.post(f"/api/lessons/{lesson}/reviews", json={"paragraph_id": "P4", "rung": 1, "reviewer": "T1", "verdict": "wrong", "correction": fixed, "apply": True})
    body = r.json()
    assert r.status_code == 201 and body["applied"] is True
    assert any("token" in f for f in body["paragraph"]["teacher"]["1"]["check_failures"]), body["paragraph"]["teacher"]["1"]
    after = client.get(f"/api/lessons/{lesson}").json()
    p4c = next(p for s in after["sections"] for p in s["paragraphs"] if p["id"] == "P4")
    assert p4c["r1"] == fixed and p4c["teacher"]["1"]["corrected"] is True
    assert after["stats"]["teacher_corrected"] == 1
    # "ok" with apply changes nothing.
    r = client.post(f"/api/lessons/{lesson}/reviews", json={"paragraph_id": "P3", "rung": 2, "verdict": "ok", "correction": "ignored", "apply": True})
    assert r.json()["applied"] is False


def test_teacher_approves_a_proposed_term(client, tmp_path):
    lesson = next(l for l in client.get("/api/lessons").json() if l["is_sample"])["id"]
    pack = client.get(f"/api/lessons/{lesson}").json()
    unofficial = [t for t in pack["glossary"] if not t["official"]]
    assert unofficial and unofficial[0]["en"] == "subscript"
    r = client.post("/api/glossary/approve", json={"lang": "hi", "en": "Subscript", "hi": unofficial[0]["hi"], "reviewer": "T1", "lesson_id": lesson})
    assert r.status_code == 201, r.text
    assert r.json()["term"] == {"en": "subscript", "hi": unofficial[0]["hi"], "status": "approved"} and r.json()["updated_terms"] >= 2
    pack = client.get(f"/api/lessons/{lesson}").json()
    assert all(t["official"] for t in pack["glossary"]) and pack["stats"]["unofficial_terms"] == 0
    g = client.get("/api/glossary?lang=hi").json()
    assert any(t["en"] == "subscript" and t["status"] == "approved" for t in g["terms"])
    approved_file = tmp_path / "glossary" / "hi.approved.csv"
    assert approved_file.exists() and "subscript" in approved_file.read_text(encoding="utf-8")
    # Idempotent for the same pair; refused for a curated term with a different Hindi form.
    assert client.post("/api/glossary/approve", json={"en": "subscript", "hi": unofficial[0]["hi"]}).status_code == 201
    assert client.post("/api/glossary/approve", json={"en": "limiting reagent", "hi": "गलत रूप"}).status_code == 409
    assert client.post("/api/glossary/approve", json={"en": "new term", "hi": "latin"}).status_code == 409


def test_validation_errors(client):
    assert client.post("/api/lessons", json={"text": "too short", "language": "hi"}).status_code == 400
    assert client.post("/api/lessons", json={"sample_id": "motion", "language": "xx"}).status_code == 400
    assert client.post("/api/lessons", json={"sample_id": "nope"}).status_code == 404
    assert client.get("/api/lessons/does-not-exist").status_code == 404
    assert client.post("/api/lessons/does-not-exist/ask", json={"question": "x"}).status_code == 404


def test_upload_txt(client):
    text = ("Heading\n\n" + "This is a sentence about motion and speed. " * 30).encode("utf-8")
    r = client.post("/api/lessons/upload", files={"file": ("chapter.txt", text, "text/plain")}, data={"language": "hi"})
    assert r.status_code == 202, r.text
    pack = _wait_ready(client, r.json()["id"])
    assert pack["status"] == "ready"
    assert pack["sections"][0]["paragraphs"][0]["terms"][0]["en"] in {"motion", "speed"}



def _settings(tmp_path, **overrides):
    base = get_settings()
    glossary_dir = tmp_path / "glossary"
    glossary_dir.mkdir(exist_ok=True)
    shutil.copy(base.glossary_dir / "hi.csv", glossary_dir / "hi.csv")
    if DB_URL:
        prepare_sync(make_store(tmp_path))  # start from empty tables on the shared database
    return replace(base, provider="mock", db_path=tmp_path / "t.db", database_url=DB_URL, skip_review=False, glossary_dir=glossary_dir, **overrides)


def test_generation_needs_the_token_when_one_is_set(tmp_path):
    with TestClient(create_app(settings=_settings(tmp_path, api_token="s3cret"))) as c:
        assert c.get("/api/config").json()["token_required"] is True
        assert c.get("/api/lessons").status_code == 200, "reading never needs the token"
        body = {"sample_id": "chemical_reactions", "language": "hi"}
        assert c.post("/api/lessons", json=body).status_code == 401
        assert c.post("/api/lessons", json=body, headers={"X-Samajh-Token": "wrong"}).status_code == 401
        assert c.post("/api/lessons", json=body, headers={"X-Samajh-Token": "s3cret"}).status_code == 202
        ask = {"question": "why?", "history": []}
        assert c.post("/api/lessons/sample-chem-hi/ask", json=ask).status_code == 401
        assert c.post("/api/lessons/sample-chem-hi/ask", json=ask, headers={"X-Samajh-Token": "s3cret"}).status_code == 200


@pytest.mark.skipif(bool(DB_URL), reason="writes the SQLite file directly")
def test_daily_budget_stops_generation_but_not_reading(tmp_path):
    import sqlite3

    from app.storage import today

    app = create_app(settings=_settings(tmp_path, daily_budget_inr=50.0))
    with TestClient(app) as c:
        body = {"sample_id": "chemical_reactions", "language": "hi"}
        assert c.post("/api/lessons", json=body).status_code == 202, "under the cap"
        with sqlite3.connect(tmp_path / "t.db") as db:  # a day of spend, written outside the app's loop
            db.execute("INSERT INTO spend (day, calls, input_tokens, output_tokens, usd, inr) VALUES (?, 3, 100, 50, 0.7, 60.0)", (today(),))
        assert c.get("/api/config").json()["spent_today"]["inr"] == 60.0
        r = c.post("/api/lessons", json=body)
        assert r.status_code == 429 and "Daily budget" in r.json()["detail"]
        assert c.post("/api/lessons/sample-chem-hi/ask", json={"question": "why?", "history": []}).status_code == 429
        assert c.get("/api/lessons/sample-chem-hi").status_code == 200
        assert c.post("/api/lessons/sample-chem-hi/events", json={"participant": "P1", "events": [_event(1)]}).status_code == 201, "learning data still flows"


def test_client_mode_writes_the_chapter_through_step_calls(tmp_path):
    """A serverless host cannot keep working after it has answered, so the lesson page asks for the
    work piece by piece. step_seconds=0 makes every call do exactly one unit."""
    with TestClient(create_app(settings=_settings(tmp_path, generation="client", step_seconds=0, max_concurrency=2))) as c:
        cfg = c.get("/api/config").json()
        assert cfg["generation"] == "client" and cfg["storage"] in {"sqlite", "postgres"}
        r = c.post("/api/lessons", json={"sample_id": "motion", "language": "hi"})
        assert r.status_code == 202 and r.json()["status"] == "queued"
        lesson_id = r.json()["id"]
        time.sleep(0.3)
        assert c.get(f"/api/lessons/{lesson_id}").json()["status"] == "queued", "nothing happens until a page asks"
        seen = []
        for _ in range(200):
            s = c.post(f"/api/lessons/{lesson_id}/step").json()
            assert s["busy"] is False and s["id"] == lesson_id
            seen.append(s["stage"])
            if s["status"] in {"ready", "failed"}:
                break
        assert s["status"] == "ready", s
        assert len(seen) > 5 and seen[0] == "adapt" and "review" in seen and "items" in seen, seen
        pack = c.get(f"/api/lessons/{lesson_id}").json()
        assert pack["progress"] == ["segment", "adapt", "review", "items", "answerability"]
        assert all(p["r1"] and p["r2"] for sec in pack["sections"] for p in sec["paragraphs"])
        assert pack["items"] and pack["usage"]["calls"] == 4 * len(pack["sections"])
        assert c.get("/api/config").json()["spent_today"]["calls"] == pack["usage"]["calls"], "every step's calls are counted once"
        again = c.post(f"/api/lessons/{lesson_id}/step").json()
        assert again["status"] == "ready" and again["progress"] == pack["progress"], "a finished lesson is left alone"
        assert c.post("/api/lessons/nope/step").status_code == 404
        # A retry queues it again; the next steps write it again from the top.
        assert c.post(f"/api/lessons/{lesson_id}/retry").status_code == 202
        assert c.get(f"/api/lessons/{lesson_id}").json()["status"] == "queued"
        for _ in range(200):
            if c.post(f"/api/lessons/{lesson_id}/step").json()["status"] == "ready":
                break
        rebuilt = c.get(f"/api/lessons/{lesson_id}").json()
        assert rebuilt["status"] == "ready" and len(rebuilt["items"]) == len(pack["items"])


def test_step_needs_the_token_when_one_is_set(tmp_path):
    with TestClient(create_app(settings=_settings(tmp_path, generation="client", step_seconds=0, api_token="s3cret"))) as c:
        r = c.post("/api/lessons", json={"sample_id": "motion", "language": "hi"}, headers={"X-Samajh-Token": "s3cret"})
        lesson_id = r.json()["id"]
        assert c.post(f"/api/lessons/{lesson_id}/step").status_code == 401, "a step spends money too"
        assert c.post(f"/api/lessons/{lesson_id}/step", headers={"X-Samajh-Token": "s3cret"}).status_code == 200


def test_approval_survives_without_the_approved_file(tmp_path):
    """On a host whose disk is not kept (a redeploy on Vercel), the approved CSV is gone on the next
    start; the approval is read back from the database."""
    settings = _settings(tmp_path)
    store = make_store(tmp_path / "t.db")
    with TestClient(create_app(settings=settings, store=store)) as c:
        lesson = next(l for l in c.get("/api/lessons").json() if l["is_sample"])["id"]
        hi = next(t for t in c.get(f"/api/lessons/{lesson}").json()["glossary"] if not t["official"])["hi"]
        assert c.post("/api/glossary/approve", json={"lang": "hi", "en": "subscript", "hi": hi, "reviewer": "T1"}).status_code == 201
    approved_file = tmp_path / "glossary" / "hi.approved.csv"
    assert approved_file.exists()
    approved_file.unlink()
    with TestClient(create_app(settings=settings, store=store)) as c:
        g = c.get("/api/glossary?lang=hi").json()
        assert any(t["en"] == "subscript" and t["hi"] == hi and t["status"] == "approved" for t in g["terms"])


def test_pipeline_usage_is_added_to_the_day(tmp_path):
    with TestClient(create_app(settings=_settings(tmp_path))) as c:
        r = c.post("/api/lessons", json={"sample_id": "chemical_reactions", "language": "hi"})
        assert r.status_code == 202
        lesson_id = r.json()["id"]
        for _ in range(400):
            pack = c.get(f"/api/lessons/{lesson_id}").json()
            if pack["status"] in ("ready", "failed"):
                break
            time.sleep(0.05)
        assert pack["status"] == "ready"
        spent = c.get("/api/config").json()["spent_today"]
        assert spent["calls"] == pack["usage"]["calls"] > 0, "the mock is free but its calls are counted"
        assert spent["inr"] == 0.0


@pytest.mark.skipif(bool(DB_URL), reason="writes the SQLite file directly")
def test_lesson_saved_by_an_older_version_is_hidden_not_fatal(tmp_path, caplog):
    import sqlite3

    settings = _settings(tmp_path)
    with TestClient(create_app(settings=settings)):
        pass  # first start: creates the schema and seeds the sample pack
    old_doc = '{"id": "%s", "title": "Old", "glossary": [{"term_en": "atom"}]}'  # the Round 1 shape
    with sqlite3.connect(tmp_path / "t.db") as db:
        db.execute(
            "INSERT INTO lessons (id, title, language, status, is_sample, created_at, doc) VALUES (?,?,?,?,?,?,?)",
            ("old-lesson", "Old", "hi", "ready", 0, "2026-12-11T00:00:00+00:00", old_doc % "old-lesson"),
        )
        db.execute("UPDATE lessons SET doc = ? WHERE id = 'sample-chem-hi'", (old_doc % "sample-chem-hi",))
    with TestClient(create_app(settings=settings)) as c:  # second start on the same database
        ids = [l["id"] for l in c.get("/api/lessons").json()]
        assert "sample-chem-hi" in ids, "the sample is re-seeded from its file"
        assert "old-lesson" not in ids, "an unreadable lesson is hidden from the list"
        assert c.get("/api/lessons/sample-chem-hi").status_code == 200
        assert c.get("/api/lessons/old-lesson").status_code == 404
        assert c.delete("/api/lessons/old-lesson").status_code in (200, 204), "and can still be deleted"
        assert "old-lesson" in caplog.text and "older version" in caplog.text
