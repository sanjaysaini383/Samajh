# Architecture

Samajh is a FastAPI backend with a pipeline of model calls wrapped in deterministic code, and a no-framework web app that works offline. This document is the technical reference for the Round 2 prototype. Nothing here describes a feature that is not in the repository.

## 1. Data model

A chapter becomes a **Lesson Pack** (`backend/app/schemas.py`, `LessonPack`), stored as one JSON document per lesson in SQLite.

```
LessonPack
  id, title, language (hi), status (queued|processing|ready|failed), stage, progress[], error
  source_text, source_chars
  sections[]                 Section: id S1.., heading_en, heading_hi, paragraphs[], status, error
    paragraphs[]             Paragraph: id P1.. (chapter-wide), section_id, index
      source                 the original paragraph
      r1                     Hindi explanation, English terms kept beside Hindi forms
      r2                     simplified English with Hindi glosses
      terms[]                TermUse: en, hi, official (true if the pair is in the glossary file)
      glosses[]              Gloss: word, hi (for R2)
      masks[]                MaskSpan: token [[Kn]], text, kind
      checks                 status (ok|retried|needs_review|failed), failures[], attempts
      review_flags[]         ReviewFlag: kind (unsupported|missing), text, note
  items[]                    Item: id I1.., section_id, concept, paragraph_ids[], depends_on,
                             answer_index, en {stem, options[4], explanation}, hi {same shape},
                             sibling {stem, options, explanation}, sibling_answer_index, problems[]
  glossary[]                 every TermUse in the chapter, de-duplicated
  stats                      paragraphs, checks_ok_first_try, checks_ok_after_retry, needs_review,
                             review_flags, unofficial_terms, items
  model, review_model, provider, usage (tokens, calls, estimated cost), stage_seconds, is_sample
```

Learner activity is row data, not part of the pack:

```
events    event_id (client id, unique per lesson), lesson_id, participant (code), phase
          (placement|check|pilot|pilot_reading), concept, item_id, paragraph_id, lang (en|hi),
          correct, ms, rung_before, rung_after, diagnosis (''|language|concept), arm
          (''|samajh|english), ts (device time), created_at (server time)
reviews   lesson_id, paragraph_id, rung (1|2), reviewer (code), verdict (ok|minor|wrong),
          correction, created_at
```

There is no table with a name, an email, a phone number or a device identifier.

## 2. Pipeline

`backend/app/pipeline/runner.py` runs five stages and saves the pack after each so the app can show sections as they finish.

| Stage | Code | Model | What it guarantees |
|---|---|---|---|
| segment | `segment.py`, `build_sections` | none | sections of about 350 words with headings; paragraph ids and mask tokens numbered across the chapter |
| mask | `mask.py` | none | equations (`2H2 + O2 → 2H2O`), physics equations (`v = u + at`, `speed = distance / time`), scientific notation, quantities with units (`20 m/s`), formulae (`H2O`), standalone units and symbols become `[[Kn]]`; `unmask` restores them verbatim; `apply_spans` is the inverse used on hand-written text |
| adapt | `runner.adapt_section`, prompts `adapt_system`/`adapt_user` | Opus 5.5, structured output `AdaptOutput` | one call per section with the section's glossary terms injected; R1 and R2 per paragraph plus the terms and glosses used |
| check | `checks.py`, `check_paragraph` | none | see section 3; one retry per section with the failures named; the better attempt per paragraph is kept |
| review | `runner.review_section`, prompts `review_*` | Haiku 5.5 at low effort, `ReviewOutput` | flags of kind `unsupported` or `missing` attached to the paragraph; a failure here is recorded on the section and does not fail the chapter |
| items | `runner.items_section`, `items.py` | Opus 5.5, `ItemsOutput` | per section: concept, English item, Hindi twin with the same options and key, sibling item, `depends_on`; hard failures (option count, duplicate options, key out of range) reject the item; soft problems (paragraph outside the section, prerequisite not earlier) are repaired and noted in `problems` |
| answerability | `runner.answerability_section`, prompts `answerability_*` | Haiku 5.5 at low effort, `AnswerabilityOutput` | a second model answers every item from its paragraphs only; an item it cannot answer, or answers differently from the key, gets `answerability = "flagged"` with the reason in `problems`; the client keeps flagged items out of placement and the check; a failure here marks the section's items `skipped` |

A teacher's correction (`POST /api/lessons/{id}/reviews` with `apply: true`) replaces `r1` or `r2`, is masked and run through `check_paragraph`, and is stored as a `TeacherMark` on the paragraph with any check failures; `compute_stats` no longer counts a paragraph as `needs_review` once rung 1 has a teacher mark. A proposed term approved through `POST /api/glossary/approve` is appended to `hi.approved.csv` (the curated file is never written) and matching terms in the lesson become official.

The masked text is what the model sees; checks run on the masked model output; unmasking happens last. A term that appears only inside a masked span is restored with it and is not demanded in the prose.

## 3. Deterministic checks

`check_paragraph(source, source_masked, spans, r1_masked, r2_masked, glossary)` returns a list of failure strings. Empty means pass.

| Check | R1 | R2 |
|---|---|---|
| every `[[Kn]]` token exactly once | yes | yes |
| every number in the source present | yes | yes |
| glossary term present as its Hindi form (English term kept) | yes | term kept in English |
| length ratio to the source | 0.8 to 2.2 | 0.6 to 1.4 |
| script | at least 15 Devanagari characters | at most 10% Devanagari letters |
| not empty | yes | yes |

Failures are human-readable (`r1: token [[K1]] appears 0 times, expected exactly once`) because they go back into the retry prompt and are shown to teachers.

## 4. Glossary

`backend/glossary/hi.csv`: `en, hi, source, status, notes`. 140 rows entered from NCERT Hindi-edition usage, each with the chapter it was taken from; status `curated` until a subject teacher verifies a row. `Glossary.find` matches the longest term first, case-insensitively, tolerating plurals and hyphen or space variation; `terms_in` gives the distinct terms of a text in order of first appearance. Pairs the model proposes that are not in the file are stored with `official = false` and marked in the UI.

## 5. Model calls

`backend/app/llm/anthropic_provider.py` uses the official SDK: `client.messages.parse` with a Pydantic schema for every pipeline call, `output_config={"effort": ...}` (adaptation and items at the configured effort, review and tutor at low), a cached system block, streaming for the tutor, and `stop_reason == "refusal"` surfaced as `LLMRefusal` so a refused section is marked rather than silently empty. `gemini_provider.py` uses the official `google-genai` SDK: `generate_content` with `response_mime_type="application/json"` and the Pydantic schema's JSON Schema in `response_json_schema`, the text validated client-side with the same schema; `thinking_level` low / medium / high from the effort; retries on 429 and 5xx; a blocked prompt or a safety stop raised as `LLMRefusal`, a truncated answer as `LLMError`; thinking tokens counted as output for the cost estimate. Defaults: `gemini-helium` for the main stages, `gemini-3.5-flash-lite` for review and answerability. `mock_provider.py` implements the same interface deterministically: it parses the prompt, returns placeholder rungs that satisfy the checks, and flags a sentence only when it contains a documented test phrase. The test suite forces the mock provider.

## 6. Learner loop (client)

`frontend/js/learner.js` is pure: placement thresholds, rung transitions, diagnosis, option order, progress rows. `check.js`, `placement.js` and `progress.js` only draw. State per lesson and participant code is in IndexedDB (`session.js`, `store.js`): placement result, rung per paragraph, manual overrides, concept records. Each answer is an event written to IndexedDB first (`events.js`) and sent in batches; the server ignores an event id it has already stored, so a retry after a lost response never double-counts.

```
placement (5 EN items)  0-2 -> R1, 3 -> R2, 4-5 -> R3   (skippable; per-paragraph override later)
check, per concept (open concepts first, then cleared concepts due for a retest after ~20 h):
  EN item   right -> rung + 1 (cap 3)             event lang=en
            wrong or "I don't know" -> HI twin    event lang=en (unknown=true for "I don't know")
  HI twin   right -> language gap -> tappable EN stem + HI stem -> sibling EN item
                                                   event lang=hi, diagnosis=language; each tapped word: phase=blocker, detail=word
            wrong -> concept gap  -> R1 of paragraph + prerequisite -> same item again
                                                   event lang=hi, diagnosis=concept, rung -> 1
            "I don't know" -> same screens as a concept gap, but diagnosis=unknown (not counted as a concept gap)
  sibling   right -> rung + 1; wrong -> stay
  re-ask    right -> concept cleared (cleared_at recorded), rung stays 1 for this reading; wrong -> stays open
```

Items with `answerability === "flagged"` are filtered out before any of this (`usableItems`).

## 7. Web app

Vanilla JavaScript modules, hash routes, DOM built with a small `el()` helper, no innerHTML from model text. Tabs: Read, Check, Progress, Terms, Ask, Review; hidden routes `place` and `pilot`. The service worker caches the shell (stale-while-revalidate); API calls are network only. Ready packs are saved to IndexedDB on first load so the chapter, the check and the progress map work offline; the tutor and syncing need a connection.

`pack.js` writes a ready pack as one JSON file (`samajh-pack/1`, usage counters dropped) and shares it through the Web Share API where the browser supports files, otherwise downloads it. The home page imports such a file into IndexedDB and lists it as "on this device"; the lesson list merges server lessons with device-only packs. Events for a lesson the server returns 404 for are marked `local` and kept, not deleted. `api.js` adds the `X-Samajh-Token` header from the saved preference to every call. `speech.js` cuts each sentence into Devanagari and Latin runs and speaks each run with the matching voice. Accessibility: 40 px targets, text size, high contrast and wide spacing toggles, `lang` attributes per rung for screen readers and on-device text-to-speech, `aria-live` feedback.

## 8. Tests

- `backend/tests`: masking round trips on 36 spans from both sample chapters, glossary loading and matching, segmentation, every named check failure, retry and needs_review paths with a provider that drops a token, item validation and repair, the full mock pipeline, the API including events idempotency, reports, reviews and glossary.
- `backend/tests` also cover: teacher corrections replacing a rung and being checked, term approval into the approved file, the answerability stage with a second reader that disagrees, unknown answers and blocker words in the report, the token gate and the daily cap.
- `frontend/tests`: the learner loop transitions including "I don't know", retest ordering, pack file round trip and refusal, speech runs by script, and the span highlighter (`node --test`).
- `scripts/screenshot.mjs`: headless Chrome with console capture, used as the UI smoke test.

## 9. Deployment shape

One process serves the API and the static app. Chapters are generated once and read many times, so a school can run the server on a laptop, generate its syllabus, and serve the packs on the LAN; the packs are plain JSON and can also travel as files to phones that never reach the server. A server exposed beyond the LAN should set `SAMAJH_API_TOKEN` and `SAMAJH_DAILY_BUDGET_INR`; the gate is a header check and a per-day spend row, nothing more. Scaling the generation side is a queue in front of the same pipeline; nothing in the pack format depends on the server.

A serverless host (Vercel) breaks two of those assumptions: a function cannot keep working after it has answered, and its disk is not kept. The pipeline is therefore written as units (the segmentation, or one batch of sections at one stage) whose completion is recorded on the pack, so a run can stop after any unit and another process can continue from the saved pack. On such a host the open lesson page asks for the next units with `POST /api/lessons/{id}/step` until the pack is ready (`SAMAJH_GENERATION_MODE=client`, chosen automatically when `VERCEL` is set); a lease row on the lesson keeps two callers from writing the same chapter at once. The store runs the same SQL on Postgres (`DATABASE_URL`) as on SQLite, and teacher approvals are kept in it as well as in the approved CSV. A long-lived server runs the same units back to back in a background task, as before.
