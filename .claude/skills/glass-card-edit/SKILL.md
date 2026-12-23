---
name: glass-card-edit
description: Turn a raw talking-head clip into a short wine-red studio reel - your room swapped for a coloured studio backdrop, a frosted glass phone card behind your head with the hook word, glowing trend-line scenes behind a glass arrow tile, a gold orb that fans out glass cards with the words that matter, and one heavy word landing over your head to close; white captions with the key word in gold script, rack-focus cuts. Use when someone wants a premium short (8-12 s) reel from a selfie or talking-head clip, a "studio backdrop" look, glass cards, or a price/number story. Free tools only (ffmpeg, whisper, rembg, HyperFrames).
---

# glass-card-edit

Input: one raw talking-head clip (any size; centre-cropped to 9:16). Best at 8-12 s. Output: `<workdir>/out/final.mp4`, 1080x1920, 30 fps, -14 LUFS.

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (`npx hyperframes@latest`). The cut-out model (about 170 MB) downloads on first run to `~/.rembg/models/`.

## Steps
1. **Plan:** `scripts/run.sh plan <clip> <workdir>` (`MODEL=small.en` hears names better). Writes `<workdir>/plan.json` and prints the words and beats.
2. **Review the plan. Numbers and names first.**
   - **Check every number and name** in `<workdir>/assets/words.json`. They go on screen in huge type. When unsure, re-hear that second with a bigger model (`medium.en`); fix by index.
   - **Beats (`mode`)**, 1-3 s each, in an order like card → trend → orb → trend → word:
     - `card` - the opening: the hook (1-2 words in `big`) on a glass phone card behind your head, the two words before it above it, a check badge, a chip with the hook.
     - `trend` - a glowing line behind a glass arrow tile, the `big` words under it. `"dir": "up"|"down"`, `"color": "gold"` for good news, red (default) for cost or loss.
     - `orb` - the gold orb, `big` in gold script above it, and `cards`: 4-6 short labels the viewer should keep, taken from what you say.
     - `word` - the close: one heavy word or number (`big`) over your head, the words before it as a small label.
3. **Render:** `scripts/run.sh render <clip> <workdir>` - cuts pauses, speeds up 1.1x, cuts you out, swaps the room for the studio (`studio`: centre and edge colour; `room_mix`: how much real room shows through), builds and renders. About 5 minutes for 10 s.
4. **Check** `<workdir>/out/sheet.jpg`: hook card behind your head, captions on your chest, numbers spelled right, nothing in the bottom 20%.

## plan.json
```json
{"speed": 1.1, "max_gap": 0.25, "grade": "studio", "room_mix": 0.15, "studio": [[150, 28, 56], [34, 5, 14]], "color": "#E8B85C", "caption_y": 0.76,
 "groups": [{"span": [0, 3], "big": [2, 3], "mode": "card"},
            {"span": [4, 9], "big": [7, 8], "mode": "trend", "dir": "up", "color": "gold"},
            {"span": [10, 19], "big": [15, 16], "mode": "orb", "cards": ["Photo editor", "6 weeks", "Adobe"]},
            {"span": [20, 28], "big": [26], "mode": "word"}]}
```
`studio` in blue (`[[40, 70, 160], [6, 10, 30]]`) or green works too.

## How the look works (the reverse-engineered rules)
- **Studio:** everything outside your cut-out is replaced by a radial backdrop (brightest just above your head), with a trace of the real room for texture.
- **Glass phone card:** a tall rounded card (pill notch on top, pink-white frosted gradient, thin bright border, soft inner glow) rises behind your head; the two lead-in words, then the hook in heavy white; a check badge pops on its corner; a gold-dot chip with the hook slides in by your cheek.
- **Trend:** near-black wine scene; a jagged glowing line draws across the frame (falls red for loss, climbs gold for growth) behind a frosted square tile with an arrow; the key words sit under the tile.
- **Orb:** warm sand-gold scene; a shiny gold sphere scales up and turns; the line above it with the key word in gold script; up to six cream glass cards fly out from the orb's centre to a ring around it, one every 90 ms.
- **Close:** a small label, then one heavy word (Inter 900) lands over your head from 1.35x scale with blur.
- **Captions:** white, word by word, the key word in Great Vibes gold script; on scenes without you they sit in a dark pill.
- **Cuts:** a 0.22 s rack focus (blur to sharp) at every scene change.

## Limits
- The cut-out (rembg `u2net_human_seg`) is trusted for head and shoulders; below the chest the layer is solid and shows the studio colour there.
- Scenes without you (trend, orb) keep your voice; keep them under 2.5 s each so the viewer is not away from you for long.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`).
- **Fonts:** Inter and Great Vibes, SIL OFL 1.1 (`fonts/OFL-*.txt`).
- **Tools:** rembg (MIT), faster-whisper (MIT), HyperFrames (see its licence).
