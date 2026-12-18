"""Pydantic models.

Two families live here:
  * LLM output schemas (what the model must return, used with structured outputs).
    Keep them simple: str / int / float / bool / list / nested models, no constraints,
    because structured outputs reject exotic JSON-schema keywords.
  * Lesson Pack + API models (what is stored and served).
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

# --------------------------------------------------------------------------------------
# Shared building blocks
# --------------------------------------------------------------------------------------


class KeyTerm(BaseModel):
    term_en: str = Field(description="Technical term exactly as written in the English source")
    transliteration: str = Field(description="The term written in the target-language script")
    meaning: str = Field(description="One-line meaning in the target language")


class WorkedExample(BaseModel):
    title: str
    problem: str
    steps: list[str]
    answer: str


class MCQ(BaseModel):
    id: str = Field(description="Short unique id, e.g. q1")
    concept: str = Field(description="Concept tested, 1-4 English words, e.g. 'combination reaction'")
    question: str
    options: list[str] = Field(description="Exactly four options")
    answer_index: int = Field(description="0-based index of the correct option")
    explanation: str = Field(description="Why the answer is right, in the target language")


class ShortQuestion(BaseModel):
    concept: str
    question: str
    model_answer: str


# --------------------------------------------------------------------------------------
# LLM output schemas
# --------------------------------------------------------------------------------------


class AdaptOutput(BaseModel):
    heading: str = Field(description="Section heading in the target language")
    adapted_paragraphs: list[str] = Field(
        description="One adapted paragraph per source paragraph, same order, same count"
    )
    key_terms: list[KeyTerm]


class EnrichOutput(BaseModel):
    summary: list[str] = Field(description="Five bullet points in the target language")
    examples: list[WorkedExample]
    practice_mcqs: list[MCQ]
    practice_short: list[ShortQuestion]


class VerifyOutput(BaseModel):
    fidelity: float = Field(description="0.0-1.0; 1.0 = every fact preserved, nothing added")
    flagged_sentences: list[str] = Field(
        description="Sentences quoted verbatim from the adaptation that are wrong or unsupported"
    )
    missing_points: list[str] = Field(description="Facts in the source that the adaptation lost")
    added_points: list[str] = Field(description="Claims in the adaptation absent from the source")
    notes: str


class StudyQuizPair(BaseModel):
    concept: str
    before: MCQ = Field(description="English question on the source text")
    after: MCQ = Field(description="Target-language question on the adapted text, same concept")


class AssessOutput(BaseModel):
    pairs: list[StudyQuizPair]


# --------------------------------------------------------------------------------------
# Lesson Pack (stored + served)
# --------------------------------------------------------------------------------------

LessonStatus = Literal["queued", "processing", "ready", "failed"]


class AdaptedSection(BaseModel):
    id: str
    index: int
    heading_en: str
    heading: str = ""
    source_paragraphs: list[str]
    adapted_paragraphs: list[str] = []
    key_terms: list[KeyTerm] = []
    fidelity: float | None = None
    flagged_sentences: list[str] = []
    missing_points: list[str] = []
    added_points: list[str] = []
    status: Literal["pending", "ready", "failed"] = "pending"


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
    language: str
    language_name: str
    language_native: str
    reading_level: str
    status: LessonStatus = "queued"
    stage: str = "queued"
    progress: list[str] = []
    error: str | None = None
    created_at: str
    source_text: str
    source_chars: int = 0
    sections: list[AdaptedSection] = []
    summary: list[str] = []
    examples: list[WorkedExample] = []
    practice_mcqs: list[MCQ] = []
    practice_short: list[ShortQuestion] = []
    glossary: list[KeyTerm] = []
    study_pairs: list[StudyQuizPair] = []
    model: str = ""
    provider: str = ""
    usage: Usage = Usage()
    is_sample: bool = False


class LessonSummary(BaseModel):
    id: str
    title: str
    language: str
    language_native: str
    reading_level: str
    status: LessonStatus
    stage: str
    created_at: str
    sections: int
    is_sample: bool = False


# --------------------------------------------------------------------------------------
# API request / response models
# --------------------------------------------------------------------------------------


class CreateLessonRequest(BaseModel):
    title: str = ""
    text: str = ""
    sample_id: str = ""
    language: str = "hi"
    reading_level: str = "standard"


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AskRequest(BaseModel):
    question: str
    history: list[ChatTurn] = []


class QuizAnswer(BaseModel):
    question_id: str
    concept: str
    correct: bool
    time_ms: int = 0


class SubmitResultsRequest(BaseModel):
    mode: Literal["before", "after", "practice"]
    answers: list[QuizAnswer]
    confidence: int | None = Field(default=None, description="Self-rated 1-5")
    participant: str = Field(default="", description="Anonymous pilot code, never a name")
