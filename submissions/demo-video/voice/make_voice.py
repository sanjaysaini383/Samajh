"""Generate the narration from voice/lines.json with word timings.

Writes voice/<id>.mp3 per line, one joined track assets/audio/voice.mp3 (normalised to -16 LUFS) with a fixed gap
between lines, and voice/voice.json with every word's absolute start time in the joined track, which the
compositions use to land text on the word that says it. Run from the project root:
    py -3.14 voice/make_voice.py
Requires edge-tts (pip install edge-tts) and ffmpeg on PATH.
"""
import asyncio
import json
import subprocess
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent.parent
VOICE_DIR = ROOT / "voice"
OUT_DIR = ROOT / "assets" / "audio"
SPEC = json.loads((VOICE_DIR / "lines.json").read_text(encoding="utf-8"))


async def synth(line: dict) -> dict:
    tts = edge_tts.Communicate(line["text"], SPEC["voice"], rate=SPEC.get("rate", "+0%"), boundary="WordBoundary")
    words = []
    mp3 = VOICE_DIR / f"{line['id']}.mp3"
    with open(mp3, "wb") as f:
        async for chunk in tts.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({"text": chunk["text"], "start": chunk["offset"] / 1e7, "end": (chunk["offset"] + chunk["duration"]) / 1e7})
    wav = VOICE_DIR / f"{line['id']}.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "48000", "-ac", "1", str(wav)], check=True)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)], capture_output=True, text=True, check=True).stdout.strip())
    return {"id": line["id"], "text": line["text"], "duration": dur, "words": words}


async def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    lines = [await synth(line) for line in SPEC["lines"]]
    gap = float(SPEC.get("gap_s", 0.35))
    gap_wav = VOICE_DIR / "gap.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", str(gap), str(gap_wav)], check=True)
    t = 0.0
    concat = []
    for i, line in enumerate(lines):
        line["start"] = t
        for w in line["words"]:
            w["abs"] = round(t + w["start"], 3)
        concat.append(f"file '{(VOICE_DIR / (line['id'] + '.wav')).as_posix()}'")
        t += line["duration"]
        if i + 1 < len(lines):
            concat.append(f"file '{gap_wav.as_posix()}'")
            t += gap
    (VOICE_DIR / "concat.txt").write_text("\n".join(concat) + "\n", encoding="utf-8")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(VOICE_DIR / "concat.txt"), "-c", "copy", str(VOICE_DIR / "voice.wav")], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(VOICE_DIR / "voice.wav"), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-b:a", "160k", str(OUT_DIR / "voice.mp3")], check=True)
    (VOICE_DIR / "voice.json").write_text(json.dumps({"total": round(t, 3), "lines": lines}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"voice.mp3 {t:.1f} s, {sum(len(l['words']) for l in lines)} words")
    for line in lines:
        print(f"  {line['start']:6.2f}  {line['id']:<9} {line['duration']:5.2f}s  {line['text'][:60]}")


asyncio.run(main())
