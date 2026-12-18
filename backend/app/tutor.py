"""Grounded "ask about this paragraph": answers only from the Lesson Pack, at the learner's rung."""
from __future__ import annotations

from typing import AsyncIterator

from .config import Settings
from .llm import LLMProvider, UsageCounter
from .prompts import tutor_system
from .schemas import AskRequest, LessonPack
from .storage import Store

MAX_HISTORY_TURNS = 10
CONTEXT_CHAR_BUDGET = 60_000


def build_context(pack: LessonPack, rung: int = 1, budget: int = CONTEXT_CHAR_BUDGET) -> str:
    """The chapter at the learner's rung first (what they are reading), then the English source
    for rungs 1 and 2 while the budget allows."""
    parts: list[str] = []
    used = 0
    for sec in pack.sections:
        lines = [f"[{sec.id}] {sec.heading_hi or sec.heading_en} ({sec.heading_en})"]
        for p in sec.paragraphs:
            lines.append(f"[{p.id}] {p.rung(rung) or p.source}")
        block = "\n".join(lines) + "\n"
        parts.append(block)
        used += len(block)
    if rung != 3:
        for sec in pack.sections:
            block = f"[{sec.id} source, English]\n" + "\n".join(f"[{p.id}] {p.source}" for p in sec.paragraphs) + "\n"
            if used + len(block) > budget:
                break
            parts.append(block)
            used += len(block)
    return "\n".join(parts)


async def answer_stream(
    pack: LessonPack,
    req: AskRequest,
    store: Store,
    provider: LLMProvider,
    settings: Settings,
    usage_out: UsageCounter | None = None,
    weak_concepts: list[str] | None = None,
) -> AsyncIterator[str]:
    rung = req.rung if req.rung in (1, 2, 3) else 1
    system = tutor_system(pack.title, rung, req.paragraph_id.strip(), build_context(pack, rung), weak_concepts or [])
    history = [{"role": t.role, "content": t.content} for t in req.history[-MAX_HISTORY_TURNS:]]
    if history and history[0]["role"] != "user":
        history = history[1:]
    messages = history + [{"role": "user", "content": req.question.strip()}]

    def _on_usage(counter: UsageCounter) -> None:
        if usage_out is not None:
            usage_out.merge(counter)

    async for chunk in provider.stream_text(system=system, messages=messages, effort="low", max_tokens=2000, on_usage=_on_usage):
        yield chunk
