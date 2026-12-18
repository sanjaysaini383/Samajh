import asyncio
import json
from pathlib import Path

import pytest

from app.config import GLOSSARY_DIR, get_settings
from app.glossary import Glossary
from app.llm.mock_provider import MockProvider
from app.pipeline.checks import check_paragraph
from app.pipeline.mask import apply_spans, mask
from app.pipeline.runner import run_pipeline
from app.schemas import AdaptOutput, LessonPack
from app.storage import Store, now_iso

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"
SOURCE = "In a displacement reaction, iron displaces copper: Fe(s) + CuSO4(aq) → FeSO4(aq) + Cu(s). A nail of 5 g turns brown in 2 minutes because iron is more reactive."
R1 = "Displacement reaction (विस्थापन अभिक्रिया) में iron, copper को हटा देता है: Fe(s) + CuSO4(aq) → FeSO4(aq) + Cu(s). 5 g की कील 2 मिनट में भूरी हो जाती है, क्योंकि iron अधिक reactive (अभिक्रियाशील) है।"
R2 = "In a displacement reaction, iron pushes copper out: Fe(s) + CuSO4(aq) → FeSO4(aq) + Cu(s). A nail of 5 g turns brown in 2 minutes, because iron is more reactive."


@pytest.fixture(scope="module")
def glossary():
    return Glossary.load(GLOSSARY_DIR / "hi.csv")


def run(glossary, r1=R1, r2=R2, source=SOURCE):
    masked, spans = mask(source)
    return check_paragraph(source, masked, spans, apply_spans(r1, spans), apply_spans(r2, spans), glossary)


def test_good_paragraph_passes(glossary):
    assert run(glossary) == []


def test_term_only_inside_an_equation_is_not_required_in_prose(glossary):
    """'displacement' occurs only inside `velocity = displacement / time`, which is masked and restored
    verbatim, so neither rung has to repeat it (this failed every motion paragraph before the fix)."""
    source = "Velocity is the speed of an object in a given direction: velocity = displacement / time. Two cars can differ."
    masked, spans = mask(source)
    assert "displacement" not in masked
    r1 = "वेग (velocity) किसी वस्तु की एक दिशा में चाल है: [[K1]]. दो cars अलग हो सकती हैं।"
    r2 = "Velocity is speed in one direction: [[K1]]. Two cars can differ."
    assert check_paragraph(source, masked, spans, r1, r2, glossary) == []


def test_reference_pack_passes_every_check(glossary):
    pack = LessonPack.model_validate(json.loads((SAMPLE_DIR / "lesson_pack_chemical_reactions_hi.json").read_text(encoding="utf-8")))
    for p in pack.paragraphs():
        masked, spans = mask(p.source, start_index=int(p.masks[0].token[3:-2]) if p.masks else 1)
        assert check_paragraph(p.source, masked, spans, apply_spans(p.r1, spans), apply_spans(p.r2, spans), glossary) == [], p.id


@pytest.mark.parametrize(
    "r1, r2, expected",
    [
        (R1.replace("Fe(s) + CuSO4(aq) → FeSO4(aq) + Cu(s)", "Fe + CuSO4 → FeSO4 + Cu"), R2, "r1: token [[K1]] appears 0 times"),
        (R1 + " [[K1]]", R2, "r1: token [[K1]] appears 2 times"),
        (R1, R2.replace("5 g", "a few grams"), "r2: token [[K2]] appears 0 times"),
        (R1.replace("2 मिनट", "दो मिनट"), R2, "r1: number 2 from the source is missing"),
        (R1.replace("विस्थापन अभिक्रिया", "हटाने वाली अभिक्रिया"), R2, "r1: glossary term 'displacement reaction' must appear as विस्थापन अभिक्रिया"),
        (R1, R2.replace("displacement reaction", "replacement process"), "r2: technical term 'displacement reaction' must be kept in English"),
        ("Fe(s) + CuSO4(aq) → FeSO4(aq) + Cu(s). 5 g, 2 मिनट, displacement reaction (विस्थापन अभिक्रिया), reactive (अभिक्रियाशील)", R2, "r1: length is"),
        (R1, "Fe(s) + CuSO4(aq) → FeSO4(aq) + Cu(s). 5 g 2 displacement reaction reactive", "r2: length is"),
        ("[placeholder] " + R2, R2, "r1: must be written in Hindi"),
        (R1, R1, "r2: must be English"),
        ("", R2, "r1: empty"),
    ],
)
def test_each_failure_is_named(glossary, r1, r2, expected):
    failures = run(glossary, r1=r1, r2=r2)
    assert any(f.startswith(expected) for f in failures), failures


class DropTokenOnce(MockProvider):
    """Returns a first answer with one protected span missing from P1's rung 1, then behaves."""

    def __init__(self, always: bool = False):
        super().__init__()
        self.calls = 0
        self.always = always

    async def structured(self, **kw):
        out = await super().structured(**kw)
        if kw["schema"] is not AdaptOutput:
            return out
        self.calls += 1
        if self.always or self.calls == 1:
            po = next((p for p in out.paragraphs if p.id == "P1"), None)
            if po and "[[K1]]" in po.r1_hindi:
                po.r1_hindi = po.r1_hindi.replace("[[K1]]", "")
        return out


def _run(tmp_path, provider, glossary):
    store = Store(tmp_path / "t.db")
    asyncio.run(store.init())
    text = "Motion\n\nSpeed is distance per unit time: speed = distance / time. A car covering 100 m in 5 s has an average speed of 20 m/s.\n\nVelocity is speed with a direction. Displacement is the shortest distance between two points."
    asyncio.run(store.save_lesson(LessonPack(id="c1", title="Motion", created_at=now_iso(), source_text=text)))
    return asyncio.run(run_pipeline("c1", store, get_settings(), provider=provider, glossary=glossary))


def test_failed_check_is_retried_once_and_marked_when_fixed(tmp_path, glossary):
    provider = DropTokenOnce()
    pack = _run(tmp_path, provider, glossary)
    p1 = pack.paragraph("P1")
    assert p1.checks.status == "retried" and p1.checks.attempts == 2 and p1.checks.failures == []
    assert "speed = distance / time" in p1.r1
    assert pack.stats.checks_ok_after_retry == 1 and pack.stats.needs_review == 0
    assert provider.calls == 2, "one adapt call plus one retry"


def test_paragraph_failing_twice_is_kept_with_needs_review(tmp_path, glossary):
    pack = _run(tmp_path, DropTokenOnce(always=True), glossary)
    p1 = pack.paragraph("P1")
    assert p1.checks.status == "needs_review" and p1.checks.attempts == 2
    assert p1.checks.failures == ["r1: token [[K1]] appears 0 times, expected exactly once"]
    assert p1.r1 and "[[K" not in p1.r1, "the best attempt is still stored, unmasked, for the reviewer"
    assert pack.status == "ready" and pack.stats.needs_review == 1
