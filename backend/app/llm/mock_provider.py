"""Deterministic provider for tests, CI and key-less local runs.

It never calls the network. Output is clearly labelled as placeholder content and is derived from
the input so that paragraph alignment, glossary merging, quiz plumbing and the UI all exercise
real code paths.
"""
from __future__ import annotations

import asyncio
import re
from typing import AsyncIterator, Callable

from pydantic import BaseModel

from ..schemas import (
    MCQ,
    AdaptOutput,
    AssessOutput,
    EnrichOutput,
    KeyTerm,
    ShortQuestion,
    StudyQuizPair,
    VerifyOutput,
    WorkedExample,
)
from .base import LLMProvider, T, UsageCounter

_PARA_RE = re.compile(r"\[P(\d+)\]\s*(.*?)(?=\n\n\[P\d+\]|\Z)", re.S)
_TERM_RE = re.compile(r"\b([A-Z][a-z]{3,}|[a-z]{6,})\b")


def _source_paragraphs(user: str) -> list[str]:
    return [m.group(2).strip() for m in _PARA_RE.finditer(user)]


def _mcq(qid: str, concept: str, lang_tag: str, i: int) -> MCQ:
    return MCQ(
        id=qid,
        concept=concept,
        question=f"[{lang_tag} mock] Question {i} about {concept}?",
        options=[f"Option A ({concept})", f"Option B ({concept})", f"Option C ({concept})", f"Option D ({concept})"],
        answer_index=i % 4,
        explanation=f"[{lang_tag} mock] Option {'ABCD'[i % 4]} is correct because the chapter says so.",
    )


class MockProvider(LLMProvider):
    name = "mock"

    def __init__(self, model: str = "mock-model", delay: float = 0.0) -> None:
        self.model = model
        self.delay = delay

    async def structured(
        self,
        *,
        system: str,
        user: str,
        schema: type[T],
        effort: str = "medium",
        max_tokens: int = 16000,
        usage: UsageCounter | None = None,
    ) -> T:
        if self.delay:
            await asyncio.sleep(self.delay)
        if usage is not None:
            usage.add(input_tokens=len(system + user) // 4, output_tokens=400)
        result: BaseModel
        if schema is AdaptOutput:
            paragraphs = _source_paragraphs(user) or [user]
            heading = re.search(r"Section heading \(English\): (.*)", user)
            terms = sorted({t for p in paragraphs for t in _TERM_RE.findall(p)})[:6]
            result = AdaptOutput(
                heading=f"[mock] {heading.group(1) if heading else 'Section'}",
                adapted_paragraphs=[f"[mock adaptation] {p}" for p in paragraphs],
                key_terms=[KeyTerm(term_en=t, transliteration=f"<{t}>", meaning=f"[mock] meaning of {t}") for t in terms],
            )
        elif schema is VerifyOutput:
            result = VerifyOutput(fidelity=0.92, flagged_sentences=[], missing_points=[], added_points=[], notes="[mock] no issues")
        elif schema is EnrichOutput:
            concepts = ["concept one", "concept two", "concept three", "concept four", "concept five"]
            result = EnrichOutput(
                summary=[f"[mock] Summary point {i + 1}." for i in range(5)],
                examples=[
                    WorkedExample(
                        title="[mock] Worked example 1",
                        problem="[mock] Solve a problem from the chapter.",
                        steps=["[mock] Step 1", "[mock] Step 2"],
                        answer="[mock] Answer",
                    )
                ],
                practice_mcqs=[_mcq(f"q{i + 1}", c, "practice", i + 1) for i, c in enumerate(concepts)],
                practice_short=[
                    ShortQuestion(concept=c, question=f"[mock] Short question on {c}?", model_answer="[mock] Model answer.")
                    for c in concepts[:3]
                ],
            )
        elif schema is AssessOutput:
            concepts = ["concept one", "concept two", "concept three", "concept four", "concept five"]
            result = AssessOutput(
                pairs=[
                    StudyQuizPair(concept=c, before=_mcq(f"b{i + 1}", c, "before/en", i + 1), after=_mcq(f"a{i + 1}", c, "after", i + 2))
                    for i, c in enumerate(concepts)
                ]
            )
        else:
            raise NotImplementedError(f"Mock has no template for {schema.__name__}")
        return result  # type: ignore[return-value]

    async def stream_text(
        self,
        *,
        system: str,
        messages: list[dict],
        effort: str = "low",
        max_tokens: int = 4000,
        on_usage: Callable[[UsageCounter], None] | None = None,
    ) -> AsyncIterator[str]:
        question = messages[-1]["content"] if messages else ""
        answer = f"[mock tutor] You asked: \"{question}\". The chapter explains this in section [S1]. Can you tell me one example from the chapter?"
        for word in answer.split(" "):
            if self.delay:
                await asyncio.sleep(self.delay / 20)
            yield word + " "
        if on_usage is not None:
            counter = UsageCounter()
            counter.add(input_tokens=len(system) // 4, output_tokens=len(answer) // 4)
            on_usage(counter)

    async def ocr_image(self, data: bytes, media_type: str, usage: UsageCounter | None = None) -> str:
        if usage is not None:
            usage.add(input_tokens=1500, output_tokens=200)
        return "[mock OCR] Heading\n\nThis is placeholder text transcribed from the uploaded image."
