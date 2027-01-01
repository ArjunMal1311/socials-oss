---
name: blocky-story
description: Turns one line of an idea into a vertical 3D story acted by blocky toy people with big painted eyes, shiny hair and folded cloth - a new picture about every 1.5 seconds, coloured cinema light, a voice, big captions and sound, all made on your computer. For little fantasy stories with a strange rule, a twist and an open ending. Use for "/blocky-story at my school, the last kid out feeds the monster", "make a blocky animation", "a toy people story", "a story short with block characters". No footage, no paid API, no AI video.
---

# /blocky-story: one line in, a little film with toy people out

```
┌──────────────────────┐
│       WITH A         │  one or two words at a time, white with a thick black edge
│    ▟▙▟▙    ⚡         │  hair of hundreds of locks, a blade that crackles
│   ┌────┐  ╱          │  a block head with a real face: 15 looks, blinks, glances
│   │◉  ◉│ ╱   ▟▙      │  sewn hoodies: the cloth is simulated once, so it folds
│  ▟█████▙    ▐▌ crowd │
│   ██ ██              │  7 places, 25 things to do, a beast, a cat, a glowing box
└──────────────────────┘
```

Input: an idea in one line. Output: `film.mp4`, 1080x1920, 30 fps, 20 to 50 seconds, with sound. You write one scene file: words, people, swords, shots.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy --with pillow --with kokoro-onnx --with faster-whisper python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --ready
$UV "${CLAUDE_SKILL_DIR}/scripts/sound.py" --get-voice     # once, 340 MB, only if "voice" is false
```

`"ready": true` means go. It also needs ffmpeg and Google Chrome (or `python3 -m playwright install chromium`). "exact word times" is optional: with a speech model on the
computer the captions sit on the real words. `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a folder of your own, not in the skill.

## 1. The words

70 words for 20 seconds, 150 for 45, told by the hero, as a kid would tell it to a friend. Short sentences. This order holds people:

1. **The strange rule of this world**, in the first sentence. "At my school, the last kid out feeds the monster."
2. What everybody does because of it.
3. The day it goes wrong for the one who tells it. Something small and nice is to blame.
4. The one thing you are told not to do. The hero does it.
5. The big moment is not what everybody expects: the scary one is scared, the box is empty, the winner cries.
6. **Last line: a new question**, never the answer.

Something breaks, falls or bursts, but nobody gets hurt and there is no blood. Show the user the words before you make pictures.

## 2. The scene file

Copy `examples/feed-the-monster.json` and change it: other people, another rule, another ending. `"say"` holds the lines, `"red"` the words that turn red.

**When.** The start of a shot is a spoken word: `"7:leaned"` (that word in line 7), `"7:"` (line 7 starts), `"7:end"`, `"cat+0.3"`. Inside a shot a number counts from its start.
The picture stays on the voice when you change a sentence.

**Where.** x is left and right, y is up, z comes towards you. A person is about 6 high, the eyes at 4.8. `"face": 0` looks at you, 180 away.

**People** (`"people"`: a name and what they wear)

| | |
|---|---|
| `skin`, `hair`, `tip`, `eye`, `cloth`, `legs`, `shoes`, `sole`, `trim`, `stripe` | colours; `tip` is the end of the locks |
| `style` | `spikes` `flame` `pony` `bob` `short` `curly` `buns` `ring` (a bald top) `none`; `beard`: a colour |
| `top` | `hoodie` `sweater` `jacket` `tee`; `"stripes"`: a colour, for a tee |
| `hat`: `"straw"`, `glasses`, `freckles`, `brow`, `size`, `seed` | another `seed`, other folds and locks |
| `"far": true` | for a crowd: lighter to draw |

**Swords** (`"swords"`): `blade` is `long` `great` `curved` `leaf` `rake` `star` `butter`; `steel`, `guard`, `grip`, `gem` are colours, `size` and `len` numbers. `"fire": "#ff5a1a"` burns, `"lit": "#b06bff"` glows and crackles.

**Shots** (`"shots"`)

| | |
|---|---|
| `at`, `place` | when it starts; `hall` `ranks` `rule` `street` `school` `room` `gate` |
| `cam` | rows of `[when, from, to, angle, tilt]`; it glides through them |
| `cast` | `who`, `at` [x, z] or rows of `[when, [x, z]]`, `face`, `do`, `hold`: {`"L"` or `"R"`: a sword}, `wind` |
| `do` | one name, or rows of `[when, name]`: `stand` `hero` `lift` `show` `twirl` `mow` `knife` `proud` `chop` `kneel` `laugh` `close` `open` `asleep` `situp` `run` `panic` `dare` `swing` `after` `hide` `ask` `behold` `turnlook` |
| `fx` | `do`: `steel` `sparks` `grass` `light` `slash` `ring` `shake` `flash`, with `at`, `p`, `size`, `by` |
| `lay` | a sword without a hand: `p`, `turn`, `rise`, `spin` |
| `beast`, `pet` | `at`, `walk`, `roar`, `lean`, `burst` (it falls into blocks); `at`, `face`, `sit`, `hop`, `wow` |
| `set` | the place moves: `mow`, `open` and `glow` (the box), `gate`, `bin`, `sign` |
| `more`, `lamp`, `haze`, `broken` | up to three small lights, one spot, dust in the air, the moment a sword breaks |

**The camera decides whether it looks expensive.** Go low and look up at a hero, close for a joke, wide for the crowd. Tilt a little, change size at every cut, always move.
A new shot about every 1.5 seconds. Keep both eyes, a sword's whole blade and the thing the voice names inside the picture, below the caption.

## 3. Plan, sheet, film, check

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --plan                                               # words with seconds, and what a viewer would mind
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --sheet sheet.jpg --size 432x768 --samples 6         # one small picture of every shot
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --stills 0,7:leaned,end-.5 --out look.jpg             # single moments, full quality
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --out film.mp4                                       # stopped half-way? The same command goes on
$UV "${CLAUDE_SKILL_DIR}/scripts/check.py" film.mp4 --sheet done.jpg
```

Look at the sheet as a stranger with a thumb on the screen, and fix the cameras before you render. Is a face or a hand cut off? Is a face too dark? Can you tell the story without the words?
`--voice me.wav` takes any recording of the whole story and finds the words in it. `--no-voice` guesses the times for a first look. `--minutes 3` stops after about three minutes and goes on at the next call.

| Time for a film of 45 seconds | |
|---|---|
| Laptop with a graphics card (RTX 4060), 1080x1920 | about 4 minutes |
| The sheet on the same laptop | under a minute |
| No graphics card | hours: make sheets only, or use another computer |

## 4. Hand over

The path, the spoken words, and the weakest second. Don't post anything.

## What makes it work

- One rule that makes you ask "what would I do?" People answer that in the comments.
- One colour for each person, and one for the magic. Nothing else gets that colour.
- Your own people, names and world. Don't copy a game's characters, its logo, or somebody's film.
- A new thing to do is one line in `assets/moves.js`. A new place goes into `assets/places.js` and into `PLACES` in `scripts/film.py`.
