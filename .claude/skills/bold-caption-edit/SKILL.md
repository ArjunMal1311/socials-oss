---
name: bold-caption-edit
description: Turn a raw talking-head clip into a fast bold-caption reel - every pause cut, big heavy captions popping in 1-3 words at a time with key words in yellow or green, a punch-in zoom on a hard cut every 2-3 s, a whoosh into every cut and a pop on every key word. Use when someone gives a talking-head clip and asks for bold captions, "no dead air", podcast-clip or business-creator style edits. Free tools only (ffmpeg, whisper, HyperFrames).
---

# bold-caption-edit

Input: one raw talking-head clip (any size; centre-cropped to 9:16). Output: `<workdir>/out/final.mp4`, 1080x1920, 30 fps, -14 LUFS.

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (`npx hyperframes@latest`).

## Steps
1. **Plan:** `scripts/run.sh plan <clip> <workdir>` (`MODEL=medium.en` hears names better). Prints the caption chunks with key words in [brackets].
2. **Review.** Fix misheard names in `assets/words.json` ("clod" -> "Claude"), then in `plan.json`:
   - `chunks`: 1-3 words each; `key` is the index of the word that lights up (a name, a number, the strong noun or verb), or null. About every other chunk.
   - `beats`: 2-3 s each; `zoom` alternates 1.0 and about 1.2 (the punch-in).
   - `caption_y`: share of the height for the caption centre (0.75 = chest). Keep it off the mouth.
3. **Render:** `scripts/run.sh render <clip> <workdir>`. A few minutes for 15 s (no cut-out).
4. **Check** `<workdir>/out/sheet.jpg`: captions on the chest, key words readable, no word cut at the frame edge.

## How the look works
- **No dead air:** every gap over 0.15 s is cut, the voice is sped up 1.1x with the pitch kept.
- **Captions:** heavy condensed caps (Archivo 900), white with a thick black outline and a drop shadow; each word pops in as it is said; key words 16% larger, tilted 2 degrees, in yellow then green.
- **Punch zoom:** a hard cut between 1.0 and 1.22 zoom every beat, zoomed towards the face.
- **Sound:** a short synthesised whoosh into every cut and a pop on every key word, mixed under the voice.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Archivo and Inter, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
