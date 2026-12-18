# Round 2 kit: prototype submission (window 1 to 3 January 2027)

Shortlist is announced 16 December. The prototype window is 17 December to 3 January. Only the team lead can upload. Three things go up: a PPT, a 3 to 5 minute MP4 (100 MB or less), and a link to the code repository. The engineering plan, day-by-day schedule and demo flow live in `round2_blueprint.md` (sections 12 and 13); this file covers only what the upload needs.

## A. Checklist

- [ ] Repository public (or reachable from the link), README explains setup in under five minutes, `.env` not committed, pre-registered primary outcome written in the README before the pilot.
- [ ] `pytest` passes; the sample lesson opens without a key; real Hindi generation has been run and screenshots updated.
- [ ] Pilot data collected (10 to 30 participants; report the real n); `scripts/pilot_report.py` output pasted into the deck.
- [ ] Teacher review counts (ok / minor / wrong) for every pilot paragraph; deterministic-check pass rate; measured cost and wall time per chapter from the usage log.
- [ ] PPT exported as `.pptx` plus a PDF copy, 12 to 15 slides, every number traceable to a log or the pilot.
- [ ] Video: MP4 (H.264 + AAC), 1080p, 3:00 to 4:30, under 100 MB, clear voice, captions burned in.
- [ ] Repo link, PPT and MP4 uploaded by the team lead on 2 January if possible, 3 January at the latest.

Required content per the brief, and where it lives: solution overview (slides 1 to 5), tech stack and architecture (6), GenAI models (7), data sources (8), security, privacy and responsible AI (10), scalability (11).

## B. Deck outline (12 slides)

1. **Title.** Samajh (समझ): from Hindi-medium school to the English science textbook. Team, Problem Statement 2.
2. **The learner.** One student: Hindi-medium Class 10, now Class 11 science in English. The limiting reagent example: right in Hindi, wrong in English. Why the NCERT Hindi edition does not solve it.
3. **The thesis.** "Samajh helps a student understand what they used to need translated." Three rungs per paragraph, from Hindi explanation to the English original. The conventional-tool versus Samajh table from `round1_critical_review.md`. Name Physics Wallah, Embibe and Project Udaan yourself and say what each already does well (`competitive_landscape.md`).
4. **The bilingual check.** Same item in English and Hindi; language gap versus concept gap; what the student sees next in each case.
5. **Demo frames.** Three screenshots: a paragraph at R1 with the equation identical to R3; the diagnosis screen; the progress map.
6. **How it works.** Pipeline: extract, segment, mask, adapt, unmask, check, flag, items. What is deterministic and what is a model call. Online versus offline split.
7. **GenAI components.** Opus 5.5 for adaptation, items and OCR; Haiku 5.5 for review flags; structured outputs; prompt caching; refusal fallback. Why the glossary is injected rather than left to the model.
8. **Data.** NCERT Class 11 chapters (English and Hindi editions); glossary file and how it was built; pack schema; SQLite tables; no personal fields.
9. **Results.** Pilot design (within-subject, counterbalanced, teacher-written items) and outcomes with n and CI; teacher review counts; delayed vocabulary recall; rung reached per paragraph. If the pilot is incomplete, say so on the slide.
10. **Responsible AI and privacy.** Masking as a hard guarantee; flags not scores; teacher in the loop; injection handling; deletion after generation; consent; nothing trains on student data.
11. **Scale.** Generate once per chapter, serve many; measured cost per chapter; static packs on a school server; the condition for a new language (an official terminology source) and Kannada as the next one.
12. **What is next, and the ask.** Diagram descriptions, teacher view, Kannada for the finale. What we want from mentors.

## C. Judging criteria mapped to evidence

| Likely criterion | Evidence |
|---|---|
| One learner group, one real barrier | Slides 2 to 3; Round 1 text |
| Working prototype | Video 0:20 to 2:20; repo; tests |
| Meaningful GenAI use | Slide 7; prompts and schemas in the repo; the deterministic layer around them |
| Tested on real material in an Indian language | NCERT Class 11 chapters; teacher review table; glossary from the Hindi edition |
| Measurable before and after | Pilot protocol and `pilot_report` output; pre-registered outcome in README |
| Responsible AI and privacy | Slide 10; `docs/responsible_ai.md`; injection test fixture |
| Scalability and real-world path | Slide 11; measured cost per chapter; static pack deployment |

## D. Finale notes (20 January 2027, KTPO Bengaluru)

Live pitch, then jury questions: see `jury_prep.md`. Have two pilot chapters cached offline on two phones (venue Wi-Fi fails). Open with the student, run the bilingual check live on one concept, end with the pilot number and the teacher review counts, then the one line: Samajh helps a student understand what they used to need translated. If a Kannada pack exists by then, show one paragraph of it; if not, do not mention Kannada as done.
