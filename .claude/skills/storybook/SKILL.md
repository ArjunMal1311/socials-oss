---
name: storybook
description: Tell any story or piece of history as a 7-second hand-painted storybook animation (vertical, one HTML file plus MP4) - bristle brush strokes, canvas grain, captions on torn paper strips, a camera that starts close on a detail and pulls back to the whole scene. Use for "/storybook how the pyramids were built", painted, picture-book or history explainers, with no AI video credits.
---

# /storybook: a story as a painted scene

## 0. Setup check

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/render.py" --check
```

`"ready": true` means go. It needs Playwright (`python3 -m pip install playwright`), Google Chrome (or
`python3 -m playwright install chromium`) and ffmpeg. With `uv`, no install is needed: `uv run --no-project --with playwright
python scripts/render.py ...`. `${CLAUDE_SKILL_DIR}` is this skill's folder.

## 1. Plan it

- **One place, one moment.** Pick the detail to start on (water poured on sand), the key moment (the blocks going up) and the
  wide view that ends it (the finished pyramid).
- **5 or 6 colours** for the whole picture, plus their lighter and darker versions.
- **Three captions**, up to 5 words each, that make sense read one after another.
- Draw people simply and with respect, in clothes and tools that are right for the time.

## 2. Write the scene

Copy `examples/how-pyramids-were-built.js` to `topic.js` and change it. `setup(k)` paints the pieces once, `draw(k, c, t, s)`
places them at time `t`, `cues` lists the moments that have a sound.

| Helper | What it gives |
|---|---|
| `k.shape(w, h, path, colors, {seed, ang, len, wid, after})` | A painted object: `path(c)` is its outline, strokes fill it, `after(c)` adds details |
| `k.cover(c, x, y, w, h, colors, {len, wid, ang, field})` | Brush strokes over an area; `field(x, y)` gives colour and direction per spot (skies, water) |
| `k.stroke(c, x, y, length, width, angle, color, r)` | One bristle stroke, for leaves, grass, light |
| `k.look(c, t, keys, depth)` ... `c.restore()` | The camera. `keys` = `[[time, x, y, zoom], ...]`; `depth` below 1 moves less, for far layers |
| `k.strip(text, {seed})`, `k.putStrip(c, strip, x, y, t - start, tilt)` | A caption on torn paper |

Paint big pieces larger than they appear, so the close-up stays sharp.

**Always available:** `W`, `H` (1080, 1920), `prog(t, start, end, ease)` for 0 to 1 (`out in inout back sine linear`),
`lerp`, `clamp`, `rng(seed)`, `wave(seed)`, `sprite(w, h, draw)`, `put(c, sprite, x, y, {rot, scale, alpha})`, `quad(a, bend, b)`.
Draw only from `t`: no `Math.random`, no clock (the renderer refuses them, because parts are rendered separately and joined).

## 3. Look, then render

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/render.py" topic.js --sheet sheet.jpg      # 12 frames on one image
python3 "${CLAUDE_SKILL_DIR}/scripts/render.py" topic.js --still 4.5 --out f.png # one frame at full size
python3 "${CLAUDE_SKILL_DIR}/scripts/render.py" topic.js --html topic.html --out topic.mp4
```

Look at the sheet and at one full-size frame before rendering, and fix what is wrong: text covered or cut off, two things on
the same spot, an empty frame 0, a subject nobody would recognise. The HTML file is self-contained and plays in any browser;
the MP4 is 1080x1920 at 60 fps.

**Sound** (optional): add `--sound topic.sound.json` (copy `examples/how-pyramids-were-built.sound.json`). Each cue in the scene plays the
effect with the same name, music sits under it, and `"lines": [{"at": 0.2, "say": "..."}]` adds a voice. It is made by
ElevenLabs, so it needs `ELEVENLABS_API_KEY` and spends credits; results are cached, and every run prints what it spent. Your
own files work too: `{"file": "slap.wav"}`. Say what it will cost before the first run (voice by the character, effects by
the second).

For a full reel with a phone typing the command, use the `type-it-reel` skill.

## Rules

- **Real facts only.** Check every fact against a source before drawing, write the sources in the comment at the top of the
  scene, and tell the user which ones you used. If experts disagree, word it so it stays true.
- **Safe area:** keep words between y 200 and y 1600 and off the right 60 px; Instagram covers the rest.
- **The main beats land in the first 4.5 seconds**, then hold, so the last frame can be read.
- **Frame 0 already shows something.**

## Licences

Code: Apache 2.0 (this repo's `LICENSE`). Fonts: EB Garamond, SIL OFL 1.1 (`fonts/OFL-*.txt`). ElevenLabs sound follows the terms of
your own ElevenLabs plan.
