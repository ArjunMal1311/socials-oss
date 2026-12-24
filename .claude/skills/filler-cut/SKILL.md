---
name: filler-cut
description: Cut filler words (um, uh), false starts (a word or phrase said twice in a row) and long pauses out of a talking-head clip, with a report of every cut and a preview that shows the original waveform, the cuts in red and a playhead jumping over them. Use when someone wants a take cleaned up, dead air removed, or ums and repeats cut before editing. Free tools only.
---

# filler-cut

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (`npx hyperframes@latest`).

## Steps
1. **Find:** `scripts/run.sh find <clip> <workdir>` - transcribes with a prompt that keeps fillers and repeats, prints every word with its number.
2. **Overrule (optional):** `<workdir>/plan.json` `{"remove": [word numbers], "keep": [word numbers]}`; fix misheard names in `assets/words.json` for the preview captions.
3. **Render:** `scripts/run.sh render <clip> <workdir>` -> `assets/clean.mp4` (the clean clip), `assets/report.json` (every cut), `out/final.mp4` (the preview).


## How the look works
- Fillers: um, uh, er, erm, ah, hmm.
- False starts: the same 1-3 words twice in a row; the first take goes, also with an "uh" in between ("I, uh, I want").
- Pauses over 0.3 s are shortened to 0.12 s; nothing is sped up.
- Every cut has 8-10 ms fades so there are no clicks.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Inter, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
