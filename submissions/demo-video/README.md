# Samajh demo film

A two-minute narrated demo of the Round 2 prototype, built as a [HyperFrames](https://hyperframes.heygen.com)
project: HTML scenes rendered frame by frame to MP4. Every screen in it is the real product, recorded
from the running app; the only drawn things are the paper scenes (the opening paragraph, the exam card,
the "concept gap" note, the offline and stack cards, the end card).

## Files

- `STORYLINES.md`, `SPEC.md`, `REVIEW.md`: the three candidate films, the chosen film as numbers, and the review notes.
- `index.html`: the root; mounts the eleven scenes from `compositions/` and places the voice, music and effects.
- `voice/lines.json` + `voice/make_voice.py`: the narration, one line per beat, and the script that
  synthesises it with Microsoft Edge TTS (`en-IN-NeerjaNeural`) and writes `voice/voice.json` with every
  word's time. Scenes land their text on those times.
- `assets/clips/`: the two screen recordings made by `scripts/record_demo.mjs` (desktop 1920x1080, phone 780x1688).
- `assets/audio/`: the voice track normalised to -16 LUFS, the music bed (a HeyGen catalog loop resolved with
  `hyperframes media-use`, trimmed and crossfaded to the film's length), and four bundled effects. `assets/stills/`: two frames of the desktop recording.
- `assets/fonts/`: the product's own fonts (Bricolage Grotesque, Inter, Mukta; OFL).

## Rebuild

```bash
# 1. record the product (server on :8000, see the repository README)
node scripts/record_demo.mjs desktop rec && node scripts/record_demo.mjs phone rec
# 2. narration
cd submissions/demo-video && py -3.14 voice/make_voice.py
# 3. check, look, render
npx hyperframes check --json
npx hyperframes snapshot --review
npx hyperframes render --quality delivery --video-frame-format png --output renders/samajh-demo.mp4
```

Renders, the media cache and the tool's reports are git-ignored; the MP4 goes to the hackathon portal, not the repository.
