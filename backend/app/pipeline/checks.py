"""Deterministic checks on every adapted paragraph, run on the model's masked output before it is
stored. Each failure is a short sentence naming the rung and the problem, so it can be fed back to
the model on the single retry and shown to a reviewer afterwards. No score is computed."""
from __future__ import annotations

import re

from ..glossary import Glossary, Term
from .mask import TOKEN_RE, MaskSpan, token_counts, unmask

R1_BOUNDS = (0.8, 2.2)  # r1 characters relative to the source paragraph
R2_BOUNDS = (0.6, 1.4)
MIN_DEVANAGARI_R1 = 15
MAX_DEVANAGARI_SHARE_R2 = 0.10

_NUMBER_RE = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?(?![\w.])")
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LETTER_RE = re.compile(r"[A-Za-z\u0900-\u097F]")


def _term_pattern(term: Term) -> re.Pattern[str]:
    words = [re.escape(w) for w in term.en.lower().split(" ")]
    return re.compile(r"(?<![A-Za-z])" + r"[\s-]+".join(words) + r"(?:e?s|e)?(?![A-Za-z])", re.IGNORECASE)


def check_rung(name: str, rung_masked: str, source_masked: str, spans: list[MaskSpan], terms: list[Term]) -> list[str]:
    """Checks shared by both rungs: tokens, numbers, glossary terms, emptiness."""
    failures: list[str] = []
    if not rung_masked.strip():
        return [f"{name}: empty"]
    expected = {sp.token: 1 for sp in spans}
    got = token_counts(rung_masked)
    for token in expected:
        n = got.get(token, 0)
        if n != 1:
            failures.append(f"{name}: token {token} appears {n} times, expected exactly once")
    for token in got:
        if token not in expected:
            failures.append(f"{name}: unknown token {token}")
    src_numbers = set(_NUMBER_RE.findall(source_masked))
    rung_numbers = set(_NUMBER_RE.findall(rung_masked))
    for num in sorted(src_numbers - rung_numbers):
        failures.append(f"{name}: number {num} from the source is missing")
    for term in terms:
        if name == "r1":
            if term.hi not in rung_masked:
                failures.append(f"{name}: glossary term '{term.en}' must appear as {term.hi}")
        elif not _term_pattern(term).search(rung_masked):
            failures.append(f"{name}: technical term '{term.en}' must be kept in English")
    return failures


def check_length(name: str, rung_text: str, source_text: str, bounds: tuple[float, float]) -> list[str]:
    if not source_text or not rung_text:
        return []
    ratio = len(rung_text) / len(source_text)
    lo, hi = bounds
    if ratio < lo or ratio > hi:
        return [f"{name}: length is {ratio:.2f}x the source, allowed {lo}x to {hi}x"]
    return []


def check_script(name: str, rung_text: str) -> list[str]:
    deva = len(_DEVANAGARI_RE.findall(rung_text))
    letters = len(_LETTER_RE.findall(rung_text)) or 1
    if name == "r1" and deva < MIN_DEVANAGARI_R1:
        return [f"{name}: must be written in Hindi (Devanagari); found {deva} Devanagari characters"]
    if name == "r2" and deva / letters > MAX_DEVANAGARI_SHARE_R2:
        return [f"{name}: must be English; {deva / letters:.0%} of the letters are Devanagari"]
    return []


def check_paragraph(source: str, source_masked: str, spans: list[MaskSpan], r1_masked: str, r2_masked: str, glossary: Glossary) -> list[str]:
    """All checks for one paragraph. Returns the list of failures; empty means the paragraph passed."""
    terms = glossary.terms_in(source_masked)  # a term inside a masked equation is restored verbatim, so it is not required in the prose
    failures: list[str] = []
    for name, rung_masked, bounds in (("r1", r1_masked, R1_BOUNDS), ("r2", r2_masked, R2_BOUNDS)):
        rung_failures = check_rung(name, rung_masked, source_masked, spans, terms)
        if rung_failures and rung_failures[0].endswith("empty"):
            failures += rung_failures
            continue
        rung_text = unmask(rung_masked, spans)
        rung_failures += check_length(name, rung_text, source, bounds)
        rung_failures += check_script(name, TOKEN_RE.sub("", rung_text))
        failures += rung_failures
    return failures
