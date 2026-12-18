"""Pydantic models.

Two families live here:
  * LLM output schemas: what a model must return through structured outputs. Plain fields only
    (str / int / bool / list / nested models, no constraints), because structured outputs reject
    exotic JSON-schema keywords. Everything beyond shape is checked in pipeline/checks.py.
  * Lesson Pack and API models: what is stored and served.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

RUNGS = (1, 2, 3)  # 1 = Hindi explanation, 2 = simplified English, 3 = original English

# --------------------------------------------------------------------------------------
# LLM output: adapt one section into rungs 1 and 2
# --------------------------------------------------------------------------------------


class TermUseOut(BaseModel):
    en: str = Field(description="English technical term exactly as the source paragraph writes it")
    hi: str = Field(description="Hindi term used for it in r1_hindi, in Devanagari")


class GlossOut(BaseModel):
    word: str = Field(description="A hard English word or phrase, copied exactly from r2_simple_english")
    hi: str = Field(description="Its Hindi meaning in Devanagari, at most five words")


class ParagraphOut(BaseModel):
    id: str = Field(description="The paragraph id from the input, for example P3")
    r1_hindi: str = Field(description="Rung 1: the Hindi explanation of the paragraph")
    r2_simple_english: str = Field(description="Rung 2: the paragraph in simplified English")
    terms_used: list[TermUseOut]
    glosses: list[GlossOut]


class AdaptOutput(BaseModel):
    heading_hi: str = Field(description="The section heading in Hindi, technical terms kept in English")
    paragraphs: list[ParagraphOut] = Field(description="One entry per input paragraph, same ids, same order")


# --------------------------------------------------------------------------------------
# LLM output: second-model review of one section (flags, no score)
# --------------------------------------------------------------------------------------


class ReviewFlagOut(BaseModel):
    paragraph_id: str = Field(description="The paragraph id, for example P3")
    kind: str = Field(description="'unsupported' for a rung-1 sentence the source does not support, 'missing' for a source point absent from rung 1")
    text: str = Field(description="The rung-1 sentence quoted verbatim (unsupported), or the source point in one line (missing)")
    note: str = Field(description="One short line saying why, in English")


class ReviewOutput(BaseModel):
    flags: list[ReviewFlagOut] = Field(description="Empty when nothing needs a reviewer's eye")


# --------------------------------------------------------------------------------------
# Lesson Pack (stored and served)
# --------------------------------------------------------------------------------------

LessonStatus = Literal["queued", "processing", "ready", "failed"]


class TermUse(BaseModel):
    en: str
    hi: str
    official: bool = True  # True: from the curated file. False: proposed by the model, shown with a marker.


class Gloss(BaseModel):
    word: str
    hi: str


class MaskSpanModel(BaseModel):
    token: str
    text: str
    kind: str


class Checks(BaseModel):
    status: Literal["pending", "ok", "retried", "needs_review", "failed"] = "pending"
    failures: list[str] = []
    attempts: int = 0


class ReviewFlag(BaseModel):
    kind: str = "unsupported"  # unsupported: sentence in R1 with no support in the source. missing: source point absent from R1.
    text: str
    note: str = ""


class Paragraph(BaseModel):
    id: str
    section_id: str
    index: int
    source: str
    r1: str = ""
    r2: str = ""
    terms: list[TermUse] = []
    glosses: list[Gloss] = []
    masks: list[MaskSpanModel] = []
    checks: Checks = Checks()
    review_flags: list[ReviewFlag] = []

    def rung(self, n: int) -> str:
        return {1: self.r1, 2: self.r2}.get(n, self.source)


class Section(BaseModel):
    id: str
    index: int
    heading_en: str
    heading_hi: str = ""
    paragraphs: list[Paragraph] = []
    status: Literal["pending", "ready", "failed"] = "pending"
    error: str | None = None


class PackStats(BaseModel):
    paragraphs: int = 0
    checks_ok_first_try: int = 0
    checks_ok_after_retry: int = 0
    needs_review: int = 0
    review_flags: int = 0
    unofficial_terms: int = 0
    items: int = 0


class Usage(BaseModel):
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    estimated_usd: float = 0.0
    estimated_inr: float = 0.0
    seconds: float = 0.0


class LessonPack(BaseModel):
    id: str
    title: str
    language: str = "hi"
    status: LessonStatus = "queued"
    stage: str = "queued"
    progress: list[str] = []
    error: str | None = None
    created_at: str
    source_text: str
    source_chars: int = 0
    sections: list[Section] = []
    glossary: list[TermUse] = []
    stats: PackStats = PackStats()
    model: str = ""
    review_model: str = ""
    provider: str = ""
    usage: Usage = Usage()
    stage_seconds: dict[str, float] = {}
    is_sample: bool = False

    def paragraphs(self) -> list[Paragraph]:
        return [p for sec in self.sections for p in sec.paragraphs]

    def paragraph(self, pid: str) -> Paragraph | None:
        for sec in self.sections:
            for p in sec.paragraphs:
                if p.id == pid:
                    return p
        return None


class LessonSummary(BaseModel):
    id: str
    title: str
    language: str
    status: LessonStatus
    stage: str
    created_at: str
    sections: int
    paragraphs: int
    needs_review: int = 0
    is_sample: bool = False


# --------------------------------------------------------------------------------------
# API request models
# --------------------------------------------------------------------------------------


class CreateLessonRequest(BaseModel):
    title: str = ""
    text: str = ""
    sample_id: str = ""
    language: str = "hi"


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AskRequest(BaseModel):
    question: str
    history: list[ChatTurn] = []
    paragraph_id: str = Field(default="", description="Paragraph the learner is asking about, e.g. P4")
    rung: int = Field(default=1, description="Rung the learner is reading at: 1, 2 or 3")
