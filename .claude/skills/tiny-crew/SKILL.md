---
name: tiny-crew
description: Makes a vertical 3D short that explains something in the human body with a tiny crew at work inside it - small woolly workers in knitted hats plug, push, run, yawn and fall asleep on a wet, glowing wall of cells, while the real process happens around them. With cuts, camera moves, a voice, captions and sound, all made on your computer. Use for "/tiny-crew what coffee does to your brain", "how does a painkiller work", "why do you get tired", or any body, medicine or cell explainer. No footage, no paid API and no AI video.
---

# /tiny-crew: the people who work inside you

```
┌──────────────────────┐
│ (o)  (●)  (o)   seats│  a living wall: every seat glows, or goes dark when something sits in it
│   (o)  (●)  (o)      │
│ ═══╤═══     ☼ lamps  │  hanging planks, lanterns, nerve cells far away, dust in the water
│  ▄█▄   ●●●           │  the crew: yawns, runs, carries, pushes, drops asleep
│  (••) ●●●●●●  a pile │  hundreds of plugs that fall, heap up and rush in
│      "captions"      │  one or two words at a time, with the voice
└──────────────────────┘
```

Input: a topic about the body. Output: `film.mp4`, 1080x1920, 30 fps, 20 to 30 seconds, with sound. You write one small scene file; the place, the crew, how they move, the
falling, the light and the sound are already here.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy --with pillow --with kokoro-onnx --with faster-whisper python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --ready
$UV "${CLAUDE_SKILL_DIR}/scripts/sound.py" --get-voice     # once, 340 MB, only if "voice" is false
```

`"ready": true` means go. It also needs ffmpeg and Google Chrome (or `python3 -m playwright install chromium`). "exact word times" is optional: with a speech model on the
computer the captions sit on the real words. `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a folder of your own, not in the skill.

## 1. The topic and the words

- Read two good sources first (a university, a hospital, a medical library) and write each claim with its source into `"facts"`. If they don't back the exciting version, tell
  the one they do back: "sometimes all at once" is not "always".
- Say in one sentence what the crew's job stands for. Something **sits in a seat** and switches a light on or off: a messenger, a drug, a hormone, a germ. If your topic has no
  seats, use the pile, the paths and `"seats": false`.
- 55 to 70 words. The first sentence has 10 words at most and surprises ("Coffee doesn't give you energy."). Name the one real thing people should remember, once. The last sentence
  ends the thought. No "follow for more", no health advice.
- Show the user the words before you make pictures.

## 2. The scene file

Copy `examples/coffee.json` (two things fight for the same seats) or `examples/painkiller.json` (other colours, pills and alarms) and change it.

**When.** Everywhere a time is needed, write seconds or a spoken word: `"lets"`, `"lets+0.3"`, `"5:lets"` (the word in line 5), `"5:"` (line 5 starts), `"5:end"`, `"end"`.
The picture stays on the voice when you change a sentence.

**Where.** Metres. x is left and right, y is up (0 is the floor), z comes towards you. The wall stands at z -1.5, the crew works between -0.6 and 3. A worker is 1.1 high.

| `"world"` | |
|---|---|
| `seats` | `across`, `rows`, `gap`, `low` (height of the first row), `size`; or `false`. They count from 0, below left, row by row; every second row has one less |
| `colors` | `flesh`, `deep`, `vein`, `villi`, `light` (a seat that is on), `dim` (one that is off), `cool`, `far`, `nerve`, `key` (the work lamp) |
| `planks`, `strings` | `[x, y, z, width]` hanging boards to stand on; `[from, to, slack, how many]` lanterns on a cable |

`"plugs"`: a name and `{"shape": "jelly" | "bean" | "pill" | "spiky", "color", "light", "size"}`. `light` is what the seat does when it sits there: 1 stays on, 0 goes dark.

| `"crew"` | |
|---|---|
| `name`, `is` | a name for `"by"`; 0 to 3 chooses wool and hat, `look` changes `hat`, `rib`, `kit`, `wool`, `eye` |
| `path` | `[when, [x, z]]` or `[when, [x, z, y]]` on a plank. They walk or run there by themselves, as fast as they must. A third `"cut"` jumps, for a new shot |
| `face` | degrees, or `[when, degrees]`: 0 looks at you, 180 at the wall |
| `acts` | `[when, "yawn"]`: `stand`, `yawn`, `doze`, `sleep`, `drop` (falls over asleep; `"fall": "back"`, `"left"`, `"right"`, `"front"`), `jolt`, `buzz`, `push`, `carry`, `lookup`, `worry`, `cheer`, `point` |
| `lamp`, `hair` | rows of 0 to 1 for the head lamp; less hair draws faster |

| `"acts"` | What it does | Fields |
|---|---|---|
| `dock` | plugs fly in and sit down | `at`, `kind`, `seats`: numbers, `"all"` or `"free"`, `every` (seconds between two), `long` (of the flight), `from`: a place or `"pile"`, `by`: who carries it |
| `undock` | they pop out | `at`, `seats`, `kind`, `every`; `"away": [x, y, z]` is the way they fly, otherwise they keep clear of the lens; `"cut": true` empties them unseen at a cut |
| `bump` | a plug tries a seat that is taken, again and again | `at`, `until`, `kind`, `seat`, `by` |
| `pile` | plugs fall and heap up | `kind`, `place` [x, z], `wide`, `rows`: [when, how many], `keep`: [x, z, radius] stays free, `rush`: {`at`, `long`, `to`, `pull`} a wave |
| `label` | a word with a line to it | `at`, `until`, `text`, `to`: [x, y, z], {`plug`, `of`}, {`seat`} or {`crew`}, `shift`, `color` |
| `shake`, `mood` | the camera jolts; rows of 0 (night) to 1, otherwise the seats decide | `at`, `by`, `fade`; `rows` |

**The camera** is rows of `{"at", "from", "to", "fov", "focus", "lens"}`. It glides from row to row; `"cut": true` starts a new shot. `"focus": "mo"` keeps
that worker sharp until a later row says otherwise; without it the lens is sharp at `to`. A good film has 7 to 9 shots: a face, a hand at the
work, the whole wall, up from below, the pile, a face again. Change size at every cut. `"captionAt": 0.77` is where the words sit, 0 above and 1 below; keep them off the faces.

## 3. Plan, stills, film, check

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --plan                                  # words with seconds, and what a viewer would mind
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --stills 0,lets+.2,end-.3 --samples 12 --out look.jpg
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --out film.mp4                         # stopped half-way? The same command goes on
$UV "${CLAUDE_SKILL_DIR}/scripts/check.py" film.mp4 --sheet sheet.jpg
```

Look at the stills as a stranger with a thumb on the screen. Is the first picture big, clear and already moving? Do you see a face in most shots? Is what the voice says in the picture at
that second? Does a hat or a plug hide the thing that matters? `--minutes 2` stops after about two minutes and goes on at the next call.

| Time for a film of 25 seconds | |
|---|---|
| Laptop with a graphics card (RTX 4060), 1080x1920 | about 4 minutes |
| Twelve stills on the same laptop | 5 to 15 seconds |
| No graphics card, `--size 540x960 --samples 6` | hours: make stills only, or use another computer |

## 4. Hand over

The path, the spoken words, the sources, and the weakest second. Say that the crew, the wall and the plugs are a picture, not anatomy. Don't post anything.

## What makes it work

- The mood of the crew is the explanation: lights on and they run, lights off and they drop.
- One colour for each thing, from the first second to the last.
- Learn from films like this, but don't rebuild one: your own topic, words, colours and jokes.
- A new kind of plug goes into `shape` and `DRESS` in `assets/plugs.js` and `SHAPES` in `scripts/film.py`, a new thing to do into `DO` in `assets/crew.js` and `DOES`. Most topics need neither.
