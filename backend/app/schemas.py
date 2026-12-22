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
# LLM output: bilingual items for one section
# --------------------------------------------------------------------------------------


class ItemOut(BaseModel):
    concept: str = Field(description="The concept tested, one to four English words")
    paragraph_ids: list[str] = Field(description="Ids of the paragraphs in this section that teach the concept, e.g. [\"P7\"]")
    depends_on: str = Field(description="Id of one earlier paragraph a learner who is wrong in both languages should re-read, e.g. P3")
    stem_en: str = Field(description="The question in English, as an exam would ask it")
    options_en: list[str] = Field(description="Exactly four options in English")
    answer_index: int = Field(description="0-based index of the correct option; the same for the English and the Hindi item")
    explanation_en: str = Field(description="One line saying why the key is right")
    stem_hi: str = Field(description="The same question in Hindi (Devanagari), technical terms kept in English with the Hindi term in brackets")
    options_hi: list[str] = Field(description="The same four options in the same order, in Hindi; formulas, numbers and English terms stay as they are")
    explanation_hi: str = Field(description="The explanation in Hindi")
    sibling_stem_en: str = Field(description="A second English question on the same concept with a different example, number or wording")
    sibling_options_en: list[str] = Field(description="Exactly four options in English")
    sibling_answer_index: int = Field(description="0-based index of the sibling's correct option")
    sibling_explanation_en: str = Field(description="One line saying why the sibling's key is right")


class ItemsOutput(BaseModel):
    items: list[ItemOut] = Field(description="Two or three concepts for this section")


# --------------------------------------------------------------------------------------
# LLM output: answerability check of items by a second model
# --------------------------------------------------------------------------------------


class ItemAnswerOut(BaseModel):
    item_id: str = Field(description="The item id from the input, e.g. I3")
    answerable: bool = Field(description="True when the paragraphs alone contain what the question needs and the wording does not give the answer away")
    answer_index: int = Field(description="0 to 3: the option the paragraphs support; -1 when not answerable")
    note: str = Field(default="", description="One line when not answerable or when two options were close; otherwise empty")


class AnswerabilityOutput(BaseModel):
    answers: list[ItemAnswerOut] = Field(description="One entry per input item, same ids")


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


class TeacherMark(BaseModel):
    """A teacher's latest verdict on one rung of a paragraph. `corrected` means the rung text was
    replaced by the teacher's correction; the checks on that text are kept for information only."""

    verdict: Literal["ok", "minor", "wrong"]
    reviewer: str = ""
    at: str = ""
    corrected: bool = False
    check_failures: list[str] = []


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
    teacher: dict[str, TeacherMark] = {}  # keyed by rung: "1", "2"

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
    done: list[str] = []  # later stages finished for this section (review, items, answerability), so a run can resume


class ItemText(BaseModel):
    stem: str
    options: list[str]
    explanation: str = ""


class Item(BaseModel):
    id: str
    section_id: str
    concept: str
    paragraph_ids: list[str] = []
    depends_on: str = ""  # an earlier paragraph id, or "" when none applies
    answer_index: int
    en: ItemText
    hi: ItemText  # same stem meaning, same options in the same order, same key
    sibling: ItemText  # a second English item on the concept, asked after a "language" diagnosis
    sibling_answer_index: int
    problems: list[str] = []  # validator notes that did not make the item unusable
    answerability: str = "pending"  # pending | ok | flagged (a second model could not answer it, or picked another key) | skipped


class PackStats(BaseModel):
    paragraphs: int = 0
    checks_ok_first_try: int = 0
    checks_ok_after_retry: int = 0
    needs_review: int = 0
    review_flags: int = 0
    unofficial_terms: int = 0
    items: int = 0
    teacher_reviewed: int = 0
    teacher_corrected: int = 0
    items_flagged: int = 0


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
    items: list[Item] = []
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
    items: int = 0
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
    participant: str = Field(default="", description="Anonymous code, used only to look up recent concept misses")


class LearnerEvent(BaseModel):
    """One answer in the check loop. Written on the device first, synced in batches."""

    id: str = Field(description="Client-generated id; the same event sent twice is stored once")
    phase: str = Field(default="check", description="placement | check | pilot | pilot_reading | blocker")
    concept: str = ""
    item_id: str = ""
    paragraph_id: str = ""
    lang: str = Field(default="en", description="en | hi")
    correct: bool
    ms: int = 0
    rung_before: int | None = None
    rung_after: int | None = None
    diagnosis: str = Field(default="", description="'' | language | concept | unknown")
    arm: str = Field(default="", description="pilot only: samajh | english")
    unknown: bool = Field(default=False, description="The learner chose 'I don't know' instead of guessing")
    detail: str = Field(default="", description="Free field: for phase 'blocker', the English word the learner tapped")
    ts: str = ""


class SubmitEventsRequest(BaseModel):
    participant: str = Field(default="", description="Anonymous pilot code handed out on paper, never a name")
    events: list[LearnerEvent]


class ReviewRequest(BaseModel):
    paragraph_id: str
    rung: int = 1
    reviewer: str = Field(default="", description="Reviewer initials or code")
    verdict: Literal["ok", "minor", "wrong"]
    correction: str = ""
    apply: bool = Field(default=False, description="Replace the rung text with the correction (minor or wrong, non-empty correction)")


class ApproveTermRequest(BaseModel):
    lang: str = "hi"
    en: str
    hi: str
    reviewer: str = ""
    lesson_id: str = Field(default="", description="If given, matching unofficial terms in this lesson become official")
