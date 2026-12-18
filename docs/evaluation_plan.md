# Evaluation plan

The problem statement asks for one learner group, one barrier, real course material in an Indian language, and a measurable before and after. This is the protocol. It was written before any pilot session; the pilot has not been run as of the Round 2 submission, and no result is claimed anywhere in the repository.

## 1. Pre-registered primary outcome

**Accuracy on teacher-written English multiple-choice items after reading a section with Samajh, versus after reading the same kind of section as the original English text, paired within participant.**

Each participant reads two sections of comparable length and difficulty from the same chapter, one in each arm, order counterbalanced, and answers the teacher's items for both. The statistic is the mean within-participant difference in accuracy (Samajh minus English), with a 95% confidence interval and a paired t-test (`scripts/pilot_report.py`). We report the number, the interval and the n, whatever they are.

The items are written by a subject teacher from the original English text, not generated, and not shown to the model. They test the concept in English, because that is what the exam does.

## 2. Secondary and descriptive outcomes

| Outcome | Instrument | Analysis |
|---|---|---|
| Reading time per section, by arm | pilot runner timer (`pilot_reading` events) | paired difference, same method |
| Language versus concept diagnoses | check loop events (`diagnosis` field) | counts per concept and per participant; descriptive. "I don't know" in both languages is recorded as `unknown` and reported separately, not as a concept gap |
| English words that blocked a student | `blocker` events (`detail` = the word tapped on a language-gap card) | top words by count; descriptive; feeds the glossary and the glosses |
| Items flagged by the answerability check | pack `stats.items_flagged` | share of generated items kept out of the check; descriptive |
| Retests survived | learner state `concepts[c].retests` and later check events on a cleared concept | share of cleared concepts cleared again after about a day; descriptive |
| Rung reached per paragraph | `rung_after` on the latest event per paragraph | distribution; descriptive |
| Placement scores | `placement` events | distribution; descriptive |
| Correction rate of generated text | teacher review verdicts (`reviews` table) | share of paragraphs marked ok / minor / wrong, latest verdict per paragraph and rung |
| Deterministic check pass rate | pack `stats` | first-try, after-retry, needs_review per chapter |
| Cost and wall time per chapter | pack `usage` and `stage_seconds` | reported as measured on the pilot chapters |
| Delayed vocabulary recall (if time allows) | 10 glossary terms, English to meaning, one week later | share recalled; descriptive |

## 3. Materials

- Two NCERT Class 11 chapters in English (Chemistry: *Some Basic Concepts of Chemistry*, including the mole concept and limiting reagent; Physics: *Motion in a Straight Line*), generated once with real credentials and frozen, so every participant sees identical text.
- The NCERT Hindi editions as the reference for the glossary and for `scripts/eval_fidelity.py` (chrF of R1 against the Hindi edition paragraph, aligned by index; a fidelity signal, not a target).
- Teacher review of every generated paragraph before the pilot, using the Review tab. Paragraphs marked *wrong* are corrected or excluded; the counts are reported.

## 4. Participants

Target 20 to 30 students who completed Class 10 in a Hindi-medium school and are now in a Class 11 or 12 science stream or a first-year college course taught in English. Recruitment through one college and one coaching centre. Participation is voluntary and anonymous: a participant code on paper, no name, no phone number. Minors with guardian consent. One session of about 30 minutes on a shared phone or their own. The real n is reported; a small n is reported as a small n.

## 5. Procedure (one participant)

1. Participant code is entered on the home screen. No other field.
2. Placement: five English items from the chapter, no help. This sets the starting rung and is itself data.
3. Arm A on section X: in the pilot runner, read (Samajh arm: rungs, terms, check available; English arm: original text only), press done, answer the teacher's items for that section.
4. Arm B on section Y, the other arm.
5. Optional: two questions to the tutor, logged as helpful or not by the participant.

Counterbalancing: half the participants get Samajh first, half English first; sections X and Y swap arms across participants so each section is read in both arms.

## 6. Analysis

- Primary: paired difference in accuracy, mean, 95% CI, paired t-test. Also reported split by placement score, because the thesis predicts the largest difference for low placement scores.
- Secondary: reading time, same method.
- Descriptive: diagnosis counts by concept, with unknown answers and blocker words; rung reached; teacher review counts; check pass rate and items flagged; cost and time. `scripts/eval_pipeline.py` writes the pipeline numbers to `results/`; `scripts/pilot_report.py` prints the learning numbers.
- Export: `GET /api/report.csv`; the raw table is kept with the results, participant codes only.

## 7. Threats to validity

| Threat | What we do |
|---|---|
| Section X easier than Y | Both sections read in both arms across participants; report per-section results too |
| Order effect (second section benefits from warm-up) | Counterbalanced order |
| Items answerable without reading | Teacher writes items that require the section; we check item-level accuracy in the English arm |
| Samajh arm takes longer, so more time explains the gain | Reading time is a secondary outcome and is reported next to accuracy |
| Model errors in the generated text | Teacher review before the pilot; errors reported, not hidden |
| Participants already comfortable in English | Placement score reported as a covariate |
| Small sample | Report CI and n; call it a pilot |

## 8. Timeline

| Date | Milestone |
|---|---|
| 18 to 22 Dec 2026 | Real generation on the two chapters; teacher review; glossary rows verified |
| 23 to 30 Dec | Pilot sessions |
| 31 Dec to 2 Jan 2027 | `pilot_report.py` output into the deck; video; submission by 3 Jan |
| 20 Jan 2027 | Finale; a Kannada paragraph only if a term file exists by then |
