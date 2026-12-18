"""Orchestrates the Lesson Pack pipeline for one lesson, saving progress after every stage so the
UI can show sections as they become ready."""
from __future__ import annotations

import asyncio
import logging
import time

from ..config import MODEL_PRICES_USD_PER_MTOK, Settings
from ..llm import LLMProvider, UsageCounter, make_provider
from ..prompts import (
    adapt_system,
    adapt_user,
    assess_system,
    assess_user,
    enrich_system,
    enrich_user,
    verify_system,
    verify_user,
)
from ..schemas import AdaptedSection, AdaptOutput, AssessOutput, EnrichOutput, KeyTerm, LessonPack, Usage, VerifyOutput
from ..storage import Store
from .segment import segment

log = logging.getLogger("samajh.pipeline")


def estimate_cost(model: str, usage: UsageCounter, usd_to_inr: float) -> tuple[float, float]:
    price_in, price_out = MODEL_PRICES_USD_PER_MTOK.get(model, (0.0, 0.0))
    # Cache reads are billed at roughly 10% of input price.
    uncached = max(usage.input_tokens - usage.cache_read_tokens, 0)
    usd = (uncached * price_in + usage.cache_read_tokens * price_in * 0.1 + usage.output_tokens * price_out) / 1_000_000
    return round(usd, 4), round(usd * usd_to_inr, 2)


def merge_glossary(sections: list[AdaptedSection]) -> list[KeyTerm]:
    seen: dict[str, KeyTerm] = {}
    for sec in sections:
        for term in sec.key_terms:
            key = term.term_en.strip().lower()
            if key and key not in seen:
                seen[key] = term
    return sorted(seen.values(), key=lambda t: t.term_en.lower())


def _section_tuples(pack: LessonPack) -> list[tuple[str, list[str], list[str]]]:
    return [(s.heading_en, s.source_paragraphs, s.adapted_paragraphs) for s in pack.sections]


async def _adapt_section(pack: LessonPack, sec: AdaptedSection, provider: LLMProvider, settings: Settings, usage: UsageCounter, store: Store) -> None:
    system = adapt_system(pack.language, pack.reading_level)
    user = adapt_user(pack.title, sec.heading_en, sec.source_paragraphs, pack.reading_level)
    out: AdaptOutput = await provider.structured(system=system, user=user, schema=AdaptOutput, effort=settings.effort, usage=usage)
    if len(out.adapted_paragraphs) != len(sec.source_paragraphs):
        # One retry with an explicit reminder; alignment powers the "show source" feature.
        log.warning("section %s: %d adapted vs %d source paragraphs, retrying", sec.id, len(out.adapted_paragraphs), len(sec.source_paragraphs))
        retry_user = user + (
            f"\n\nIMPORTANT: your previous answer had {len(out.adapted_paragraphs)} paragraphs but the source has "
            f"{len(sec.source_paragraphs)}. Return exactly {len(sec.source_paragraphs)} adapted paragraphs, one per [Pn]."
        )
        out = await provider.structured(system=system, user=retry_user, schema=AdaptOutput, effort=settings.effort, usage=usage)
    sec.heading = out.heading.strip() or sec.heading_en
    sec.adapted_paragraphs = [p.strip() for p in out.adapted_paragraphs]
    sec.key_terms = out.key_terms
    sec.status = "ready"
    await store.save_lesson(pack)


async def _verify_section(pack: LessonPack, sec: AdaptedSection, provider: LLMProvider, usage: UsageCounter, store: Store) -> None:
    out: VerifyOutput = await provider.structured(
        system=verify_system(pack.language),
        user=verify_user(sec.heading_en, sec.source_paragraphs, sec.adapted_paragraphs),
        schema=VerifyOutput,
        effort="low",
        max_tokens=4000,
        usage=usage,
    )
    sec.fidelity = max(0.0, min(1.0, float(out.fidelity)))
    sec.flagged_sentences = [s.strip() for s in out.flagged_sentences if s.strip()]
    sec.missing_points = [s.strip() for s in out.missing_points if s.strip()]
    sec.added_points = [s.strip() for s in out.added_points if s.strip()]
    await store.save_lesson(pack)


async def run_pipeline(
    lesson_id: str,
    store: Store,
    settings: Settings,
    provider: LLMProvider | None = None,
    verify_provider: LLMProvider | None = None,
) -> LessonPack:
    pack = await store.get_lesson(lesson_id)
    if pack is None:
        raise KeyError(lesson_id)
    provider = provider or make_provider(settings)
    if verify_provider is None:
        verify_provider = provider if settings.verify_model == provider.model else make_provider(settings, model=settings.verify_model)
    usage = UsageCounter()
    started = time.time()
    pack.model = provider.model
    pack.provider = provider.name
    pack.error = None
    try:
        pack.status = "processing"
        pack.stage = "segment"
        pack.progress = []
        sections = segment(pack.source_text, max_sections=settings.max_sections)
        if not sections:
            raise ValueError("No readable text found in this chapter")
        pack.sections = [
            AdaptedSection(id=f"S{i + 1}", index=i, heading_en=s.heading_en, source_paragraphs=s.paragraphs)
            for i, s in enumerate(sections)
        ]
        pack.source_chars = len(pack.source_text)
        pack.progress.append("segment")
        pack.stage = "adapt"
        await store.save_lesson(pack)

        semaphore = asyncio.Semaphore(max(1, settings.max_concurrency))

        async def guarded(coro_fn, *args):
            async with semaphore:
                await coro_fn(*args)

        await asyncio.gather(*(guarded(_adapt_section, pack, sec, provider, settings, usage, store) for sec in pack.sections))
        pack.progress.append("adapt")

        if not settings.skip_verify:
            pack.stage = "verify"
            await store.save_lesson(pack)
            await asyncio.gather(*(guarded(_verify_section, pack, sec, verify_provider, usage, store) for sec in pack.sections))
            pack.progress.append("verify")

        pack.stage = "enrich"
        await store.save_lesson(pack)
        enrich: EnrichOutput = await provider.structured(
            system=enrich_system(pack.language, pack.reading_level),
            user=enrich_user(pack.title, _section_tuples(pack)),
            schema=EnrichOutput,
            effort="medium",
            usage=usage,
        )
        pack.summary = enrich.summary
        pack.examples = enrich.examples
        pack.practice_mcqs = [q for q in enrich.practice_mcqs if len(q.options) >= 2 and 0 <= q.answer_index < len(q.options)]
        pack.practice_short = enrich.practice_short
        pack.glossary = merge_glossary(pack.sections)
        pack.progress.append("enrich")

        pack.stage = "assess"
        await store.save_lesson(pack)
        assess: AssessOutput = await provider.structured(
            system=assess_system(pack.language),
            user=assess_user(pack.title, _section_tuples(pack)),
            schema=AssessOutput,
            effort="medium",
            usage=usage,
        )
        pack.study_pairs = [
            p for p in assess.pairs
            if len(p.before.options) >= 2 and len(p.after.options) >= 2
            and 0 <= p.before.answer_index < len(p.before.options)
            and 0 <= p.after.answer_index < len(p.after.options)
        ]
        pack.progress.append("assess")

        pack.status = "ready"
        pack.stage = "done"
    except Exception as exc:  # noqa: BLE001 - report every failure on the lesson itself
        log.exception("pipeline failed for lesson %s", lesson_id)
        pack.status = "failed"
        pack.error = f"{type(exc).__name__}: {exc}"
    finally:
        usd, inr = estimate_cost(provider.model, usage, settings.usd_to_inr)
        pack.usage = Usage(
            calls=usage.calls,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cache_read_tokens=usage.cache_read_tokens,
            estimated_usd=usd,
            estimated_inr=inr,
            seconds=round(time.time() - started, 1),
        )
        await store.save_lesson(pack)
    return pack
