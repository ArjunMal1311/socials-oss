---
name: caption-pack
description: Add word-timed captions to a talking-head clip in six styles, chosen per beat - bold outline (yellow key word), karaoke pill (word lights gold as it is said), serif mix (key word big in serif italic), highlight box (key word in a blue box), neon outline (pink key word) and typewriter (typed letter by letter on a black strip). Use when someone wants captions on a clip, wants to try caption styles, or match a captions look. Free tools only.
---

# caption-pack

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
Beats: `style` (bold, karaoke, serif, box, neon, type), `key` (the accent word), `zoom`. Top level: `caption_y` (share of height, 0.74), `show_style` (true adds a tag naming the style - for showing styles off).

Common plan.json fields: `speed` (1.1, pitch kept), `max_gap` (0.2: longer pauses are cut), `frame_x` (where your face is across a landscape source, 0-1), `look` (`contrast`, `sat`, `gain` [r,g,b], `lift`, `vignette`), and `beats`: `[{"span": [first word, last word], "zoom": 1.0, "key": word, ...}]` - the zoom changes on a hard cut at every beat, and `key` words get a sound tick.

## How the look works
- bold: Archivo 900, 14 px black outline, pop-in; key word yellow and bigger.
- karaoke: dark rounded pill, the spoken word turns gold.
- serif: small sans words, key word in Instrument Serif italic at 140 px.
- box: bold caps, a blue box wipes in behind the key word.
- neon: outline letters with a cyan glow, key word pink.
- type: monospace typed letter by letter with a block caret.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Archivo, Inter and Instrument Serif, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
