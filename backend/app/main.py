"""Samajh API + static frontend host.

Run:  uvicorn app.main:app --reload --port 8000   (from the backend/ folder)
Open: http://localhost:8000
"""
from __future__ import annotations

import asyncio
import secrets
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .config import FRONTEND_DIR, LANGUAGES, SAMPLE_DIR, Settings, get_settings
from .glossary import Glossary, normalise
from .llm import LLMError, LLMRefusal, UsageCounter, make_provider
from .pipeline.extract import clean_text, extract_text, guess_title
from .pipeline.checks import check_paragraph
from .pipeline.mask import apply_spans
from .pipeline.runner import LessonBusy, estimate_cost, compute_stats, masked_source, run_lesson, spans_of
from .schemas import ApproveTermRequest, AskRequest, CreateLessonRequest, LessonPack, ReviewRequest, SubmitEventsRequest, TeacherMark
from .storage import Store, load_lesson_json, new_lesson_id, now_iso
from .tutor import answer_stream


class RevalidatedStaticFiles(StaticFiles):
    """Static files that browsers must revalidate on every use.

    Without a Cache-Control header a browser may treat a stylesheet or module as fresh for a
    while (heuristic caching), so a redeploy shows new markup with old styles. no-cache keeps
    the ETag/304 path, which is cheap, and the service worker still provides offline copies.
    """

    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response

log = logging.getLogger("samajh")
MIN_TEXT_CHARS = 200
MAX_TEXT_CHARS = 80_000
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


def list_samples() -> list[dict]:
    samples = []
    for path in sorted(SAMPLE_DIR.glob("*.en.txt")):
        text = path.read_text(encoding="utf-8")
        samples.append(
            {
                "id": path.name.replace(".en.txt", ""),
                "title": guess_title(text, path.stem),
                "words": len(text.split()),
                "preview": " ".join(text.split()[:40]) + " ...",
            }
        )
    return samples


def read_sample(sample_id: str) -> str:
    safe = "".join(ch for ch in sample_id if ch.isalnum() or ch in "-_")
    path = SAMPLE_DIR / f"{safe}.en.txt"
    if not path.exists():
        raise HTTPException(404, f"Unknown sample '{sample_id}'")
    return path.read_text(encoding="utf-8")


async def seed_sample_packs(store: Store) -> None:
    """Load hand-authored Lesson Packs so the app demos without credentials."""
    for path in sorted(SAMPLE_DIR.glob("lesson_pack_*.json")):
        try:
            pack = load_lesson_json(path)
        except Exception as exc:  # noqa: BLE001
            log.warning("could not load sample pack %s: %s", path.name, exc)
            continue
        pack.is_sample = True
        existing = await store.get_lesson(pack.id)
        if existing is not None and any(p.teacher for p in existing.paragraphs()):
            continue  # a teacher has reviewed or corrected it; keep their work across restarts
        if existing is None or existing.provider == "reference":
            await store.save_lesson(pack)
            log.info("seeded sample lesson pack %s (%s)", pack.id, pack.title)


def create_app(settings: Settings | None = None, store: Store | None = None) -> FastAPI:
    settings = settings or get_settings()
    store = store or Store(settings.database_url or settings.db_path)

    init_lock = asyncio.Lock()

    async def init_state(app: FastAPI) -> None:
        """Opens the store, seeds the sample packs and loads the glossaries. Runs once: from the
        lifespan on a normal server, or from the first request on a host that skips lifespans."""
        async with init_lock:
            if getattr(app.state, "ready", False):
                return
            logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
            await store.init()
            await seed_sample_packs(store)
            app.state.settings = settings
            app.state.store = store
            app.state.provider = make_provider(settings)
            app.state.review_provider = app.state.provider if settings.provider == "mock" else make_provider(settings, model=settings.review_model)
            glossaries: dict[str, Glossary] = {}
            for code in LANGUAGES:
                g = Glossary.load(path=settings.glossary_dir / f"{code}.csv", language=code)
                g.restore(await store.list_approvals(code))
                glossaries[code] = g
            app.state.glossaries = glossaries
            app.state.tasks = set()
            app.state.owner = f"server-{secrets.token_hex(4)}"
            if settings.provider == "mock":
                log.warning("LLM_PROVIDER=mock: the pipeline runs with placeholder content. Put GEMINI_API_KEY (Google AI Studio) or ANTHROPIC_API_KEY in backend/.env for real output.")
            else:
                log.info("LLM provider: %s, model=%s, review_model=%s, effort=%s, max_concurrency=%d", settings.provider, settings.model, settings.review_model, settings.effort, settings.max_concurrency)
            log.info("storage: %s; generation: %s", store.kind, settings.generation)
            app.state.ready = True

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await init_state(app)
        yield
        for task in list(app.state.tasks):
            task.cancel()

    app = FastAPI(title="Samajh API", version="0.2.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def ensure_ready(request: Request, call_next):
        if not getattr(app.state, "ready", False):
            await init_state(app)
        return await call_next(request)

    def _schedule(coro) -> None:
        task = asyncio.create_task(coro)
        app.state.tasks.add(task)
        task.add_done_callback(app.state.tasks.discard)

    async def _work(pack_id: str, language: str) -> None:
        try:
            await run_lesson(pack_id, store, settings, provider=app.state.provider, glossary=app.state.glossaries[language], review_provider=app.state.review_provider, lease_owner=app.state.owner)
        except LessonBusy:
            log.warning("lesson %s is being written by another process", pack_id)

    def _run(pack_id: str, language: str) -> None:
        """Server mode: the chapter is written in a background task here. Client mode (a serverless
        host): nothing happens until the open lesson page asks for the next piece of work (/step)."""
        if settings.generation == "server":
            _schedule(_work(pack_id, language))

    # Generation endpoints spend money. With SAMAJH_API_TOKEN set, they need the X-Samajh-Token
    # header; with SAMAJH_DAILY_BUDGET_INR set, they stop for the day once the estimate reaches it.
    async def spend_gate(request: Request) -> None:
        if settings.api_token:
            given = request.headers.get("x-samajh-token", "")
            if not secrets.compare_digest(given.encode(), settings.api_token.encode()):
                raise HTTPException(401, "This server needs a token for generation. Set it under Settings on the home page.")
        if settings.daily_budget_inr > 0:
            spent = (await store.spend_today())["inr"]
            if spent >= settings.daily_budget_inr:
                raise HTTPException(429, f"Daily budget reached: INR {spent:.2f} of {settings.daily_budget_inr:.2f} spent today (UTC). Try again tomorrow or raise SAMAJH_DAILY_BUDGET_INR.")

    async def _start_lesson(title: str, text: str, language: str) -> LessonPack:
        if language not in LANGUAGES:
            raise HTTPException(400, f"Unsupported language '{language}'")
        text = clean_text(text)
        if len(text) < MIN_TEXT_CHARS:
            raise HTTPException(400, f"Chapter text is too short ({len(text)} chars); paste at least {MIN_TEXT_CHARS}")
        if len(text) > MAX_TEXT_CHARS:
            raise HTTPException(400, f"Chapter text is too long ({len(text)} chars); the prototype caps at {MAX_TEXT_CHARS}. Split it into two.")
        pack = LessonPack(
            id=new_lesson_id(),
            title=(title or guess_title(text)).strip()[:120],
            language=language,
            created_at=now_iso(),
            source_text=text,
            source_chars=len(text),
            provider=settings.provider,
            model=settings.model if settings.provider != "mock" else "mock-model",
            review_model=settings.review_model if settings.provider != "mock" else "mock-model",
        )
        await store.save_lesson(pack)
        _run(pack.id, language)
        return pack

    # ------------------------------------------------------------------ meta
    @app.get("/api/health")
    async def health():
        return {"status": "ok", "provider": settings.provider, "model": settings.model, "review_model": settings.review_model, "storage": store.kind, "generation": settings.generation}

    @app.get("/api/config")
    async def config():
        return {
            "provider": settings.provider,
            "model": settings.model,
            "review_model": settings.review_model,
            "languages": [{"code": k, **v, "glossary_terms": len(app.state.glossaries[k])} for k, v in LANGUAGES.items()],
            "limits": {"min_chars": MIN_TEXT_CHARS, "max_chars": MAX_TEXT_CHARS, "max_upload_mb": settings.max_upload_mb},
            "token_required": bool(settings.api_token),
            "generation": settings.generation,
            "step_seconds": settings.step_seconds,
            "storage": store.kind,
            "daily_budget_inr": settings.daily_budget_inr,
            "spent_today": await store.spend_today(),
        }

    @app.get("/api/samples")
    async def samples():
        return list_samples()

    @app.get("/api/glossary")
    async def glossary(lang: str = "hi"):
        if lang not in app.state.glossaries:
            raise HTTPException(404, f"No glossary for '{lang}'")
        g = app.state.glossaries[lang]
        return {"language": lang, "terms": [{"en": t.en, "hi": t.hi, "status": t.status, "source": t.source} for t in g.terms]}

    @app.post("/api/glossary/approve", status_code=201)
    async def approve_term(req: ApproveTermRequest):
        """A teacher accepts a model-proposed pair. It goes to <lang>.approved.csv (a staging file for
        the curated glossary) and matching terms in the given lesson become official."""
        g = app.state.glossaries.get(req.lang)
        if g is None:
            raise HTTPException(404, f"No glossary for '{req.lang}'")
        who = req.reviewer.strip()[:32] or "teacher"
        try:
            term = g.approve(req.en, req.hi, source=f"approved by {who}" + (f" from lesson {req.lesson_id}" if req.lesson_id else ""))
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        await store.add_approval(req.lang, term.en, term.hi, source=term.source, notes=term.notes)
        updated = 0
        if req.lesson_id:
            pack = await store.get_lesson(req.lesson_id)
            if pack is not None:
                for t in [t for p in pack.paragraphs() for t in p.terms] + list(pack.glossary):
                    if not t.official and normalise(t.en) == term.en and t.hi == term.hi:
                        t.official = True
                        updated += 1
                if updated:
                    pack.stats = compute_stats(pack)
                    await store.save_lesson(pack)
        return {"term": {"en": term.en, "hi": term.hi, "status": term.status}, "glossary_terms": len(g), "updated_terms": updated}

    # --------------------------------------------------------------- lessons
    @app.post("/api/lessons", status_code=202, dependencies=[Depends(spend_gate)])
    async def create_lesson(req: CreateLessonRequest):
        text = read_sample(req.sample_id) if req.sample_id else req.text
        pack = await _start_lesson(req.title, text, req.language)
        return {"id": pack.id, "status": pack.status, "title": pack.title}

    @app.post("/api/lessons/upload", status_code=202, dependencies=[Depends(spend_gate)])
    async def upload_lesson(file: UploadFile = File(...), language: str = Form("hi"), title: str = Form("")):
        data = await file.read()  # the bytes are used once for extraction and never stored
        if len(data) > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(413, f"File larger than {settings.max_upload_mb} MB")
        content_type = (file.content_type or "").lower()
        try:
            if content_type in IMAGE_TYPES:
                usage = UsageCounter()
                text = await app.state.provider.ocr_image(data, content_type, usage=usage)
            else:
                text = extract_text(file.filename or "upload.txt", data)
        except LLMRefusal as exc:
            raise HTTPException(422, str(exc)) from exc
        except LLMError as exc:
            raise HTTPException(502, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        pack = await _start_lesson(title or Path(file.filename or "").stem.replace("_", " "), text, language)
        return {"id": pack.id, "status": pack.status, "title": pack.title, "chars": len(text)}

    @app.get("/api/lessons")
    async def list_lessons():
        return [s.model_dump() for s in await store.list_lessons()]

    @app.get("/api/lessons/{lesson_id}")
    async def get_lesson(lesson_id: str, include_source: bool = True):
        pack = await store.get_lesson(lesson_id)
        if pack is None:
            raise HTTPException(404, "Lesson not found")
        data = pack.model_dump()
        if not include_source:
            data["source_text"] = ""
        return data

    @app.delete("/api/lessons/{lesson_id}")
    async def delete_lesson(lesson_id: str):
        is_sample = await store.is_sample(lesson_id)  # works for a row saved by an older version too
        if is_sample is None:
            raise HTTPException(404, "Lesson not found")
        if is_sample:
            raise HTTPException(400, "Sample lessons cannot be deleted")
        await store.delete_lesson(lesson_id)
        return {"deleted": lesson_id}

    @app.post("/api/lessons/{lesson_id}/retry", status_code=202, dependencies=[Depends(spend_gate)])
    async def retry_lesson(lesson_id: str):
        pack = await store.get_lesson(lesson_id)
        if pack is None:
            raise HTTPException(404, "Lesson not found")
        if pack.status == "processing":
            raise HTTPException(409, "Lesson is already processing")
        pack.status = "queued"
        pack.stage = "queued"
        await store.save_lesson(pack)
        _run(pack.id, pack.language)
        return {"id": pack.id, "status": "queued"}

    @app.post("/api/lessons/{lesson_id}/step", dependencies=[Depends(spend_gate)])
    async def step_lesson(lesson_id: str):
        """Does the next pieces of work for a queued or processing lesson, for up to SAMAJH_STEP_SECONDS,
        and says where it stands. The lesson page calls this in a loop when the server cannot keep
        working after it has answered (generation = client). On a server that writes chapters in the
        background the lease is held there and the call just reports busy."""
        pack = await store.get_lesson(lesson_id)
        if pack is None:
            raise HTTPException(404, "Lesson not found")
        busy = False
        if pack.status in {"queued", "processing"}:
            try:
                pack = await run_lesson(
                    lesson_id, store, settings, provider=app.state.provider, glossary=app.state.glossaries[pack.language], review_provider=app.state.review_provider,
                    budget_seconds=settings.step_seconds, lease_owner=f"step-{secrets.token_hex(4)}",
                )
            except LessonBusy:
                busy = True
        return {"id": pack.id, "status": pack.status, "stage": pack.stage, "progress": pack.progress, "busy": busy}

    # ----------------------------------------------------------------- tutor
    @app.post("/api/lessons/{lesson_id}/ask", dependencies=[Depends(spend_gate)])
    async def ask(lesson_id: str, req: AskRequest):
        pack = await store.get_lesson(lesson_id)
        if pack is None:
            raise HTTPException(404, "Lesson not found")
        if not req.question.strip():
            raise HTTPException(400, "Question is empty")
        if not any(p.r1 for p in pack.paragraphs()):
            raise HTTPException(409, "Lesson is not ready yet")
        usage = UsageCounter()

        weak = await store.weak_concepts(pack.id, req.participant)

        async def event_stream():
            try:
                async for chunk in answer_stream(pack, req, store, app.state.provider, settings, usage_out=usage, weak_concepts=weak):
                    yield f"data: {json.dumps({'delta': chunk}, ensure_ascii=False)}\n\n"
                usd, inr = estimate_cost(app.state.provider.model, usage, settings.usd_to_inr)
                await store.add_spend(calls=usage.calls, input_tokens=usage.input_tokens, output_tokens=usage.output_tokens, usd=usd, inr=inr)
                yield f"data: {json.dumps({'done': True, 'usage': usage.__dict__}, ensure_ascii=False)}\n\n"
            except LLMError as exc:
                yield f"data: {json.dumps({'error': str(exc)}, ensure_ascii=False)}\n\n"

        return StreamingResponse(event_stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    # ------------------------------------------------------- learner events
    @app.post("/api/lessons/{lesson_id}/events", status_code=201)
    async def submit_events(lesson_id: str, req: SubmitEventsRequest):
        if await store.get_lesson(lesson_id) is None:
            raise HTTPException(404, "Lesson not found")
        if not req.events:
            raise HTTPException(400, "No events")
        stored = await store.add_events(lesson_id, req)
        return {"stored": stored, "received": len(req.events)}

    @app.get("/api/lessons/{lesson_id}/report")
    async def lesson_report(lesson_id: str):
        if await store.get_lesson(lesson_id) is None:
            raise HTTPException(404, "Lesson not found")
        return await store.report(lesson_id)

    @app.get("/api/report")
    async def global_report():
        return await store.report(None)

    @app.get("/api/report.csv")
    async def report_csv(lesson: str = ""):
        return Response(content=await store.events_csv(lesson or None), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=samajh_events.csv"})

    # ------------------------------------------------------- teacher reviews
    @app.post("/api/lessons/{lesson_id}/reviews", status_code=201)
    async def add_review(lesson_id: str, req: ReviewRequest):
        pack = await store.get_lesson(lesson_id)
        if pack is None:
            raise HTTPException(404, "Lesson not found")
        if pack.paragraph(req.paragraph_id) is None:
            raise HTTPException(400, f"No paragraph {req.paragraph_id} in this lesson")
        if req.rung not in (1, 2):
            raise HTTPException(400, "Only rungs 1 and 2 are generated text")
        review_id = await store.add_review(lesson_id, req)
        p = pack.paragraph(req.paragraph_id)
        mark = TeacherMark(verdict=req.verdict, reviewer=req.reviewer.strip()[:32], at=now_iso())
        if req.apply and req.verdict != "ok" and req.correction.strip():
            # The teacher's text replaces the rung. The checks still run on it, for information:
            # a teacher may drop an equation on purpose, but should see that it happened.
            text = req.correction.strip()
            spans = spans_of(p)
            masked = apply_spans(text, spans)
            r1m = masked if req.rung == 1 else apply_spans(p.r1, spans)
            r2m = masked if req.rung == 2 else apply_spans(p.r2, spans)
            failures = check_paragraph(p.source, masked_source(p), spans, r1m, r2m, app.state.glossaries[pack.language])
            mark.corrected = True
            mark.check_failures = [f for f in failures if f.startswith(f"r{req.rung}:")]
            if req.rung == 1:
                p.r1 = text
            else:
                p.r2 = text
        p.teacher[str(req.rung)] = mark
        pack.stats = compute_stats(pack)
        await store.save_lesson(pack)
        return {"id": review_id, "counts": await store.review_counts(lesson_id), "applied": mark.corrected, "paragraph": p, "stats": pack.stats}

    @app.get("/api/lessons/{lesson_id}/reviews")
    async def list_reviews(lesson_id: str):
        if await store.get_lesson(lesson_id) is None:
            raise HTTPException(404, "Lesson not found")
        return {"reviews": await store.list_reviews(lesson_id), "counts": await store.review_counts(lesson_id)}

    @app.exception_handler(LLMError)
    async def llm_error_handler(_: Request, exc: LLMError):
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    # --------------------------------------------------------------- frontend
    if FRONTEND_DIR.exists():
        app.mount("/", RevalidatedStaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
    return app


app = create_app()
