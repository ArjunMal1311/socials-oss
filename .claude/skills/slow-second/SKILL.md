---
name: slow-second
description: Takes something that is over in a blink - popcorn popping, a cork leaving a bottle, a drop hitting milk - and stretches it into a vertical 3D short of 20 to 30 seconds that looks like high speed film. A big clock counts the real milliseconds, the camera flies round the thing while it changes shape without a cut, and at the end it runs once at real speed. With a voice, captions and sound, all made on your computer. Use for "/slow-second popcorn popping", "what happens in the second when ...", "show it in super slow motion", "how fast is a ... really", or anything that is too quick to see. No footage, no paid API and no AI video.
---

# /slow-second: over in a blink, seen for 20 seconds

```
┌──────────────────────┐
│      13.8 ms         │  the clock: the real time of what you see, never a guess
│  ─┼┼┼──────────┼──   │  a tick for every measured moment
│    leg hits the pan  │
│      .  ___   .      │  drops that hang in the air
│     .  (___)==>      │  the thing, changing shape in front of the lens
│  ~~~~~~~~||~~~~~~~~  │  hot oil that mirrors it
│      "captions"      │  one or two words at a time, with the voice
└──────────────────────┘
```

Input: something quick. Output: `film.mp4`, 1080x1920, 30 fps, 20 to 30 seconds, with sound. You write one scene file, and one small file with a model if your thing is not here yet. The dark
kitchen, the lamp from behind, the oil, the drops, the steam, the clock, the camera and the sound are already here.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy --with pillow --with kokoro-onnx --with faster-whisper python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --ready
$UV "${CLAUDE_SKILL_DIR}/scripts/sound.py" --get-voice     # once, 340 MB, only if "voice" is false
```

`"ready": true` means go. It also needs ffmpeg and Google Chrome (or `python3 -m playwright install chromium`). "exact word times" is optional: with a speech model on the
computer the captions sit on the real words. `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a folder of your own, not in the skill.

## 1. The times and the words

- Find the study or the high speed film first, before you write a word. You need 2 to 5 moments with a time in milliseconds. No measured times, no film: take another subject.
- Two good sources for every claim and for every time on the clock, written into `"facts"`. The film stops when a mark has fewer. What only one page says is left out.
- Between two measured moments the clock just runs on. Say so when you hand over: a time in between is worked out, not measured.
- 50 to 70 words. The first sentence has 10 words at most and turns something everybody believes upside down ("The pop in popcorn isn't the shell breaking."). Then one short sentence
  for each moment, in order. The last sentence hands over to the real speed ("And all of it takes this long.") and is followed by nothing but the sound. No "follow for more".
- Show the user the times with sources and the words before you make pictures.

## 2. The scene file

Copy `examples/popcorn.json` (a body that changes shape, warm, in oil) or `examples/cork.json` (models from parts, cold, in the air, with its own model in `cork.js`) and change it.

**When.** Everywhere a time is needed, write seconds or a spoken word: `"cracks"`, `"cracks+0.3"`, `"5:cracks"` (the word in line 5), `"5:"` (line 5 starts), `"5:end"`, `"end"`.
The picture stays on the voice when you change a sentence.

**Two times.** Seconds belong to the film, `ms` belongs to the blink. Everything that moves in the blink follows `ms`, the same number the clock shows. So the clock can't be wrong.

| | |
|---|---|
| `"clock"` | rows of `[when, ms]`: which moment of the blink is seen at which moment of the film. It may run back to 0 before the end: the thing folds itself up again |
| `"marks"` | the measured moments: `ms`, `says` (words under the clock), `word` (where the voice says it), `fact` (the id of the fact with the same `ms`), `until` (ms, when the words go) |
| `"real"` | once at real speed: `at`, `from`, `to` in ms. Inside it a millisecond takes a millisecond |
| `"subject"` | `is`: the model; `with`: wishes it understands; `see`: rows of `[when, 0 to 1]`, for the kernel how far you look into the shell |
| `"place"` | `look`: `oil` or `ice`; `room`: another number, other lamps in the background; `pan`: how wide, 0 for none; `others`: more of the same standing around, `[x, z, turn]`; `steam`, `mist`, `bubbles` |
| `"place": {"drops"}` | bursts of drops: `ms`, `long`, `at`, `n`, `speed` in cm for each ms, `wide`, `big`, `spread`. After that only gravity moves them |
| `"camera"` | rows of `at`, `round` (degrees round the thing, 0 has the lamp behind it), `up`, `far` in cm, `look` [x, y, z] beside the thing, `follow`: 1 goes with it when it flies, 0 stays |
| `"notes"` | a number with a line to the thing: `at`, `until`, `text`, `small`, `to`, `shift` in pixels |
| `"sounds"` | `at` and `is`: `crack`, `thud`, `leap`, `burst`, `rewind`, `pop`, `land` |
| `"dial"`, `"light"`, `"captionAt"`, `"shakes"` | place, end and colours of the clock; brightness; height of the captions; the camera trembles |

**How to build it**

- First frame: the thing before it happens, big, sharp, with drops already in the air. The clock says 0 and runs.
- Give the short first moments the most time. In the popcorn film the first 21 ms take 12 seconds and the next 80 ms take 3.
- One move of the camera round the thing, 60 to 90 degrees in all. Keep `round` between -50 and 50: the lamp has to stay behind it, or the picture goes flat.
- Keep the thing between the clock and the captions (0.24 to 0.78 of the height). When it grows, go back with `far`.
- Before the real speed: back to 0, a breath of quiet, then `"real"`. Go far enough away that the whole jump stays in the picture.

## 3. A model of your own

Make `my.js` next to the scene, write `"models": "my.js"` into it, and give each model a function that returns an object. From parts, like the cork:

```js
import * as T from 'three';
import { V } from 'kit/lens.js';
import { turned, dressed } from 'kit/stuff.js';
export const MODELS = { cork: () => { const g = new T.Group(); /* put meshes into g */ return {
  meshes: true, build(stage) { stage.scene.add(g); }, pose(ms, t) { g.position.y = 1.5 * ms; }, at: ms => V(0, 1.5 * ms, 0),
  jets: ms => [{ at: V(), way: V(0, 1, 0), r: .3, wide: .2, age: ms * 20, long: 4, strong: 1.5 }] }; } };
```

Centimetres, and `ms` as the only clock. `at` is where the camera looks, `jets` are clouds of steam. For something that changes shape bring `code` with `float map(vec3 p)`, the distance to its
surface, and `paint`, its colour, as `assets/models/kernel.js` does: then it casts shadows, sinks into the oil and is mirrored in it without more work.

- Throw things with a real start speed and the real pull of the earth (`G` in `kit/stage.js`), and check height and time against your sources.
- What makes it look real: light that comes through thin places, valleys darker and warmer than hills, scratches and streaks, bulbs of very different size. Equal round balls look like a toy.
- No names of firms on the models.

## 4. Plan, stills, film, check

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --plan                                  # words with seconds, the clock, and what a viewer would mind
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --stills 0,3:cracks+.5,end-.3 --samples 10 --wide 2400 --out look.jpg
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --out film.mp4                         # stopped half-way? The same command goes on
$UV "${CLAUDE_SKILL_DIR}/scripts/check.py" film.mp4 --sheet sheet.jpg
```

Look at the stills as a stranger with a thumb on the screen. Then look at three or four at full size: does the thing cover the clock? Is there a hard line in the oil? Do soft drops fall apart into
dots (then more `--samples`)? Is the thing still in the picture in the fastest frames (`--stills 6:end+.45,6:end+.48,...`)? `--minutes 2` stops after about two minutes and goes on at the next call.

| Time for a film of 23 seconds | |
|---|---|
| Laptop with a graphics card (RTX 4060), 1080x1920 | about 10 to 14 minutes for a 23 second film at 24 samples, half of that at `--samples 8` |
| Eight stills on the same laptop | 15 seconds |
| No graphics card | hours: make stills only, or use another computer |

## 5. Hand over

The path, the spoken words, every time and claim with its two sources, and the weakest second. Say which times are measured and that shapes, colours and the way from one moment to the next are a
careful guess. Don't post anything.

## What makes it work

- The clock is a promise. One wrong time and the film is worth nothing.
- One strong lamp from behind: everything wet, thin or steaming glows by itself.
- The joke is the end: after 20 seconds of detail, all of it in one blink.
- Learn from films like this, but don't rebuild one: your own subject, times, words and place.
