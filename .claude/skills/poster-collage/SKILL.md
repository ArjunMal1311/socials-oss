---
name: poster-collage
description: Turn a raw talking-head clip into a 1980s poster-collage reel - you cut out in front of a new retro poster on every phrase (synthwave sunset with palms, red glow, sunburst, city skyline, teal sky, all drawn in code), a small spaced label, the key words in tall condensed type with a 3D extrude, film grain and a 16 fps cadence, push-in cuts. Use when someone gives a selfie/talking-head clip and asks for a retro, 80s, synthwave, vintage poster or "new background every line" edit. Free tools only (ffmpeg, whisper, rembg, HyperFrames); no stock images.
---

# poster-collage

Input: one raw talking-head clip (any size; centre-cropped to 9:16). Best at 8-25 s. Output: `<workdir>/out/final.mp4`, 1080x1920, 30 fps (16 fps cadence), -14 LUFS.

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (`npx hyperframes@latest`). The cut-out model (about 170 MB) downloads on first run to `~/.rembg/models/`.

## Steps
1. **Plan:** `scripts/run.sh plan <clip> <workdir>` (`MODEL=small.en` hears names better). Writes `<workdir>/plan.json` and prints the words and scenes.
2. **Review the plan.**
   - **Fix misheard words** in `<workdir>/assets/words.json` by index; names are the usual misses ("Lorde" for "Claude").
   - **One scene per phrase, 1-3 s, never longer.** `label` = the words before the key words (up to ~7, small caps), `big` = 1-2 key words (the poster headline), `sub` = a few words after it in small italic, or `null`. Words left out of the headline still appear in the captions.
   - **`bg`**: `sunset`, `glow`, `burst`, `city`, `teal`. No two neighbours the same.
3. **Render:** `scripts/run.sh render <clip> <workdir>` - cuts pauses, speeds up 1.1x, grades warm, cuts you out (the whole body, so the poster shows all around you), builds and renders, then adds grain, vignette and the 16 fps cadence. About 6 minutes for 12 s.
4. **Check** `<workdir>/out/sheet.jpg`: your hands and mic kept by the cut-out, headline above your head, captions on your chest (`caption_y`, 0.80 default), nothing important in the bottom 20%.

## plan.json
```json
{"speed": 1.1, "max_gap": 0.25, "grade": "film", "solid_from": 1.0, "caption_y": 0.80,
 "groups": [{"span": [0, 4], "label": [0, 3], "big": [4, 4], "sub": null, "bg": "sunset", "zoom": 1.0},
            {"span": [5, 8], "label": [5, 5], "big": [6, 6], "sub": [7, 8], "bg": "glow", "zoom": 1.0}]}
```
`solid_from` (share of the height) makes the layer solid below that line if the cut-out loses your hands; 1.0 = never.

## How the look works (the reverse-engineered rules)
- **You in front of a poster:** the whole room is replaced; you keep your own colours with a warm film grade.
- **Backdrops** (SVG/CSS, drawn per scene): sunset = purple-to-orange sky, a sun with widening black stripes across its lower half, a pink-lined horizon, two palm silhouettes; glow = black with a deep red radial glow; burst = orange and yellow rays from behind you; city = sunset sky with a skyline; teal = teal-to-pink sky with sun and palms.
- **Headline:** small spaced label in Anton caps, then the key words in Anton ~190 px with a yellow-to-orange gradient (pink on glow and teal) and a 9 px hard extrude in deep red, landing from 1.4x; an optional italic line under it in Instrument Serif.
- **Cuts:** every new scene pushes in from 1.18x with a blur in 0.22 s, then slowly grows 6% while it stays.
- **Film:** 16 fps cadence (frames held), animated grain, soft vignette.
- **Captions:** 1-4 words at a time in Anton caps, warm yellow with a hard dark shadow.

## Limits
- Needs a cut-out of the whole body; busy hands in front of a busy background may lose fingers. Raise `solid_from` to 0.85 to keep the bottom of the frame solid.
- The poster sits behind you only; nothing passes in front of you.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`).
- **Fonts:** Anton and Instrument Serif, SIL OFL 1.1 (`fonts/OFL-*.txt`).
- **Tools:** rembg (MIT), faster-whisper (MIT), HyperFrames (see its licence).
