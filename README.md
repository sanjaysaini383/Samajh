# Samajh (समझ)

**GHCI 27 Hackathon · Problem Statement 2: Accessible Learning · Round 2 prototype**

Samajh takes an English science chapter and gives a student from a Hindi-medium school three rungs for every paragraph: a Hindi explanation that keeps the English terms, a simplified English version with Hindi glosses, and the original. Equations, formulae and quantities are masked before any model call and restored verbatim, so they are identical on every rung. A bilingual check tells a language gap (right in Hindi, wrong in English) from a concept gap (wrong in both), and moves each paragraph up a rung as the student clears it.

Samajh helps a student understand what they used to need translated. The product exists to make itself unnecessary.

| Home | Read: three rungs | Check: diagnosis | Progress map |
|---|---|---|---|
| ![Home](docs/screenshots/home.png) | ![Read](docs/screenshots/read.png) | ![Check](docs/screenshots/check.png) | ![Progress](docs/screenshots/progress.png) |

## Status, honestly

- Working end to end against a **mock provider** (no network): pipeline, checks, items with an answerability pass, reader, check loop with "I don't know" and retests, placement, progress map, tutor, teacher review with corrections applied to the pack and term approval into the glossary, pilot runner, pack files for devices with no server, events, reports, a token and a daily spend cap for shared servers.
- The bundled chapter *Chemical Reactions and Equations* is **hand-authored**: its Hindi rungs, items and terms were written by us and pass the same deterministic checks the pipeline applies to model output. It is labelled "reference" in the app.
- **Real generation has not been run yet** on this machine. It needs a model credential: a Gemini key from Google AI Studio (free tier) or a Claude credential (below). Numbers for cost and wall time are therefore estimates from list prices, not measurements.
- **The pilot has not been run.** The protocol and the pre-registered primary outcome are in [docs/evaluation_plan.md](docs/evaluation_plan.md). No learning results are claimed anywhere in this repository.
- Glossary rows are marked `curated` (entered by us from NCERT Hindi-edition usage, still to be verified by a subject teacher), not `verified`.

## The learner and the barrier

A student who finished Class 10 in a Hindi-medium school and is now in a Class 11 science stream, or a first-year college course, where the textbook and the exam are in English. The NCERT Hindi editions exist; translation is not the missing piece. What is missing is a way to get from the Hindi explanation to the English page the exam will quote, with the technical vocabulary intact and the equations untouched.

## What Samajh does

**Three rungs per paragraph.** R1 is a Hindi explanation that keeps every exam term in English beside its NCERT Hindi form (`chemical reaction (रासायनिक अभिक्रिया)`). R2 is simplified English with Hindi glosses for hard everyday words. R3 is the original. The learner reads at their rung and can switch any paragraph by hand.

**Masking as a hard guarantee.** Chemical equations, physics equations, formulae, quantities with units and standalone symbols are replaced by `[[K7]]` tokens before the model sees the text and restored after. A rung that does not contain every token exactly once fails a check.

**Curated terminology, injected, not guessed.** `backend/glossary/hi.csv` holds 140 English terms with the Hindi forms used in the NCERT Hindi editions, each with a source. Terms found in a section go into the prompt; a term the model proposes that is not in the file is stored and shown as *unofficial*.

**Deterministic checks before trust.** Tokens present exactly once, every number from the source present, glossary terms rendered as required, R2 keeps terms in English, length ratios (R1 0.8 to 2.2 times the source, R2 0.6 to 1.4), R1 in Devanagari, R2 in English. One retry with the failures named; then the paragraph is marked *needs review* and shown with its failures, never hidden.

**Flags, not a score.** A second, cheaper model reads each R1 against the source and flags sentences the source does not support, or points it leaves out. The flags are shown under the paragraph.

**Bilingual check items, checked for answerability.** Per concept: an English item, its Hindi twin (same options, same key), a sibling English item, and the paragraph the concept depends on. A second model then answers every item from its paragraphs alone; an item it cannot answer, or answers differently from the key, is flagged, kept out of placement and the check, and listed for the teacher.

**The check loop.** English right: the paragraph climbs a rung. English wrong: the Hindi twin. Hindi right: language gap, the two stems side by side with the terms, then the sibling item. Hindi wrong: concept gap, R1 of the paragraph and of its prerequisite, then the same item again.

**"I don't know" is not a guess.** Every item has an "I don't know" button. In Hindi too, it is recorded as *not sure* and shown rung 1, but it is not counted as a concept gap. On the language-gap card the student taps the English words that blocked them; each tap is an event, so the pilot can list which English words stand between students and a concept they already have.

**Retests.** A cleared concept comes back after about a day. Clearing it again is the evidence that it stayed; the check asks open concepts and due retests first.

**Placement and progress.** Five English items set the starting rung (0 to 2 right: rung 1; 3: rung 2; 4 or 5: rung 3). The progress map shows every paragraph's rung and the gaps found on it, with a manual override the loop then respects.

**Ask about this paragraph.** A tutor that answers only from the chapter, at the learner's rung, citing `[P4]`; it knows which concepts the learner recently missed.

**Teacher review that changes the pack.** Every generated rung can be marked ok, minor or wrong with a correction. A correction can be applied: it replaces the rung in the pack, runs through the same deterministic checks, and clears the *needs review* marker. A term the model proposed can be approved into the glossary from the Terms tab; approved rows go to a separate file next to the curated one. The latest verdict per paragraph is the correction rate we will report.

**Pilot runner.** Participant code, arm (Samajh or original English), section, timed reading, then teacher-written items pasted as text. Answers are events with the arm recorded; `scripts/pilot_report.py` does the paired analysis.

**Offline on a phone, and without a server at all.** No framework, no build step; the interface is a small token-based stylesheet with self-hosted fonts (Bricolage Grotesque, Inter, Mukta for Devanagari) and inlined Lucide icons. The shell is cached by a service worker, ready chapters and learner state live in IndexedDB, answers queue on the device and sync when a connection returns. A ready chapter can be shared as one pack file (WhatsApp, Bluetooth, a USB stick) and imported on a device that has never seen the server; reading, the check and the progress map work there, and answers are kept on the device. Rung 1 is read aloud with a Hindi voice for the Hindi and an English voice for the English terms.

## Quick start

Prerequisites: Python 3.11 or newer, a modern browser. Node is needed only for the UI tests and screenshots.

```bash
git clone https://github.com/sanjaysaini383/Samajh.git && cd Samajh/backend
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000. The reference chapter opens without any credentials.

**Real generation needs one model credential.** The cheapest path is a Gemini key from [Google AI Studio](https://aistudio.google.com/apikey), which has a free tier:

```bash
# backend/.env
GEMINI_API_KEY=...             # provider becomes gemini; models default to gemini-helium + gemini-3.5-flash-lite
```

On Gemini the pipeline makes one model call at a time by default, because the free tier allows 5 requests a minute per model; a chapter of a dozen paragraphs takes a few minutes. A paid key can raise `SAMAJH_MAX_CONCURRENCY`. `python scripts/gemini_models.py` lists the models the key can call, if the defaults have been renamed by the time you read this. Claude works the same way: `ant auth login` plus `LLM_PROVIDER=anthropic`, or `ANTHROPIC_API_KEY=...`. Without any credential the server runs in **demo mode** (`LLM_PROVIDER=mock`): new chapters get clearly labelled placeholder rungs so every screen can still be exercised.

On a phone on the same Wi-Fi: run with `--host 0.0.0.0`, open `http://<laptop-ip>:8000`, add to home screen.

## How it works

```
chapter (PDF / text / photo)
   │  extract (pypdf; Claude vision for a photo)
   ▼
segment  sections of about 350 words, headings kept; paragraphs numbered P1..Pn chapter-wide
   │
mask     equations, formulae, quantities, symbols -> [[K1]]..[[Kn]]        deterministic
   │
adapt    per section, one structured call: R1 Hindi + R2 simple English    Claude Opus 5.5
   │     glossary terms for the section injected into the prompt
check    tokens, numbers, terms, length, script -> retry once -> needs_review   deterministic
   │
review   per section: unsupported / missing sentences in R1 -> flags        Claude Haiku 5.5
   │
items    per section: EN item + HI twin + sibling + depends_on              Claude Opus 5.5
   │     validated: 4 distinct options, key in range, prerequisite earlier  deterministic
answer   a second model answers each item from its paragraphs only;          Claude Haiku 5.5
   │     unanswerable or a different answer -> item flagged, kept out of the check
   ▼
Lesson Pack (JSON) -> SQLite -> API -> PWA (IndexedDB) -> learner
                                   └-> tutor (streamed, chapter-grounded, cites [Pn])
learner answers -> events (device first) -> /api/lessons/{id}/events -> reports, CSV
```

The provider is an interface with three implementations. Claude uses the official Anthropic SDK with structured outputs (`messages.parse` with Pydantic schemas), adaptive thinking at a configurable effort, a cached system prompt, and explicit handling of refusals. Gemini uses the official `google-genai` SDK with a JSON Schema response format validated by the same Pydantic schemas, `thinking_level` mapped from the effort, and blocked prompts reported as refusals. The mock is deterministic and drives the test suite. The model names above are the Claude defaults; with Gemini the stages run on `gemini-helium` and the review on `gemini-3.5-flash-lite`. See [docs/architecture.md](docs/architecture.md).

## Measuring before and after

The pre-registered primary outcome is **accuracy on teacher-written English items after reading with Samajh versus after reading the original English, paired within participant** (two sections per participant, order counterbalanced). Secondary: reading time. Descriptive: language versus concept diagnoses, rung reached per paragraph, teacher review counts. The full protocol is in [docs/evaluation_plan.md](docs/evaluation_plan.md). The pilot has not been run; this section will carry the numbers when it has.

```bash
# Paired report from the events table (or a CSV from GET /api/report.csv)
backend/.venv/Scripts/python scripts/pilot_report.py --db backend/data/samajh.db

# chrF of generated R1 against a reference Hindi text, paragraph-aligned (needs sacrebleu)
backend/.venv/Scripts/python scripts/eval_fidelity.py --lesson <id> --reference reference_hi.txt

# Pipeline evaluation: run chapters through a server, write every number to results/pipeline_<time>.json
backend/.venv/Scripts/python scripts/eval_pipeline.py --api http://localhost:8000 --samples chemical_reactions motion
```

`results/` holds the evaluation files. No run against a real model is recorded there yet.

## Project layout

```
backend/app/
  main.py          FastAPI: lessons, upload, tutor (SSE), events, reports, reviews, glossary; serves the PWA
  config.py        settings, languages, prices
  schemas.py       Pydantic: model outputs, Lesson Pack, API requests
  prompts.py       adapt, review, items, tutor, OCR prompts
  glossary.py      the term file: load, match, prompt lines
  llm/             provider interface, Anthropic provider, Gemini provider, deterministic mock
  pipeline/        extract, segment, mask, checks, items, runner
  storage.py       lessons as JSON, events, reviews, approvals and daily spend as rows; SQLite, or Postgres with a DATABASE_URL
  tutor.py         chapter-grounded context at a rung, streaming
backend/glossary/        hi.csv (140 terms with sources), hi.approved.csv once a teacher approves a term, README
backend/sample_data/     two original sample chapters, the hand-authored reference pack
backend/tests/           pytest, fully offline with the mock provider
frontend/                PWA: js/ (app, session, reader, check, learner, placement, progress, pilot, pack, ask, teacher, events, store, api, i18n, speech, icons), css/, fonts/ (self-hosted, OFL), sw.js
frontend/tests/          node --test: learner loop, retests, pack files, speech runs, span highlighting
scripts/                 build_sample_pack.py, pilot_report.py, eval_fidelity.py, eval_pipeline.py, gemini_models.py, fetch_fonts.py, screenshot.mjs, record_demo.mjs
results/                 pipeline evaluation files written by eval_pipeline.py (none from a real model yet)
docs/                    architecture, evaluation plan, responsible AI, screenshots
submissions/             Round 1 text and PDF, Round 2 blueprint and kit, demo-video/ (the film project)
main.py, requirements.txt, vercel.json, .vercelignore   the Vercel entrypoint and its function settings (see Deploy)
```

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health`, `/api/config`, `/api/samples`, `/api/glossary?lang=hi` | status, settings, bundled chapters, term file |
| POST | `/api/lessons` | create from `text` or `sample_id`; `202 {id}` |
| POST | `/api/lessons/upload` | multipart PDF/TXT/MD/image; the bytes are not stored |
| GET | `/api/lessons`, `/api/lessons/{id}` | list; full Lesson Pack (poll while `processing`) |
| POST / DELETE | `/api/lessons/{id}/retry`, `/api/lessons/{id}` | re-run; remove with its events and reviews |
| POST | `/api/lessons/{id}/step` | serverless hosts: do the next pieces of work for a queued or processing lesson and report the stage; the lesson page calls it in a loop |
| POST | `/api/lessons/{id}/ask` | tutor, Server-Sent Events `{delta}` then `{done, usage}` |
| POST | `/api/lessons/{id}/events` | batch of learner events; idempotent by event id |
| GET | `/api/lessons/{id}/report`, `/api/report`, `/api/report.csv` | accuracy per language, diagnoses, rungs, arms; CSV export |
| POST / GET | `/api/lessons/{id}/reviews` | teacher verdicts per paragraph and rung; with `apply: true` the correction replaces the rung and is checked |
| POST | `/api/glossary/approve` | approve a proposed term into `hi.approved.csv` and the database; the lesson's matching terms become official |

With `SAMAJH_API_TOKEN` set, the five endpoints that spend money (`POST /api/lessons`, `/upload`, `/retry`, `/step`, `/ask`) need the `X-Samajh-Token` header; reading, events and reviews never do. The web app sends the token saved under Settings on the home page.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | – | Google AI Studio key; the free tier is enough to generate chapters |
| `ANTHROPIC_API_KEY` | – | API key, or sign in with `ant auth login` and set `LLM_PROVIDER=anthropic` |
| `LLM_PROVIDER` | `anthropic` if a Claude credential, else `gemini` if a Gemini key, else `mock` | `gemini`, `anthropic` or `mock` |
| `SAMAJH_MODEL` | `gemini-helium` / `claude-opus-5-5` | adaptation, items, tutor, photo OCR; a name from the other provider is ignored |
| `SAMAJH_REVIEW_MODEL` | `gemini-3.5-flash-lite` / `claude-haiku-5-5` | the review and answerability passes |
| `SAMAJH_EFFORT` | `high` | adaptation and items effort (`low`, `medium`, `high`) |
| `SAMAJH_MAX_CONCURRENCY` | `1` on gemini, `4` on anthropic | parallel section calls; the Gemini free tier allows 5 requests a minute per model |
| `SAMAJH_MAX_SECTIONS` | `12` | section budget per chapter |
| `SAMAJH_SKIP_REVIEW` | `false` | skip the second-model pass |
| `SAMAJH_USD_TO_INR` | `85` | for the cost estimate shown per lesson |
| `SAMAJH_DB_PATH` | `data/samajh.db` | SQLite file (`/tmp/samajh.db` on Vercel) |
| `SAMAJH_DATABASE_URL` | empty | a `postgres://` URL switches the store to Postgres; `DATABASE_URL` and `POSTGRES_URL` are read too. Needed on a host whose disk is not kept |
| `SAMAJH_GENERATION_MODE` | `server`; `client` on Vercel | `server`: a chapter is written in a background task. `client`: the open lesson page asks for one piece of work at a time (`/step`) |
| `SAMAJH_STEP_SECONDS` | `150` | client mode: how long one `/step` call keeps working before it answers; keep it under the host's function timeout |
| `SAMAJH_MAX_UPLOAD_MB` | `10`; `4` on Vercel | largest upload accepted |
| `SAMAJH_GLOSSARY_DIR` | `backend/glossary` | folder with `hi.csv`; teacher approvals are appended to `hi.approved.csv` there |
| `SAMAJH_API_TOKEN` | empty | when set, generation endpoints need this value in `X-Samajh-Token` |
| `SAMAJH_DAILY_BUDGET_INR` | `0` | when set, generation stops with 429 for the rest of the UTC day once the estimated spend reaches it |

The app shows an estimated cost per chapter computed from token usage and list prices, and the day's total under Settings. We have not measured a real run yet. A chapter is generated once and served to every learner from the stored pack, so the per-learner cost is the serving cost.

## Deploy

The app is one FastAPI process that serves the PWA and the API, so any host that keeps a Python process running works: Render, Railway, Fly.io, a school laptop. The store is a SQLite file under `backend/data/` there. From the repository root:

```bash
pip install -r backend/requirements.txt
cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

**Vercel** runs the app as a function that cannot keep working after it has answered, on a disk that is not kept. Two things change there, both automatic because Vercel sets `VERCEL=1`: the lesson page drives generation one piece at a time (`client` mode, `POST /api/lessons/{id}/step`, each call bounded by `SAMAJH_STEP_SECONDS`), and the store should be Postgres.

1. Import the GitHub repository in Vercel. The root `main.py`, `requirements.txt` and `vercel.json` are picked up; there is no build command. `vercel.json` sets the function's `maxDuration` to 300 s, the most the Hobby plan allows.
2. Storage tab: create a Neon Postgres database from the marketplace (its free tier is enough). It adds `DATABASE_URL` to the project.
3. Settings, Environment Variables: `GEMINI_API_KEY`; `SAMAJH_API_TOKEN`, a long random string that you also enter under Settings in the app so only you can spend the key; `SAMAJH_DAILY_BUDGET_INR` as a cap.
4. Deploy and open `/api/health`: it should report `"storage": "postgres"` and `"generation": "client"`.

What is different on Vercel: uploads are limited to 4 MB (the platform accepts request bodies up to 4.5 MB); a chapter is written only while its page is open in some browser, and the page says so; a teacher's approvals are kept in the database because the approved CSV cannot be written. Without a `DATABASE_URL` the function falls back to a SQLite file in `/tmp`, which shows the reference chapter but keeps nothing else between requests.

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest -q        # backend: pipeline, checks, items, mask, glossary, API, store; no network
SAMAJH_TEST_DATABASE_URL=postgresql://user:pw@host/db .venv/Scripts/python -m pytest -q   # the same suite on an empty Postgres database
npm test                                                # UI logic: learner loop, retests, pack files, speech runs, span highlighting
node scripts/screenshot.mjs http://localhost:8000/ shot.png   # headless Chrome smoke test, prints console errors
```

## Responsible AI and privacy

No learner identity is collected; the participant field is a code handed out on paper. Uploaded files are read once and not stored. Every rung links to its source paragraph, equations cannot be altered by the model, failed checks and second-model flags are shown rather than hidden, items a second reader cannot answer are kept out of the check, the tutor cites paragraphs and says when a question is outside the chapter, and a model refusal is reported as such. A shared server can require a token for generation and stops at a daily spend cap. Details and limitations: [docs/responsible_ai.md](docs/responsible_ai.md).

## Next

1. Run real generation on two NCERT Class 11 chapters (a Gemini free-tier key is enough), have a subject teacher review every paragraph, and record the counts.
2. Run the pilot as pre-registered and publish the paired numbers, whatever they are.
3. Verify the glossary rows against the NCERT Hindi editions (status `curated` to `verified`).
4. Kannada: needs a term file anchored to the Karnataka textbooks before anything else.

## License

MIT. The two sample chapters are original text written for this project in the style of a school textbook. NCERT material used in evaluation stays with its copyright holder.
