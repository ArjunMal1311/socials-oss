---
name: cutaway
description: Makes a vertical 3D short that answers an everyday "what happens if" question with one picture - a house and its garden with the ground sliced open like cake, so you see deep into the soil below the lawn. Pits are dug, things are buried, hollows grow, water runs, the lawn caves in, all in daylight with a voice, captions and sound made on your computer. Use for "/cutaway what happens if you bury a freezer", "how does a sinkhole open", "show what is under the lawn", a cross-section or underground explainer. No footage, no paid API and no AI video.
---

# /cutaway: one garden, sliced open

```
┌──────────────────────┐
│   sky, tiled roof    │  a real-looking house and garden, daylight, soft shadows
│  ▛▀▀▜  ▒  ▛▀▀▜  🌳   │
│▔▔▔▔▔▔ lawn ▔▔▔▔▔▔▔▔▔▔│  the ground is cut here
│ roots · stones · clay│  dug, filled, hollowed out or caved in, live
│      "captions"      │  one or two words at a time, with the voice
│   ○ hollow   ══ pipe │
│▓▓▓▓▓▓▓ rock ▓▓▓▓▓▓▓▓▓│  the camera only pushes in, sinks down or pulls back
└──────────────────────┘
```

Input: a question. Output: `film.mp4`, 1080x1920, 30 fps, 20 to 30 seconds, with sound. There is one place and no cut to another one: every sentence changes
something in the same picture. You write one small scene file; the garden, the soil, the falling and the sound are already here.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy --with pillow --with kokoro-onnx --with faster-whisper python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --ready
$UV "${CLAUDE_SKILL_DIR}/scripts/sound.py" --get-voice     # once, 340 MB, only if "voice" is false
```

`"ready": true` means go. It also needs ffmpeg and Google Chrome (or `python3 -m playwright install chromium`). "exact word times" is optional: with a speech
model on the computer the captions sit on the real words, without one the times are worked out from the length of the words. A graphics card matters here:
see the table in step 5. `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a folder of your own, not in the skill.

## 1. The question and the words

- Find out what really happens, from two good sources, and write each claim with its source into `"facts"`. If the sources don't back the exciting version, tell the
  one they do back. Leave out numbers and times nobody gives.
- 55 to 70 words. The first sentence is the surprising thing itself, 10 words at most ("A leak this small can swallow your garden."). Then one consequence after the
  other, each something you can see. Somewhere in the middle, look from above, where everything seems fine. The last sentence ends the thought. No "follow for more".
- Show the user the words before you make pictures.

## 2. The scene file

Copy `examples/sinkhole.json` (a hollow and a collapse) or `examples/freezer.json` (a pit, a buried thing, rain, a sinking lawn) and change it.

**When.** Everywhere a time is needed, write seconds or a spoken word: `"hollow"`, `"hollow+0.3"`, `"5:hollow"` (the word in line 5), `"5:"` (line 5 starts), `"5:end"`,
`"end"`. The picture then stays on the voice when you change a sentence. Many values can be rows of `[when, value]`, smooth in between.

**Where.** Metres. x is left and right (the picture is about 7 wide), y is up (0 is the lawn, minus is below), z is away from you (0 is the cut, the lawn is minus,
the house stands at -5.6).

| `"acts"` | What it does | Fields |
|---|---|---|
| `hollow` | a cave in the soil that can grow and move | `id`, `place` [x, y], `grow`: rows of [half width, half height, how far back] |
| `dig` | a pit from the lawn down; back to 0 fills it again and leaves bare soil | `id`, `x`, `wide`, `back`, `deep`: rows |
| `gap` | a narrow crack things trickle into | `place`, `wide`, `high` |
| `collapse` | the roof of a hollow breaks into lumps and falls, with everything that stood on it, dust and a shaking camera. One per film | `at`, `under` (the hollow's id), `open` [x, width, how far back] |
| `sag` | the lawn sinks a little | `place` [x, z], `r`, `by`: rows |
| `leak` | water falls from a point and carries sand to another | `at`, `from`, `to`, `into` (a hollow's id), `by`: rows 0 to 1 |
| `water` | a pit or hollow fills up, or drains | `at`, `level`: rows of y |
| `rain`, `wet` | rain; a dark wet patch | `at`, `until`; `place` [x, y, z], `r`, `by` |
| `arrow` | an arrow that keeps running along a path | `at`, `until`, `path`, `color`, `every` (seconds) |
| `label` | a word with a line to a place | `at`, `until`, `text`, `to` [x, y, z], `shift` |
| `shake` | the camera jolts | `at`, `shake` |

| `"things"` | |
|---|---|
| `pipe` | runs along the cut: `y`, `wide`, `crack` (x of the leak) |
| `trampoline`, `ball`, `freezer` | `at` [x, y, z] or rows of it; `turn` in degrees; `freezer` has `rust` and `crushed`, 0 to 1 |
| `parts` | anything else from boxes, rods and balls: `parts`: [{`shape`, `size`, `at`, `turn`, `color`, `finish`: paint, metal, plastic, wood, rubber, cloth, stone, glass, rust, glow}]. Ten to twenty parts with softened edges look like a real thing, three look like a toy |

`"pocket": true` on a thing keeps the soil open around it, so you still see it once it is buried. `"from"` and `"until"` let a thing appear and go, for example a clean one and
then a rusty one. `"falls": when` lets a thing that waits at the edge of a collapse roll in later: a good last second. `"garden"` changes the house (`wall`, `roof`, `door`, `shutter`, `seed`), or leaves out `tree`, `hedge`, `beds`, `path`, `daisies`. `"ground": {"layers"}` sets other
soil: at most six, from the top down, each `{"to": depth, "color", "is": "earth" | "sand" | "clay" | "rock"}`.

**The camera** is rows of `{"at", "from", "to"}`. It glides, it never cuts. A good film goes: the whole house and the slice (17 m away), down to the detail (7 m), up over the lawn
to where nothing shows, down again, back for the big moment (13 to 14 m), then slowly over the edge. Keep the thing you talk about just above or below the middle: the captions sit in it.

## 3. Plan

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --plan
```

It says every line with its seconds, and what a viewer would mind: too many words, two seconds without anything new, no sources. Fix that first; nothing is drawn yet.

## 4. Stills

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --stills 0,3:hollow,drops+.4,end-.3 --samples 12 --out look.jpg
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --sheet sheet.jpg --samples 8        # every 2 seconds
```

Look at them as a stranger with a thumb on the screen. Does the first picture show the slice and something moving? Is what the voice says in the picture, at that second? Is a
caption on top of the thing that matters? Does anything stand in front of the cut that should be in the soil?

## 5. Film and check

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --out film.mp4                 # stopped half-way? The same command goes on
$UV "${CLAUDE_SKILL_DIR}/scripts/check.py" film.mp4 --sheet sheet.jpg
```

`--minutes 4` stops after about four minutes and goes on at the next call. `check.py` finds empty pictures, seconds where nothing happens, smooth soil, silence and wrong
loudness. Then look at the sheet yourself.

| Time for a film of 25 seconds | |
|---|---|
| Laptop with a graphics card (RTX 4060), 1080x1920 | about 5 minutes |
| One sheet of twelve stills on the same laptop | about 10 seconds |
| No graphics card, `--size 540x960 --samples 6` | hours: make stills only, or use another computer |

## 6. Hand over

The path, the spoken words, the sources, and the weakest second. Don't post anything.

## What makes it work

- One picture people understand without sound: the calm lawn on top, and what they can't see below it.
- Only claim what a source says. Keep people out of the hole: chairs and trampolines may fall, nobody gets hurt.
- Learn from films like this, but don't rebuild one: your own question, words, house and timing.
- A new kind of thing goes into `THINGS` in `assets/things.js`, a new kind of event into `assets/film.js` and `ACTS` in `scripts/film.py`. Most questions need neither.
