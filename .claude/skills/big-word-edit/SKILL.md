---
name: big-word-edit
description: Turn a raw talking-head clip into the "giant word behind your head" reel edit - one huge glowing key word per phrase sitting behind the speaker's head, small lead-in words above it, an outlined word at the waist, pauses cut, punch-ins, whip blurs and a moody grade. Use when someone gives a selfie/podcast/talking-head video and asks for this edit, "word behind my head", "big text behind me", or a viral talking-head caption style. Free tools only (ffmpeg, whisper, rembg, HyperFrames).
---

# big-word-edit

Input: one raw, uncut talking-head clip (any size; it is centre-cropped to 9:16). Output: `<workdir>/out/final.mp4`, 1080x1920, 30 fps, -14 LUFS.

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (HyperFrames runs through `npx hyperframes@latest`). The cut-out model (about 170 MB) downloads on first run to `~/.rembg/models/`.

## Steps
1. **Plan:** `scripts/run.sh plan <clip> <workdir>`. This transcribes with word times and writes a first-pass `<workdir>/plan.json`. It prints every word with its index and the planned groups.
2. **Review the plan. This is your job, and it decides how good the edit is.**
   - **Fix misheard words** in `<workdir>/assets/words.json`, by index only. Names are the usual misses: "Lord" for "Claude". If unsure, re-transcribe that second with a bigger model.
   - **Pick the key word** for each phrase. It goes big and ends its phrase. Use the word that carries the point: a name, a number, a noun ("Photoshop", "free", "developer"). Never a filler word ("it's", "and", "just").
   - **Lead-in lines** stay short. 2–6 words reads best.
   - **A group** is one `top` phrase (big word behind the head) plus an optional `waist` phrase (outlined word that fills on its beat). The waist phrase should be short and land the punchline.
   - **Zoom** alternates 1.0 and 1.12. Add `whip_after` on about every third group change, at topic turns.
   - **Coverage:** words outside every phrase are cut from the captions but still spoken. That's fine for filler, not for the point.
3. **Render:** `scripts/run.sh render <clip> <workdir>`. This cuts the pauses, speeds up to 1.1x, centre-crops, zooms, grades, cuts out the speaker, builds `index.html` and renders it with HyperFrames. A 20 s clip takes about 5 minutes on a CPU.
4. **Check** `<workdir>/out/sheet.jpg` and at least 3 frames at big-word moments:
   - The head must cover part of each top word. If the word floats above the head, `head_top` in `assets/timing.json` was misread; fix the framing or the clip.
   - Text stays inside the frame.
   - Nothing important sits in the bottom 20%, where Instagram puts its UI.

## plan.json
```json
{"speed": 1.1, "max_gap": 0.25, "grade": "moody", "color": "#D4F062", "waist_y": 0.765,
 "groups": [{"top": {"lead": [0, 3], "big": 4}, "waist": {"lead": [5, 5], "big": 6}, "zoom": 1.0, "whip_after": false}]}
```
- `lead` is `[first, last]` word index, or `null`. `big` is the index of the key word, and it must come right after `lead`.
- `grade` is `moody` (darker, warm tones pulled down, teal shadows, vignette) or `none`.
- `color` is the big-word colour. Lime is the default; gold `#F2C14E` and red `#FF5A4E` also work.

## How the look works (the reverse-engineered rules)
- **Top big word:** heavy grotesk (Inter 800), lowercase except names, about 86% of the frame width at most. Its centre sits just over the top of the head, so the cut-out head covers part of it.
  - **Entrance:** it slides in from the left over 5 frames with motion blur, then blinks once.
- **Lead-in words:** small white text. Each fades in when it's spoken.
- **Waist word:** appears as an outline on its beat, then fills.
- **Exits:** everything from a group blurs out as the next group starts.
- **Pauses** over 0.25 s are cut, and speech runs 1.1x with the pitch kept.
- **Whip:** 4 frames of horizontal blur into the cut, 2 out.

## Limits
- The cut-out uses rembg `u2net_human_seg`, and it's only trusted for the head and shoulders. Below the chest the layer is solid, so the waist word always sits in front.
- Busy backgrounds the same colour as hair can leave a halo around the head on top words. A plainer background or `grade: none` hides it.
- Runs on the CPU. Long clips (60 s+) take 15 minutes or more.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`).
- **Inter font:** SIL OFL 1.1 (`fonts/OFL.txt`).
- **Tools:** rembg (MIT), faster-whisper (MIT), HyperFrames (see its licence).
