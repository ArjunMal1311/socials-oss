---
name: grade-match
description: Give any clip the colour look of a reference image or reel - builds a 33-point .cube LUT (usable in Premiere, Resolve, CapCut, Final Cut), grades the clip with it, and renders a before/after wipe with the reference pinned in the corner. Use when someone wants their footage to match another video's look, a film look, or a consistent grade across clips. Free tools only.
---

# grade-match

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (`npx hyperframes@latest`).

## Steps
1. `scripts/run.sh <clip> <reference image or video> <workdir> [strength]` (strength 0-1, default 0.85).
2. You get `<workdir>/look.cube`, `<workdir>/graded.mp4` and `<workdir>/out/compare.mp4` (the wipe, with the clip's sound at -14 LUFS).
3. Check `out/sheet.jpg`; if skin goes too far, run again with a lower strength.


## How the look works
- Both images go to Lab colour. Lightness follows the reference's tonal curve (33-point quantile matching); the colour channels take the reference's average and spread (Reinhard transfer).
- The mapping is baked into a 3D LUT and applied with tetrahedral interpolation, so there is no banding or flicker.
- The wipe: a white line sweeps across (before left, after right), holds, sweeps back.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Inter, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** HyperFrames (see its licence).
