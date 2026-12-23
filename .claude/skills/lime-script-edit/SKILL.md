---
name: lime-script-edit
description: Turn a raw talking-head clip into a dark cinematic reel with lime captions - small lowercase words, the key words big in lime with one in a flowing script, a name lower third with an outlined pill, and retro desktop pop-up windows that type the line that matters over a dimmed, blurred shot. Use when someone asks for cinematic, moody, lifestyle or storytelling captions. Free tools only.
---

# lime-script-edit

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
Top level: `name`, `title` (lower third).
Beats: `big` [first, last] (lime words), `script` (the one word in script), or `"mode": "popup"` with `head` [first, last] (words typed in the window), `window` (title bar text), `button` (default "Done").

Common plan.json fields: `speed` (1.1, pitch kept), `max_gap` (0.2: longer pauses are cut), `frame_x` (where your face is across a landscape source, 0-1), `look` (`contrast`, `sat`, `gain` [r,g,b], `lift`, `vignette`), and `beats`: `[{"span": [first word, last word], "zoom": 1.0, "key": word, ...}]` - the zoom changes on a hard cut at every beat, and `key` words get a sound tick.

## How the look works
- Dark cinematic grade, low saturation, heavy vignette, black fade at the bottom.
- Captions: small lowercase white words, then the key words big in lime (#D8F35A), one of them in a script face.
- Pop-up: a grey bevelled desktop window with a blue title bar pops in in four steps; the headline types word by word.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Inter, Archivo and Great Vibes, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
