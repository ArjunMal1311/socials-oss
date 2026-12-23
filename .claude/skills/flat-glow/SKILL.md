---
name: flat-glow
description: Explain how something works as a 6-second animation of flat glowing shapes on deep purple (vertical, one HTML file plus MP4) - three steps of cause and effect, light travelling from one step to the next, a numbered pill label popping up at each. Use for "/flat-glow how your body fights a virus", science, body, space or tech explainers in a glowing vector style, with no AI video credits.
---

# /flat-glow: cause and effect in glowing shapes

## 0. Setup check

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/render.py" --check
```

`"ready": true` means go. It needs Playwright (`python3 -m pip install playwright`), Google Chrome (or
`python3 -m playwright install chromium`) and ffmpeg. With `uv`, no install is needed: `uv run --no-project --with playwright
python scripts/render.py ...`. `${CLAUDE_SKILL_DIR}` is this skill's folder.

## 1. Plan it

- **Three steps, each causing the next.** Write them as "A happens, so B happens, so C happens". If the topic has no chain, use
  `paper-collage` instead.
- **One actor per step**, a simple rounded shape someone recognises, each in its own colour (mint, pink, yellow, white).
- **One label per step**, up to 4 words, plain language ("White cell eats it", not "Phagocytosis").
- **Timing:** step 1 at about 0.8 s, step 2 at 2.0 s, step 3 at 3.6 s, with a beam of light in between.

## 2. Write the scene

Copy `examples/body-fights-virus.js` to `topic.js` and change it. `draw(k, c, t)` paints the whole picture at time `t`,
back to front; `cues` lists the moments that have a sound.

| Helper | What it gives |
|---|---|
| `k.space(c, t)` | Purple background with drifting dust |
| `k.blob(c, x, y, r, t, {seed, wob, sx, sy})` then `k.flat(c, x, y, r, {fill, rim, glow, halo})` | A living round shape, filled flat with a darker rim and light around it |
| `k.spiky(c, x, y, r, t, {color, dark, spikes, grey})` | A spiky ball: virus, pollen, sun. `grey` 1 switches it off |
| `k.beam(c, from, bend, to, p, color)` | Light travelling between steps; let `p` run on to 1.5 so the trail fades |
| `k.burst(c, x, y, p, color)`, `k.sparkle(c, x, y, r, a)`, `k.light(c, x, y, r, color, a)` | Impact ring, star, soft light |
| `k.pill(c, text, x, y, p, {num, color, to})` | Numbered label with a line to the thing it names |
| `k.title(c, lines, y, p, size)` | Headline, one word in colour |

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

**Sound** (optional): add `--sound topic.sound.json` (copy `examples/body-fights-virus.sound.json`). Each cue in the scene plays the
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

Code: Apache 2.0 (this repo's `LICENSE`). Fonts: Inter, SIL OFL 1.1 (`fonts/OFL-*.txt`). ElevenLabs sound follows the terms of
your own ElevenLabs plan.
