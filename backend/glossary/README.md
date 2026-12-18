# Hindi terminology file

`hi.csv` is the term list the adapt prompt is anchored to. Columns:

| Column | Meaning |
|---|---|
| `en` | English term exactly as textbooks write it (lower case, singular) |
| `hi` | Hindi term in Devanagari |
| `source` | Where the Hindi form comes from: the NCERT Hindi-edition chapter the team read it in |
| `status` | `curated`: entered by the team from NCERT Hindi-edition usage and still to be verified line by line against the printed edition before the pilot. `verified`: checked against the printed edition by a named reviewer. `unofficial`: proposed by the model for a term not in this file; shown with a marker until a reviewer accepts it. |
| `notes` | Free text |

Rules: one row per English term; no duplicate `en`; the pipeline matches whole words, case-insensitively, and tolerates a plural `s`/`es`. A term the model needs that is not in this file is stored on the lesson as `unofficial`, never written back into this file by the pipeline.

The two Class 9 and Class 10 chapters cover the bundled sample chapters; the Class 11 rows cover the pilot chapter (mole concept, stoichiometry, limiting reagent).
