---
name: layer-edit
description: Turn a raw talking-head clip into a layered silver motion-graphics reel - a chrome condensed word behind your head on key beats, line graphics in the room behind you (sine wave, radar sweep, gauge), small dark glass pills beside your head, dark striped "curtain" scenes with big silver words between your lines, and two-tier captions (small caps, key word dropping in under them in big serif italic). Use when someone gives a talking-head clip and asks for a layered, premium, silver/chrome, "graphics behind me" or self-improvement style edit. Free tools only (ffmpeg, whisper, rembg, HyperFrames).
---

# layer-edit

Input: one raw talking-head clip (any size; centre-cropped to 9:16). Best at 10-30 s. Output: `<workdir>/out/final.mp4`, 1080x1920, 30 fps, -14 LUFS.

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (`npx hyperframes@latest`). The cut-out model (about 170 MB) downloads on first run to `~/.rembg/models/`.

## Steps
1. **Plan:** `scripts/run.sh plan <clip> <workdir>` (`MODEL=small.en` hears names better). Writes `<workdir>/plan.json` and prints words and beats.
2. **Review the plan.** One beat per sentence or half-sentence (1-3 s):
   - `behind` - the key word (`big`, 1-2 words) in chrome behind your head. Use it for the word that names the thing ("COMFORT", "URGENT").
   - `plain` - just you; the key word still drops in under the caption in serif italic. Good for the hook line.
   - `scene` - a dark striped curtain, no you: the words before `big` as a small label, `big` in large silver type, up to four `pills` (short phrases you said) sliding in. Use it for a turn in the story, once every 4-6 beats.
   - `graphic`: `wave`, `radar` or `gauge` drawn in the room behind you on a `behind` or `plain` beat. Every other beat at most.
   - `plate`: a short phrase (2-3 words, from what you say) on a glass pill beside your head.
3. **Render:** `scripts/run.sh render <clip> <workdir>` - cuts pauses, speeds up 1.1x, cuts you out, builds and renders. About 10 minutes for 20 s.
4. **Check** `<workdir>/out/sheet.jpg`: chrome word above your head with your hair over its bottom edge, captions on your chest (`caption_y`, 0.78 default), pills not over your face.

## plan.json
```json
{"speed": 1.1, "max_gap": 0.25, "grade": "warm", "bg_dim": 0.85, "bg_sat": 0.9, "color": "#5AB8FF", "caption_y": 0.78,
 "groups": [{"span": [0, 2], "big": [2], "mode": "plain", "graphic": "wave"},
            {"span": [3, 5], "big": [5], "mode": "behind", "plate": "Chasing"},
            {"span": [6, 13], "big": [7, 8], "mode": "scene", "pills": ["Your phone's", "In your hand"]}]}
```
`color` is the accent on the pills' rings.

## How the look works (the reverse-engineered rules)
- **Room:** your real room stays, warm and only slightly dimmed; you are cut out so things can sit between you and the wall.
- **Chrome word:** Anton, as wide as the frame allows, filled with a banded silver gradient (white, grey, white, grey) like brushed metal, a soft shadow; it sharpens in from blur and 88% scale, then grows 4% while it stays.
- **Line graphics:** a white glowing sine wave that draws across the room, a dotted radar ring with a sweeping wedge, or a gauge arc with ticks that draws over your head.
- **Pills:** dark translucent rounded labels with a thin light border and a glowing blue ring icon; they slide in beside your head on the word they belong to.
- **Curtain scenes:** dark vertical stripes with one soft diagonal light band; small caps label at 21% height, big silver words under it as they are said, pills sliding in below.
- **Captions:** small white caps word by word; the key word drops 30 px into a second line in Instrument Serif italic at 120 px.
- **Cuts:** a 0.2 s blur-to-sharp at every change between you and a curtain scene.

## Limits
- The cut-out (rembg `u2net_human_seg`) is trusted for head and shoulders; below the chest the layer is solid.
- Pills sit on the right; if you lean right, move them in the plan or skip `plate` on that beat.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`).
- **Fonts:** Inter, Anton and Instrument Serif, SIL OFL 1.1 (`fonts/OFL-*.txt`).
- **Tools:** rembg (MIT), faster-whisper (MIT), HyperFrames (see its licence).
