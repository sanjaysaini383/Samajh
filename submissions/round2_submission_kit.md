# Round 2 kit: prototype submission (window 1 to 3 January 2027)

Shortlisted on 16 December. The prototype window is 17 December to 3 January; the upload window is 1 to 3 January. Only the team lead can upload. Three things go up: a PPT (solution overview, key features, tech stack, system architecture), a 3 to 5 minute MP4 (100 MB or less), and the repository link. The engineering plan and demo flow are in `round2_blueprint.md`; this file tracks what is done and what the upload still needs.

## A. State of the repository (18 December 2026)

Done and verified against the mock provider, in `https://github.com/sanjaysaini383/Samajh`:

- Pipeline: segment, mask, adapt (R1 + R2), deterministic checks with one retry, second-model flags, bilingual items with sibling and prerequisite, an answerability pass that flags items a second reader cannot answer. Backend test suite passes offline.
- Glossary file: 140 curated terms with NCERT Hindi-edition sources (`curated`, not yet `verified`).
- Web app: reader with rung tabs and masked-span highlighting, check loop with language/concept diagnosis, "I don't know" and tappable blocker words, retests after a day, placement, progress map with override, tutor, teacher review with corrections applied to the pack and term approval, pilot runner, pack files that open on a device with no server, offline cache and event sync, speech with a voice per script. UI logic tests pass; every tab smoke-tested in headless Chrome.
- Events, reports (per language, per diagnosis, per arm), CSV export, teacher verdict counts.
- `scripts/pilot_report.py` for the paired analysis; `scripts/eval_fidelity.py` for chrF of R1 against a reference Hindi text; `scripts/eval_pipeline.py` to record pipeline numbers per chapter into `results/`.
- A token and a daily spend cap for a server that is exposed beyond one laptop.
- Docs: README (with an honest status section), architecture, evaluation plan with the pre-registered primary outcome, responsible AI.

Not done, and must not be claimed:

- Real generation (needs a Gemini key from Google AI Studio, free tier, or a Claude credential in `backend/.env`).
- Teacher review of generated chapters; glossary verification.
- The pilot. No learning numbers exist.
- Measured cost and wall time per chapter.

## B. Checklist before upload

- [ ] Run real generation on the two pilot chapters (NCERT Class 11 Chemistry ch. 1, Physics ch. 3) with credentials through `scripts/eval_pipeline.py --files ... --keep`; the JSON under `results/` is the source for every pipeline number on the deck.
- [ ] Teacher review in the Review tab for every paragraph of both chapters, applying corrections where the rung is wrong; export the counts from `/api/lessons/{id}/reviews`; approve or reject every unofficial term from the Terms tab.
- [ ] Verify glossary rows used in those chapters against the Hindi editions; change status to `verified` where confirmed.
- [ ] Pilot: participant codes on paper, counterbalanced arms, teacher-written items pasted into the pilot runner; export `/api/report.csv`; run `scripts/pilot_report.py --csv ...`; paste the output into the deck with the real n. If the pilot could not run, the slide says so.
- [ ] Replace `docs/screenshots/*.png` with screenshots of a real generated chapter (`node scripts/screenshot.mjs`).
- [ ] `pytest` and `npm test` pass on the final commit; README quick start works from a clean clone in under five minutes.
- [ ] Repository public; `.env` not committed (it is git-ignored).
- [ ] PPT exported as `.pptx` plus a PDF copy, 12 to 15 slides, every number traceable to a pack, a log or the pilot.
- [ ] Video: MP4 (H.264 + AAC), 1080p, 3:00 to 4:30, under 100 MB, clear voice, captions burned in.
- [ ] Team lead uploads repo link, PPT and MP4 on 2 January if possible, 3 January at the latest.

## C. Deck outline (12 slides)

1. **Title.** Samajh (समझ). Team, Problem Statement 2.
2. **The learner.** Hindi-medium Class 10, now Class 11 science in English. The limiting reagent example: right in Hindi, wrong in English. Why the NCERT Hindi edition does not solve it.
3. **The thesis.** "Samajh helps a student understand what they used to need translated." Three rungs per paragraph. What Physics Wallah, Embibe and Project Udaan already do well (`competitive_landscape.md`), stated plainly.
4. **The bilingual check.** Same item in English and Hindi; language gap versus concept gap; "I don't know" counted as unsure, not as a gap; the blocker words a student taps; what the student sees next in each case. One diagram.
5. **Demo frames.** Three screenshots: a paragraph at R1 with the equation identical to R3; the diagnosis screen; the progress map.
6. **How it works.** Pipeline: extract, segment, mask, adapt, check, flag, items. Which steps are deterministic and which are model calls. Online versus offline split.
7. **GenAI components.** Opus 5.5 for adaptation, items, tutor and OCR; Haiku 5.5 for flags; structured outputs; prompt caching; refusal handling. Why the glossary is injected rather than left to the model.
8. **Data.** NCERT Class 11 chapters (English and Hindi editions); the glossary file and how it was built; pack schema; the two row tables; no personal fields.
9. **Results.** Pilot design (paired, counterbalanced, teacher-written items) and outcomes with n and CI; teacher review counts; check pass rates; measured cost and time per chapter. If any of these is missing, the slide says what was not done.
10. **Responsible AI and privacy.** Masking as a hard guarantee; flags not scores; teacher in the loop; injection handling; files not stored; codes not names; nothing trains on student data.
11. **Scale.** Generate once per chapter, serve many; measured cost per chapter; packs on a school laptop; the condition for a new language (a terminology source) and Kannada as the next.
12. **Next, and the ask.** Diagram descriptions, verified glossary, Kannada. What we want from mentors.

## D. Demo video (3:00 to 4:30)

| Time | On screen | Voice |
|---|---|---|
| 0:00 | Title card, one student | Who the learner is, one sentence. |
| 0:20 | Paste a chapter, watch the stages | Mask, adapt, check, flag, items. |
| 0:50 | Read tab, P4 with the equation, tap R1, R2, R3 | The equation does not change. Terms underlined with the NCERT Hindi form. |
| 1:20 | Check tab: English wrong, Hindi right | Language gap: the glossed sentence, then the sibling item. |
| 1:50 | Check tab: English wrong, Hindi wrong | Concept gap: R1 of the paragraph and its prerequisite, then the same item. |
| 2:20 | Progress map | Rungs per paragraph, gaps found, override. |
| 2:40 | Review tab | A correction applied and checked; a proposed term approved; the correction rate we report. |
| 2:55 | Share pack, import on a second phone | The pack as one file; reading and the check with no server. |
| 3:00 | Pilot runner, then `pilot_report.py` output | The pre-registered outcome and the real numbers, or the plain statement that the pilot is pending. |
| 3:30 | Closing line | "Samajh helps a student understand what they used to need translated." |

## E. Judging criteria mapped to evidence

| Likely criterion | Evidence |
|---|---|
| One learner group, one real barrier | Slides 2 to 3; Round 1 text |
| Working prototype | Video 0:20 to 3:00; repo; two test suites |
| Meaningful GenAI use | Slide 7; prompts and schemas in the repo; the deterministic layer around them |
| Tested on real material in an Indian language | NCERT chapters; teacher review table; glossary from the Hindi edition |
| Measurable before and after | Evaluation plan with pre-registered outcome; `pilot_report.py` output |
| Responsible AI and privacy | Slide 10; `docs/responsible_ai.md`; injection test |
| Scalability and real-world path | Slide 11; measured cost per chapter; packs served from a laptop |

## F. Finale notes (20 January 2027, KTPO Bengaluru)

Two chapters cached offline on two phones (venue Wi-Fi fails). Open with the student, run the bilingual check live on one concept, end with the pilot number and the teacher review counts, then the one line. If a Kannada term file exists, show one paragraph; if not, do not mention Kannada as done.
