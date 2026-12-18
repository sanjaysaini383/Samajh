"""Validation of bilingual items. The model returns ItemOut; this turns it into a stored Item or
rejects it. Hard failures (wrong option count, key out of range, empty stems) drop the item; soft
problems (bad paragraph ids, a depends_on that is not earlier) are repaired and noted."""
from __future__ import annotations

from ..schemas import Item, ItemOut, ItemText, Section

OPTIONS = 4


class InvalidItem(ValueError):
    pass


def _options(name: str, options: list[str]) -> list[str]:
    cleaned = [o.strip() for o in options if o and o.strip()]
    if len(cleaned) != OPTIONS:
        raise InvalidItem(f"{name}: {len(cleaned)} options, expected {OPTIONS}")
    if len({o.lower() for o in cleaned}) != OPTIONS:
        raise InvalidItem(f"{name}: duplicate options")
    return cleaned


def _index(name: str, index: int) -> int:
    if not 0 <= index < OPTIONS:
        raise InvalidItem(f"{name}: answer_index {index} out of range")
    return index


def build_item(out: ItemOut, sec: Section, order: list[str], number: int) -> Item:
    """`order` is every paragraph id of the chapter in reading order. Raises InvalidItem."""
    problems: list[str] = []
    if not out.stem_en.strip() or not out.stem_hi.strip() or not out.sibling_stem_en.strip():
        raise InvalidItem("empty stem")
    en = ItemText(stem=out.stem_en.strip(), options=_options("en", out.options_en), explanation=out.explanation_en.strip())
    hi = ItemText(stem=out.stem_hi.strip(), options=_options("hi", out.options_hi), explanation=out.explanation_hi.strip())
    sibling = ItemText(stem=out.sibling_stem_en.strip(), options=_options("sibling", out.sibling_options_en), explanation=out.sibling_explanation_en.strip())
    answer_index = _index("en", out.answer_index)
    sibling_index = _index("sibling", out.sibling_answer_index)

    section_ids = [p.id for p in sec.paragraphs]
    wanted = [pid.strip() for pid in out.paragraph_ids]
    pids = [pid for pid in wanted if pid in section_ids]
    if len(pids) != len(wanted):
        problems.append(f"paragraph_ids: dropped ids outside the section: {[w for w in wanted if w not in section_ids]}")
    if not pids:
        pids = section_ids[:1]
        problems.append(f"paragraph_ids: none given, using {pids}")
    first = order.index(pids[0]) if pids[0] in order else 0

    depends = out.depends_on.strip()
    if depends and depends not in order:
        problems.append(f"depends_on: unknown paragraph {depends!r}")
        depends = ""
    elif depends and order.index(depends) >= first:
        problems.append(f"depends_on: {depends} is not earlier than {pids[0]}")
        depends = ""
    if not depends and first > 0:
        depends = order[first - 1]

    return Item(
        id=f"I{number}",
        section_id=sec.id,
        concept=out.concept.strip() or f"concept {number}",
        paragraph_ids=pids,
        depends_on=depends,
        answer_index=answer_index,
        en=en,
        hi=hi,
        sibling=sibling,
        sibling_answer_index=sibling_index,
        problems=problems,
    )
