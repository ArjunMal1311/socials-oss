---
name: size-lineup
description: Turns a list of real sizes into a vertical 3D short that lets you feel them - a bumblebee, then an albatross, a flying reptile, a jumbo jet, and at last something that dwarfs them all, on one salt flat under one evening sky, next to the same person. Everything is modelled at its true size, the camera pulls back in one long move, with labels, a voice, captions and sound, all made on your computer. Use for "/size-lineup the biggest flying machines", "compare the size of rockets", "how big is a blue whale really", "smallest to biggest", or any size comparison. No footage, no paid API and no AI video.
---

# /size-lineup: small, bigger, unbelievable

```
┌──────────────────────┐
│    245 m long        │  the size, as you say it
│   (===============)  │  the last one: longer than everything before it, nose to tail
│    -=≡>   -=≡>  -=≡> │  the ones from before stay in the picture
│       ===o==o===     │
│   ~v~                │
│_______________i______│  the same person as in the first shot, now a dot
│      "captions"      │  one or two words at a time, with the voice
└──────────────────────┘
```

Input: a topic or a list of things. Output: `film.mp4`, 1080x1920, 30 fps, 20 to 30 seconds, with sound. You write one scene file, and one small file with models if your things are
not here yet. The plain, the sky, the light, the person, the camera, the labels and the sound are already here.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy --with pillow --with kokoro-onnx --with faster-whisper python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --ready
$UV "${CLAUDE_SKILL_DIR}/scripts/sound.py" --get-voice     # once, 340 MB, only if "voice" is false
```

`"ready": true` means go. It also needs ffmpeg and Google Chrome (or `python3 -m playwright install chromium`). "exact word times" is optional: with a speech model on the
computer the captions sit on the real words. `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a folder of your own, not in the skill.

## 1. The list and the words

- 4 to 6 things, smallest first. Each one at least half as big again as the one before; the first fits in a hand or next to a person, the last one dwarfs the rest.
- Two good sources for every number: a museum, a university, the maker, a record book. Open the page and read the number there. Write each claim with its source into `"facts"`.
  Sources differ? Take the careful number and write the range down.
- Say what you measure. A plane can be the widest and not the longest. The label says `long`, `wide` or `high`, and the sentence must stay true with it: "the widest **plane**",
  "the widest wings of any **living** bird".
- 50 to 75 words. The first sentence has 10 words at most and surprises ("The biggest flying machine ever wasn't a plane."). Then one short sentence for each thing with its size as
  words ("seventy one meters"). For the last one a comparison with an earlier one ("longer than three jumbo jets, nose to tail"). The last sentence ends the thought. No "follow for more".
- Show the user the list, the numbers with sources and the words before you make pictures.

## 2. The scene file

Copy `examples/flew.json` (things that fly past, evening) or `examples/rockets.json` (things that stand, morning, with its own models in `rockets.js`) and change it.

**When.** Everywhere a time is needed, write seconds or a spoken word: `"jumbo"`, `"jumbo+0.3"`, `"5:jumbo"` (the word in line 5), `"5:"` (line 5 starts), `"5:end"`, `"end"`.
The picture stays on the voice when you change a sentence.

**Where.** Metres, for the bee too. x is left and right, y is up (0 is the ground), z comes towards you. The person stands at 0, 0 and their eyes are at 1.64.

| `"things"`, smallest first | |
|---|---|
| `name`, `is`, `says` | a name of its own; the model; the words above the size |
| `size` | `"2 cm long"`, `"3.5 m wide"`, `"111 m high"`. The film stops when the model is more than 1 % off |
| `path` | `[when, [x, y, z], [turn, nose up, lean]]`. Turn 0 flies towards you, 90 to the right, -90 to the left. It glides from row to row |
| `from`, `until` | seen only between these moments; `"again": true` for a second one of the same ("three jumbo jets") |
| `labels` | `at`, `until`, `place` [across, down] from 0 to 1 for the words, `off`: how far the measuring line lies beside the thing, minus is the other side |
| `with`, `beat` | wishes a model understands; how strongly wings beat, a number or rows of `[when, number]` |

| The rest | |
|---|---|
| `"place"` | `look`: `evening` or `morning`; `sun` [round, up] in degrees; `wet`: 0 dry to 1, how much water lies on the salt and mirrors; `colors` changes single colours of the look |
| `"person"` | `at` [x, z], `turn`, `coat` (a colour), `look`: `[when, "name of a thing"]` or `[when, [x, y, z]]`; or `false` |
| `"camera"` | rows of `at`, `from`, `to`, `fov`, `lens`. The distance grows by the same share every moment, so one move goes from a bee to an airship. `"cut": true` is there, but a cut loses the scale |
| `"notes"` | a small word with a line to a place: `at`, `until`, `to` [x, y, z], `text`, `shift` [across, down] in pixels |
| `"shakes"`, `"captionAt"` | the camera trembles: `at`, `by`, `rise`, `long`; rows of `[when, 0 to 1]` for the height of the captions |

Models that are here: `bee`, `albatross`, `pterosaur`, `jumbo`, `twin` (the widest plane), `airship`, and in the second example `first`, `redstone`, `lander`, `moon`.

**How to build the shots**

- First frame: the smallest thing, close enough to fill half the picture, with the person soft behind it. Nothing else has to be explained.
- A new thing comes in **while** the camera pulls back, and arrives when its name is spoken. Pull back in about a second, then only drift until the next one.
- Put the big things on one line, 60 to 90 m behind the person, and look along that line at an angle of 40 to 60 degrees. That is how 245 metres fit into a narrow picture without
  becoming a strip in an empty sky. A camera 2 m above the ground looking up makes a thing look bigger than one from above.
- Keep the person clear of the captions (`0.80`) in every shot. They are the measure.
- End on all of them together, and push in slowly towards the person.

## 3. Models of your own

Make `my.js` next to the scene, write `"models": "my.js"` into it, and give each model a function that returns `{ group, sound, bob, pose }`:

```js
import * as T from 'three';
import { put, mat, dressed, turned, loft, wing, tube, LINES } from 'kit/stuff.js';
function balloon() { const g = new T.Group(); put(g, turned([[.01, 0], [3, 4], [8, 14], [5, 22], [.01, 24]], 96), mat('#c8472f', .6)); return { group: g, sound: '', bob: .01, pose(t) {} }; }
export const MODELS = { balloon };
```

Metres, nose towards +z, wings along x, or the foot at y 0 for things that stand. `sound` is `buzz`, `wings`, `jet`, `props` or empty. `userData.size = false` keeps a part (a pad, a light) out
of the size. Look at the model alone before it goes into a film:

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --model balloon --big 24 --stands --models my.js --samples 10 --wide 1900 --out look.jpg
```

- Get four or five measures of the real thing (length, width, height, thickest place), not only the one on the label.
- What makes it look real and not like a toy: lines at the true distance (windows every half metre, plates every 2.5 m), dirt and streaks, small parts at the edges, soft bends instead of balls and boxes.
  `examples/rockets.js` shows it in 80 lines, `assets/models/` in full. `kit/stuff.js` has fur and feathers (`hairs`), soft bodies (`sculpt`), bodies from rings (`loft`), wings and painted skin (`dressed`).
- No flags, emblems or names of firms on the models.

## 4. Plan, stills, film, check

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --plan                                  # words with seconds, and what a viewer would mind
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --stills 0,5:jumbo+1,end-.3 --samples 12 --wide 2000 --out look.jpg
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --out film.mp4                         # stopped half-way? The same command goes on
$UV "${CLAUDE_SKILL_DIR}/scripts/check.py" film.mp4 --sheet sheet.jpg
```

Look at the stills as a stranger with a thumb on the screen. Then look at two or three at full size: do labels lie on a face or on the thing? Does the measuring line start and end where the thing
does? Is a wing cut off? Is there a second where nothing is in the picture but sky? Stills every 0.2 seconds through each reveal (`--stills 11.6,11.8,12.0,...`) show that best.
`--minutes 2` stops after about two minutes and goes on at the next call. `--sound out.wav` makes only the sound.

| Time for a film of 28 seconds | |
|---|---|
| Laptop with a graphics card (RTX 4060), 1080x1920 | about 6 minutes; the first 5 seconds take a third of it, because soft close-ups need more light samples |
| Six stills on the same laptop | 5 to 10 seconds |
| No graphics card, `--size 540x960 --samples 6` | hours: make stills only, or use another computer |

## 5. Hand over

The path, the spoken words, every number with its two sources, and the weakest second. Say that sizes are true and that colours and small parts are a careful guess, above all for animals nobody has seen.
Don't post anything.

## What makes it work

- True scale, all the time. Never shrink the last one to make it fit: move the camera.
- The size hits when the eye still has the last one in mind, so the old ones stay, and there is no cut.
- One person, one plain, one sun from the first second to the last.
- Learn from films like this, but don't rebuild one: your own list, words, place and models.
