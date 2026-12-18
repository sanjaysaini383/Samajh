# Critical review of the Round 1 draft, and the refined concept

Written 11 December 2026, before the Round 1 window closes on 13 December. Part A is the jury's view of the earlier draft (the version that opened with "textbooks that speak your language"). Part B is the product we are submitting instead. Part C is the quality-control log for the final 500-word text.

## A. The earlier draft, read as a sceptical jury member

**1. The core is the default GenAI education stack.** Translate the chapter, simplify it, add a summary, worked examples, MCQs, a glossary, audio and a grounded chatbot. Most Problem Statement 2 entries will describe some subset of exactly this list. Nothing in the draft says what a student can do afterwards that they could not do with a general tool.

**2. NCERT already publishes Hindi editions.** Class 11 and 12 Physics, Chemistry, Biology and Mathematics exist in Hindi (भौतिकी, रसायन विज्ञान, जीव विज्ञान, गणित). The draft answers "why not Google Translate" (it keeps the terms, lowers density) but never answers "why not the official Hindi book". It even uses the Hindi editions as a fidelity reference, which concedes the point. A judge who has taught in India sees this in the first paragraph.

**3. Feature by feature, it already exists.**

| Draft feature | Where a judge has seen it |
|---|---|
| Rewrite in simple Hindi at a chosen level | ChatGPT, Gemini, Claude with a one-line prompt; Google Translate or Lens on a photo |
| Summary, worked examples, practice questions | NotebookLM study guides and quizzes, Gemini in Classroom, Khanmigo, every "AI study buddy" app |
| Tutor grounded in the chapter with citations | NotebookLM, Perplexity, ChatGPT with an uploaded file |
| Text-to-speech, speech-to-text | Built into the phone; Bhashini, Sarvam |
| Offline PWA, 50 KB packs | Good engineering, not a reason for the product to exist |

The combination is not a differentiator either. It is the obvious combination. The Indian market adds competitors the earlier draft never mentioned: Physics Wallah and Doubtnut already explain science in Hinglish to millions of Hindi-belt students, Embibe already diagnoses prerequisite gaps from a concept graph, and IIT Bombay's Project Udaan already translates science textbooks into Hindi using official terminology. The full table with sources is in `competitive_landscape.md`, together with the list of claims that are safe to make and the ones that are not.

**4. "Reading level: basic / standard / exam" is undefined.** What is exam-level Hindi? A judge cannot evaluate it and the team cannot measure it.

**5. The verifier claim overreaches.** "A verification pass back-translates each paragraph and scores fidelity" implies a measurement. The fidelity numbers in the sample pack (0.96 to 0.98) were typed into a hand-authored reference file; no model has produced them. One model scoring another model's paragraph is a flag, not a measurement, and the draft presents it as the latter.

**6. Study Mode is not an experiment.** Five English questions, then five Hindi questions on the same concepts, minutes apart, written by the model that wrote the explanation, with no control condition. Three faults at once: practice effect, the model teaching to its own test, and no baseline. A headline such as "accuracy rose 40 points" from this design would be challenged by any evaluator and would cost the team credibility on everything else.

**7. The root problem is missed.** The draft solves "understand this chapter in Hindi". What a Hindi-medium student actually needs is to read and answer in English, because that is what the exam, the next textbook and the lecturer demand. A Hindi lesson pack, however good, keeps the student dependent on Hindi. That is the same outcome as the NCERT Hindi edition, delivered more slowly.

**8. Unsupported numbers.** "Fewer than one in four Indian school students study in English medium" could not be verified against a current UDISE+ release. "Under Rs 30 of inference per chapter" and "within three minutes" have never been run with a real model. "Pilot: 30 Hindi-medium learners, 17 December to 1 January" reads as a commitment without a recruitment plan.

**9. Feature sprawl against a 17-day window.** OCR, TTS, STT, tutor, verifier, glossary, summary, examples, MCQs, short questions, study mode, offline cache, Kannada. A small team ships all of these at 60 percent quality. Judges reward the one thing that works completely.

**10. "Scale" is a list of institutions.** It does not say what deploying it means or what it would cost them.

**What makes a judge remember a submission after a hundred others.** A thesis that fits in one sentence and is not "translate it with AI". A mechanism that produces one visible moment in a demo. A deterministic guarantee that answers the hallucination question before it is asked. An evaluation with a baseline a judge respects, and targets stated as targets. One honest line about what has not been done.

## B. The refined concept

**Thesis.** Samajh exists to make itself unnecessary. It moves a Hindi-medium student from a Hindi explanation to the original English textbook, one paragraph at a time, and tells the student and the teacher whether each miss was a language problem or a concept problem.

**Target user, sharpened.** Students who completed Class 10 in a Hindi-medium school (UP, Bihar, MP, Rajasthan, Chhattisgarh, Jharkhand, Uttarakhand and Haryana boards, and Hindi-medium CBSE schools) and are now in Class 11 or 12 science, or in first-year B.Sc., B.Tech., nursing or polytechnic courses taught and examined in English. Material: NCERT Class 11 and 12 Physics and Chemistry first, because every Indian college entrant has met them, then college texts and lecture notes that have no Hindi edition at all.

**Why the NCERT Hindi edition does not solve it.** The Hindi edition is a destination, not a path. A student who reads it still cannot read the English edition, the English question paper or the English reference book. Samajh treats the Hindi edition as an asset: the source of official terminology (so the model never invents Hindi coinages) and the strongest possible baseline in the evaluation.

**Signature mechanism: rungs and the bilingual check.**

- Three rungs per paragraph. R1: Hindi explanation, each English technical term shown with its official Hindi term and a one-line gloss at first use. R2: simplified English, Hindi glosses only on hard words. R3: the original NCERT paragraph, verbatim.
- Masking. Equations, chemical formulas, numbers with units and symbols are replaced by placeholder tokens before the model sees the text and restored byte for byte afterwards. The model cannot change them. A deterministic check confirms that every token came back exactly once.
- Bilingual check per concept. An English MCQ in exam form. Wrong: the same item in Hindi (same stem, same options, same key). Right in Hindi: "language" diagnosis, then the English sentence with glossed terms, then a sibling item. Wrong in both: "concept" diagnosis, then the R1 explanation plus the earlier paragraph the item points to. Correct in English: the concept's paragraphs move up one rung.
- Per-concept rung state is the learner's visible progress. The chapter is done when its paragraphs are being read at R3.
- The diagnosis is a heuristic aggregated over items. A single MCQ miss is noisy (one in four by guessing), so it is shown as "probably a vocabulary gap", never as a verdict, and the teacher view shows counts, not labels on individual students.

**Deliberately left out.** Reading levels (replaced by rungs). The fidelity score as a headline. The tutor chatbot as a headline feature; it stays as a secondary "ask about this paragraph" that answers at the learner's current rung and only from the chapter. Speech-to-text. Kannada in Round 2. A prerequisite knowledge graph, replaced by one "depends on paragraph" pointer per item.

**Concrete learner journey.** NCERT Class 11 Chemistry, Chapter 1, "Some Basic Concepts of Chemistry", the section on limiting reagent, which uses ammonia synthesis, N2(g) + 3H2(g) → 2NH3(g). The numbers below are an illustration modelled on that section, not a quotation of the book's worked example.

1. Priya photographs the two pages. Samajh extracts the text, masks the equation, the masses (50.0 kg, 10.0 kg), the molar masses and every number, segments the section into paragraphs P1 to P6, and generates R1 and R2 for each.
2. A five-item English placement puts her at R1. P3 reads, in Hindi: "किसी अभिक्रिया में जो अभिकारक (reactant) पहले समाप्त हो जाता है, उसे limiting reagent (सीमांत अभिकर्मक) कहते हैं; वही तय करता है कि उत्पाद (product) कितना बनेगा।" The equation appears exactly as in the book. "limiting reagent" is tappable: सीमांत अभिकर्मक, with the gloss.
3. Check, in English: "50.0 kg of N2 and 10.0 kg of H2 are mixed. Which is the limiting reagent?" She picks N2. Wrong. The same item appears in Hindi: "50.0 kg N2 और 10.0 kg H2 मिलाए गए। सीमांत अभिकर्मक (limiting reagent) कौन-सा है?" She picks H2. Right. Samajh says: "शब्द की बात है। limiting reagent = सीमांत अभिकर्मक." It shows the English sentence with the term glossed, then a sibling item in English. She answers correctly. P3 and P4 move to R2.
4. Next concept: molar mass of NH3 from atomic masses. Wrong in English, wrong in Hindi. Diagnosis: concept. Samajh shows the R1 paragraph on molar mass and the earlier paragraph on atomic mass it depends on, then re-asks.
5. End of session. The chapter map shows four paragraphs at R2, two at R3; three misses tagged language, one tagged concept. The same view, under an anonymous code, is what her teacher sees.
6. Offline. The pack (three rungs, glossary, check pairs) is cached. Steps 2 to 5 run with no connection. Only step 1 needed one.

**A second illustration, from Physics.** NCERT Class 11 Physics, Laws of Motion, Newton's second law. R3, the original: "The rate of change of momentum of an object is proportional to the applied force." R1: "किसी वस्तु के momentum (संवेग) में बदलाव की दर उस पर लगाए गए force (बल) के समानुपाती होती है।" The equation F = dp/dt is masked before generation and appears unchanged at every rung. Check, in English: "If the same force acts on two objects of different masses, which object accelerates more?" Right: the paragraph moves toward R2 and the next item uses "net force" and "acceleration" without glosses. Wrong: the Hindi twin decides whether the gloss or the paragraph on mass and inertia comes next.

**What the comparison looks like.** This is the table for slide 3 of the deck. Every row describes the design, not a measured result.

| A conventional AI learning tool | Samajh |
|---|---|
| Translates the content | Explains in Hindi, then hands the English back one paragraph at a time |
| Generates generic quizzes | Asks each item in both languages and uses the pair to tell a vocabulary miss from a concept miss |
| Answers the question asked | Points to the earlier paragraph a concept-miss depends on |
| One static explanation | Three rungs per paragraph, with the rung chosen by demonstrated understanding |
| Measures completion | Measures English-item accuracy, time, delayed vocabulary recall and the rung reached |
| Optimises immediate access | Optimises for the day the student no longer needs it |

One-line pitch: Samajh helps a student understand what they used to need translated.

**Why GenAI, and why not more of it.** The model does two things rules cannot: write R1 and R2 prose, and write parallel English and Hindi items. Rules do masking, alignment, numeric checks, glossary enforcement, the diagnosis logic, rung progression and caching. No vector database (a chapter fits in context), no agents, no fine-tuning in Round 2. Prerequisite handling stays at one pointer per item on purpose: Embibe already has a 74,000-concept graph, and that is not where the difference lies.

## C. Quality-control log for the final text

Removed, with the reason:

- Every number that cannot be verified today: the UDISE+ medium-of-instruction figure, ₹30 per chapter, three minutes, "30 learners". Replaced by a recruitment route and targets labelled as targets.
- "Fidelity score" and "back-translation". Replaced by "flags sentences with no support in the source" and "does not certify correctness".
- Reading levels. Replaced by rungs.
- The heading "Tested on real material". Nothing has been tested with students. Replaced by a status line: a first pipeline version runs; nothing evaluated with students yet.
- The tutor, TTS and STT from the 500 words. None differentiates; they stay in the product as secondary features.
- The old Study Mode. Replaced by a counterbalanced within-subject comparison with teacher-written items and a delayed vocabulary test.
- "Any scheduled Indian language". Replaced by one named next language and the condition it needs (an official terminology source).
- Checked against the banned-phrase list and for em dashes. None remain.

Five-perspective pass on the final text:

- Accessibility specialist: rung switching is a text-level control that works with screen readers and large text; glosses are tap targets, not hover. Diagrams are not adapted, and we say so when asked (jury prep, question 6).
- GenAI engineer: mask, generate with a schema, check deterministically, then flag with a second model, in that order. Cost is paid once per chapter. The English and Hindi item pairs are themselves model output, so the evaluation uses teacher-written items.
- Educator: this is how bilingual teachers already teach (explain in Hindi, test in English). The diagnosis is actionable. A student who wants to read linearly can override the rung by hand.
- Jury member: thesis in one sentence, mechanism visible in a demo, baseline credible, honesty line present, no slogans.
- Student: the first screen is in Hindi, the goal is clear, and "it is just the word" is encouraging rather than remedial.
