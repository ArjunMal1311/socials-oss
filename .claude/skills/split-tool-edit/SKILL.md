---
name: split-tool-edit
description: Turn a raw talking-head clip about a tool or app into a split tutorial reel - a two-line header (plain line plus a blue box line), a browser-window card on top showing the tool's key lines that get highlighted as they are said, captions with blue serif-italic key words, the speaker in a rounded blue-bordered frame below, and dark full-screen moments with a huge gradient number. Use for tool reviews, AI tool demos and 'this free tool does X' reels. Free tools only.
---

# split-tool-edit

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
Top level: `header` [line 1, line 2 in the blue box], `url` (text in the address bar), `bg` ("grid" or "sky"), `keys` (word indexes shown blue).
Beats: `"mode": "split"` with `page` {`title`, `body`, `dark`, `hl`: [word, "phrase in body"]}; `"mode": "stat"` with `stat` ("30+") and a `page` body; `"mode": "full"` for you full screen.
Card text comes only from what the speaker says - never invent features.

Common plan.json fields: `speed` (1.1, pitch kept), `max_gap` (0.2: longer pauses are cut), `frame_x` (where your face is across a landscape source, 0-1), `look` (`contrast`, `sat`, `gain` [r,g,b], `lift`, `vignette`), and `beats`: `[{"span": [first word, last word], "zoom": 1.0, "key": word, ...}]` - the zoom changes on a hard cut at every beat, and `key` words get a sound tick.

## How the look works
- Light grid background, header with a blue box line in serif italic.
- Browser card with traffic-light dots; its page changes per beat and the said phrase gets a blue highlight sweep.
- You in a rounded frame with a blue border; captions 1-3 words with blue serif-italic key words.
- Blur-to-sharp when the layout changes.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Inter and Instrument Serif, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
