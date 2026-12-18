# Samajh (समझ) — textbooks that speak your language

**GHCI 27 Hackathon · Problem Statement 2: Accessible Learning · Human-Centered AI: Solving for Scale, Solving for All**

Samajh turns any textbook chapter into a **Lesson Pack** in the learner's own language, at the right reading level: a faithful rewrite with the English exam vocabulary preserved, a summary, worked examples, practice questions, a glossary with transliteration, one-tap audio, and a doubt-solving tutor that answers only from the chapter. It is a lightweight web app that works offline on a low-end Android phone, and it measures its own impact with a built-in before/after comprehension test.

| Home | Read | Practice | Ask |
|---|---|---|---|
| ![Home](docs/screenshots/home.png) | ![Read](docs/screenshots/read.png) | ![Practice](docs/screenshots/practice.png) | ![Ask](docs/screenshots/ask.png) |

## The learner and the barrier

Fewer than one in four Indian school students study in English medium, yet almost every science and engineering textbook beyond Class 10 is English-only. Our learner is the **first-generation student from a Hindi-medium school** entering an English-medium Class 11, 12 or first-year college course. The barrier is **dense English course material with nobody at home to ask**.

Samajh is built for that learner first. The same pipeline serves any scheduled Indian language; Hindi is the tested language, Kannada is next.

## What is in the box

- **Faithful adaptation, not translation.** Every technical term stays in English (students are examined on it) with the Hindi transliteration and meaning at first use. Formulae, numbers and units are kept exactly. Each adapted paragraph is aligned to its English source paragraph, so the learner can tap *Show English* at any point.
- **Verifier.** A second pass compares each section against the source, scores fidelity and flags sentences that lost or added meaning. Flags are shown to the learner, not hidden.
- **Study aids.** Five-point summary, worked examples, five MCQs with explanations, three short-answer questions, glossary.
- **Poochho (ask).** A tutor grounded in the chapter, with `[S2]`-style citations that jump to the section, voice input, and read-aloud. It re-explains the concepts the learner got wrong in practice.
- **Study Mode.** Matched before/after quizzes (English original vs Samajh version) that record accuracy, time per question and self-rated confidence, anonymously, with a CSV export for the pilot.
- **Accessible by default.** Large tap targets, adjustable text size, high-contrast and easy-reading modes, keyboard and screen-reader friendly, on-device text-to-speech and speech-to-text.
- **Offline and light.** A Lesson Pack is about 50 KB of JSON. The PWA caches the app shell and saved packs, so reading, audio and practice keep working without a connection.

## Quick start

Prerequisites: Python 3.11+ and a modern browser. No Node build step is needed.

```bash
git clone <this repo> samajh && cd samajh/backend
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                # optional: edit model, limits
uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000. The hand-checked Hindi sample lesson works immediately, with no API key.

**Real generation needs Claude credentials.** Either sign in once with the browser flow (no key to manage):

```bash
ant auth login            # then set LLM_PROVIDER=anthropic in backend/.env
```

or put an API key in `backend/.env` as `ANTHROPIC_API_KEY=...`. Without either, the server runs in **demo mode** (`LLM_PROVIDER=mock`) and new lessons get clearly labelled placeholder content.

To try it on a phone on the same Wi-Fi, run with `--host 0.0.0.0` and open `http://<your-laptop-ip>:8000`. Install it from the browser menu ("Add to Home screen").

## How it works

```
chapter (PDF / text / photo)
   │  extract (pypdf, or Claude vision for photos)
   ▼
segment ─► sections of ≤350 words, headings detected
   │
   ├─► adapt   (per section, parallel)  Claude structured output: heading, paragraphs 1:1, key terms
   ├─► verify  (per section, parallel)  bilingual examiner: fidelity 0-1, flagged / missing / added
   ├─► enrich  (whole chapter)          summary, worked examples, MCQs, short questions
   └─► assess  (whole chapter)          five matched before/after MCQ pairs
   ▼
Lesson Pack (JSON) ─► SQLite ─► API ─► PWA (IndexedDB cache) ─► learner
                                      └─► tutor (streamed, grounded in the pack, weak concepts injected)
```

Every model call uses the official Anthropic SDK with **structured outputs** (`messages.parse` + Pydantic), adaptive thinking at a tuned `effort`, and a cached system prompt. Stage-by-stage progress is saved, so sections appear in the app while the rest is still being written. See [docs/architecture.md](docs/architecture.md).

## Measuring before and after

Study Mode is the measurement instrument and ships inside the product. The protocol, metrics, sample size and analysis plan are in [docs/evaluation_plan.md](docs/evaluation_plan.md). Two helper scripts:

```bash
# Fidelity of a generated Hindi pack against a reference Hindi text (e.g. the official NCERT Hindi edition)
backend/.venv/Scripts/python scripts/eval_fidelity.py --lesson <id> --reference path/to/reference_hi.txt

# Before/after report from the pilot results (paired by participant code)
backend/.venv/Scripts/python scripts/pilot_report.py --db backend/data/samajh.db
```

## Project layout

```
backend/app/
  main.py          FastAPI app: lessons, upload, tutor (SSE), results, report; serves the PWA
  config.py        settings, languages, reading levels, prices
  schemas.py       Pydantic models: LLM outputs + Lesson Pack + API
  prompts.py       all prompts (adapt, verify, enrich, assess, tutor, OCR)
  llm/             provider interface, Anthropic provider, deterministic mock
  pipeline/        extract, segment, runner (orchestration)
  storage.py       SQLite (aiosqlite): lessons as JSON, quiz results as rows
  tutor.py         grounded chat context builder + streaming
backend/sample_data/   two original sample chapters + the hand-checked Hindi reference pack
backend/tests/         pytest suite (runs fully offline with the mock provider)
frontend/              PWA: index.html, css/, js/ (app, api, store, i18n, speech), sw.js, manifest
scripts/               build_sample_pack.py, eval_fidelity.py, pilot_report.py, screenshot.mjs
docs/                  architecture, evaluation plan, responsible AI, screenshots
submissions/           Round 1 text (≤500 words), Round 2 kit (deck outline, demo script, checklist)
```

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health`, `/api/config`, `/api/samples` | status, languages/levels, bundled chapters |
| POST | `/api/lessons` | create from `text` or `sample_id` → `202 {id}` |
| POST | `/api/lessons/upload` | multipart PDF/TXT/MD/image → `202 {id}` |
| GET | `/api/lessons`, `/api/lessons/{id}` | list, full Lesson Pack (poll while `processing`) |
| POST | `/api/lessons/{id}/retry`, DELETE `/api/lessons/{id}` | re-run, remove |
| POST | `/api/lessons/{id}/ask` | tutor, Server-Sent Events `{delta}` … `{done, usage}` |
| POST | `/api/lessons/{id}/results` | quiz attempt (`before` / `after` / `practice`) |
| GET | `/api/lessons/{id}/report`, `/api/report`, `/api/report.csv` | before/after aggregates, export |

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `ANTHROPIC_API_KEY` | – | API key (or use `ant auth login` + `LLM_PROVIDER=anthropic`) |
| `LLM_PROVIDER` | `anthropic` if credentials else `mock` | `anthropic` or `mock` |
| `SAMAJH_MODEL` | `claude-opus-5-5` | adaptation, enrichment, tutor. `claude-sonnet-5-5` / `claude-haiku-5-5` are cheaper |
| `SAMAJH_VERIFY_MODEL` | same as model | the fidelity verifier |
| `SAMAJH_EFFORT` | `medium` | adaptation effort: `low` / `medium` / `high` |
| `SAMAJH_MAX_CONCURRENCY` | `3` | parallel section calls |
| `SAMAJH_MAX_SECTIONS` | `12` | section budget per chapter |
| `SAMAJH_SKIP_VERIFY` | `false` | skip the verifier (faster, cheaper) |
| `SAMAJH_DB_PATH` | `data/samajh.db` | SQLite file |

Cost at the defaults is roughly ₹25-35 per 1,000-word chapter on Claude Opus 5.5 (shown in the app per lesson); under ₹2 on Haiku 5.5. Pre-generating a syllabus once and serving the packs as static JSON brings the per-learner cost to near zero.

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest      # 15 tests, no network, ~2 s
node scripts/screenshot.mjs http://localhost:8000/ shot.png   # UI smoke test + screenshot, prints console errors
```

## Responsible AI and privacy

No learner identity is collected (an optional anonymous participant code only). Chapter text is processed transiently through the API and is not used for training. Every adapted paragraph links to its source, the verifier flags doubtful sentences, the tutor cites sections and says when a question is outside the chapter, and model refusals are reported rather than papered over. Details, limitations and the teacher-review workflow: [docs/responsible_ai.md](docs/responsible_ai.md).

## Roadmap

1. Pilot with 30 Hindi-medium learners on NCERT Class 10 Science (17 Dec – 1 Jan), publish the before/after numbers.
2. Kannada pack for the Bengaluru finale; Bhashini / Sarvam voices for languages without on-device TTS.
3. Teacher review mode: approve a pack once, serve it to a whole class from a static bundle.
4. Diagram descriptions for blind and low-vision learners (Claude vision on figure crops).

## License

MIT. Sample chapters are original text written for this project in the style of school textbooks; NCERT material used in evaluation stays with its copyright holder.
