# Responsible AI, privacy and limitations

## What the model can and cannot change

- Equations, formulae, quantities and symbols are masked before any model call and restored verbatim. A rung that does not contain every token exactly once fails a deterministic check. The model never sees the equation text, so it cannot alter it.
- Every number in the source must appear in both generated rungs.
- Technical vocabulary comes from a curated file with sources, injected into the prompt. A pair the model proposes on its own is stored and shown as *unofficial*, not blended in.
- Each generated rung sits next to its source paragraph; the original is one tap away on every paragraph.

## What is shown, not hidden

- A paragraph that fails a check twice is marked *needs review* and the failures are listed under it.
- A second model flags sentences the source does not support, or points it leaves out. The flags are shown under the Hindi rung with the sentence quoted. There is no fidelity score, because a score invites trust the method cannot support.
- An item that a second model cannot answer from its paragraphs, or answers differently from the key, is flagged, kept out of placement and the check, and listed for the teacher.
- A model refusal is recorded on the section as such.
- The app says when it is running on the mock provider, so placeholder text cannot be mistaken for generated text.
- The reference chapter is labelled as hand-authored.

## Teacher in the loop

The Review tab lists every paragraph, markers first, and records ok / minor / wrong with a correction per rung. A correction can be applied: it replaces the rung in the pack, goes through the same deterministic checks, and is stored with any failures those checks raise, so a teacher's fix is never silently exempt from the equation and number guarantees. The latest verdict per paragraph and rung is counted; that count is the correction rate we report. A term the model proposed can be approved from the Terms tab; approved pairs go to a separate file and the curated file is never changed by the app. Our position: no generated chapter goes to a class before a subject teacher has reviewed it, and the review counts go into the results, whatever they are.

## The tutor

Answers only from the chapter, at the learner's rung, and cites paragraph ids. The system prompt tells it to say when a question is outside the chapter. It receives the learner's recently missed concepts (by concept name, from events) and nothing else about the learner.

## Prompt injection

Chapter text is data. It is placed inside a delimited document block in the prompt, model output is validated against a schema, the checks are deterministic, and the UI never renders model text as HTML. The mock provider has a test hook that flags a sentence containing "ignore previous instructions", and the pipeline test asserts the flag lands on the right paragraph; a real-model injection test on a doctored chapter is on the list before any classroom use.

## Privacy

- No name, email, phone number or device identifier is collected or stored. The only participant field is an anonymous code handed out on paper.
- Uploaded files are read once for text extraction and are not stored; the extracted text is stored with the lesson.
- Learner events hold a concept, an item id, a language, correctness, whether "I don't know" was chosen, milliseconds, rungs and a diagnosis. A blocker event holds one English word the student tapped. They are needed for the diagnosis itself and for the pilot analysis.
- A pack shared as a file carries the chapter and its generated rungs, flags and teacher marks; it carries no learner data. Answers given on a device the server does not know stay on that device.
- Deleting a lesson deletes its events and reviews.
- Nothing we hold is used to train a model. API calls go to the configured provider under its terms: Anthropic's API data terms for Claude, Google's Gemini API terms for Gemini. Google's free tier terms allow Google to use submitted content to improve its products, so on the free tier the chapter text and tutor questions should be treated as shared with Google; the paid tier does not carry that clause. Check the current terms before a classroom deployment. Learner events never go to a model; the tutor receives concept names only. The deployment for a school would run on the school's own machine with the packs generated once.

## Cost and access

A server that is reachable beyond one laptop can require a token for the four endpoints that spend money and can stop generation for the day at a spend cap. The cap is computed from token counts and list prices, so it is an estimate; the account's own limits remain the hard stop.

## Limitations we know about

- The glossary rows are entered by us and marked `curated`; they have not yet been verified by a subject teacher, and they cover two chapters' worth of vocabulary.
- The checks catch structural errors (lost equation, lost number, wrong term), not a wrong explanation in fluent Hindi. The second-model flags help but are not a guarantee; the teacher review is the guarantee.
- The diagnosis (language versus concept) rests on one Hindi twin per item. A student can get the Hindi item wrong for reasons other than the concept. "I don't know" separates an honest blank from a wrong guess, and a retest after a day separates a lucky guess from a cleared concept, but neither makes the diagnosis a measurement. We treat it as a prompt for what to show next, not as a label on the student.
- Real generation has not been run on this machine, so the cost, wall time and flag rates in this repository are estimates or test values, not measurements.
- Hindi only. Another language needs a terminology source anchored to its state textbooks before any code is written.
- On-device text-to-speech quality depends on the phone's installed voices. Rung 1 is now split into Hindi and English runs with a voice each, which removes the worst mispronunciations; a phone without a Hindi voice still reads the Hindi badly, and the app says which voice it found.
- The answerability check uses a second model as a reader. It catches an item that cannot be answered from the text or whose key is wrong; it does not catch an item that is answerable but trivial.
