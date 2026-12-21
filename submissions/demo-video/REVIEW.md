# Review of the Samajh demo film

Pass made on the HyperFrames check report and snapshots at the QA frames of SPEC.md plus the seams
(40.8/41.0, 58.4/58.7, 70.3/70.5, 78.1/78.4, 83.7/84.3). The audio was measured, not heard.

## Beat frames, read as a stranger

- 2 s: a textbook paragraph arriving word by word on paper, with its chapter title. Reads as a textbook.
- 12 s: the prose has gone faint and three underlined words stay sharp: chemical reaction, reactants, products.
- 17 s: an exam question card sits over a faint Hindi paragraph. The card is in English.
- 20 s: the real home page, dark hero on the left, a white card cycling rungs on the right.
- 33 s: the real reader on P4, R3 selected, the equation highlighted in yellow.
- 45 s: the check, option D red with "Not this one."
- 52 s: "Language gap" card with the English and Hindi sentence together.
- 56 s: the same page, a drawn note on the empty right side: "Wrong in Hindi too? Concept gap."
- 62 s: the progress map with "1 language gaps" on P1.
- 68 s: the review page pushed in on "Items kept out of the check".
- 76 s: original beside rung 1, "ok" chosen, "Saved: ok".
- 82 s: the terms list filtered to "oxi" with Approve buttons.
- 88 s: a phone in a dark bezel, "Works offline on a phone."
- 101 s: two columns, Built and Not done yet.
- 115 s: the mark, Samajh समझ, the line, the repository.

## Fixed in this pass

- t=16.5 · wall · exam card over the Hindi text flagged as overlap → marked the overlap as intended.
- t=0 · wall · first frame empty → the chapter heading is on screen from frame 0.
- t=5.7-9.1 · wall · 3.35 s with nothing moving → the terms underline at 8.7 instead of 9.2.
- t=2 · wall · paragraph too small for the frame → 46 px, Hindi 48 px.
- several · labels at 20-24 px under the 28 px floor → 28 px (exam label, note label, column labels).
- t=67.8-71.5 · review still · 3.7 s dead hold → the still ends at 70.4 and the compare footage,
  which scrolls at once, starts there.
- t=39.3 · reader → check · the recorded tab click fell inside the reader scene → reader runs at 0.85x so
  the click is the seam at 40.9, the check opens on it.
- t=58.7 · check → progress · the recorded tab click now lands at 58.7, on "The progress map".
- clicks · sound placed on the measured frame changes of the recording, not on the recorder's markers.

## Kept on purpose

- The English paragraph (81 words) and its Hindi translation are on screen for less than their reading
  floors: they are the wall, an object to recognise, not a line to read. The words that must be read are
  the three terms, the exam question, and the lines on paper, all held past their floors.
- wall.html holds 7 timed elements. It is one scene of one object changing state; splitting it would
  spread one beat over files.

## Still open (P2)

- The recorded cursor jumps a little at 70.4 and 78.2 where the footage is cut inside the same page.
- Playback runs at 0.72x to 1.2x in four scenes to land clicks on words; the cursor glides a touch slower
  or faster there.
- The music bed is a 27 s catalog loop repeated; a longer track would avoid the loop point.
