---
name: podcast-graph-edit
description: Turn a raw talking-head clip into a clean podcast-style reel with chart scenes - cinematic grade with a dark fade at the bottom, a date tag, a name lower third with an orange bar, two-tier captions (small caps run-up, key words big in serif italic caps), and clean off-white chart scenes where your words build the title with the key words in an orange box, a line chart draws and the number counts. Use for talking-head clips with numbers, prices, stats or growth, or when someone asks for a podcast, interview or business-news look. Free tools only.
---

# podcast-graph-edit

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
Top level: `tag` (date, top right), `name` and `title` (lower third).
Beats: `"mode": "talk"` with `big` (word indexes shown big in serif italic caps), or `"mode": "chart"` with `hl` [first, last] (words in the orange box), `chart_title`, `chart_sub`, `line` (values for the line, drawn left to right), `num` ("8%"), `num_from` (count from this), `num_at` (word where the count runs), `num_label`, `tabs` and `active`.
Put a chart beat on every sentence that carries a number. The line must show the shape of what is said (a drop, a rise) - no made-up data.

Common plan.json fields: `speed` (1.1, pitch kept), `max_gap` (0.2: longer pauses are cut), `frame_x` (where your face is across a landscape source, 0-1), `look` (`contrast`, `sat`, `gain` [r,g,b], `lift`, `vignette`), and `beats`: `[{"span": [first word, last word], "zoom": 1.0, "key": word, ...}]` - the zoom changes on a hard cut at every beat, and `key` words get a sound tick.

## How the look works
- Cinematic grade, a dark fade over the bottom half so white type reads.
- Captions: small caps for the run-up words; the key words big in serif italic caps; they blur in.
- Chart scenes: off-white, a title built word by word with an orange box wiping in behind the key words, a black line chart drawing with an orange end dot, a big number counting in the corner, a row of tabs.
- A blur-to-sharp at every change between you and a chart.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Inter and Instrument Serif, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
