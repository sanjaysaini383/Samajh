# Samajh — Architecture

## 1. Goals that shaped the design

| Goal | Design decision |
|---|---|
| Faithful to the textbook, never "creative" | Structured outputs with explicit fidelity rules; paragraph-aligned output; second-pass verifier; source always one tap away |
| Keeps exam vocabulary | Prompt rule: technical terms stay in English, transliteration + meaning at first use; glossary merged per chapter |
| Works on a low-end phone, offline | No-framework PWA (~60 KB of JS/CSS), Lesson Pack ≈ 50 KB JSON cached in IndexedDB, on-device TTS/STT |
| Measurable | Study Mode generates matched before/after MCQ pairs and records accuracy, time and confidence |
| Cheap enough for a state board | One generation per chapter (not per learner), cached system prompts, cheaper verifier model optional, Batch API for bulk |
| Demoable and testable without keys | Provider interface with a deterministic mock; hand-checked Hindi reference pack seeded at startup |

## 2. Components

```
┌──────────────────────────── PWA (frontend/) ────────────────────────────┐
│ app.js  routing, views, Study Mode, chat     speech.js  Web Speech TTS/STT │
│ api.js  fetch + SSE client                   store.js   IndexedDB + prefs   │
│ i18n.js UI strings (en, hi)                  sw.js      app-shell cache     │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ HTTPS / JSON / SSE
┌───────────────────────────────▼───────────────── FastAPI (backend/app) ─┐
│ main.py      routes, upload, background tasks, static hosting            │
│ pipeline/    extract → segment → runner (adapt, verify, enrich, assess)  │
│ tutor.py     context builder + streaming answer                           │
│ llm/         LLMProvider interface: AnthropicProvider | MockProvider      │
│ storage.py   SQLite: lessons(JSON doc), quiz_results(rows)                │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ anthropic SDK (messages.parse / stream)
                         Claude Opus 5.5 (configurable)
```

## 3. The pipeline, stage by stage

1. **Extract.** PDF text via `pypdf`; TXT/MD decoded; photos transcribed by Claude vision (OCR prompt). `clean_text` de-hyphenates line breaks, drops page numbers and rebuilds paragraphs from line-broken PDF output using line-length heuristics.
2. **Segment.** Headings are detected (short, no terminal punctuation, title-like). Sections are capped at ~350 words; oversized sections are split into parts, and the smallest adjacent sections are merged until the section budget (12) is met. Each section keeps its list of source paragraphs.
3. **Adapt** (per section, parallel with a semaphore). One structured call returns `heading`, `adapted_paragraphs` (exactly one per source paragraph) and `key_terms`. If the paragraph counts differ, the call is retried once with an explicit reminder; alignment powers *Show English*.
4. **Verify** (per section, parallel). A bilingual examiner prompt returns `fidelity` (0-1), `flagged_sentences` (quoted verbatim so the UI can highlight them), `missing_points`, `added_points`. Runs on `SAMAJH_VERIFY_MODEL`, which can be cheaper. Can be skipped.
5. **Enrich** (whole chapter). Summary (5 bullets), worked examples, 5 MCQs with concept tags, 3 short questions. Questions must be answerable from the chapter alone.
6. **Assess** (whole chapter). Five matched pairs: an English MCQ on the source and a target-language MCQ on the adaptation testing the same concept with a different surface form.

The pack is saved after every stage and after every section, so the UI shows progress and the learner can start reading before the quiz is ready. Failures are written to the pack (`status=failed`, `error`) and can be retried.

## 4. GenAI usage details

* **Model.** Default `claude-opus-5-5`; thinking left adaptive (the model default), depth controlled with `output_config.effort` (`medium` for adaptation and enrichment, `low` for the verifier and the tutor).
* **Structured outputs.** `client.messages.parse(..., output_format=PydanticModel)`; the schema is validated server- and client-side. Schemas avoid constraints that structured outputs reject.
* **Prompt caching.** The stable system prompt carries `cache_control`; per-call content lives in the user turn. For a 12-section chapter the adapt and verify system prompts are reused 12 times each.
* **Refusals.** `stop_reason == "refusal"` is surfaced as `LLMRefusal` and reported on the lesson; nothing is silently retried on another model.
* **Tutor.** Streamed with `messages.stream`; the system prompt contains the adapted sections (ids `S1..Sn`), the English source while a character budget allows, the summary, and the learner's recently-wrong concepts from the results table. The model is told to answer only from the chapter, cite `[Sn]`, and end with one check question.
* **Costs.** Token usage is accumulated per pack and converted with a small price table; the estimate is shown in the UI. Typical: 14 calls, ~₹25-35 per 1,000-word chapter on Opus 5.5.

## 5. Data model

`LessonPack` (stored as one JSON document): metadata (language, level, status, stage, progress, model, usage) + `source_text` + `sections[]` (`heading_en`, `heading`, `source_paragraphs[]`, `adapted_paragraphs[]`, `key_terms[]`, `fidelity`, flags) + `summary[]`, `examples[]`, `practice_mcqs[]`, `practice_short[]`, `glossary[]`, `study_pairs[]`.

`quiz_results` (rows): `attempt_id, lesson_id, participant, mode(before|after|practice), question_id, concept, correct, time_ms, confidence, created_at`. The before/after report is a `GROUP BY mode` over these rows; `weak_concepts` is the set of concepts with a wrong answer, newest first.

## 6. Offline and low-end devices

* App shell cached by the service worker (stale-while-revalidate); API calls are network-only and the app falls back to IndexedDB for packs.
* A pack is saved to IndexedDB the first time it is opened in `ready` state; the list view merges server and offline packs and marks what is saved.
* Audio uses `speechSynthesis` with the language's BCP-47 tag (`hi-IN`), sentence-chunked for reliability; voice input uses `SpeechRecognition` where available. Both are free and run on the device. Languages without an on-device voice can use a server TTS provider (Bhashini / Sarvam) behind the same interface.
* No framework, no build step, system fonts (Android ships Noto Sans Devanagari). Text size, contrast and spacing are user-adjustable and persisted.

## 7. Security and privacy

* No accounts, no names; an optional anonymous participant code (≤12 chars) for the pilot.
* Uploads are capped at 10 MB and chapter text at 80k characters; file types are whitelisted; image OCR goes through the model, not through a shell tool.
* API keys live only in `backend/.env` (git-ignored) or the `ant auth` profile; the frontend never sees them.
* CORS is open for the prototype; lock it to the deployed origin in production.

## 8. Scaling path

1. **Generate once, serve many.** A syllabus (say NCERT Class 9-12 Science, Hindi) is ~150 chapters ≈ ₹5k of one-time generation; packs are static JSON that a CDN or a school's local server can serve to every learner at no inference cost. Only the tutor needs live inference, at `low` effort.
2. **Batch API** for bulk generation at 50% cost; **Haiku 5.5** for the verifier and tutor if budgets are tight.
3. **Storage.** SQLite is enough for a pilot; the `Store` class is the single seam to swap in Postgres.
4. **Stateless API** behind a load balancer; background tasks move to a queue (e.g. Redis/RQ) when there are many simultaneous uploads.
5. **Teacher review mode.** Flagged sentences become a review queue; an approved pack is frozen and distributed to a class.
