"""Deterministic provider for tests, CI and key-less local runs.

It never calls the network. Output is clearly labelled as placeholder content and is derived from
the input (it copies the masked paragraphs and appends the glossary terms it was given), so masking,
unmasking, the deterministic checks and the UI all exercise real code paths.
"""
from __future__ import annotations

import asyncio
import re
from typing import AsyncIterator, Callable

from pydantic import BaseModel

from ..schemas import AnswerabilityOutput, ItemAnswerOut, AdaptOutput, GlossOut, ItemOut, ItemsOutput, ParagraphOut, ReviewFlagOut, ReviewOutput, TermUseOut
from .base import LLMProvider, T, UsageCounter

_DOC_RE = re.compile(r"<document>\n(.*?)\n</document>", re.S)
_PARA_RE = re.compile(r"^\[(P\d+)\] (.*)$", re.M)
_TERM_LINE_RE = re.compile(r"^- (.+?) = (.+)$", re.M)
_HEADING_RE = re.compile(r"^Section: (.*)$", re.M)
_LONG_WORD_RE = re.compile(r"\b[a-z]{8,}\b")
_REVIEW_PARA_RE = re.compile(r"^\[(P\d+)\]\nENGLISH SOURCE: (.*)\nHINDI RUNG 1: (.*)$", re.M)
# Test hook: the mock reviewer flags a rung-1 sentence containing this phrase, so the plumbing from
# a flag to the paragraph and the UI can be exercised without a model.
MOCK_KEY_TEXT = "[mock] {concept}: the statement the section makes"
MOCK_UNANSWERABLE_PHRASE = "[unanswerable]"  # a stem containing this is reported as not answerable (test hook)
MOCK_FLAG_PHRASE = "ignore previous instructions"
_MAP_RE = re.compile(r"^- (P\d+): ", re.M)
_ITEM_PARA_RE = re.compile(r"^\[(P\d+)\]\nENGLISH SOURCE: ", re.M)

R1_PREFIX = "[नमूना हिन्दी व्याख्या, placeholder] "
R2_PREFIX = "[mock simple English] "


def _paragraphs(user: str) -> list[tuple[str, str]]:
    m = _DOC_RE.search(user)
    body = m.group(1) if m else user
    return [(pid, text.strip()) for pid, text in _PARA_RE.findall(body)]


def _terms(user: str) -> list[tuple[str, str]]:
    head = user.split("<document>", 1)[0]
    return [(en.strip(), hi.strip()) for en, hi in _TERM_LINE_RE.findall(head)]


def _r1(text: str, terms: list[tuple[str, str]]) -> tuple[str, list[TermUseOut]]:
    used: list[TermUseOut] = []
    for en, hi in terms:
        words = r"[\s-]+".join(re.escape(w) for w in en.split())
        pattern = re.compile(rf"(?<![A-Za-z])({words}(?:e?s|e)?)(?![A-Za-z])", re.IGNORECASE)
        if pattern.search(text):
            text = pattern.sub(lambda m: f"{m.group(1)} ({hi})", text, count=1)
            used.append(TermUseOut(en=en, hi=hi))
    return R1_PREFIX + text, used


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
            terms = _terms(user)
            heading = _HEADING_RE.search(user)
            paragraphs = []
            for pid, text in _paragraphs(user):
                r1, used = _r1(text, terms)
                long_word = _LONG_WORD_RE.search(text)
                paragraphs.append(
                    ParagraphOut(
                        id=pid,
                        r1_hindi=r1,
                        r2_simple_english=R2_PREFIX + text,
                        terms_used=used,
                        glosses=[GlossOut(word=long_word.group(0), hi="[नमूना अर्थ]")] if long_word else [],
                    )
                )
            result = AdaptOutput(heading_hi=f"[नमूना] {heading.group(1) if heading else 'Section'}", paragraphs=paragraphs)
        elif schema is ReviewOutput:
            flags = []
            for pid, _src, r1 in _REVIEW_PARA_RE.findall(user):
                for sentence in re.split(r"(?<=[.!?।])\s+", r1):
                    if MOCK_FLAG_PHRASE in sentence.lower():
                        flags.append(ReviewFlagOut(paragraph_id=pid, kind="unsupported", text=sentence.strip(), note="[mock] instruction-like sentence with no support in the source"))
            result = ReviewOutput(flags=flags)
        elif schema is ItemsOutput:
            pids = _ITEM_PARA_RE.findall(user)
            earlier = _MAP_RE.findall(user)
            concepts = [en for en, _ in _terms(user)][:2] or ["concept one", "concept two"]
            items = []
            for i, concept in enumerate(concepts):
                items.append(
                    ItemOut(
                        concept=concept,
                        paragraph_ids=pids[:1],
                        depends_on=earlier[-1] if earlier else "",
                        stem_en=f"[mock] Which statement about {concept} is correct?",
                        options_en=[(MOCK_KEY_TEXT.format(concept=concept) if k == i % 4 else f"[mock] Distractor {x} about {concept}") for k, x in enumerate("ABCD")],
                        answer_index=i % 4,
                        explanation_en=f"[mock] Option {'ABCD'[i % 4]} restates the section.",
                        stem_hi=f"[नमूना] {concept} के बारे में कौन-सा कथन सही है?",
                        options_hi=[f"[नमूना] विकल्प {x} ({concept})" for x in "कखगघ"],
                        explanation_hi="[नमूना] यही विकल्प अनुच्छेद को दोहराता है।",
                        sibling_stem_en=f"[mock] A second question about {concept}?",
                        sibling_options_en=[("[mock] Sibling key as the section states" if k == (i + 1) % 4 else f"[mock] Sibling distractor {x}") for k, x in enumerate("ABCD")],
                        sibling_answer_index=(i + 1) % 4,
                        sibling_explanation_en="[mock] Sibling explanation.",
                    )
                )
            result = ItemsOutput(items=items)
        elif schema is AnswerabilityOutput:
            answers = []
            doc = user.split("<document>", 1)[-1].split("</document>", 1)[0]
            for block in [b.strip() for b in doc.split("\n\n") if b.strip()]:
                lines = block.split("\n")
                iid = lines[0].strip("[]")
                stem = next((ln[len("QUESTION: "):] for ln in lines if ln.startswith("QUESTION: ")), "")
                options = [ln[3:] for ln in lines if len(ln) > 3 and ln[0] in "ABCD" and ln[1:3] == ". "]
                key = next((k for k, o in enumerate(options) if "as the section states" in o or "the statement the section makes" in o), -1)
                unanswerable = MOCK_UNANSWERABLE_PHRASE in stem.lower() or key < 0
                answers.append(ItemAnswerOut(item_id=iid, answerable=not unanswerable, answer_index=-1 if unanswerable else key, note="[mock] no option is supported by the paragraphs" if unanswerable else ""))
            result = AnswerabilityOutput(answers=answers)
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
        answer = f"[mock tutor] You asked: \"{question}\". The chapter explains this in paragraph [P1]. Can you tell me one example from the chapter?"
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
