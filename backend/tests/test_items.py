import pytest

from app.pipeline.items import InvalidItem, build_item
from app.schemas import ItemOut, Paragraph, Section

SEC = Section(id="S2", index=1, heading_en="B", paragraphs=[Paragraph(id="P3", section_id="S2", index=0, source="x"), Paragraph(id="P4", section_id="S2", index=1, source="y")])
ORDER = ["P1", "P2", "P3", "P4", "P5"]


def good(**overrides) -> ItemOut:
    base = dict(
        concept="limiting reagent", paragraph_ids=["P4"], depends_on="P2",
        stem_en="Which reactant limits the product?", options_en=["A", "B", "C", "D"], answer_index=2, explanation_en="because",
        stem_hi="कौन-सा reactant (अभिकारक) product को सीमित करता है?", options_hi=["क", "ख", "ग", "घ"], explanation_hi="क्योंकि",
        sibling_stem_en="Another question?", sibling_options_en=["E", "F", "G", "H"], sibling_answer_index=0, sibling_explanation_en="since",
    )
    base.update(overrides)
    return ItemOut(**base)


def test_good_item_builds_without_problems():
    item = build_item(good(), SEC, ORDER, 7)
    assert item.id == "I7" and item.section_id == "S2" and item.depends_on == "P2" and item.paragraph_ids == ["P4"]
    assert item.answer_index == 2 and item.sibling_answer_index == 0 and item.hi.options == ["क", "ख", "ग", "घ"]
    assert item.problems == []


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"options_en": ["A", "B", "C"]}, "en: 3 options"),
        ({"options_hi": ["क", "ख", "ग", "घ", "ङ"]}, "hi: 5 options"),
        ({"sibling_options_en": ["E", "E", "G", "H"]}, "sibling: duplicate options"),
        ({"answer_index": 4}, "en: answer_index 4 out of range"),
        ({"sibling_answer_index": -1}, "sibling: answer_index -1 out of range"),
        ({"stem_hi": " "}, "empty stem"),
    ],
)
def test_hard_failures_drop_the_item(overrides, message):
    with pytest.raises(InvalidItem, match=message):
        build_item(good(**overrides), SEC, ORDER, 1)


def test_soft_problems_are_repaired_and_noted():
    item = build_item(good(paragraph_ids=["P9", "P3"], depends_on="P4"), SEC, ORDER, 1)
    assert item.paragraph_ids == ["P3"]
    assert item.depends_on == "P2", "depends_on must be earlier than the first taught paragraph; falls back to the previous one"
    assert any(p.startswith("paragraph_ids: dropped") for p in item.problems)
    assert any(p.startswith("depends_on: P4 is not earlier") for p in item.problems)

    item = build_item(good(paragraph_ids=[], depends_on="P77"), SEC, ORDER, 1)
    assert item.paragraph_ids == ["P3"] and item.depends_on == "P2"


def test_first_paragraph_has_no_dependency():
    sec = Section(id="S1", index=0, heading_en="A", paragraphs=[Paragraph(id="P1", section_id="S1", index=0, source="x")])
    item = build_item(good(paragraph_ids=["P1"], depends_on=""), sec, ORDER, 1)
    assert item.depends_on == "" and item.problems == []
