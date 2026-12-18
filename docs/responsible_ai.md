# Responsible AI, privacy and safety

## Principles

1. **Faithful first.** The tool's job is to carry the textbook's meaning across a language barrier, not to be creative. Prompts forbid adding facts; the verifier checks for loss and addition; the learner can always see the source.
2. **Transparent about uncertainty.** Fidelity scores and flagged sentences are shown in the reading view, with the English beside them. Model name, cost and generation time are visible on every pack. Reference packs that were hand-authored are labelled as such.
3. **Grounded tutoring.** The tutor answers only from the chapter, cites sections, and must say when a question is outside the chapter. It never invents numbers or formulas by instruction and is checked in the pilot with a thumbs up/down log.
4. **Private by design.** No accounts, names, emails or phone numbers. The only identifier is an optional anonymous participant code chosen by the pilot coordinator. Chapter text is sent to the model API for processing and is not used for training. Preferences live in the browser.
5. **Honest failure.** A model refusal or an API error is written to the lesson and shown to the user with a retry button. Nothing is silently swapped for a different model or a lower-quality output.
6. **Open.** The code is MIT-licensed so a school, NGO or state board can inspect every prompt.

## Known limitations

* Translation quality varies by language; Hindi is tested, other languages are supported by the same prompts but not yet evaluated. Register and dialect default to standard textbook Hindi.
* Figures and diagrams are not yet described; the extractor handles text. This matters most for blind learners and is first on the roadmap.
* OCR of photographed pages depends on image quality; unreadable regions are marked `[unreadable]` rather than guessed.
* On-device voices depend on the phone; some languages need a server voice (Bhashini / Sarvam) which would send text to a third party.
* The verifier is itself a model; it reduces but does not eliminate errors. A teacher review step is the recommended workflow before a pack is used by a class.

## Content and copyright

Sample chapters shipped in the repo are original text written for this project. NCERT chapters used in evaluation are downloaded by the evaluator from ncert.nic.in and are not redistributed here. Generated packs derived from copyrighted textbooks should be used under the textbook's terms (NCERT permits non-commercial educational use with attribution).

## Safety

Educational science content rarely triggers safety classifiers, but if a request is declined (`stop_reason: refusal`) the lesson shows the decline and the category. Uploads are size- and type-limited. The API exposes no shell or file-system tools to the model.
