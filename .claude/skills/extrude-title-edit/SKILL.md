---
name: extrude-title-edit
description: Turn a raw talking-head clip into a reel where the key words land as huge white 3D titles - heavy italic letters with extruded grey sides and a soft shadow, built word by word as they are said, numbers counting up - with a minimal caption (small white words and one big bold word) between titles. Use for clips with big numbers, bold claims or announcements, or when someone asks for big 3D text, MrBeast-style or headline titles. Free tools only.
---

# extrude-title-edit

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (`npx hyperframes@latest`).

## Steps
1. **Transcribe:** `scripts/run.sh plan <clip> <workdir>` (`MODEL=medium.en` hears names and numbers better). Prints every word with its number.
2. **Fix and plan:** correct misheard names in `<workdir>/assets/words.json`, then write `<workdir>/plan.json` (below). Only use words the speaker says.
3. **Render:** `scripts/run.sh render <clip> <workdir>` -> `<workdir>/out/final.mp4` (1080x1920, 30 fps, -14 LUFS) and `out/sheet.jpg`.
4. **Check** the contact sheet: captions off the mouth, nothing cut at the frame edge, numbers right.

## plan.json
Beats: `title` [first, last] (words that become the 3D title; numbers count up), `pos` ("top" or "bottom"), `key` (the one big word in the minimal caption), `zoom`.
A title on about every other beat; the strongest number or noun of the sentence.

Common plan.json fields: `speed` (1.1, pitch kept), `max_gap` (0.2: longer pauses are cut), `frame_x` (where your face is across a landscape source, 0-1), `look` (`contrast`, `sat`, `gain` [r,g,b], `lift`, `vignette`), and `beats`: `[{"span": [first word, last word], "zoom": 1.0, "key": word, ...}]` - the zoom changes on a hard cut at every beat, and `key` words get a sound tick.

## How the look works
- Titles: Archivo 900 slanted 9 degrees, white faces, 20 stepped grey layers for the 3D side, a soft shadow; each word drops in from big and blurred.
- Numbers count from 0 to the value as they land.
- Minimal caption: small white words with the key word big and heavy.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Archivo and Inter, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
