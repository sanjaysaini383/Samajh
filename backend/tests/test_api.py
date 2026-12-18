import time

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app
from app.storage import Store


@pytest.fixture
def client(tmp_path):
    settings = get_settings()
    assert settings.provider == "mock"
    store = Store(tmp_path / "api.db")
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
    assert any(l["code"] == "hi" for l in cfg["languages"])
    assert any(r["code"] == "exam" for r in cfg["reading_levels"])


def test_samples_listed(client):
    samples = client.get("/api/samples").json()
    ids = {s["id"] for s in samples}
    assert {"chemical_reactions", "motion"} <= ids


def test_sample_pack_seeded(client):
    lessons = client.get("/api/lessons").json()
    assert any(l["is_sample"] for l in lessons), "pre-generated sample pack should be seeded"


def test_create_lesson_from_sample_and_full_flow(client):
    r = client.post("/api/lessons", json={"sample_id": "motion", "language": "hi", "reading_level": "basic"})
    assert r.status_code == 202, r.text
    lesson_id = r.json()["id"]
    pack = _wait_ready(client, lesson_id)
    assert pack["status"] == "ready", pack.get("error")
    assert pack["language_native"] == "हिन्दी"
    assert pack["sections"][0]["adapted_paragraphs"]

    # Tutor streams SSE
    with client.stream("POST", f"/api/lessons/{lesson_id}/ask", json={"question": "What is velocity?", "history": []}) as resp:
        assert resp.status_code == 200
        body = "".join(resp.iter_text())
    assert '"delta"' in body and '"done": true' in body

    # Before/after measurement
    before = [{"question_id": p["before"]["id"], "concept": p["concept"], "correct": i % 2 == 0, "time_ms": 9000} for i, p in enumerate(pack["study_pairs"])]
    after = [{"question_id": p["after"]["id"], "concept": p["concept"], "correct": True, "time_ms": 6000} for p in pack["study_pairs"]]
    assert client.post(f"/api/lessons/{lesson_id}/results", json={"mode": "before", "answers": before, "confidence": 2, "participant": "P01"}).status_code == 201
    r = client.post(f"/api/lessons/{lesson_id}/results", json={"mode": "after", "answers": after, "confidence": 4, "participant": "P01"})
    report = r.json()["report"]
    assert report["modes"]["before"]["accuracy_pct"] == 60.0
    assert report["modes"]["after"]["accuracy_pct"] == 100.0
    assert report["delta"]["accuracy_pp"] == 40.0
    assert report["delta"]["confidence"] == 2.0

    csv_text = client.get("/api/report.csv").text
    assert csv_text.count("\n") >= 11  # header + 10 rows

    # Deleting works, sample lessons protected
    assert client.delete(f"/api/lessons/{lesson_id}").status_code == 200
    sample = next(l for l in client.get("/api/lessons").json() if l["is_sample"])
    assert client.delete(f"/api/lessons/{sample['id']}").status_code == 400


def test_validation_errors(client):
    assert client.post("/api/lessons", json={"text": "too short", "language": "hi"}).status_code == 400
    assert client.post("/api/lessons", json={"sample_id": "motion", "language": "xx"}).status_code == 400
    assert client.post("/api/lessons", json={"sample_id": "nope"}).status_code == 404
    assert client.get("/api/lessons/does-not-exist").status_code == 404


def test_upload_txt(client):
    text = ("Heading\n\n" + "This is a sentence about motion and speed. " * 30).encode("utf-8")
    r = client.post("/api/lessons/upload", files={"file": ("chapter.txt", text, "text/plain")}, data={"language": "kn", "reading_level": "exam"})
    assert r.status_code == 202, r.text
    pack = _wait_ready(client, r.json()["id"])
    assert pack["status"] == "ready"
    assert pack["language"] == "kn"
