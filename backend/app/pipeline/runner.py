"""Orchestrates the pipeline for one lesson, saving after every stage and every section so the
learner can start reading while the rest is still being written.

Stages: segment (deterministic) -> adapt (model, per section; masking before, checks and unmasking
after, one retry naming the failed checks) -> review (a second, cheaper model flags rung-1
sentences the source does not support) -> items (model, per section: an English item, its Hindi
twin and a sibling per concept) -> answerability (the second model answers each item from its
paragraphs alone) -> done. Every failure is written on the lesson and can be retried.

The work is done in units: one unit is the segmentation, or one batch of up to max_concurrency
sections at one stage. The pack on disk records which units are done (pack.stage, pack.progress,
section.status, section.done), so a run can stop after any unit and another process can continue
from the saved pack. A long-lived server runs the units back to back in a background task; on a
serverless host the open lesson page asks for a few units per request (see run_lesson's budget).
"""
from __future__ import annotations

import asyncio
import logging
import time

from ..config import MODEL_PRICES_USD_PER_MTOK, Settings
from ..glossary import Glossary, normalise
from ..llm import LLMProvider, UsageCounter, make_provider
from ..prompts import adapt_system, adapt_user, items_system, items_user, review_system, review_user, answerability_system, answerability_user
from ..schemas import AnswerabilityOutput, AdaptOutput, Checks, Gloss, Item, ItemsOutput, LessonPack, MaskSpanModel, PackStats, Paragraph, ParagraphOut, ReviewFlag, ReviewOutput, Section, TermUse, Usage
from ..storage import Store
from .checks import check_paragraph
from .items import InvalidItem, build_item
from .mask import MaskSpan, apply_spans, mask, unmask
from .segment import segment

log = logging.getLogger("samajh.pipeline")

STAGES = ["segment", "adapt", "review", "items", "answerability"]
LEASE_SECONDS = 240.0  # longer than any one unit; an abandoned lease (a killed process) expires after this


class LessonBusy(Exception):
    """Another process holds the lease on this lesson right now."""


def estimate_cost(model: str, usage: UsageCounter, usd_to_inr: float) -> tuple[float, float]:
    price_in, price_out = MODEL_PRICES_USD_PER_MTOK.get(model, (0.0, 0.0))
    # Cache reads are billed at roughly 10% of the input price.
    uncached = max(usage.input_tokens - usage.cache_read_tokens, 0)
    usd = (uncached * price_in + usage.cache_read_tokens * price_in * 0.1 + usage.output_tokens * price_out) / 1_000_000
    return round(usd, 4), round(usd * usd_to_inr, 2)


# ------------------------------------------------------------------ segment + mask


def build_sections(text: str, max_sections: int = 12) -> list[Section]:
    """Segment the chapter and mask every paragraph. Paragraph ids (P1..Pn) and mask tokens
    ([[K1]]..) are numbered across the whole chapter so nothing is ambiguous inside one prompt."""
    sections: list[Section] = []
    pid = 0
    token_index = 1
    for i, raw in enumerate(segment(text, max_sections=max_sections)):
        sec = Section(id=f"S{i + 1}", index=i, heading_en=raw.heading_en)
        for j, para in enumerate(raw.paragraphs):
            pid += 1
            _, spans = mask(para, start_index=token_index)
            token_index += len(spans)
            sec.paragraphs.append(
                Paragraph(id=f"P{pid}", section_id=sec.id, index=j, source=para, masks=[MaskSpanModel(**sp.as_dict()) for sp in spans])
            )
        sections.append(sec)
    return sections


def spans_of(p: Paragraph) -> list[MaskSpan]:
    return [MaskSpan(token=m.token, text=m.text, kind=m.kind) for m in p.masks]


def masked_source(p: Paragraph) -> str:
    start = int(p.masks[0].token[3:-2]) if p.masks else 1
    return mask(p.source, start_index=start)[0]


# ------------------------------------------------------------------------- adapt


def apply_adaptation(p: Paragraph, out: ParagraphOut, glossary: Glossary) -> None:
    """Unmask the two rungs and record the terms and glosses the model reported."""
    spans = spans_of(p)
    p.r1 = unmask(out.r1_hindi.strip(), spans)
    p.r2 = unmask(out.r2_simple_english.strip(), spans)
    terms: dict[str, TermUse] = {}
    for t in out.terms_used:
        en, hi = t.en.strip(), t.hi.strip()
        if not en or not hi:
            continue
        curated = glossary.get(en)
        official = curated is not None and curated.hi == hi
        terms.setdefault(normalise(en), TermUse(en=en, hi=hi, official=official))
    p.terms = list(terms.values())
    p.glosses = [Gloss(word=g.word.strip(), hi=g.hi.strip()) for g in out.glosses if g.word.strip() and g.hi.strip()]


def _failures(p: Paragraph, po: ParagraphOut, glossary: Glossary) -> list[str]:
    return check_paragraph(p.source, masked_source(p), spans_of(p), po.r1_hindi.strip(), po.r2_simple_english.strip(), glossary)


async def adapt_section(pack: LessonPack, sec: Section, provider: LLMProvider, settings: Settings, glossary: Glossary, usage: UsageCounter, store: Store) -> None:
    paragraphs = [(p.id, masked_source(p)) for p in sec.paragraphs]
    terms = glossary.terms_in("\n".join(p.source for p in sec.paragraphs))
    system = adapt_system()
    try:
        out: AdaptOutput = await provider.structured(system=system, user=adapt_user(pack.title, sec.heading_en, terms, paragraphs), schema=AdaptOutput, effort=settings.effort, usage=usage)
        by_id = {po.id.strip(): po for po in out.paragraphs}
        failures = {p.id: (_failures(p, by_id[p.id], glossary) if p.id in by_id else ["paragraph missing from output"]) for p in sec.paragraphs}
        failing = {pid: names for pid, names in failures.items() if names}
        if failing:
            # One retry for the whole section with the failed checks named; keep whichever attempt is better per paragraph.
            log.warning("section %s: %d paragraph(s) failed checks, retrying once: %s", sec.id, len(failing), failing)
            out2: AdaptOutput = await provider.structured(system=system, user=adapt_user(pack.title, sec.heading_en, terms, paragraphs, failures=failing), schema=AdaptOutput, effort=settings.effort, usage=usage)
            by_id2 = {po.id.strip(): po for po in out2.paragraphs}
            for p in sec.paragraphs:
                if p.id not in failing:
                    continue
                po2 = by_id2.get(p.id)
                failures2 = _failures(p, po2, glossary) if po2 else ["paragraph missing from output"]
                if po2 and len(failures2) <= len(failures[p.id]):
                    by_id[p.id] = po2
                    failures[p.id] = failures2
        for p in sec.paragraphs:
            po = by_id.get(p.id)
            names = failures[p.id]
            attempts = 2 if p.id in failing else 1
            if po is None:
                p.checks = Checks(status="failed", failures=names, attempts=attempts)
                continue
            apply_adaptation(p, po, glossary)
            if not names:
                p.checks = Checks(status="retried" if attempts == 2 else "ok", attempts=attempts)
            else:
                p.checks = Checks(status="needs_review", failures=names, attempts=attempts)
        sec.heading_hi = out.heading_hi.strip() or sec.heading_en
        sec.status = "ready"
    except Exception as exc:  # noqa: BLE001 - one bad section must not sink the chapter
        log.exception("section %s failed", sec.id)
        sec.status = "failed"
        sec.error = f"{type(exc).__name__}: {exc}"
        for p in sec.paragraphs:
            p.checks = Checks(status="failed", failures=[sec.error], attempts=1)
    await store.save_lesson(pack)


# ------------------------------------------------------------------------ review


async def review_section(pack: LessonPack, sec: Section, provider: LLMProvider, usage: UsageCounter, store: Store) -> None:
    """Second-model pass. Flags are attached to paragraphs; a failed review never fails the chapter."""
    paragraphs = [(p.id, masked_source(p), apply_spans(p.r1, spans_of(p))) for p in sec.paragraphs if p.r1]
    if not paragraphs:
        return
    try:
        out: ReviewOutput = await provider.structured(
            system=review_system(), user=review_user(pack.title, sec.heading_en, paragraphs), schema=ReviewOutput, effort="low", max_tokens=4000, usage=usage
        )
        by_id = {p.id: p for p in sec.paragraphs}
        for p in sec.paragraphs:
            p.review_flags = []
        for flag in out.flags:
            p = by_id.get(flag.paragraph_id.strip())
            text = unmask(flag.text.strip(), spans_of(p)) if p else ""
            if p is None or not text:
                continue
            kind = "missing" if flag.kind.strip().lower().startswith("miss") else "unsupported"
            p.review_flags.append(ReviewFlag(kind=kind, text=text, note=flag.note.strip()))
    except Exception as exc:  # noqa: BLE001
        log.exception("review of section %s failed", sec.id)
        sec.error = f"review: {type(exc).__name__}: {exc}"
    await store.save_lesson(pack)


# ------------------------------------------------------------------------- items


async def items_section(pack: LessonPack, sec: Section, provider: LLMProvider, settings: Settings, glossary: Glossary, usage: UsageCounter, store: Store) -> list[Item]:
    order = [p.id for p in pack.paragraphs()]
    earlier = [(p.id, " ".join(p.source.split()[:12]) + " ...") for s_ in pack.sections if s_.index < sec.index for p in s_.paragraphs]
    paragraphs = [(p.id, masked_source(p), apply_spans(p.r1, spans_of(p))) for p in sec.paragraphs if p.r1]
    if not paragraphs:
        return []
    terms = glossary.terms_in("\n".join(p.source for p in sec.paragraphs))
    try:
        out: ItemsOutput = await provider.structured(
            system=items_system(), user=items_user(pack.title, sec.heading_en, earlier, terms, paragraphs), schema=ItemsOutput, effort=settings.effort, usage=usage
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("items for section %s failed", sec.id)
        sec.error = f"items: {type(exc).__name__}: {exc}"
        return []
    items: list[Item] = []
    for raw in out.items:
        try:
            item = build_item(raw, sec, order, number=0)
        except InvalidItem as exc:
            log.warning("section %s: dropped item '%s': %s", sec.id, raw.concept, exc)
            continue
        spans = [sp for p in sec.paragraphs for sp in spans_of(p)]
        for text in (item.en, item.hi, item.sibling):
            text.stem = unmask(text.stem, spans)
            text.options = [unmask(o, spans) for o in text.options]
            text.explanation = unmask(text.explanation, spans)
        items.append(item)
    return items


# ---------------------------------------------------------------- answerability


async def answerability_section(pack: LessonPack, sec: Section, provider: LLMProvider, usage: UsageCounter, store: Store) -> None:
    """A second model answers each item from its paragraphs alone. An item it cannot answer, or
    answers differently from the key, is flagged and kept out of the check loop; a teacher sees it."""
    items = [it for it in pack.items if it.section_id == sec.id]
    if not items:
        return
    by_id = {p.id: p for p in pack.paragraphs()}
    payload = [(it.id, " ".join(by_id[pid].source for pid in it.paragraph_ids if pid in by_id), it.en.stem, it.en.options) for it in items]
    try:
        out: AnswerabilityOutput = await provider.structured(system=answerability_system(), user=answerability_user(pack.title, payload), schema=AnswerabilityOutput, effort="low", usage=usage)
    except Exception as exc:  # noqa: BLE001
        log.exception("answerability for section %s failed", sec.id)
        sec.error = f"answerability: {type(exc).__name__}: {exc}"
        for it in items:
            it.answerability = "skipped"
        await store.save_lesson(pack)
        return
    answers = {a.item_id.strip(): a for a in out.answers}
    for it in items:
        a = answers.get(it.id)
        if a is None:
            it.answerability = "skipped"
            continue
        note = f": {a.note.strip()}" if a.note.strip() else ""
        if not a.answerable:
            it.answerability = "flagged"
            it.problems.append(f"answerability: not answerable from its paragraphs{note}")
        elif a.answer_index != it.answer_index:
            picked = "ABCD"[a.answer_index] if 0 <= a.answer_index < 4 else str(a.answer_index)
            it.answerability = "flagged"
            it.problems.append(f"answerability: a reader of the paragraphs picked {picked}, the key is {'ABCD'[it.answer_index]}{note}")
        else:
            it.answerability = "ok"
    await store.save_lesson(pack)


# ------------------------------------------------------------------- aggregate


def merge_terms(pack: LessonPack) -> list[TermUse]:
    seen: dict[str, TermUse] = {}
    for p in pack.paragraphs():
        for t in p.terms:
            key = normalise(t.en)
            if key not in seen or (t.official and not seen[key].official):
                seen[key] = t
    return sorted(seen.values(), key=lambda t: t.en.lower())


def compute_stats(pack: LessonPack) -> PackStats:
    paras = pack.paragraphs()
    return PackStats(
        paragraphs=len(paras),
        checks_ok_first_try=sum(1 for p in paras if p.checks.status == "ok"),
        checks_ok_after_retry=sum(1 for p in paras if p.checks.status == "retried"),
        needs_review=sum(1 for p in paras if p.checks.status in {"needs_review", "failed"} and "1" not in p.teacher),
        review_flags=sum(len(p.review_flags) for p in paras),
        unofficial_terms=sum(1 for t in pack.glossary if not t.official),
        items=len(pack.items),
        teacher_reviewed=sum(1 for p in paras if p.teacher),
        teacher_corrected=sum(1 for p in paras if any(m.corrected for m in p.teacher.values())),
        items_flagged=sum(1 for it in pack.items if it.answerability == "flagged"),
    )


# ------------------------------------------------------------------------ driver


def stages_for(settings: Settings) -> list[str]:
    return [s for s in STAGES if not (settings.skip_review and s in {"review", "answerability"})]


def _begin(pack: LessonPack, provider: LLMProvider, review_provider: LLMProvider) -> None:
    """A fresh start, or a retry: everything is written again from the top."""
    pack.status = "processing"
    pack.stage = "segment"
    pack.progress = []
    pack.stage_seconds = {}
    pack.error = None
    pack.sections = []
    pack.items = []
    pack.glossary = []
    pack.usage = Usage()
    pack.stats = PackStats()
    pack.model = provider.model
    pack.review_model = review_provider.model
    pack.provider = provider.name


def _finish_stage(pack: LessonPack, stages: list[str]) -> None:
    pack.progress.append(pack.stage)
    later = stages[stages.index(pack.stage) + 1:] if pack.stage in stages else []
    if later:
        pack.stage = later[0]
    else:
        pack.stage = "done"
        pack.status = "ready"


def _pending(pack: LessonPack, stage: str, limit: int) -> list[Section]:
    return [s for s in pack.sections if s.status == "ready" and stage not in s.done][: max(1, limit)]


async def run_unit(
    pack: LessonPack,
    store: Store,
    settings: Settings,
    provider: LLMProvider,
    glossary: Glossary,
    review_provider: LLMProvider,
    usage: UsageCounter,
) -> None:
    """Does the next unit of work for the pack's current stage and moves the stage on when the
    stage has nothing left. The caller saves the pack afterwards."""
    stages = stages_for(settings)
    stage = pack.stage
    if stage == "segment":
        pack.sections = build_sections(pack.source_text, max_sections=settings.max_sections)
        pack.source_chars = len(pack.source_text)
        if not pack.sections:
            raise ValueError("No readable text found in this chapter")
        _finish_stage(pack, stages)
    elif stage == "adapt":
        batch = [s for s in pack.sections if s.status == "pending"][: max(1, settings.max_concurrency)]
        if batch:
            await asyncio.gather(*(adapt_section(pack, s, provider, settings, glossary, usage, store) for s in batch))
            return
        if all(s.status == "failed" for s in pack.sections):
            raise RuntimeError(pack.sections[0].error or "every section failed")
        pack.glossary = merge_terms(pack)
        _finish_stage(pack, stages)
    elif stage == "review":
        batch = _pending(pack, stage, settings.max_concurrency)
        if batch:
            await asyncio.gather(*(review_section(pack, s, review_provider, usage, store) for s in batch))
            for s in batch:
                s.done.append(stage)
            return
        _finish_stage(pack, stages)
    elif stage == "items":
        batch = _pending(pack, stage, settings.max_concurrency)
        if batch:
            groups = await asyncio.gather(*(items_section(pack, s, provider, settings, glossary, usage, store) for s in batch))
            for s, group in zip(batch, groups):
                for item in group:
                    item.id = f"I{len(pack.items) + 1}"
                    pack.items.append(item)
                s.done.append(stage)
            return
        _finish_stage(pack, stages)
    elif stage == "answerability":
        batch = _pending(pack, stage, settings.max_concurrency)
        if batch:
            await asyncio.gather(*(answerability_section(pack, s, review_provider, usage, store) for s in batch))
            for s in batch:
                s.done.append(stage)
            return
        _finish_stage(pack, stages)
    else:  # a pack saved mid-run by an older version with a stage name this version does not know
        pack.stage = "done"
        pack.status = "ready"


def _account(pack: LessonPack, usage: UsageCounter, seconds: float, stage: str, model: str, settings: Settings) -> tuple[float, float]:
    """Adds one unit's model usage to the pack's running totals; returns the unit's estimated cost."""
    unit_usd, unit_inr = estimate_cost(model, usage, settings.usd_to_inr)
    total = UsageCounter(
        calls=pack.usage.calls + usage.calls,
        input_tokens=pack.usage.input_tokens + usage.input_tokens,
        output_tokens=pack.usage.output_tokens + usage.output_tokens,
        cache_read_tokens=pack.usage.cache_read_tokens + usage.cache_read_tokens,
    )
    usd, inr = estimate_cost(model, total, settings.usd_to_inr)
    pack.usage = Usage(
        calls=total.calls,
        input_tokens=total.input_tokens,
        output_tokens=total.output_tokens,
        cache_read_tokens=total.cache_read_tokens,
        estimated_usd=usd,
        estimated_inr=inr,
        seconds=round(pack.usage.seconds + seconds, 1),
    )
    pack.stage_seconds[stage] = round(pack.stage_seconds.get(stage, 0.0) + seconds, 1)
    return unit_usd, unit_inr


async def run_lesson(
    lesson_id: str,
    store: Store,
    settings: Settings,
    provider: LLMProvider | None = None,
    glossary: Glossary | None = None,
    review_provider: LLMProvider | None = None,
    *,
    budget_seconds: float | None = None,
    lease_owner: str | None = None,
) -> LessonPack:
    """Works on a queued or processing lesson until it is ready or failed, or, with a budget, until
    the budget is spent (a new unit is not started once it is). Returns the pack as saved.

    With a lease owner, the run holds the lesson's lease for its duration and raises LessonBusy
    when another process holds it, so the same chapter is never written twice at once.
    """
    pack = await store.get_lesson(lesson_id)
    if pack is None:
        raise KeyError(lesson_id)
    if pack.status not in {"queued", "processing"}:
        return pack
    provider = provider or make_provider(settings)
    if review_provider is None:
        review_provider = provider if provider.name == "mock" else make_provider(settings, model=settings.review_model)
    glossary = glossary or Glossary.load(language=pack.language)
    if lease_owner and not await store.acquire_lease(lesson_id, lease_owner, LEASE_SECONDS):
        raise LessonBusy(lesson_id)
    started = time.time()
    try:
        if pack.status == "queued" or pack.stage == "queued":
            _begin(pack, provider, review_provider)
            await store.save_lesson(pack)
        units = 0
        while pack.status == "processing":
            if units and budget_seconds is not None and time.time() - started >= budget_seconds:
                break  # a call always does at least one unit, so every call makes progress
            units += 1
            if lease_owner and not await store.acquire_lease(lesson_id, lease_owner, LEASE_SECONDS):
                raise LessonBusy(lesson_id)
            usage = UsageCounter()
            stage = pack.stage
            t0 = time.time()
            try:
                await run_unit(pack, store, settings, provider, glossary, review_provider, usage)
            except Exception as exc:  # noqa: BLE001 - report every failure on the lesson itself
                log.exception("pipeline failed for lesson %s at stage %s", lesson_id, stage)
                pack.status = "failed"
                pack.error = f"{type(exc).__name__}: {exc}"
            finally:
                usd, inr = _account(pack, usage, time.time() - t0, stage, provider.model, settings)
                pack.stats = compute_stats(pack)
                await store.save_lesson(pack)
                await store.add_spend(calls=usage.calls, input_tokens=usage.input_tokens, output_tokens=usage.output_tokens, usd=usd, inr=inr)
    finally:
        if lease_owner:
            await store.release_lease(lesson_id, lease_owner)
    return pack


async def run_pipeline(
    lesson_id: str,
    store: Store,
    settings: Settings,
    provider: LLMProvider | None = None,
    glossary: Glossary | None = None,
    review_provider: LLMProvider | None = None,
) -> LessonPack:
    """Runs a lesson to the end in this process."""
    return await run_lesson(lesson_id, store, settings, provider, glossary, review_provider)
