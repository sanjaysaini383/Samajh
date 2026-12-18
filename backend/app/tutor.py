"""Grounded doubt-solving tutor: answers only from the Lesson Pack, adapts to weak concepts."""
from __future__ import annotations

from typing import AsyncIterator

from .config import Settings
from .llm import LLMProvider, UsageCounter
from .prompts import tutor_system
from .schemas import AskRequest, LessonPack
from .storage import Store

MAX_HISTORY_TURNS = 10
CONTEXT_CHAR_BUDGET = 60_000


def build_context(pack: LessonPack, budget: int = CONTEXT_CHAR_BUDGET) -> str:
    """Adapted text first (what the learner reads), then the English source while budget allows."""
    parts: list[str] = []
    used = 0
    for sec in pack.sections:
        adapted = "\n".join(sec.adapted_paragraphs) if sec.adapted_paragraphs else "\n".join(sec.source_paragraphs)
        block = f"[{sec.id}] {sec.heading or sec.heading_en} ({sec.heading_en})\n{adapted}\n"
        parts.append(block)
        used += len(block)
    for sec in pack.sections:
        if not sec.adapted_paragraphs:
            continue
        block = f"[{sec.id} source, English]\n" + "\n".join(sec.source_paragraphs) + "\n"
        if used + len(block) > budget:
            break
        parts.append(block)
        used += len(block)
    if pack.summary:
        parts.append("[Summary]\n" + "\n".join(f"- {s}" for s in pack.summary))
    return "\n".join(parts)


async def answer_stream(
    pack: LessonPack,
    req: AskRequest,
    store: Store,
    provider: LLMProvider,
    settings: Settings,
    usage_out: UsageCounter | None = None,
) -> AsyncIterator[str]:
    weak = await store.weak_concepts(pack.id)
    system = tutor_system(pack.language, pack.reading_level, pack.title, build_context(pack), weak)
    history = [{"role": t.role, "content": t.content} for t in req.history[-MAX_HISTORY_TURNS:]]
    if history and history[0]["role"] != "user":
        history = history[1:]
    messages = history + [{"role": "user", "content": req.question.strip()}]

    def _on_usage(counter: UsageCounter) -> None:
        if usage_out is not None:
            usage_out.merge(counter)

    async for chunk in provider.stream_text(system=system, messages=messages, effort="low", max_tokens=2000, on_usage=_on_usage):
        yield chunk
