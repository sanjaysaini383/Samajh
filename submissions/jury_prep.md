# Jury preparation: the ten hardest questions

Answers are written to be spoken in under a minute each. Where an answer depends on pilot data, say what the data shows on the day; never quote a number that is not in the log or the pilot report.

**1. NCERT already publishes every Class 11 and 12 science textbook in Hindi. Why does Samajh exist?**

Because the Hindi edition is where the student is, not where they need to go. The exam, the lecturer and the next book are in English. A student who reads the Hindi edition understands the chapter and still cannot answer the English paper. Samajh uses the Hindi edition as an asset, as the source of official terminology and as a baseline in our evaluation, and its job is to move the student from that Hindi explanation to the English original. For college material and lecture notes there is no Hindi edition at all, and the same pipeline applies.

**2. Isn't this ChatGPT with a prompt?**

A chatbot explains a paragraph when asked. Samajh does four things a chatbot does not do by design: it holds equations and numbers fixed with masking rather than asking the model nicely; it forces official Hindi terminology from a curated glossary; it asks every check twice, in English and Hindi, and uses the pair to separate a vocabulary miss from a concept miss; and it tracks a rung per paragraph so the student ends at the English original. The prompt is the smallest part of the product. The loop, the checks and the glossary are the product.

**2a. Physics Wallah and Doubtnut already explain science in Hinglish to millions of Hindi-belt students. Embibe already diagnoses concept gaps. What do you add?**

They are good at what they do and we checked them before claiming anything (the table is in the repo). Physics Wallah explains in the language the student thinks in, and stops there; the student still cannot read the English page. Embibe diagnoses which concept is missing, and cannot tell whether a miss was the concept or the English word for it, because its items are in one language. Samajh starts where Physics Wallah starts and ends at the English textbook, and its diagnosis has two axes, language and concept, because every item is asked in both. A Physics Wallah student is exactly our user. We do not claim to be first at explaining in Hindi, at prerequisites or at glossaries; we claim the rung ladder and the bilingual pair, and we say "we did not find" rather than "nobody does".

**3. You say a second model flags unsupported sentences. One model checking another proves nothing.**

Agreed, and we do not present it as proof. The order is: deterministic checks first (tokens restored, numbers present, terms used, paragraph alignment), which catch the mechanical errors; a second-model pass that produces flags, not scores; and a subject teacher who reviews every paragraph in the pilot sections and whose counts of ok, minor and wrong are the only "accuracy" number we report. The flags exist to point the teacher at the right paragraphs faster.

**4. Your before-and-after will have practice effects. The student sees the same concepts twice.**

The in-app rung progression is a learning tool, and we do not use it as the evidence. The evaluation is a within-subject, counterbalanced comparison: each student reads one section with Samajh and a matched section as original English, order alternated, tested with teacher-written English items the model never saw, with no feedback during test items, plus a delayed vocabulary test two days later. We pre-register the primary outcome in the README before the pilot. If the result is null, we report it as null.

**5. A multiple-choice miss is 75 percent signal at best. How can you call a miss "language" or "concept" from one item?**

We cannot, and we do not. The diagnosis is shown to the student as "probably a vocabulary gap", it drives what is shown next (a glossed sentence versus the prerequisite paragraph), and the cost of being wrong is small: the student reads one more paragraph. For the teacher we show counts aggregated over items and students, never a label on an individual. Over a chapter the pattern is informative even when any single item is noisy.

**6. What about diagrams, graphs and tables? Science textbooks are full of them.**

Not adapted in Round 2, and the student sees the original figure with its original caption at every rung. The text pipeline handles captions and in-text references. Diagram descriptions in Hindi for blind and low-vision learners are the first item on the roadmap after the finale, with the same mask-and-check discipline applied to any numbers in the figure. We would rather say this plainly than show a half-working figure feature.

**7. What does a chapter cost, and what happens at a million students?**

Our estimate before the first real run is about a dollar per typed chapter with Opus 5.5, and the pipeline logs the actual figure per stage, so by the deck we will quote the measured number. The important property is that a chapter is generated once and cached, so cost scales with the number of chapters, not the number of students. The entire NCERT Class 11 and 12 Physics and Chemistry syllabus is a few dozen chapters. A state board or NGO could generate its syllabus once and serve it as static packs from a school server. Only the tutor costs per student, and it runs at low effort.

**8. Students upload copyrighted textbooks. Is that legal, and what do you do with the text?**

Students upload material they already own for their own study, the text is processed to produce their lesson pack and the upload is deleted; we do not redistribute uploaded chapters. NCERT textbooks are also published free online by NCERT itself, and our pilot uses them. For a deployment that pre-generates packs for a syllabus, the deploying institution would do so under its own rights, which for a state board is its own material. On data: no account, no personal fields, events under a code handed out on paper, consent form in Hindi, and nothing is used to train anything.

**9. Why Hindi, and does this generalise to languages where official terminology is weaker?**

Hindi first because the team can judge the output, the NCERT Hindi editions give us official terminology and the largest number of Hindi-medium students enter English-medium science each year. The method generalises wherever an official terminology source exists: Karnataka, Maharashtra, Tamil Nadu and other state textbooks carry their own science terms. Kannada is next for the finale. Where no official source exists, the glossary is built by a teacher and the model's proposals stay marked as unofficial until accepted. We will not claim "22 languages" until each one has a glossary and a reviewer.

**10. What works offline, honestly?**

Everything after generation. The pack holds the three rungs, the glossary and the item pairs, so reading at any rung, the whole check loop, rung progression and event logging run from IndexedDB with no connection, and events sync when one returns. Generation needs a connection because the model is remote, and the tutor needs one. We show that split in the interface rather than claim "works offline" without qualification.

Two more to have ready:

**11. Why not fine-tune a small open model or use Bhashini and avoid API dependence?**

Translation is the part of the problem that is already solved; explanation at controlled difficulty with held-constant terminology, and parallel item writing, are not, and the quality difference is visible in the first paragraph. For Round 2 the right call is the strongest model behind a provider interface that the code already has, with a deterministic mock for tests. A fine-tuned small model for R1 generation is a sensible cost project once there is a corpus of teacher-approved paragraphs to train on, which the review table starts collecting.

**12. Is there evidence that moving from Hindi explanation to English text works pedagogically?**

It is how bilingual science teachers in Hindi-belt classrooms already teach: explain in Hindi, test in English. The design draws on scaffolding and gradual release, which are standard in reading instruction, and on translanguaging practice in multilingual classrooms. We are not claiming the literature proves our product; we are claiming the pilot is designed to test it, and the result, whatever it is, will be in the deck.
