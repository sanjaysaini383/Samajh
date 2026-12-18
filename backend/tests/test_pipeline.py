import asyncio
from pathlib import Path

import pytest

from app.config import get_settings
from app.llm.mock_provider import MockProvider
from app.pipeline.runner import estimate_cost, merge_glossary, run_pipeline
from app.llm.base import UsageCounter
from app.schemas import AdaptedSection, KeyTerm, LessonPack
from app.storage import Store, now_iso

SAMPLE = Path(__file__).resolve().parent.parent / "sample_data" / "chemical_reactions.en.txt"


@pytest.fixture
def settings():
    return get_settings()


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "test.db")
    asyncio.run(s.init())
    return s


def _pack(text: str) -> LessonPack:
    return LessonPack(
        id="t1",
        title="Chemical Reactions and Equations",
        language="hi",
        language_name="Hindi",
        language_native="हिन्दी",
        reading_level="standard",
        created_at=now_iso(),
        source_text=text,
    )


def test_full_pipeline_with_mock(store, settings):
    pack = _pack(SAMPLE.read_text(encoding="utf-8"))
    asyncio.run(store.save_lesson(pack))
    result = asyncio.run(run_pipeline("t1", store, settings, provider=MockProvider()))
    assert result.status == "ready", result.error
    assert result.progress == ["segment", "adapt", "verify", "enrich", "assess"]
    assert result.sections and all(s.status == "ready" for s in result.sections)
    for sec in result.sections:
        assert len(sec.adapted_paragraphs) == len(sec.source_paragraphs)
        assert sec.fidelity is not None
    assert len(result.summary) == 5
    assert len(result.practice_mcqs) == 5
    assert len(result.study_pairs) == 5
    assert result.glossary
    assert result.usage.calls > 0
    # Persisted copy matches
    saved = asyncio.run(store.get_lesson("t1"))
    assert saved.status == "ready"


def test_pipeline_marks_failure(store, settings):
    pack = _pack("")
    asyncio.run(store.save_lesson(pack))
    result = asyncio.run(run_pipeline("t1", store, settings, provider=MockProvider()))
    assert result.status == "failed"
    assert "No readable text" in (result.error or "")


def test_merge_glossary_dedupes():
    a = AdaptedSection(id="S1", index=0, heading_en="A", source_paragraphs=["x"], key_terms=[KeyTerm(term_en="Oxidation", transliteration="ऑक्सीकरण", meaning="m")])
    b = AdaptedSection(id="S2", index=1, heading_en="B", source_paragraphs=["y"], key_terms=[KeyTerm(term_en="oxidation", transliteration="x", meaning="y"), KeyTerm(term_en="Catalyst", transliteration="उत्प्रेरक", meaning="m")])
    merged = merge_glossary([a, b])
    assert [t.term_en for t in merged] == ["Catalyst", "Oxidation"]


def test_estimate_cost():
    usage = UsageCounter()
    usage.add(input_tokens=100_000, output_tokens=10_000)
    usd, inr = estimate_cost("claude-opus-5-5", usage, 84)
    assert usd == 0.6
    assert inr == 50.4
    assert estimate_cost("unknown-model", usage, 84) == (0.0, 0.0)
