---
name: space-dive
description: Turns a place in space into one unbroken fall into it, as a vertical short - towards a black hole over its glowing disk, across the line, and on until the last ring of light goes out; or down into the clouds of Jupiter. Every pixel follows its ray of light through bent space, small bodies fall along for scale, and a true number runs in the picture (distance, speed, time left), with a voice, captions and sound, all made on your computer. Use for "/space-dive what happens when you fall into a black hole", "a dive into Jupiter", "what would you see if you fell into...", or any fall into something huge. No footage, no paid API and no AI video.
---

# /space-dive: slow and huge, then through

```
┌──────────────────────┐
│     TO THE LINE      │  one true number that runs all the time
│    95 500 000 km     │  worked out from the mass of the hole, not typed in
│    .-"'''''''"-.     │  the far side of the disk, bent up over the top
│   /   (dark)    \    │  the dark disc grows until it swallows the picture
│ ==+======o=======+== │  the near side of the disk; somebody falls along, for scale
│  ~~~ hot gas ~~~     │
│      "captions"      │  one or two words at a time, with the voice
└──────────────────────┘
```

Input: a question or a place. Output: `film.mp4`, 1080x1920, 30 fps, 20 to 30 seconds, with sound. You write one scene file. The black hole, its disk, the stars, the astronaut, the camera, the
numbers and the sound are already here. Another place (a planet, a star, a nebula) needs one small file with its drawing code; Jupiter's clouds are there as an example.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy --with pillow --with kokoro-onnx --with faster-whisper python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --ready
$UV "${CLAUDE_SKILL_DIR}/scripts/sound.py" --get-voice     # once, 340 MB, only if "voice" is false
```

`"ready": true` means go. It also needs ffmpeg and Google Chrome (or `python3 -m playwright install chromium`). "exact word times" is optional: with a speech model on the
computer the captions sit on the real words. `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a folder of your own, not in the skill.

## 1. The words

- 50 to 65 words. The first sentence has 10 words at most and names what is at stake ("Cross this line, and you have 12.8 seconds."). Then where we are, what others would see, what you
  would feel, what happens behind the line. The last sentence ends the thought. No "follow for more".
- Two good sources for every claim: a space agency, a university, an astronomer who is named. Open the page and copy the sentence. Write each claim with its sources into `"facts"`.
- Black holes are full of half-true sentences. Say who found a number if it comes from one simulation ("in NASA's simulation"), and don't let the picture claim more than the voice.
- Show the user the words and the sources before you make pictures.

## 2. The scene file

Copy `examples/hole.json` or `examples/jupiter.json` (with its own place in `jupiter.js`) and change it.

**When.** Everywhere a time is needed, write seconds or a spoken word: `"line"`, `"line+0.3"`, `"5:light"` (the word in line 5), `"5:"` (line 5 starts), `"5:end"`, `"end"`.
The picture stays on the voice when you change a sentence. Values that change are rows of `[when, value]`.

| | |
|---|---|
| `"place"` | `is`: `hole` or your own file; `suns`: how many suns the hole weighs, every number comes from it; `outer`: how far the gas reaches, in radii of the hole; `hue`: tints the gas |
| `"fall"` | `[[when, distance], ...]`, in radii of the hole. 1 is the line. It may slow down, but never go back up |
| `"clock"` | `from`, `until`, `seconds`: behind the line the depth follows from the time that is left, the way a fall really goes |
| `"camera"` | rows of `at` and what changes: `over` (degrees above the disk), `round` (around the hole), `turn`, `tilt`, `roll`, and `wide`, how many degrees fit from top to bottom. 60 is a lens, 170 sees everything ahead, 340 pulls the whole sky into a small circle |
| `"bodies"` | `is`: `astronaut`; `path`: `[when, [across, down, metres away], [turn, nose up, lean]]`, across and down from 0 to 1; `from`, `until`; `red` 0 to 1 and `dim` 1 to 0 for somebody who fades at the edge; `light` (where from), `power`, `fill` |
| `"dials"` | `at`, `until`, `says`, `show`: `distance`, `speed`, `left`, or what your own place offers |
| `"lines"` | draws the edge of the dark disc: `at`, `until`, `long`; `off` in degrees, as rows it runs out of the picture when you cross |
| `"sparks"` | glowing grains that rush past: `amount`, `pace`, `color` |
| `"shakes"`, `"light"`, `"glow"`, `"gas"`, `"stars"`, `"black"`, `"captionAt"` | the camera trembles; brightness of everything, of the shine, of the gas, of the stars; fade to black; height of the captions from 0 to 1 |

**How to build the dive**

- First frame: the hole fills the width, somebody small floats in front of it, the gas moves. No title, no fade in.
- One move, no cut. Fly low over the disk (`over` 4 to 9) while you come closer: the streaks give the speed. Lean with `roll`.
- Give the eye something new every 2 to 3 seconds: a body that passes, the camera that looks up along the ring, the number that changes its meaning at the line.
- The middle of the dark disc is empty by nature. Put a body there, or turn the camera to the ring.
- The end is light, then dark: `wide` up to 350 gathers the last light into a circle that closes.

## 3. A place or a body of your own

A place is one file with `export function place(R, W, H, spec)` that returns `{ draw(target, state, t, jitter), around(cube, state, t), show }`. `draw` paints the picture, `around` the same
place into a box of six small pictures (that is the light on the bodies), `show` adds numbers for the dials: `{ height: s => ['120', 'km'] }`. `state` has `r` (the distance from `"fall"`), `wide`,
`spot` (the camera's angles) and `axes`. `examples/jupiter.js` does it in 60 lines: a landscape of heights, a sun, haze.
A body is a function that returns `{ group, pose(t, { red, dim }) }`, in a file named by `"models"`: metres, middle at 0, looking towards -z. `assets/stuff.js` has the tools (`sculpt`, `soft`, `turned`, `tube`, `dressed`).

## 4. Plan, stills, film, check

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --plan                                  # words with seconds, and what a viewer would mind
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --stills 0,4:through,end-.6 --samples 8 --wide 1900 --out look.jpg
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --out film.mp4                         # stopped half-way? The same command goes on
$UV "${CLAUDE_SKILL_DIR}/scripts/check.py" film.mp4 --sheet sheet.jpg
```

Look at one picture for every half second, then at three or four at full size. Does a caption lie on the body? Is there a second that is only dark? Do the stars look like snow (lower `"stars"`)?
Is the gas white where it should glow (lower `"light"`)? `--minutes 2` stops after about two minutes and goes on at the next call. `--sound out.wav` makes only the sound.

On a laptop with a graphics card (RTX 4060) a film of 21 seconds takes about 4 minutes, a still less than a second. Without a graphics card make stills only.

## 5. Hand over

The path, the spoken words, every claim with its two sources, and the weakest second. Say what is true and what is not:

- True: how light bends, how big the dark disc is for somebody who falls, that the gas is brighter where it comes towards you, the ring at the end, the distances and the speed.
- Not true: the gas moves faster than it would, the fall is squeezed into seconds, colours and streaks are chosen for the eye, and the brightness is evened out. A real hole of this kind can have
  far less gas. The marked edge is the edge of the dark disc; the line itself lies inside it.

Don't post anything.
