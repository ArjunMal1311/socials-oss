---
name: pill-caption-edit
description: Turn a raw talking-head clip into a warm documentary-style reel - terracotta grade with a terracotta fade from the bottom, left-aligned caption blocks that build word by word (a small-caps first line, then big condensed caps), the key phrase in a rounded terracotta pill, a "!" badge on lines that matter, a name lower third with a tick badge, and a punch-in on every other beat. Use when someone asks for documentary, wellness, interview or warm editorial captions. Free tools only.
---

# pill-caption-edit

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
Top level: `name`, `title` (lower third), optional `color` (pill colour, default #C45A3C).
Beats (one caption block each, 1-3 s): `pill` [first, last] (the key phrase), `alert` (true for the "!" badge), `zoom` (alternate 1.0 and about 1.3 for the cut-in feel).

Common plan.json fields: `speed` (1.1, pitch kept), `max_gap` (0.2: longer pauses are cut), `frame_x` (where your face is across a landscape source, 0-1), `look` (`contrast`, `sat`, `gain` [r,g,b], `lift`, `vignette`), and `beats`: `[{"span": [first word, last word], "zoom": 1.0, "key": word, ...}]` - the zoom changes on a hard cut at every beat, and `key` words get a sound tick.

## How the look works
- Warm terracotta grade and a terracotta fade up from the bottom.
- Captions left aligned: first line small caps, next lines big condensed caps (Anton), words appear as said.
- The key phrase sits in a rounded terracotta pill that springs open.
- A hard punch-in on alternate beats stands in for a B-roll cut.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Inter and Anton, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
