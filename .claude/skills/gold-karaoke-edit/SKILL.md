---
name: gold-karaoke-edit
description: Turn a raw talking-head clip into a warm gold motion-graphics reel where the look changes on every beat - a headline over you with a gold rim, your line set big over a blurred copy of you, a tall cream-to-gold word behind your head, amber title scenes - with karaoke captions (one gold word per line) and gold wipes. Use when someone gives a selfie/podcast/talking-head video and asks for a premium gold edit, karaoke captions, pull quotes, "word behind my head" in gold, or a warm luxury reel look. Free tools only (ffmpeg, whisper, rembg, HyperFrames).
---

# gold-karaoke-edit

Input: one raw talking-head clip (any size; centre-cropped to 9:16). Best at 8-20 s. Output: `<workdir>/out/final.mp4`, 1080x1920, 30 fps, -14 LUFS.

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (HyperFrames runs through `npx hyperframes@latest`). The cut-out model (about 170 MB) downloads on first run to `~/.rembg/models/`.

## Steps
1. **Plan:** `scripts/run.sh plan <clip> <workdir>` (`MODEL=small.en` hears names better). It writes a first-pass `<workdir>/plan.json` and prints every word with its index and the planned beats.
2. **Review the plan. This decides how good the edit is.**
   - **Fix misheard words** in `<workdir>/assets/words.json` by index ("PhD" for "PSD").
   - **Give each beat a kind** (`mode`), changing every 1-3 s:
     - `headline` - you stay in shot with a gold rim, the room blurs, a short headline sits at the top (`headline`: `[first, last]` word, 2-5 words). Good for the opening line: it puts words on screen from frame 0.
     - `quote` - your line, set big, builds word by word over a blurred copy of the shot. Use it for the line with the number or the surprise.
     - `behind` - a tall word behind your head. One to three words; keep the meaning ("NOT A WEBSITE", never just "WEBSITE").
     - `title` - an amber scene, no you: a small label, then the rest of the line in big condensed type. Use once.
   - **`big`** - the words that turn gold (serif italic in text, the word itself behind you). A number, a name, the thing you want remembered.
   - End on `behind` or `headline`, so the last frame is you.
3. **Render:** `scripts/run.sh render <clip> <workdir>` - cuts pauses, speeds up 1.1x, centre-crops, grades warm, cuts you out, dims the room, builds `index.html`, renders. A 12 s clip takes about 5 minutes on a CPU.
4. **Check** `<workdir>/out/sheet.jpg`: headlines inside the frame, the word behind you covered at the bottom by your head, karaoke on the chest (move `caption_y` if it sits on your mouth), nothing important in the bottom 20%.

## plan.json
```json
{"speed": 1.1, "max_gap": 0.25, "grade": "amber", "bg_dim": 0.75, "bg_sat": 0.8, "color": "#E9B44C", "caption_y": 0.78,
 "groups": [{"span": [0, 10], "big": [2], "mode": "headline", "headline": [0, 2], "zoom": 1.0},
            {"span": [11, 20], "big": [16, 17, 18, 19], "mode": "quote", "zoom": 1.0}]}
```
- `span` is the beat's `[first, last]` word; spans follow each other with no gaps.
- `bg_dim` / `bg_sat`: how bright and how colourful the room stays around you.
- `color` is the gold. Any warm accent works.

## How the look works (the reverse-engineered rules)
- **Warm grade, you stay lit:** the room around the cut-out is dimmed a little and the whole frame is pulled warm (blue down), with a soft vignette and a dark fade at the top.
- **Headline beats:** the room blurs and darkens behind you; you get a thin gold rim (two drop-shadows); a white headline at the top with the key word in Instrument Serif italic gold.
- **Quote beats:** a short gold dash, then your line in big white type, left aligned, each word appearing as you say it; gold serif italic on the key words. Underneath, a blurred dark copy of the shot.
- **Behind beats:** the word in Anton, filled with a cream-to-gold gradient, as wide as the frame allows, rising slightly as it lands and growing 5% while it stays; a thin dotted ring turns behind it.
- **Title beats:** an amber radial glow, a small spaced label, then two words per line in big condensed cream type that rise in as you say them.
- **Karaoke:** a dark rounded pill, uppercase, words appear as you say them, one gold word per line (the key word, or the longest strong word).
- **Gold wipe:** a soft gold band crosses the frame in 0.26 s every time a quote or title beat starts or ends.

## Limits
- The cut-out (rembg `u2net_human_seg`) is trusted for head and shoulders; below the chest the layer is solid.
- Big words behind you need some room above your head. When your head starts very high, the shot moves down for that beat.
- Runs on the CPU. Long clips (60 s+) take 15 minutes or more.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`).
- **Fonts:** Inter, Anton and Instrument Serif, all SIL OFL 1.1 (`fonts/OFL-*.txt`).
- **Tools:** rembg (MIT), faster-whisper (MIT), HyperFrames (see its licence).
