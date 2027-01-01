---
name: head-to-head
description: Make a 30-40 second product video out of real numbers, in three colours. The old way is a 3D object that a drop of your colour smashes, then your product races it - blocks drawn to scale, a race in slow or fast motion, liquid in tanks - and every result lands as a torn sticker while the beat stops. Every number needs a source, and the tool works out the ratios. Music made on your computer, no credits. 16:9, vertical and square. Use for "/head-to-head https://myproduct.com", a launch video for something faster, smaller, cheaper or better, or to turn a benchmark into a video.
---

# /head-to-head: your product against the old way, in real numbers

Input: a product (URL or repo) and what it is better at. Output: `film.mp4` (1920x1080, 60 fps, with sound), and the same film in 9:16 and
1:1. There is no voice: big type and hits tell it, so it also works muted.

This style lives on **two or three true comparisons**. Without numbers it is only loud: use the skill `one-take` (shows the product being
used) or `launch-film` (tells why it exists) instead, and say so.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --check
```

`"ready": true` means go. Set `UV` again in every new shell. Without `uv`: `python3 -m pip install playwright numpy scipy`. It also needs ffmpeg and Google Chrome (or
`python3 -m playwright install chromium`). `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a new folder of your own, not in the skill.

**Read `DESIGN.md` in this folder first:** how product videos that work look, in numbers, and eight questions for the last look at the sheet.

## 1. Get the numbers first (nothing else before this)

Collect them in a list: value, unit, what it is, **where it comes from**. Show the list to the user before you make pictures. If nobody
can answer, go on with the numbers you can prove, and hand the list over with the film.

- **Look for them:** the product's own benchmarks, logs, README, file sizes, price page. Ask the user for what only they can know.
- **Or measure them yourself:** both sides on the same computer, the same input, five runs, the middle one. One run first
  that does not count, a pause between runs (a warm computer gets slower), and keep the commands and every result in a file.
- **A person can be the other side:** the time it takes to watch, read or type something is a fair number when you can add it up.
- **The other side must be treated fairly:** its normal settings, its current version, the same job. If yours is worse somewhere that matters, do
  not hide it behind a neighbouring number.
- Never round up. The tool rounds every ratio down.

| The number is about | Scene | Good when |
|---|---|---|
| size, count, how much is left over | `scale` | the difference is 20 times or more |
| time | `race` | 4 to 100 times faster |
| memory, price, likes, anything with 2 to 4 values | `tanks` | 2 times or more |
| one job done while you watch | `grid` | the job ends in pictures or a clip |

## 2. Choose what gets smashed, and the line after it

The first 1.5 seconds are one object, a falling drop in the product's colour, and the hit. It must be clear at once that the object is **the old
way**. Then a line of two words, and one word for each thing that is now over:

| Object | How | For |
|---|---|---|
| a phone with real clips scrolling on it | `{"phone": ["clips/a.mp4", "clips/b.mp4"]}` | feeds, apps |
| a real 3D object | `scripts/objects.py find clock laptop`, then `get`: `{"model": "models/alarm_clock_01/alarm_clock_01.gltf", "turn": 20}` | waiting, old tools |
| a logo or sign cut out of board | `{"logo": "sign.svg"}`: an SVG with filled shapes | your own old version, a symbol |

- The words are habits or things people are tired of: "No more" scrolling, guessing, editing. 5 to 10 letters, one to three words, **and each of
  them is answered by a number later in the film, in the same order.**
- A company's name or logo only if the user asks for it, and only where the numbers are about exactly that product. Do not say more about it
  than the number says.
- A word like "plugins" or "servers" is a claim too. If yours does not replace all of them, say so in `how`, or take another word.
- Write your own line. Do not take one from another film.

## 3. Real pictures

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" https://myproduct.com --out screens/home --size 1440x2600
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" screens/home --find "Pricing"      # where a text is, in page pixels
```

Look at the picture and note the parts you need. Screens are printed in the colours of the film by themselves and stay readable; clips are
printed in dots. Never draw a stand-in for the product. A cookie notice: `--click "Reject"`. Behind a login: ask for screenshots with example
data. A product without a screen: show what goes in and what comes out.

**A command line tool:** record the real thing. This runs the command and keeps a sharp picture and a clip with the true timing:

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/terminal.py" "ruff check" --cd ~/code/django --out screens/check     # .png + .json + .mp4
```

Then `{"shot": "screens/check", "look": [0, 0, 560, 350]}` or, best in a race, `{"clip": "screens/check.mp4", "sharp": true}`. The letters stay large with
few columns (`--size 48x12`). Run the command once before, so that no download is in the recording, and look at the output for names and folders that nobody should see.

A clip only for the output of the product (`grid`, `words`) may keep its own colours with `"colour": true`. Save that for the end: after 20 seconds
of three colours it is the strongest picture in the film.

## 4. Write film.json

Copy `examples/socials/film.json`, a complete film of 38 seconds. Scenes run one after another and the times come by themselves, on the beat.
The usual order: `smash`, `gone`, two or three comparisons, `work` or `grid`, `words`, `end`.

```json
{"product": {"name": "tiny kit", "color": "#2f6bff"},
 "scenes": [
  {"do": "smash", "object": {"model": "models/alarm_clock_01/alarm_clock_01.gltf"}},
  {"do": "gone", "start": "No more", "words": ["waiting"]},
  {"do": "race", "title": "open one file, warm", "than": "faster to open",
   "fast": {"value": 41, "unit": "ms", "label": "tiny kit", "source": "bench.sh, 5 runs, 25 Dec 2026", "show": {"shot": "screens/home", "look": [240, 638, 672, 434]}},
   "slow": {"value": 930, "unit": "ms", "label": "the old way", "source": "bench.sh, 5 runs, 25 Dec 2026", "show": {"clip": "clips/old.mp4"}}},
  {"do": "tanks", "title": "memory, one window", "stamp": "× less", "than": "memory than the old way",
   "bars": [{"value": 48.2, "unit": "MB", "label": "tiny kit", "ours": true, "source": "ps, same run"}, {"value": 512.7, "unit": "MB", "label": "the old way", "source": "ps, same run"}]},
  {"do": "end", "lines": ["Opens before you let go of the key."], "link": "tinykit.dev", "how": ["Median of 5 runs on 25 December 2026, laptop with 16 GB."]}]}
```

| Scene | What happens | Fields |
|---|---|---|
| `smash` | The drop hits the object, it breaks, the colour floods the frame | `object`; `at` [x, y, z] moves the hit (the object is about 2 high, 0 is its middle, z comes to the front; the clock: [0.1, -0.15, 0.5]) |
| `gone` | The line, then one word after the other on the beat; the first is cut in two | `start` ("No more"), `words` |
| `scale` | One block is one unit. The few close up, then the camera goes back and shows how many there are | `few`, `many`, `stamp`; `note`, `than`; `block`: how much one block stands for, a number in the same unit. Take one that goes into `few` without a rest, or the picture shows another ratio than the sticker |
| `race` | While the slow one does it once, the fast one does it again and again. Then the ratio fills the frame | `title`, `than`, `fast`, `slow`, each with `show`; `fine`: the small line (it is written for you). One clip runs exactly once, from start to end, while its side works; the fast side shows its last moment |
| `tanks` | 2 to 4 values as liquid, to scale. The tallest should be 2 times the next or more | `title`, `bars` (one with `"ours": true`), `stamp`; `than`, `against`: the label to compare with (default: the one furthest from yours) |
| `work` | Left: the person does nearly nothing. Right: 3 to 6 real steps of the product, in order | `left` {`title`, `type`: lines}, `right` {`title`, `steps`: [{`text`, `small`, `show`}]}, `stamp` |
| `grid` | One line is typed, and the real result appears moment by moment while the time runs | `type`, `clip`, `lanes`: 1 to 3 times, yours first; `stamp`, `than`, `colour` |
| `words` | One word per beat, then the total. With a `clip`, the letters are windows into it. `title` stands small above all of them | `words`: texts or {`text`, `clip`, `from`}, `total`, `title` |
| `end` | A drop falls and becomes the dot after the name, or your `mark` before it | `lines` (a word in [brackets] gets a box), `link`, `how`: how it was measured, 1 or 2 lines; `mark`: an SVG with one plain shape |

- **A number** is `{"value": 41, "unit": "ms", "label": "...", "source": "..."}`. Units: `s` (100 and more becomes 8 min 48 s), `ms` (1000 and more becomes 4.11 s), `KB`, `MB`, `$`, `%` or
  nothing. `"says": "2 ideas"` shows words in place of the value. Without a source the film is not made.
- **`stamp`**: begin with `×` and the tool puts the ratio before it: `"× smaller"` becomes `118× SMALLER`. Or two to four plain words: "2 worth filming".
- **`than`** is the small line under the result and ends the sentence: 62× "faster than flake8", 96× LESS WORK "for your processor".
- **`show`** is `{"shot": "screens/home", "look": ...}`, `{"clip": "clips/a.mp4"}`, or a list of up to 4 to stand side by side. `look` is a text on the page,
  `{"around": "text", "pad": 20}`, or `[x, y, width, height]` in page pixels. What does not fit is cut off on the right and at the bottom. How large they are:

  | | wide | square | tall |
  |---|---|---|---|
  | `race` | 614 x 358 | 417 x 327 | 544 x 242 |
  | `work`, 4 steps | 346 x 216 | 168 x 84 | 248 x 124 |

  In `work` that is small: a part with 3 to 5 large words, not a whole page. Clips are used up to second 8.
- **Colour:** one strong colour of the product (`color`); the ground is black and white, or set `dark` and `light`, for example a very dark violet; the greys
  follow. The tool says when the colour is too dark for the ground. A light one such as lime works well.
- `"tall": {...}`, `"wide": {...}`, `"square": {...}` in a scene replace those fields in that shape. In tall the lowest fifth
  stays empty on purpose: the buttons and the text of the app lie there. `"music": "song.mp3"` at the top uses your own music.

## 5. Look, then render

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --plan                       # every number with its source, the ratios, what is wrong
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --sheet sheet.jpg            # four moments of every scene; add --size tall or square
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --sheet s.jpg --from 0 --to 1.6   # 24 moments of one part
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --still 7.4 --out f.png      # one frame at full size
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --out film.mp4               # under a minute with a graphics card
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --out tall.mp4 --size tall
```

**Read the list of `--plan` line by line against the sources**, also the part "Also said in words": the tool cannot check those. Then look at the
sheet of every shape you render and fix:

- the object is not recognised in one second: turn it (`turn`), or take another one
- a result that a stranger would not understand without the scene before it: change `than`
- a label that is long and therefore small: up to 25 letters
- a screen in a race where nothing can be recognised at that size: a smaller `look`
- three comparisons that say the same thing: keep the strongest two

The tool checks the finished file: every frame there, loudness -14. Tell the user that you cannot hear it; they should listen once. When you hand it
over, give the list of numbers with their sources too: people will ask in the comments.

## Rules

- **Nothing invented and nothing guessed.** No number without a source, no example number that stays in, no fake screens or customers.
- **Do not copy a film.** If the user sends one they like, take the idea, never its words, pictures or music.
- **No flicker.** The tool keeps flashes below three a second, for people who react to them. Keep that when you change the code.
- No names of other people's tools or models as credits in the film.

## Licences

Code: Apache 2.0 (this repo's `LICENSE`). three.js: MIT (`assets/three/LICENSE`). Fonts: Anton and JetBrains Mono, SIL OFL 1.1 (`fonts/`).
3D objects from `scripts/objects.py`: CC0 (Poly Haven). The music and effects are computed by `scripts/sound.py`, so nobody else has rights in them. The
clips in the example were made with other skills of this repo.
