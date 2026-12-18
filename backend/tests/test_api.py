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
