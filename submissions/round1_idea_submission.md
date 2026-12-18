# Round 1 — Idea Submission

Problem Statement 2: Accessible Learning | Limit: 500 words | Format: plain text typed into the portal (no PDF).
Paste-ready copy: `round1_portal_text.txt` · Designed PDF (not for upload): `Samajh_Round1_Professional_Proposal.pdf` (source: `design/`) · Steps: `round1_submission_checklist.md`
Why the text reads this way: `round1_critical_review.md` · Round 2 plan: `round2_blueprint.md` · Jury questions: `jury_prep.md`

Everything below the line is the submission text.

---

**Samajh (समझ): from Hindi-medium school to the English science textbook**

**Problem.** Students who finish Class 10 in Hindi-medium schools and enter Class 11 science or college meet English textbooks and exams. They are not weak at science: many can solve a limiting reagent problem asked in Hindi and fail it in English, because "limiting reagent" is an unfamiliar word, not an unfamiliar idea. NCERT's Hindi editions do not remove this barrier: the exam stays in English, and college material has no Hindi edition.

**Concept.** A student uploads a chapter as PDF, photo or text. Samajh rebuilds it paragraph by paragraph at three rungs: a Hindi explanation keeping each English term beside its official NCERT Hindi equivalent; simplified English with Hindi glosses on hard words only; and the original English. Equations, numbers and units are masked before the model sees the text and restored verbatim, so N2 + 3H2 → 2NH3 is identical at every rung.

**Innovation: the bilingual check.** After each concept, Samajh asks a question in English, as the exam will. A wrong answer is asked again in Hindi, otherwise unchanged. Right in Hindi means a vocabulary gap: it glosses the English sentence and asks a sibling question. Wrong in both means a concept gap: it shows the Hindi explanation and the earlier paragraph it depends on. Each correct English answer moves that concept up one rung; the goal is every paragraph at the original rung. Unlike a translator or chatbot, the aim is a student who reads what once needed translating, and a teacher who knows which misses were language and which concept.

**Where GenAI is needed.** Writing natural Hindi at controlled difficulty with terminology held constant, and producing parallel English and Hindi question pairs. The rest is deterministic: masking, NCERT glossary anchoring, paragraph alignment, number and unit checks. A second model pass flags sentences with no support in the source, for the learner and a reviewing teacher; it does not certify correctness. A first pipeline version runs; nothing is evaluated with students yet.

**Impact, measured in Round 2.** NCERT Class 11 Chemistry (mole concept) and Physics, with Hindi-medium students from our college and a coaching centre. Each student reads one section with Samajh and a matched one in original English, order randomised. Comprehension is tested with teacher-written English questions, not model-written ones, plus time taken and vocabulary recall two days later. A teacher reviews every generated pilot paragraph; we report the correction rate. Targets, not results: higher English-question accuracy with Samajh, and most paragraphs at the original rung by chapter end.

**Responsible AI and scale.** No account or personal data; chapters are deleted after generation, and quiz events are stored under an anonymous code with consent. Uploaded text is treated as data, never as instructions. A chapter is generated once, cached on the phone and reused offline; only generation needs a connection. Kannada is next, anchored to Karnataka state textbook terminology.
