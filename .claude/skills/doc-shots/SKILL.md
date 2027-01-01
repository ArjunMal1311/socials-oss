---
name: doc-shots
description: Makes documentary shots in code, the dark, expensive-looking kind with old paper, lamplight, grain and shallow focus - a map on which red spreads over a country, routes that draw themselves on an old chart, a night-blue map with a distance and a typed date, a leather notebook that opens on a year, a newspaper with your headline, a chapter title behind an object in the light, a timeline, old photos sliding over a table, a ship in the ice, a wreck, a gold town. Gives single clips for an edit in 16:9 or 9:16, or all of them moving at once on one 4 x 4 wall with music. Use for "/doc-shots a map where the red spreads over Persia", "documentary b-roll", "history video shots", or a list of facts that needs pictures. No footage, no paid API and no AI video.
---

# /doc-shots: the shots between the talking

```
┌────────┬────────┬────────┬────────┐
│ ship   │ graph  │CHAPTER │ telegr.│   sixteen kinds, each a finished shot of 3 to 6 seconds that loops
├────────┼────────┼────────┼────────┤
│ lamp   │ red map│ wreck  │timeline│   one table, one lamp, one lens: real light, paper fibre, wood, dust, grain
├────────┼────────┼────────┼────────┤
│1883→..│notebook│ paper  │blue map│   single clips for your edit,
├────────┼────────┼────────┼────────┤   or --wall: all of them move at once, the camera dives into the best
│ town   │ note   │ photos │ chart  │
└────────┴────────┴────────┴────────┘
```

Input: one sentence, or a list of facts. Output: a clip per shot (1920x1080 or 1080x1920, 30 fps, no sound), or the wall as one film with music.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with pillow python"
$UV "${CLAUDE_SKILL_DIR}/scripts/shots.py" --ready
$UV "${CLAUDE_SKILL_DIR}/scripts/shots.py" --kinds      # every kind with its fields
```

It also needs ffmpeg and Google Chrome (or `python3 -m playwright install chromium`). `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a folder of your own.

## 1. Choose the shot by what the sentence says

| The sentence is about | Kind |
|---|---|
| a country, an empire, a plague, a fire that spreads | `spread` |
| how far, from where to where, on which day | `distance` |
| a journey, a trade route, a race | `routes` |
| a number that rises, falls or jumps | `graph` |
| a year | `notebook`, `omen` (the year turns into a name), `town` (the year stands in the sky) |
| something that was announced or found | `newspaper` |
| several dates | `timeline` |
| a list, an order, a rule | `note` |
| a message | `wire` |
| "they looked like this" | `photos`: your own pictures with `"file"`, or other shots of this skill printed as old photos |
| a new part of the film | `chapter` |
| a riddle, a loss, a secret | `lamp`, `deep`, `ice` |

One idea per shot, and words short enough to read in a second. In a list of facts, never take the same kind twice in a row.

## 2. The list

A JSON file: `{"shots": [...], "facts": [...], "wall": {...}}`. Copy what you need from `examples/wall.json`: it has all sixteen kinds. `examples/persia.json` is one map.

```json
{"shots": [{"name": "persia", "kind": "spread", "seconds": 4.5, "center": [32.5, 53.5], "wide": 24, "from": [29.9, 52.9],
  "area": [[39.7, 44.6], [38.9, 46.2]], "labels": [{"text": "PERSIA", "at": [32.6, 54.2], "size": 120}]}]}
```

- Places are `[latitude, longitude]`, south and west are negative. `center` is the middle of the picture, `wide` how many degrees of latitude would fit across it: 20 for a country, 90 for an ocean.
- `spread`: `area` is the outline that turns red, 15 to 40 points; the coast cuts it off by itself, so go generously out to sea. `land` instead takes a point on an island and fills all of it. Old borders are not on this map: draw them from a historical atlas and say so.
- `distance`: `light` are points on islands or continents that light up; `km` is what the counter runs to. `dy` moves a name up or down.
- `routes`: smooth lines through your `points`; `"dash": true`; `at` and `until` are seconds. `"polar": true` looks down on a pole; the map data ends at 56 degrees south, so an Antarctic chart brings its own `coast` (see `pole` in the example).
- `graph`: `points` from 0 to 1 in both directions, `"sharp": true` for a needle instead of a soft curve.
- `photos`, `photo` in `newspaper` and `timeline`: `{"file": "my.jpg"}` or `{"kind": "town", "at": 1}`; `zoom`, `x`, `y` crop.
- `chapter` and `lamp` take a `thing`: `bell`, `compass`, `nugget(s)`, `key`.

**Facts.** Every date, number and place goes into `"facts"` with two sources before it is on paper. A curve you drew by feeling is a drawing: say so there. A newspaper gets a made-up title, never the name of a real one, and a true headline.

## 3. Look, then draw

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/shots.py" list.json --plan
$UV "${CLAUDE_SKILL_DIR}/scripts/shots.py" list.json --sheet look.jpg --samples 10            # one picture of each
$UV "${CLAUDE_SKILL_DIR}/scripts/shots.py" list.json --stills persia:1,3.5 --out look.jpg     # single moments
$UV "${CLAUDE_SKILL_DIR}/scripts/shots.py" list.json --out clips/                             # 1920x1080, one file per shot
$UV "${CLAUDE_SKILL_DIR}/scripts/shots.py" list.json --out clips/ --size 1080x1920 --only persia
$UV "${CLAUDE_SKILL_DIR}/scripts/shots.py" list.json --wall wall.mp4
```

Look at the stills first. Can you read the words when the picture is as small as a stamp? Does a name lie over another one, or outside its country? Is the important thing sharp? The corners are soft on purpose.

`"wall"`: `order` (sixteen names, a name may come twice; `{"shot": "map", "start": 1.2}` starts it later), `seconds`, and `dives`: `[{"shot": "ice", "at": 5.6, "hold": 1.75, "from": 1.2}]`, where `from` is the second of the shot at which the camera arrives. Dives follow each other, then the camera goes back to the wall. Fewer than sixteen good shots? Show the best ones twice from another second, not weak ones once.

| Laptop with a graphics card (RTX 4060) | |
|---|---|
| a still | 1 to 3 seconds |
| a clip of 5 seconds, 1920x1080 | about 30 seconds |
| the wall, 16 seconds | about 5 minutes; `--minutes 3` stops after three, the same command goes on |

Without a graphics card make stills at `--size 640x360 --samples 6` only.

## 4. Hand over

The files, the facts with their sources, and what is drawn and not documented (every place in here is a model, not a photo). Don't post anything.

## What makes it work

- One warm lamp from the side, shadows of a window or leaves over the paper, a cool rest. Not brighter: darker.
- Something draws, opens, sways or counts in every second, and the camera never stands still.
- A new kind is one function in `assets/shots/` that returns a scene, its lamps and a camera, plus one line in `KINDS` in `scripts/shots.py`. Surfaces are in `assets/stuff.js`, things in `assets/things.js`, the lens and the film in `assets/lens.js`.
- No real persons, no real newspaper, no symbols of a real organisation.
