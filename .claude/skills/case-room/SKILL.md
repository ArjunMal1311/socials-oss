---
name: case-room
description: Turns a true case into a vertical 3D short - a robbery, an escape, a hoax, a mystery - played in rooms that are cut open like a doll house, with lamps that cut through the dark, people in plain clothes without faces, and real things in close-up. Everything is modelled and lit on your computer, with a voice, captions and sound. Use for "/case-room the diamond heist", "tell this heist as a 3D film", "true crime short", "how did they get in", "rebuild this case in 3D", or any true story that happened in rooms. No footage, no paid API and no AI video.
---

# /case-room: the case, in rooms you can look into

```
┌──────────────────────┐
│  ┌────────────────┐  │  the house is cut open: you see through the floors
│  │      /▲\       │  │  one lamp, and dust in its light
│  │  ▓▓  /   \  ▓▓ │  │
│  ├────────────────┤  │
│  │ o ──=≡≡≡  o |█│  │  people do one clear thing with their hands
│  │/|\       /|─|█│  │
│  └──"captions"────┘  │  one or two words at a time, with the voice
└──────────────────────┘
```

Input: a true case. Output: `film.mp4`, 1080x1920, 30 fps, 20 to 30 seconds, with sound. You write one scene file and a small file with the things only your case needs (the door, the loot).
Rooms, lamps, people, hands, the wood and the road outside, the camera and the sound are already here.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy --with pillow --with kokoro-onnx --with faster-whisper python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --ready
$UV "${CLAUDE_SKILL_DIR}/scripts/sound.py" --get-voice     # once, 340 MB, only if "voice" is false
```

`"ready": true` means go. It also needs ffmpeg and Google Chrome (or `python3 -m playwright install chromium`). A graphics card makes the difference between minutes and hours.
"exact word times" is optional: with a speech model on the computer the captions sit on the real words. Work in a folder of your own, not in the skill.

## 1. The case and the words

- One detail nobody forgets carries the film: half a sandwich, an empty frame. Start with it, end on it.
- Two good sources for every claim: a court, a museum, a newspaper, a record book. Open the page and read it there. Write each claim with its sources into `"facts"`. Sources differ? Leave it out,
  or say only what they agree on. Never guess what somebody thought or said.
- 50 to 70 words, 7 or 8 short lines. The first sentence has 10 words at most. Then place and year, then one step in each line. Numbers as words. The last sentence closes the circle. No "follow for more".
- Name nobody who is alive, show no face, no blood and no weapon. Tell what is in the newspapers, not how to do it again. No emblems and no names of shops or firms in the picture.
- Show the user the claims with sources and the words before you make pictures.

## 2. The scene file

Copy `examples/diamonds.json` (a vault, a wood, a road) or `examples/frames.json` (a museum, small) and change it.

**When.** Everywhere a time is needed, write seconds or a spoken word: `"tape"`, `"tape+0.3"`, `"4:tape"` (the word in line 4), `"4:"` (line 4 starts), `"4:end"`, `"end"`.
The picture stays on the voice when you change a sentence.

**Where.** Metres. x is left and right, y is up, z comes towards you. An eye is at 1.65. A `"place"` is a stage of its own; each shot plays in one.

| One place in `"places"` | |
|---|---|
| `rooms` | `at` [x, z], `y` (which floor), `size` [wide, deep], `high`, `walls`: which are there, of `n` `e` `s` `w` (leave out the one you look through), `wall`, `floor`: `concrete`, `plaster`, `tiles`, `steel`, `colors`, `holes`: `side`, `at`, `wide`, `high` for a doorway |
| `ground` | instead of a room: `road`, `wet` 0 to 1 (mirrors the lamps), `leaves`, `reach` |
| `things` | `name`, `is` (the model), `at`, `turn`, or `path`: `[when, [x, y, z], [nod, turn, lean]]`; `set`: rows for what the model can do; `held`: `{"by": "kay", "hand": "R", "to": "door.lever"}` |
| `people` | `name`, `path`: `[when, [x, z]]` (they walk when the way is long enough), `turn`, `lean`, `twist`, `bend`, `kneel`, `crouch`, `look`, `coat`, `trousers`, `hat`: `beanie`, `cap`, `hair`, `none`, `gloves` |
| `hands` | `{"R": [[when, "mag.left", "flat", 0.2]]}`: where the hand goes, its shape (`rest`, `flat`, `pinch`, or the thickness it closes around in metres), seconds on the way |
| `lamps` | `at` or `on` (`"torch.bulb"`), `to`, `power`, `angle`, `soft`, `size`, `color`, `air`: how much its light shows in the dust. The sum counts: 2 to 4 at a time |
| `glows`, `sky`, `air` | small lights without shadow; light from everywhere; dust in the room. All can be rows of `[when, number]` |

A spot (`"mag.left"`) is a place on a thing, a person's name is their head, `{"own": [x, y, z]}` is seen from the person. `film.py` says when a hand misses its spot, and by how many centimetres.

| The rest | |
|---|---|
| `camera` | rows of `at`, `in` (the place), `from`, `to`, `fov`, `lens` (blur), `"cut": true` for a new shot. Without a cut it glides |
| `sounds` | `at`, `is`: `click`, `clunk`, `door`, `tape`, `spray`, `boxes`, `stones`, `rustle`, `thud`, `car`, `field`, `boom`, `whoosh`. Steps come from the people by themselves |
| `notes`, `shakes`, `captionAt` | a word with a line to a place; the camera trembles; the height of the captions, 0 to 1 |

Here already: `pendant`, `tube` (lamp), `torch`, `table`, `desk`, `chair`, `shelf`, `crate`, `pipes`, `lift`, `bag`, and outside `tree`, `wood`, `car`, `rail`, `rubbish`.

**How to build the shots**

- First frame: the one detail, big, sharp, with somebody's legs or shadow far behind it.
- One act for each line, and it happens on its word: the tape goes on when the voice says "tape". A shot of 1 to 3 seconds, never a still camera.
- Light tells where to look. One warm lamp on what matters, one cold weak one from behind so that people stand out from the dark, and `sky` low. If you can't see it on a phone, raise the lamp, not the sky.
- Let the camera pass through a floor once. The pale cut edge is what makes it look like a model you can reach into.
- Change between far (who and where) and very close (the hand, the thing). People seen from the side or from behind look better than from the front.
- Keep dark corners small: something should be in every third of the picture.

## 3. Things of your own

Make `my.js` next to the scene, write `"models": "my.js"` into it, and give each thing a function that returns `{ group, spots, pose }`:

```js
import * as T from 'three';
import { V } from 'kit/lens.js';
import { put, soft, used } from 'kit/stuff.js';
function safe() {
  const g = new T.Group(), door = new T.Group(); door.position.x = -.3; g.add(door);
  put(door, soft(.6, .8, .06, .01), used('#5d666b', { rough: .35, o: { metalness: .7 } }), .3, .4, 0);
  return { group: g, spots: { handle: { p: V(.5, .4, .05), n: V(0, 0, 1), f: V(0, 1, 0), in: door } }, pose(t, set) { door.rotation.y = -(set.open ?? 0) * 1.6; } };
}
export const MODELS = { safe };
```

A spot has a point `p`, `n` (away from the surface, where the back of the hand is) and `f` (where the fingers point). Look at every thing alone, and big, before it goes into the film:

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --model safe --big .8 --models my.js --samples 12 --wide 1900 --out look.jpg
```

- True measures, rounded edges (`soft`), scratches and dust (`used`), screws, seams. A plain box looks like a toy.
- `sculpt` makes soft bodies (bread, a bag, cloth), `turned` round ones, `tube` cables, `dressed` paints a surface with noise.

## 4. Plan, stills, film, check

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --plan                                  # words with seconds, and what a viewer would mind
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --stills 0,4:tape+.3,end-.3 --samples 10 --wide 2000 --out look.jpg
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --size 540x960 --samples 6 --out draft.mp4
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --out film.mp4                         # stopped half-way? The same command goes on
$UV "${CLAUDE_SKILL_DIR}/scripts/check.py" film.mp4 --sheet sheet.jpg
```

Look at one still for every half second, as a stranger with a thumb on the screen: is it clear who does what? Is a hand in the air? Is a third of the picture black? Draw two or three at full
size too, small ones hide mistakes. `--minutes 2` stops after about two minutes and goes on at the next call. `--sound out.wav` makes only the sound.

| Time for a film of 24 seconds | |
|---|---|
| Laptop with a graphics card (RTX 4060), 1080x1920, 24 light samples | about 3 minutes, 0.2 seconds a picture |
| Six stills on the same laptop | 10 to 20 seconds |
| No graphics card | hours: make stills only, or use another computer |

## 5. Hand over

The path, the spoken words, every claim with its two sources, where the sources differ, and the weakest second. Say that the rooms are a careful guess: nobody outside knows how the lamp hung.
Don't post anything.

## What makes it work

- A small thing decides a huge case. That is the story, everything else leads to it.
- Light, not detail: a dark room, one lamp, dust in the air, a wet road.
- True acts with hands that really touch things.
- Learn from films like this, but don't rebuild one: your own case, words, rooms and things.
