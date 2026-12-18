# Evaluation plan: before and after

The problem statement asks for one learner group, one barrier, real course material in an Indian language, and a measurable before-and-after. This is how Samajh measures.

## 1. What we measure

| Dimension | Metric | Instrument | Target |
|---|---|---|---|
| Comprehension | Accuracy on 5 matched MCQs, before (English source) vs after (Samajh Hindi) | Study Mode in the app | +20 percentage points mean gain |
| Effort | Mean seconds per question, before vs after | Study Mode timer | ≥25% faster |
| Confidence | Self-rating 1-5 after each part | Study Mode slider | +1 point |
| Fidelity | chrF of generated Hindi vs reference Hindi (NCERT Hindi edition); verifier fidelity score; teacher rubric | `scripts/eval_fidelity.py`, verifier, review form | chrF ≥ 45 on aligned paragraphs; verifier ≥ 0.9; zero factual errors after review |
| Access | Minutes from upload to a usable Hindi chapter; cost per chapter | Pack `usage` field | < 3 min; < ₹35 |

## 2. Materials

* NCERT Class 10 Science: Ch. 1 *Chemical Reactions and Equations*, Ch. 2 *Acids, Bases and Salts* (English PDFs from ncert.nic.in; the official Hindi editions as references).
* NCERT Class 11 Physics Ch. 3 *Motion in a Straight Line* and Chemistry Ch. 1 for the exam-level setting.
* Each chapter is processed once at `standard` level; the resulting packs are frozen for the study (so every participant sees identical material).

## 3. Participants

30 learners who completed Class 10 in a Hindi-medium school and are now in Class 11/12 or first-year college in an English-medium stream. Recruitment through one college and one NGO coaching centre; participation is voluntary, anonymous (participant code only), and takes about 25 minutes. Minors participate with guardian consent.

## 4. Procedure (per participant, one session)

1. Open the lesson on their own phone or a shared device; choose UI language.
2. **Part 1 (before).** Read the English source text (shown in the app), answer 5 English MCQs, rate confidence. The timer records seconds per question.
3. **Part 2 (after).** Read the Samajh Hindi version, answer the 5 matched Hindi MCQs, rate confidence.
4. Optional: ask the tutor two doubts; we log whether the answer was judged helpful (thumbs up/down to be added before the pilot).

Order effects: half the participants do a second chapter in the reverse order (Samajh first) to check that gains are not just "second attempt" effects. Matched pairs use different numbers/examples so Part 2 cannot be answered from memory of Part 1.

## 5. Analysis

* Primary: paired comparison of per-participant accuracy (after − before), mean gain with 95% CI and a paired t-test (`scripts/pilot_report.py`).
* Secondary: time per question and confidence, same analysis; per-concept breakdown to find where the adaptation helps least.
* Fidelity: chrF against the NCERT Hindi edition per aligned paragraph (reference text is paragraph-aligned by index with the pack); a subject teacher reviews every flagged sentence and 20% of unflagged ones using a 3-point rubric (correct / imprecise / wrong).
* All raw rows are exported with `GET /api/report.csv` and kept with the repo's results folder.

## 6. Threats to validity and how we handle them

| Threat | Mitigation |
|---|---|
| Learning from Part 1 inflates Part 2 | Matched but non-identical questions; reverse-order arm |
| Questions easier in Hindi by accident | Teacher reviews pair difficulty before the pilot; swap pairs flagged as unequal |
| Participants already fluent in English | Screening question; report results split by self-reported English comfort |
| Model errors in the adaptation | Verifier flags + teacher review before the study; errors found are reported, not hidden |
| Small sample | Report CI, not just means; present as a pilot, not a trial |

## 7. Timeline

| Date | Milestone |
|---|---|
| 11-13 Dec 2026 | Round 1 submission |
| 17-20 Dec | Generate and teacher-review the study packs (2 chapters, Hindi) |
| 21-30 Dec | Pilot sessions (30 participants) |
| 31 Dec - 2 Jan | Analysis, charts for the deck, demo video |
| 20 Jan 2027 | Finale: Kannada pack added for the Bengaluru audience |
