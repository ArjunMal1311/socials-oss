---
name: glass-ribbon-edit
description: Turn a raw talking-head clip into a premium violet reel - your room darkened and washed violet, a glowing glass ribbon wrapping behind you, a cream card behind your head whose rows tick as you talk, and short glass scenes between your lines (cards stacking along a light line with a search bar typing your next words, or a button a cursor clicks with rings rippling out). Captions are two small words plus one big serif italic word. Use when someone gives a talking-head clip and asks for a premium, glassy, violet or "ribbon behind me" edit. Free tools only (ffmpeg, whisper, rembg, HyperFrames).
---

# glass-ribbon-edit

Input: one raw talking-head clip (any size; centre-cropped to 9:16). Best at 10-20 s. Output: `<workdir>/out/final.mp4`, 1080x1920, 30 fps, -14 LUFS.

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (`npx hyperframes@latest`). The cut-out model (about 170 MB) downloads on first run to `~/.rembg/models/`.

## Steps
1. **Plan:** `scripts/run.sh plan <clip> <workdir>` (`MODEL=medium.en` for names). Writes `plan.json` and prints the beats.
2. **Review** every beat (about 2 s each, the look changes on every beat):
   - `speaker` - you. `pill`: 2-3 words you say, on a cream pill under the caption. Optional `card`: `{"title": "All|night", "rows": ["agents work", "all the night"]}` (`|` breaks the title line); rows tick one by one.
   - `cards` - no you: `cards` (up to 3 short labels) stack along a light line; `search` types your next words letter by letter.
   - `button` - no you: `label` on a cream button; the cursor clicks it on the key word.
   - `big`: the key word(s), in big serif italic; the two words before it come in small.
   - A scene without you about every third beat, never first or last. Use only words you say.
3. **Render:** `scripts/run.sh render <clip> <workdir>`. About 10 minutes for 12 s.
4. **Check** `<workdir>/out/sheet.jpg`: ribbon visible on both sides of your head, card above your head, caption and pill on your chest.

## plan.json
`tint` (default `#7B5CFF`) and `tint_mix` set the room colour; `color` is the glow; `bg_dim` how dark the room gets; `caption_y` the caption height (0.78).

## How the look works (the reverse-engineered rules)
- **Room:** you are cut out and stay lit; the room behind you is darkened, desaturated and washed in the accent colour.
- **Ribbon:** a wide translucent band with two bright glowing edges, drawn in at the start and drifting slowly, behind you at head height.
- **Card:** cream frosted card top-left with a serif italic title and rows with check circles that fill in turn; a round icon tile beside it.
- **Glass scenes:** violet gradient with soft vertical stripes and glowing orbs; a thin light line draws down while cream cards pop in along it; a search bar types the words you are about to say.
- **Button:** a cream pill button, a cursor glides in, the button dips on the click and three rings ripple out.
- **Cuts:** a short blur-to-sharp whenever the picture changes between you and a scene.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Inter and Instrument Serif, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** rembg (MIT), faster-whisper (MIT), HyperFrames (see its licence).
