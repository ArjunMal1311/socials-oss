---
name: numbered-list-edit
description: Turn a talking-head clip that lists things (features, tools, tips) into a numbered-list reel - opens on the speaker full screen with big serif captions, then a 'Number One / Two / Three' title with a blue box for each item, a browser card showing that item, captions with blue key words and the speaker in a framed window below. Use for 'X free tools', 'N features', top-5 and checklist reels. Free tools only.
---

# numbered-list-edit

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
Top level: `url`, `bg` ("sky" or "grid"), `keys`.
Beats: one `"mode": "full"` opening, then one `"mode": "number"` beat per item with `label` ("Feature Number"), `number` ("One"), `page` {`title`, `body`, `dark`, `hl`}. Each item starts on the word where the speaker starts it.

Common plan.json fields: `speed` (1.1, pitch kept), `max_gap` (0.2: longer pauses are cut), `frame_x` (where your face is across a landscape source, 0-1), `look` (`contrast`, `sat`, `gain` [r,g,b], `lift`, `vignette`), and `beats`: `[{"span": [first word, last word], "zoom": 1.0, "key": word, ...}]` - the zoom changes on a hard cut at every beat, and `key` words get a sound tick.

## How the look works
- Pale sky background; the opening full screen with big captions.
- Number cards: '<label> Number' and the number word in a blue box that springs in.
- A browser card per item, alternating light and dark; you framed below.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Inter and Instrument Serif, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
