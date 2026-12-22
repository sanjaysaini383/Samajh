"""Curated Hindi terminology: loader, matcher and prompt helper.

The file lives at backend/glossary/hi.csv (see the README beside it). Matching is by whole word,
case-insensitive, tolerant of a plural suffix (reactants, formulae), longest term first, so "double displacement reaction"
is not also counted as "displacement reaction".
"""
from __future__ import annotations

import csv
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

from .config import GLOSSARY_DIR

STATUSES = {"curated", "verified", "unofficial", "approved"}
COLUMNS = ["en", "hi", "source", "status", "notes"]
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Term:
    en: str
    hi: str
    source: str = ""
    status: str = "curated"
    notes: str = ""

    @property
    def official(self) -> bool:
        return self.status in {"curated", "verified", "approved"}


@dataclass
class TermHit:
    term: Term
    start: int
    end: int
    matched: str


def normalise(en: str) -> str:
    return re.sub(r"\s+", " ", en.strip().lower().replace("‐", "-").replace("–", "-"))


def _pattern(en: str) -> re.Pattern[str]:
    words = [re.escape(w) for w in normalise(en).split(" ")]
    body = r"[\s-]+".join(words)
    return re.compile(rf"(?<![A-Za-z]){body}(?:e?s|e)?(?![A-Za-z])", re.IGNORECASE)


@dataclass
class Glossary:
    terms: list[Term] = field(default_factory=list)
    language: str = "hi"
    path: Path | None = None  # the curated file; teacher approvals go to <stem>.approved.csv beside it

    def __post_init__(self) -> None:
        self._by_en: dict[str, Term] = {}
        self._patterns: list[tuple[Term, re.Pattern[str]]] = []
        for term in self.terms:
            self._index(term)

    def _index(self, term: Term) -> None:
        key = normalise(term.en)
        self._by_en[key] = term
        self._patterns.append((term, _pattern(term.en)))
        self._patterns.sort(key=lambda tp: -len(normalise(tp[0].en)))

    def __len__(self) -> int:
        return len(self.terms)

    def get(self, en: str) -> Term | None:
        key = normalise(en)
        if key in self._by_en:
            return self._by_en[key]
        if key.endswith("es") and key[:-2] in self._by_en:
            return self._by_en[key[:-2]]
        if key.endswith(("s", "e")) and key[:-1] in self._by_en:
            return self._by_en[key[:-1]]
        return None

    def find(self, text: str) -> list[TermHit]:
        """Terms present in `text`, each occurrence owned by the longest matching term, in text order."""
        taken: list[tuple[int, int]] = []
        hits: list[TermHit] = []
        for term, pattern in self._patterns:
            for m in pattern.finditer(text):
                s, e = m.span()
                if all(e <= ts or s >= te for ts, te in taken):
                    taken.append((s, e))
                    hits.append(TermHit(term=term, start=s, end=e, matched=m.group(0)))
        hits.sort(key=lambda h: h.start)
        return hits

    def terms_in(self, text: str) -> list[Term]:
        """Distinct terms present in `text`, in order of first appearance."""
        seen: dict[str, Term] = {}
        for hit in self.find(text):
            seen.setdefault(normalise(hit.term.en), hit.term)
        return list(seen.values())

    def add(self, term: Term) -> Term:
        """Add a term for this run only (used for model-proposed `unofficial` terms)."""
        existing = self.get(term.en)
        if existing:
            return existing
        self.terms.append(term)
        self._index(term)
        return term

    @staticmethod
    def prompt_lines(terms: list[Term]) -> str:
        return "\n".join(f"- {t.en} = {t.hi}" for t in terms)

    @property
    def approved_path(self) -> Path | None:
        return self.path.with_name(f"{self.path.stem}.approved.csv") if self.path else None

    def approve(self, en: str, hi: str, source: str = "", notes: str = "") -> Term:
        """A teacher accepts a pair the model proposed. The row is appended to the approved file (a
        staging area for the curated file) and the pair counts as official from now on in this
        process. A term already curated with a different Hindi form is refused: edit the file."""
        en_n = normalise(en)
        hi = hi.strip()
        if not en_n or not hi:
            raise ValueError("Both the English term and its Hindi form are needed")
        if self.language == "hi" and not _DEVANAGARI.search(hi):
            raise ValueError(f"The Hindi form for {en_n!r} must be in Devanagari")
        existing = self._by_en.get(en_n)
        if existing and existing.official:
            if existing.hi == hi:
                return existing
            raise ValueError(f"{en_n!r} is already in the glossary as {existing.hi!r} ({existing.status}); edit the file to change it")
        term = Term(en=en_n, hi=hi, source=source, status="approved", notes=notes)
        if self.approved_path:
            try:
                new_file = not self.approved_path.exists()
                with open(self.approved_path, "a", encoding="utf-8", newline="") as fh:
                    writer = csv.DictWriter(fh, fieldnames=COLUMNS)
                    if new_file:
                        writer.writeheader()
                    writer.writerow({"en": term.en, "hi": term.hi, "source": term.source, "status": term.status, "notes": term.notes})
            except OSError as exc:  # a read-only disk (a serverless host): the store keeps the approval instead
                log.warning("could not append to %s (%s); the approval is kept in the database only", self.approved_path, exc)
        self._replace(term)
        return term

    def _replace(self, term: Term) -> None:
        self.terms = [t for t in self.terms if normalise(t.en) != normalise(term.en)] + [term]
        self.__post_init__()

    def restore(self, rows: list[dict]) -> int:
        """Approved pairs kept in the database, which outlive a redeploy where the approved file does
        not. A pair that conflicts with an official term is skipped: the curated file wins."""
        n = 0
        for row in rows:
            en_n = normalise(row.get("en") or "")
            hi = (row.get("hi") or "").strip()
            if not en_n or not hi:
                continue
            existing = self._by_en.get(en_n)
            if existing and existing.official:
                continue
            self._replace(Term(en=en_n, hi=hi, source=(row.get("source") or "").strip(), status="approved", notes=(row.get("notes") or "").strip()))
            n += 1
        return n

    @classmethod
    def load(cls, path: Path | None = None, language: str = "hi") -> "Glossary":
        path = path or (GLOSSARY_DIR / f"{language}.csv")
        terms: list[Term] = []
        seen: set[str] = set()

        def read(file: Path, default_status: str, strict: bool) -> None:
            with open(file, encoding="utf-8", newline="") as fh:
                for row in csv.DictReader(fh):
                    en = normalise(row.get("en", ""))
                    hi = (row.get("hi") or "").strip()
                    status = (row.get("status") or default_status).strip()
                    if not en or not hi:
                        raise ValueError(f"{file.name}: row with empty en/hi: {row}")
                    if en in seen:
                        if strict:
                            raise ValueError(f"{file.name}: duplicate term {en!r}")
                        continue  # the curated file wins over an approved row
                    if status not in STATUSES:
                        raise ValueError(f"{file.name}: bad status {status!r} for {en!r}")
                    if language == "hi" and not _DEVANAGARI.search(hi):
                        raise ValueError(f"{file.name}: Hindi column for {en!r} is not Devanagari: {hi!r}")
                    seen.add(en)
                    terms.append(Term(en=en, hi=hi, source=(row.get("source") or "").strip(), status=status, notes=(row.get("notes") or "").strip()))

        read(path, "curated", strict=True)
        approved = path.with_name(f"{path.stem}.approved.csv")
        if approved.exists():
            read(approved, "approved", strict=False)
        return cls(terms=terms, language=language, path=path)
