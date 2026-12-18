"""Split clean chapter text into sections small enough for one adaptation call each."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_HEADING_RE = re.compile(r"^(\d+(\.\d+)*\s+)?[A-Z][^.!?]{1,70}$")
_SENT_SPLIT = re.compile(r"(?<=[.!?।])\s+")


@dataclass
class Section:
    heading_en: str
    paragraphs: list[str] = field(default_factory=list)

    @property
    def words(self) -> int:
        return sum(len(p.split()) for p in self.paragraphs)


def is_heading(paragraph: str) -> bool:
    p = paragraph.strip()
    if not p or len(p) > 80 or len(p.split()) > 12:
        return False
    if p.endswith((".", "!", "?", ":", ";", ",")):
        return False
    if p.isupper() and len(p) > 2:
        return True
    return bool(_HEADING_RE.match(p))


def _split_long_paragraph(paragraph: str, target_words: int) -> list[str]:
    if len(paragraph.split()) <= target_words:
        return [paragraph]
    chunks, current = [], []
    for sentence in _SENT_SPLIT.split(paragraph):
        current.append(sentence)
        if sum(len(s.split()) for s in current) >= target_words:
            chunks.append(" ".join(current))
            current = []
    if current:
        chunks.append(" ".join(current))
    return chunks


def segment(text: str, max_words: int = 350, max_sections: int = 12) -> list[Section]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        return []

    sections: list[Section] = []
    current = Section(heading_en="Introduction")
    for p in paragraphs:
        if is_heading(p):
            if current.paragraphs:
                sections.append(current)
            current = Section(heading_en=p)
            continue
        current.paragraphs.extend(_split_long_paragraph(p, max_words))
    if current.paragraphs:
        sections.append(current)
    if sections and sections[0].heading_en == "Introduction" and len(sections) > 1 and sections[0].words < 40:
        # A title line followed by a one-line blurb: fold it into the next section.
        sections[1].paragraphs = sections[0].paragraphs + sections[1].paragraphs
        sections = sections[1:]

    # Split oversized sections into parts.
    split: list[Section] = []
    for sec in sections:
        if sec.words <= max_words:
            split.append(sec)
            continue
        part, part_no = Section(heading_en=sec.heading_en), 1
        for p in sec.paragraphs:
            if part.paragraphs and part.words + len(p.split()) > max_words:
                split.append(part)
                part_no += 1
                part = Section(heading_en=f"{sec.heading_en} (part {part_no})")
            part.paragraphs.append(p)
        if part.paragraphs:
            split.append(part)
    sections = split

    # Merge the smallest adjacent pair until we fit the section budget.
    while len(sections) > max_sections and len(sections) > 1:
        best_i = min(range(len(sections) - 1), key=lambda i: sections[i].words + sections[i + 1].words)
        a, b = sections[best_i], sections[best_i + 1]
        merged = Section(heading_en=a.heading_en, paragraphs=a.paragraphs + b.paragraphs)
        sections[best_i : best_i + 2] = [merged]
    return sections
