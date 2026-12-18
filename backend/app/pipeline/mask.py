"""Mask the spans a model must not touch: chemical equations and formulae, physics equations,
quantities with units and scientific notation.

Each span is replaced by a token such as ``[[K3]]`` before the text goes to the model and restored
verbatim afterwards, so an equation is identical at every rung by construction, not by instruction.
Patterns are applied in priority order; an earlier match owns its characters and later patterns
cannot overlap it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

TOKEN_RE = re.compile(r"\[\[K(\d+)\]\]")

# One chemical formula: optional coefficient, element symbols with counts, bracket groups, charges,
# optional state symbol. Examples: H2O, 2H2, Ca(OH)2, CuSO4(aq), NH4+, SO4^2-
_SYM = r"[A-Z][a-z]?\d*"
_GROUP = rf"\((?:{_SYM})+\)\d*"
_FORMULA = rf"\d*(?:{_SYM}|{_GROUP})+(?:\^?\d*[+\-−])?(?:\((?:s|l|g|aq)\))?"
_ARROW = r"(?:→|⟶|⇌|⇋|->|=>|<=>|=)"
_EQ_SIDE = rf"{_FORMULA}(?:\s*\+\s*{_FORMULA})*"

# Units that may follow a number. Longest alternatives first so "mol" beats "m".
_UNITS = (
    r"mol⁻¹|mol-1|mol/L|mol/dm3|mol/dm³|g/mol|g/cm3|g/cm³|kg/m3|kg/m³|km/h|m/s²|m/s2|m/s|cm/s|N/m²|N/m2|"
    r"kJ/mol|J/mol|kJ|J|kPa|Pa|atm|bar|°C|°F|°|K|kg|mg|g|km|cm|mm|nm|m|mL|L|ms|s|min|h|N|u|amu|%|"
    r"mol|dm³|dm3|cm³|cm3|m³|m3|V|A|W|Hz"
)
_NUMBER = r"\d+(?:[.,]\d+)*"
_SCI = rf"{_NUMBER}\s*[×x\*]\s*10\s*(?:\^|\*\*)?\s*[-−]?\d+(?:\s*(?:{_UNITS})(?![A-Za-z]))?"

# Physics-style equations: v = u + at, F = ma, s = ut + (1/2)at², v² = u² + 2as, v = 0 + 2 × 10 = 20 m/s
_VAR = r"[A-Za-z][A-Za-z]?(?:[₀₁₂₃]|_\w)?[²³]?"
_LHS = rf"(?:[A-Za-z]{{3,12}}|{_VAR})"
_FRAC = r"(?:\(\d+/\d+\)|[½¼])(?:\s*[A-Za-z]{1,3}[²³]?)?"
_QTY = rf"\d+(?:\.\d+)?\s*(?:{_UNITS})(?![A-Za-z])"
_COEF_VAR = r"\d+(?:\.\d+)?\s*[A-Za-z]{1,3}[²³]?"
_NUM = r"\d+(?:\.\d+)?[²³]?"
_OPERAND = rf"(?:{_FRAC}|{_QTY}|{_COEF_VAR}|[A-Za-z]{{3,12}}|{_VAR}|{_NUM})"
_OP = r"\s*[+\-−×·*/]\s*"
_PHYS_EQ = rf"\b{_LHS}\s*=\s*{_OPERAND}(?:{_OP}{_OPERAND})*(?:\s*=\s*{_OPERAND}(?:{_OP}{_OPERAND})*)*(?![A-Za-z0-9])"

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("equation", re.compile(rf"{_EQ_SIDE}\s*{_ARROW}\s*{_EQ_SIDE}")),
    ("sci", re.compile(_SCI)),
    ("physics", re.compile(_PHYS_EQ)),
    ("quantity", re.compile(rf"(?<![\w.])[-−+]?{_NUMBER}\s*(?:{_UNITS})(?![A-Za-z])")),
    ("formula", re.compile(rf"(?<![A-Za-z])(?:{_SYM}|{_GROUP}){{1,8}}(?:\((?:s|l|g|aq)\))?(?![a-z])")),
    ("unit", re.compile(r"(?<![A-Za-z])(?:m/s²|m/s2|m/s|km/h|g/mol|kg/m³|kg/m3|g/cm³|g/cm3|mol/L|J/mol|kJ/mol|N/m²|N/m2|mol⁻¹)(?![A-Za-z])")),
    ("symbol", re.compile(r"[ΔΣ][A-Za-z]|[A-Za-z]\s*[²³]")),
]

# A "formula" must contain a digit or at least two element symbols, and must not be an English
# word that happens to be spelled with element symbols (He, Be, In, As, At, No, ...).
_ENGLISH_LOOKALIKES = {
    "I", "A", "In", "As", "At", "Be", "He", "No", "Of", "On", "An", "If", "Is", "It", "By", "Or", "So", "Us", "We", "Am", "Up", "Do", "Go", "Ok",
    "Co", "Pa", "Na", "Ca", "Ba", "Si", "Ti", "Al", "Ni", "Cu", "Ag", "Au", "Fe", "Zn", "Mg", "Hg", "Pb", "Sn", "Cl", "Br", "Ne", "Ar", "Kr", "Xe",
    "Li", "Mn", "Cr", "Se", "Te", "Bi", "Po", "Ra", "Rn", "Fr", "Cs", "Rb", "Sr", "Ge", "Ga", "Cd", "Pt", "Ir", "Os", "Re", "Ru", "Rh", "Pd", "Mo", "Nb", "Zr",
    "Yb", "Tb", "Dy", "Ho", "Er", "Tm", "Lu", "Hf", "Ta", "Sc", "La", "Ce", "Pr", "Nd", "Pm", "Sm", "Eu", "Gd", "Ac", "Th", "U", "Np", "Pu", "Am",
    "TV", "PDF", "SI", "AC", "DC", "NCERT", "MCQ", "OK", "ID", "AM", "PM", "US", "UK", "CBSE", "URL", "API",
}


@dataclass(frozen=True)
class MaskSpan:
    token: str
    text: str
    kind: str

    def as_dict(self) -> dict:
        return {"token": self.token, "text": self.text, "kind": self.kind}


def _formula_ok(text: str) -> bool:
    body = re.sub(r"\((?:s|l|g|aq)\)$", "", text)
    if body in _ENGLISH_LOOKALIKES:
        return False
    symbols = re.findall(r"[A-Z][a-z]?", body)
    if any(ch.isdigit() for ch in body):
        return len(symbols) >= 1 and not (len(symbols) == 1 and body[0].isdigit() and not any(c.isdigit() for c in body[1:]))
    return len(symbols) >= 2 and len(body) >= 3


def _physics_ok(text: str) -> bool:
    lhs, rhs = (part.strip() for part in text.split("=", 1))
    if re.search(r"[+\-−×·*/]", rhs):
        return True
    if len(re.sub(r"[²³₀₁₂₃_]", "", lhs)) > 2:
        # A word on the left ("speed = ...") needs an operator or a number on the right.
        return bool(re.fullmatch(r"\d+(?:\.\d+)?", rhs))
    # "F = ma": a short product of variables on the right; prose like "x = y" where y is a word is left alone
    return bool(re.fullmatch(r"[½¼]?[A-Za-z]{1,3}[²³]?|\d+(?:\.\d+)?|[½¼]", rhs))


def find_spans(text: str) -> list[tuple[int, int, str]]:
    """Return non-overlapping (start, end, kind) spans in document order."""
    taken: list[tuple[int, int, str]] = []

    def free(start: int, end: int) -> bool:
        return all(end <= s or start >= e for s, e, _ in taken)

    for kind, pattern in PATTERNS:
        for m in pattern.finditer(text):
            s, e = m.span()
            frag = text[s:e]
            if kind == "formula" and not _formula_ok(frag):
                continue
            if kind == "physics" and not _physics_ok(frag):
                continue
            if e > s and free(s, e):
                taken.append((s, e, kind))
    return sorted(taken)


def mask(text: str, start_index: int = 1) -> tuple[str, list[MaskSpan]]:
    """Replace protected spans with [[Kn]] tokens. Returns (masked_text, spans)."""
    spans: list[MaskSpan] = []
    out: list[str] = []
    pos = 0
    n = start_index
    for s, e, kind in find_spans(text):
        token = f"[[K{n}]]"
        n += 1
        out.append(text[pos:s])
        out.append(token)
        spans.append(MaskSpan(token=token, text=text[s:e], kind=kind))
        pos = e
    out.append(text[pos:])
    return "".join(out), spans


def unmask(text: str, spans: list[MaskSpan]) -> str:
    """Restore every token verbatim. Unknown tokens are left as they are so a check can catch them."""
    lookup = {sp.token: sp.text for sp in spans}
    return TOKEN_RE.sub(lambda m: lookup.get(m.group(0), m.group(0)), text)


def apply_spans(text: str, spans: list[MaskSpan]) -> str:
    """Mask a text that contains the same spans verbatim (used for hand-authored rungs). Longer span
    texts are replaced first so a formula inside an equation is not tokenised twice; spans that share
    a text take successive occurrences in order."""
    by_text: dict[str, list[MaskSpan]] = {}
    for sp in spans:
        by_text.setdefault(sp.text, []).append(sp)
    for span_text in sorted(by_text, key=len, reverse=True):
        for sp in by_text[span_text]:
            text = text.replace(span_text, sp.token, 1)
    return text


def token_counts(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for m in TOKEN_RE.finditer(text):
        counts[m.group(0)] = counts.get(m.group(0), 0) + 1
    return counts
