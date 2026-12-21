GOAL:    A judge who has never seen Samajh knows, by the end card, what a rung is, what the bilingual check
         tells apart, and that it runs offline on a phone; and remembers "understand it in Hindi, answer it in English."
OUTPUT:  HyperFrames, 1920 x 1080, 30 fps
TIME:    118 s x 30 = 3540 frames. Voice is the clock (voice/voice.json, starts at 0.6 s, ends 112.4 s).
         Music bed 95 bpm (no cuts on the beat; the voice sets the cuts).
LOOK:    ground paper #f7f5f0, no texture; ink #171c30; text #30394d; muted #6a7183; line #e6e2d9;
         accent #c8431a on one word or one box per shot; hindi blue #3d4f8c only inside the product's own screens.
         display Bricolage Grotesque 700 at 72 px (6.7% of frame height), tracking -0.02em;
         body Inter 400 at 40 px for the paragraph, 36 px for lines; Devanagari Mukta 500 at 42 px.
         medium: the product's own screens (desktop 1920x1080 recording at 1x and 1.45x punch-ins, phone 780x1688
         recording inside a dark bezel) and paper with type. Cards drawn on paper copy the product's card:
         white, radius 14, 1 px #e6e2d9, shadow 0 1px 2px rgba(23,28,48,.06) + 0 8px 24px rgba(23,28,48,.08).
         No grain, no vignette, no glow.
OBJECTS: the English paragraph (P1 of the sample chapter, verbatim); its exam terms (chemical reaction, reactants,
         products) underlined in accent; the same paragraph in plain Hindi with the terms gone; the exam question
         card (the real item: "During a chemical reaction, what are the starting substances called?" A-D);
         the real home page with the demo card cycling R1/R2/R3; the real reader on P4 with Mg + O2 -> MgO masked;
         the real check (wrong in English, Hindi twin, "Language gap" card); the real progress map ("1 language gaps");
         the real review page (items kept out, verdict, Save); the real terms list with Approve buttons;
         the real phone reader and the real "Pack file downloaded" toast; the mark (icon-512.png) on the end card.
MOTION:  words arrive by blur 6 px -> 0 and opacity 0 -> 1 in 0.13 s, 0.05-0.07 s apart (power2.out), no translate;
         lines arrive the same way; a card arrives on power4.out 0.5 s from +60 px; exits are blur 8 px + opacity 0
         in 0.2 s (power3.in). Camera (punch-in) power2.inOut 0.9 s. Whip: 0.2 s, 180 px, blur 10 px,
         power3.in out / power3.out in. Match cut on a recorded click: next scene arrives at scale 1.03 -> 1 in 0.3 s.
         Dip cut: 40% dark for 3 frames. No springs, no bounce, nothing loops.
SHOTS:   (film seconds; source = recording seconds)
         0.0-7.3    WALL hook. Paper. "Chemical Reactions and Equations / Introduction" small, then P1 word by word
                    (0.2-4.2). "IN ENGLISH" label stamps at 5.55 ("In English"). Sound: bed enters at 0.
         7.3-18.7   WALL tension. 9.2 terms underline in accent ("the science is not the problem"); 11.5 every other
                    word blurs 3 px to 30% ("The English is"); 13.5 swap to the plain Hindi paragraph, terms gone
                    ("a plain translation"); 16.2 the exam card rises ("the exam is still in English");
                    18.25 the card grows past the frame to white. Sound: whoosh 18.4.
         18.7-30.37 HOME. White flash 0.3 s into the real home page (source 0.9-11.4 at 0.9x). Push 1 -> 1.45 on the
                    hero (0.5-1.6). Demo card: R1 until 22.9, R2 22.9-25.5, R3 25.5-28.1, R1 after; the narration
                    names them at 21.4, 24.3, 25.8. Ease back 29.1-30.0, whip out.
         30.37-40.87 READER. Whip in. Source 26.6-37.1: P4 at R1, R2 at 31.75, R3 at 34.3, R1 at 36.6, term hover
                    38.25, Check tab click at 40.87 = cut. Punch 1.45 on the paragraph 32.4-33.3 (equation held
                    across rungs while "copied through exactly"), back to 1 by 40.7.
         40.87-58.88 CHECK. Match cut. Seg 1 source 37.15-44.0: D chosen 42.3, "Check answer" 44.7 (shake, "Not this
                    one"), Hindi twin scrolls in 46.9. Seg 2 source 45.0-54.49 at 0.85x: Hindi check 50.1 (Correct),
                    "Language gap" card 51.8 (whoosh short), Progress tab click 58.88 = cut. Punch 1.3 on the twin
                    46.9-53.3. Drawn note on the empty right side 53.9-58.7: "Wrong in Hindi too? Concept gap.
                    Read rung 1 of that paragraph." Sound: clicks at 42.3, 44.7, 50.1, 58.88.
         58.88-63.9 PROGRESS. Match cut. Source 54.49-59.51. Rows scroll 60.6; punch 1.5 on P1 "1 language gaps"
                    61.8-62.7 ("what the check found there"). Whip out.
         63.9-71.6  REVIEW top (still of source 65.6, real page). Whip in. Push 1 -> 1.5 on "Items kept out of the
                    check" 66.7-67.7 ("A second model flags"). Dip cut out.
         71.6-78.6  COMPARE. Source 66.6-73.6: original beside rung 1, "ok" 73.5, "Save verdict" 75.6
                    ("record a verdict"). Whip out.
         78.6-84.1  TERMS. Whip in. Source 59.75-65.25: "oxi" typed 79.4-81.5, Approve rows; punch 1.4 at 81.6
                    ("stays unofficial"). Fades to paper.
         84.1-92.6  OFFLINE. Phone rises in a bezel on the right (phone source 2.8-11.3, rungs switching) with a
                    whoosh. Left lines: "Works offline" 85.3, "One pack file per chapter" 88.6, the real toast
                    89.9, "Send it on WhatsApp" 90.4. Exit 92.3.
         92.6-107.3 STACK. Paper. Left "Built": FastAPI 93.6, plain JavaScript PWA 94.8, Gemini 96.9.
                    Right "Not done yet" 98.9: classroom pilot 100.2, teacher-written items 103.2,
                    participant codes, never names 104.4. Exit 107.0.
         107.3-118  END. Mark + "Samajh समझ" 107.5 (whoosh low), "Understand it in Hindi." 108.85,
                    "Answer it in English." 110.9, repo URL 112. Holds 6 s. Bed fades 113.5-118.
BANNED:  dark void ground; glow, bloom, particles; purple/blue gradients; glass; three cards in a row; KPI grids;
         a title over a dimmed screenshot; the logo docked in a corner; everything fading up; pill chips outside the
         product's own screens; italic accents; numbered 01/02 labels; monospace labels; any claim the product does
         not do (no pilot results, no NCERT claim, no invented numbers).
QA:      f=60 (2.0 s) words arriving, nothing else; f=175 (5.8 s) IN ENGLISH label on; f=360 (12.0 s) prose blurred,
         three terms sharp; f=510 (17.0 s) exam card up over dim Hindi; f=600 (20.0 s) home page sharp, push begun;
         f=735 (24.5 s) card shows R2; f=1005 (33.5 s) P4 punched in, equation visible; f=1350 (45.0 s) "Not this
         one" red; f=1560 (52.0 s) Language gap card; f=1680 (56.0 s) note beside the card; f=1860 (62.0 s) P1 row
         with "1 language gaps"; f=2040 (68.0 s) Items kept out, large; f=2280 (76.0 s) verdict saved;
         f=2460 (82.0 s) Approve rows; f=2640 (88.0 s) phone + "Works offline"; f=3030 (101.0 s) Not done yet;
         f=3450 (115.0 s) end card complete.
