---
name: paper-story-film
description: Turn a voice (a talking-head clip, a voice note or a recorded script) into a paper collage story film - cream paper, one big navy word or number per scene that counts up as it is said, small paper slips with the lead-in words, and collage pieces with torn white edges (a grid of little people, a newspaper with a rubber stamp, a sheet of squares filling up, paper bars on a ruler with a pen circle, sky and clouds). Use when someone wants an explainer or story video built from facts and numbers in their voice, in a magazine cut-out or documentary-collage style. Free tools only (ffmpeg, whisper, HyperFrames). Optional public-domain photo cut-outs.
---

# paper-story-film

Input: a voice recording with facts in it (8-40 s). Output: `<workdir>/out/final.mp4`, 1080x1920, 30 fps, -14 LUFS.

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (`npx hyperframes@latest`).

## Steps
1. **Plan:** `scripts/run.sh plan <voice> <workdir>` (`MODEL=medium.en` hears numbers better). Writes a first `plan.json`: one scene per 2.5-4 s, all of kind `word`.
2. **Write the scenes** (this is the main job). One fact per scene. Every word on screen must be something the voice says; check every number against the recording.
   - `span`: first and last word of the scene; `at`: the word where the big word lands.
   - `big`: the big word or number; `count` (and `count_from`) to count up or down to it; `slip`: the lead-in words; `sub`: the line under it.
   - `kind`:
     - `people` + `figures`, `key` ("EACH FIGURE = 4,000 PEOPLE" - do the maths)
     - `paper` + `headline`, `subhead`, `stamp`
     - `count` + `squares`
     - `bars` + `axis` [low, high], `bars` [{value, label, at}], `note` (say so when the axis does not start at 0)
     - `word`: sky and clouds only
     - `photo`: no built-in piece; the scene is carried by its photos
   - Any scene can add (all optional):
     - `photos`: [{`src` (image in the workdir), `mode` `cut` (plain light background keyed out) or `print` (torn photo), `x`, `y`, `w`, `rot`, `at` (word it pops in on), `from` `below`/`left`/`right`/`drop`, `z`}]
     - `tags`: [{`text`, `at`, `x`, `y`}] navy date or fact pills; `stamp` + `stamp_at` + `stamp_pos` [x, y] for a rubber stamp
     - `sky`: true/false to force the blue sky panel
   - `bars` also takes `ticks` [[value, label]] and per-bar `text`, so it works for any unit (tokens, dollars), not only percent.
   - **Photos:** public-domain or CC0 only (Wikimedia Commons, Library of Congress, Openverse with `license=pdm,cc0`). Keep a credits file next to them.
3. **Render:** (photos are cut and graded by `scripts/photos.py` first)
    `scripts/run.sh render <voice> <workdir>`. A few minutes.
4. **Check** `<workdir>/out/sheet.jpg`: big word inside the frame, collage piece not under the title, numbers right.

## How the look works (the reverse-engineered rules)
- **Paper:** warm cream with grain and a soft vignette; a powder-blue sky panel with torn edges on some scenes, clouds drifting.
- **Cut-outs:** every piece has a torn white paper border and a soft shadow (one SVG filter: dilate, roughen, white fill, drop shadow).
- **Type:** the big word in a heavy high-contrast serif (Playfair Display 800) in navy; it sharpens in from blur; numbers count as they are said. Lead-in and sub lines on small cream paper slips, slightly tilted.
- **Motion:** a new scene every 2.5-4 s slides in from below with a little tilt and blur; the camera pushes in 5% across every scene; pieces pop in one by one.
- **Sound:** a paper slide on every cut, a soft thump when the big word lands, a stamp hit, all synthesised.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Playfair Display, Inter and Instrument Serif, SIL OFL 1.1 (`fonts/OFL-*.txt`). **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
