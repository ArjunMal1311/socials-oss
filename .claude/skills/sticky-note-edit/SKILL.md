---
name: sticky-note-edit
description: Turn a raw talking-head clip into a planning-wall reel - coloured sticky notes with tape slap on around the speaker as each fact is said and stay, so the frame fills up, plus retro-monitor beats where the big number or phrase types onto a dark screen in yellow. Use for clips that list facts, steps, results or tools, or when someone asks for sticky notes, a planning board or retro computer edit. Free tools only.
---

# sticky-note-edit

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
Beats: `notes` [{"at": word, "text": "2-3 words from what is said"}], or `"mode": "screen"` with `head` [first, last] (words typed on the screen) and `sub` (small line under them).
Up to 8 notes; they take fixed places clear of the face (top band, right side, bottom corners).

Common plan.json fields: `speed` (1.1, pitch kept), `max_gap` (0.2: longer pauses are cut), `frame_x` (where your face is across a landscape source, 0-1), `look` (`contrast`, `sat`, `gain` [r,g,b], `lift`, `vignette`), and `beats`: `[{"span": [first word, last word], "zoom": 1.0, "key": word, ...}]` - the zoom changes on a hard cut at every beat, and `key` words get a sound tick.

## How the look works
- Notes: yellow, pink, cyan, green, orange, violet squares with a strip of tape, condensed caps, a slight tilt, slapped down from big.
- Screen beats: you dimmed and blurred behind a beige retro monitor; yellow condensed caps type on with a glow, scanlines over the glass.
- Caption: your last few words in bold condensed caps.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Archivo and Inter, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
