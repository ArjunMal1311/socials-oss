---
name: drone-shot
description: Films a flight through a 3D place that is drawn entirely by code - a canyon with a river and an arch, desert dunes, or a new place from a few words - with a camera that something is really holding - a racing drone that leans into turns, a hand, a boat, a rail. Use for "/drone-shot dive", "fly a drone through a canyon", "make an FPV shot", "a cinematic landscape shot without footage", or "why does the camera in my animation feel fake". Makes an MP4 with motor, wind and water sound. No footage, no paid API and no AI video.
---

# /drone-shot: say what's holding the camera

A computer camera floats: it turns on the spot, never leans and never shakes, and people feel it's fake before they know why. Here the
camera always hangs on something. A drone has weight, so it leans into every turn, turns a little late, and shakes. Its eye needs a
second when it comes out of the dark.

`fly.py` is in `${CLAUDE_SKILL_DIR}/scripts/`. It needs Python 3.10+, ffmpeg, Google Chrome, and Playwright, numpy and scipy (the last two make the sound). A graphics card makes it 30 times faster.
With `uv` nothing has to be installed: `uv run --no-project --with playwright --with numpy --with scipy python "${CLAUDE_SKILL_DIR}/scripts/fly.py" ...`

## 1. Film a shot that is ready

```bash
fly.py --list                                            # every place and every shot
fly.py dive --sheet dive.jpg                             # twelve moments on one picture
fly.py dive --out dive.mp4                               # the film, upright for a phone
fly.py dune-run --out dunes.mp4 --size 1920x1080         # wide
fly.py dive --start 9 --seconds 5 --out arch.mp4         # a part of it
```

Always make the sheet first and look at it yourself.

| Time to draw one second of film | canyon | dunes |
|---|---|---|
| Laptop with a graphics card (RTX 4060), 1080x1920 | 8 s | 2 s |
| No graphics card, `--size 540x960 --samples 4` | about 3 minutes | about 40 s |

## 2. A flight of their own

Write a `.json` where the user works, for example `my-shot.json`:

```json
{
  "place": "canyon",
  "holder": "drone",
  "path": [[0, 0, -20, 90], [3, 90, 0, 9], [6, 210, 3, 5], [9, 330, 0, 11]],
  "look": [[0, 10, -5], [2, 0, 0], [9, 0, 0]]
}
```

- `path`: seconds, metres along, metres beside the middle line (left is minus), height. Four to eight rows are enough, the curve between them is made for you.
- `"above": "ground"` counts the height from the ground below, and the drone follows the hills by itself. Good for dunes, wrong under an arch.
- `holder`: `drone`, `hand` (somebody walks, always at eye height), `boat` (the height is ignored) or `rail` (smooth, for comparing).
- `look`, if they want it: seconds, degrees to the right, degrees up. `bank`: seconds, how much it may lean, 0 to 1.
- `sun`: `[x, y, z]`, where the light comes from. Low sun (y about .3) from ahead and one side looks best.

```bash
fly.py my-shot.json --check
```

It flies the path once and says where it touches rock, how fast it is and how far it leans. Change the rows until it says "Ready.", then make the sheet.
A racing drone feels right between 15 and 45 metres a second near the ground. Come close to things: speed is only felt next to something.

**A good shot has three parts:** a slow start with the whole view, one dive or one tight passage, and a wide end that opens up.

## 3. A place that isn't here yet

The user says it in a few words: "an ice cave", "a city at night", "a forest road in fog". Copy the closest file from `places/` next to
their shot, for example `ice.glsl`, and name it in the shot: `"place": "ice.glsl"`. Start with `dunes.glsl`: a whole place in less than 40 lines.

| A place has | What it says |
|---|---|
| `map(p, fine)` | how far the nearest solid thing is. Never say more than the truth, or the camera flies through it: multiply by about .5 when edges tear. `fine` adds small bumps that only the light sees |
| `ground(p, n, t)` | the colour there, without light. Mix two or three sizes of noise, never one flat colour |
| `sky(rd)`, `daylight(p)` | the sky, and how much of it a point sees: 1 in the open, less in a gorge |
| the first lines | `middle` (the line everything follows, as waves), `sun`, `top` (above this there is only sky) |
| the colours | `SUNLIGHT`, `SKYLIGHT`, `GLOW` (light that walls throw at each other), `HAZE`, `HAZE_SUN`, `BEAMS`; with water also `#define WATER 0.`, `DEEP`, `SHALLOW`, `FOAM` |

Noise and everything else a place can use is at the top of `scripts/kit.glsl`. A mistake is reported with its line. Then make a sheet, **open it**, and ask yourself:
would someone believe this is footage? What usually gives it away: one size of detail, no haze in the distance, sun from behind, colours too clean.

## 4. When it's about the camera in their own animation

`scripts/moves.js` has no dependencies. It gives a position and three directions for any moment, for three.js, Remotion, HyperFrames or a canvas:

```js
const { flight } = require("./moves.js");
const fly = flight({ holder: "drone", path: [[0, 0, 0, 5], [2, 40, 8, 3], [4, 90, -6, 4]] }, (z) => 0);
const { p, r, u, f } = fly.at(1.5);                      // position, right, up, forward
// three.js looks the other way along z:
const v = ([x, y, z]) => new THREE.Vector3(x, y, -z);
camera.matrixAutoUpdate = false;
camera.matrix.makeBasis(v(r), v(u), v(f).negate()).setPosition(v(p));
```

If they only want words for a prompt, give them one of these, and never "cinematic":

- **A drone is holding the camera.** It has weight, leans into turns up to 45 degrees, turns a fifth of a second late and shakes a little. Coming out of the dark, the picture is too bright for half a second.
- **A hand is holding the camera.** It sinks with every step, 1.85 steps a second, sways slowly and is never quite still.
- **A boat is carrying the camera.** It rocks slowly from side to side and rises with the water.

## Before they post it

The place doesn't exist. Turn on the platform's AI or altered-content label for a shot that looks real, and never say where it was filmed.

## Give a place to everyone

Places with `by: their name` are welcome in `places/` of [socials-oss](https://github.com/ArjunMal1311/socials-oss), with one shot in `shots/` that shows it. `CONTRIBUTING.md` says how.
