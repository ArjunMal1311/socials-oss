---
name: paper-collage
description: Explain any topic as a 6-second paper photo-collage animation (vertical, one HTML file plus MP4) - torn paper, halftone print, a big serif headline behind one cut-out subject, three torn tags with facts, stop-motion wobble. Use for "/paper-collage why flights cost so much", a paper or magazine cut-out explainer, or a collage-style animation with no footage and no AI video credits.
---

# /paper-collage: a topic as a cut-paper collage

## 0. Setup check

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/render.py" --check
```

`"ready": true` means go. It needs Playwright (`python3 -m pip install playwright`), Google Chrome (or
`python3 -m playwright install chromium`) and ffmpeg. With `uv`, no install is needed: `uv run --no-project --with playwright
python scripts/render.py ...`. `${CLAUDE_SKILL_DIR}` is this skill's folder.

## 1. Plan it

- **One subject** that stands for the topic (flights: a plane; coffee prices: a cup). It covers about 90% of the width.
- **Headline** of 2 to 5 words, the key word huge and italic, sitting *behind* the subject.
- **Three tags:** one bold word and one fact of up to 6 words each. Each is pinned by a thread to the part it is about.
- **Animate the thing the fact is about:** in the example the wing turns yellow for fuel, the cockpit for crew, one window for profit.

## 2. Write the scene

Copy `examples/why-flights-cost.js` to `topic.js` and change it. `setup(k)` builds the paper pieces once, `draw(k, c, t, s)`
places them at time `t`, `cues` lists the moments that have a sound.

| Helper | What it gives |
|---|---|
| `k.cutout(w, h, draw, {edge, dots})` | Anything you draw, printed in halftone and cut out with a white edge and shadow. For a photo with a transparent background, load it first and use `c.drawImage`. |
| `k.torn(w, h, {color, seed, sides, dots})` | A torn sheet or ribbon |
| `k.tag(title, fact, {seed, tape})`, `k.putTag(c, tag, x, y, t - start, tilt)` | A fact tag that slaps down and gets a marker swipe |
| `k.pin`, `k.thread(c, from, bend, to, p)`, `k.arrow(c, from, bend, to, p)` | Pin, thread and ink arrow, drawn on by `p` |
| `k.words(c, text, x, y, {size, italic, color, p})` | Headline words landing letter by letter |
| `k.sky(top, bottom)`, `k.cloud(w, h, seed)`, `k.ridge({h, light, dark, rough})` | Background: sky, clouds, mountains or hills (`rough` 0 to 1) |

Use `step(t)` instead of `t` for movement: it holds each pose for 1/12 s, which is the stop-motion look. Draw the subject with
real detail and gradients (at least 15 shapes); the halftone needs light and dark areas to print.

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

**Sound** (optional): add `--sound topic.sound.json` (copy `examples/why-flights-cost.sound.json`). Each cue in the scene plays the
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

Code: Apache 2.0 (this repo's `LICENSE`). Fonts: EB Garamond and DM Serif Display, SIL OFL 1.1 (`fonts/OFL-*.txt`). ElevenLabs sound follows the terms of
your own ElevenLabs plan.
