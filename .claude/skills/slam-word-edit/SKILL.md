---
name: slam-word-edit
description: Turn a raw talking-head clip into the "giant glowing word slams in behind your head" reel - one huge neon word per beat that hits with a camera shake and drifts sideways like a marquee, the room darkened while you stay lit, word-by-word captions on a dark plate with the key word on a glowing blue block, punch-ins and glitch-blur cuts. Use when someone gives a selfie/podcast/talking-head video and asks for this edit, "neon word behind my head", "marquee text behind me", a 10-second slam-word reel or a dark podcast-clip look. Free tools only (ffmpeg, whisper, rembg, HyperFrames).
---

# slam-word-edit

Input: one raw talking-head clip (any size; it is centre-cropped to 9:16). Best at 8-15 s. Output: `<workdir>/out/final.mp4`, 1080x1920, 30 fps, -14 LUFS.

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (HyperFrames runs through `npx hyperframes@latest`). The cut-out model (about 170 MB) downloads on first run to `~/.rembg/models/`.

## Steps
1. **Plan:** `scripts/run.sh plan <clip> <workdir>` transcribes with word times and writes a first-pass `<workdir>/plan.json`. It prints every word with its index and the planned beats. `MODEL=small.en` hears names better than the default.
2. **Review the plan. This is your job, and it decides how good the edit is.**
   - **Fix misheard words** in `<workdir>/assets/words.json`, by index only ("hit" for "sit", "PhD" for "PSD"). Merge split words ("real" + "-life").
   - **One beat = one giant word,** about every 1-2 s. A 10 s clip wants 5-7 beats.
   - **Pick the word that carries the beat:** a thing you can picture, a number, a name ("FALL APART", "SHORTCUTS", "TEN YEARS"). One or two words; three only for a short command ("SHIFT COMMAND D"). Never a filler word.
   - **Space the slams.** Two key words less than about 0.8 s apart flash by; move the second one to a later word in its beat.
   - **`span`** is the beat's `[first, last]` word. Spans follow each other with no gaps.
   - **`zoom`** alternates 1.0 and 1.15. **`glitch_after`** on every second beat change.
   - **`chip`** (optional) puts a small label top left for that beat, for context ("Photoshop, rebuilt for free"). Keep it true and short.
3. **Render:** `scripts/run.sh render <clip> <workdir>` cuts pauses, speeds up to 1.1x, centre-crops, punches in, grades, cuts out the speaker, darkens the room, builds `index.html` and renders it with HyperFrames. A 12 s clip takes about 5 minutes on a CPU.
4. **Check** `<workdir>/out/sheet.jpg` and a few frames at slam moments:
   - The word sits just above the head and the hair covers its bottom edge.
   - Captions sit on the chest, not on the mouth. If your face is low in the frame, raise `caption_y` (0.79 default; 0.72 for a head that starts near the top).
   - Nothing important in the bottom 20%, where Instagram puts its UI.

## plan.json
```json
{"speed": 1.1, "max_gap": 0.25, "grade": "night", "bg_dim": 0.25, "color": "#2F5BFF", "caption_y": 0.79,
 "groups": [{"span": [0, 6], "big": [5, 6], "zoom": 1.0, "glitch_after": false, "chip": null}]}
```
- `big` is a list of word indexes inside `span`, said one after the other.
- `bg_dim` is how bright the room stays (0.25 = a quarter). `grade` is `night` or `none`.
- `color` is the word colour. Cobalt is the default; any bright colour works on the dark room.

## How the look works (the reverse-engineered rules)
- **The room goes dark, you stay lit.** The speaker is cut out; everything outside the cut-out is darkened and loses most of its colour, and the top of the frame fades to black.
- **Room above the head.** When the head starts higher than 27% of the frame, the whole shot moves down for that beat so the word has space above it.
- **The giant word:** heavy grotesk capitals (Archivo 800) in neon cobalt with a wide glow, repeated in a line. It slams in from 1.7x scale with blur in 4 frames, the camera shakes for 6 frames, then the line drifts left until the next slam. The head covers its bottom edge.
- **Captions:** a dark rounded plate on the chest. Words pop in one at a time as they are said (1-3 per plate); the plate grows with them. Key words are set in Instrument Serif italic on a glowing blue block that wipes in from the left.
- **Cuts:** pauses over 0.25 s are cut and speech runs 1.1x (pitch kept). Every beat change can punch in (1.15x); every second one gets a 5-frame glitch: heavy horizontal smear plus a red/blue split.

## Limits
- The cut-out uses rembg `u2net_human_seg`, trusted for the head and shoulders. Below the chest the layer is solid, so hands and props there are never lost.
- Hair against a background of the same colour can leave a soft edge on the word.
- Runs on the CPU. Long clips (60 s+) take 15 minutes or more.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`).
- **Fonts:** Inter, Archivo and Instrument Serif, all SIL OFL 1.1 (`fonts/OFL-*.txt`).
- **Tools:** rembg (MIT), faster-whisper (MIT), HyperFrames (see its licence).
