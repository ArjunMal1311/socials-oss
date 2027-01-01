---
name: one-take
description: Make a 20-second product video in one unbroken shot without a single cut. The dot after the product's name becomes a button, the pointer presses it, and every press opens the next real screen or clip out of the place that was pressed, until everything folds back into the dot and the video loops. Real screenshots, clicks on the beat, music made on your computer, no credits. Square, 16:9 and vertical. Use for "/one-take https://myproduct.com", a launch video for X, a product demo that loops, or a short video for the top of a website.
---

# /one-take: one shot, a few presses, back to the start

Input: a product URL (or screenshots) and one line about what it does. Output: `take.mp4` (1080x1080, 60 fps, with sound), and the same
film in 16:9 and 9:16. There is no voice: the words on the buttons and above the screens tell it, so it also works muted.

If the product needs a story to be understood (why it exists, what was bad before), use the skill `launch-film` instead. This one is
for a product that explains itself once you see it being used.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy python"
$UV "${CLAUDE_SKILL_DIR}/scripts/take.py" --check
```

`"ready": true` means go. Without `uv`: `python3 -m pip install playwright numpy scipy`. It also needs ffmpeg and Google Chrome (or
`python3 -m playwright install chromium`). `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a new folder of your own, not in the skill.

**Read `DESIGN.md` in this folder first:** how product videos that work look, in numbers, and eight questions for the last look at the sheet.

## 1. Write the walk (no pictures yet)

Open the product's page and write down **one thing a person does with it, from the first press to the result.** Not a tour of all
features: one walk. Then put it into this shape and show it to the user as a list before you make anything:

| Part | What it is | Good | Bad |
|---|---|---|---|
| The button | What the customer is thinking, up to 4 words | What do I film? | Get started |
| Screen 1 | The first useful thing the product shows | the list it found | the home page |
| Press | The thing on that screen a person would really press | the first row | a menu |
| Screen 2, 3 | What that press leads to. Each answers the one before | why it worked | the settings |
| The result | What the person has at the end, moving if it can move | the finished video | a list of features |
| Last press | The real button on the product's own page | Get it on GitHub | a drawn one |

- 3 to 5 presses, 18 to 28 seconds.
- A line of 1 to 5 words above a screen (`text`) only where the screen does not say it by itself. Read together, the button and the
  lines must make sense without the pictures: "What do I film? What already works. And why. Your edit, in any look."
- A press may skip steps of the real product, but it may not show something the product does not do.

## 2. Photograph the product

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" https://myproduct.com --out screens/home --size 1440x2600
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" https://myproduct.com --out screens/phone --size 430x2600 --scale 3   # for the vertical film
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" screens/home --find "Pricing"      # where a text is, in page pixels
```

Then **look at the picture** and choose the parts. Always the real screens, never a drawing of them. Behind a login, ask the user for
screenshots of an account with example data, or for a screen recording, which can be used as a clip. No real person's data in the picture.

- **A cookie notice** in the picture: `--click "Reject"` (the words on the button). The tool says when it sees one.
- **An app cut off at the side:** a wider `--size`. Still loading: `--wait 8`. Something that must not be in the picture: `--hide ".chat-bubble"`.
- **An app behind a public demo:** take all screens in one visit, because demo data often changes with every visit:
  `shoot.py https://demo.myproduct.com --click "Try the demo" --out screens/list --next "screens/item=First row" --next "screens/report=Reports"`.
- **A desktop app:** ask the user for screenshots, or use the ones on its page. `shoot.py picture.png --out screens/app` accepts a picture;
  point at it with numbers then.

Clips are optional: what the product makes, or a recording of it at work, 3 to 8 seconds each, all in the same shape. With 4 or more you can
use the wall.

## 3. Write take.json

Copy `examples/socials/take.json`, a complete film. The steps run one after another; the times come by themselves, with every press on the
beat of the music.

```json
{"product": {"name": "socials", "color": "#d9532c", "ink": "#17130f", "paper": "#f5f1ec"},
 "steps": [
  {"do": "name", "button": "What do I film?"},
  {"do": "open", "shot": "screens/home", "look": [240, 638, 672, 434], "text": "What already works"},
  {"do": "click", "on": "Make the agent write a plan"},
  {"do": "open", "shot": "screens/home", "look": [918, 655, 272, 322], "text": "And why"},
  {"do": "click", "on": "Get it on GitHub", "to": [360, 120, 720, 420], "beats": 4},
  {"do": "close"}]}
```

This is the shortest that works, 12 seconds; a real film has 3 to 5 presses.

| Step | What happens | Fields |
|---|---|---|
| `name` | The name; its dot jumps out and becomes the button. Always first | `button` |
| `open` | A screen or a clip grows out of the place that was just pressed | `shot` and `look`, or `clip`; `text` |
| `click` | The pointer goes there and presses. Give it 4 or 5 `beats` when it travels with `to` | `on`; `to`: a part of the page to travel to first; `push` 1.12: how much closer the camera comes |
| `wall` | The clip that is open becomes one of many, and the pointer picks one. The next step is `open` without a clip | `clips` (4 to 12), `pick`, `text` |
| `page` | The clip that is open flies to its real place on the product's page | `shot`, `at` (the box of the clip on the page), `look` |
| `close` | The pressed button folds into the dot and the name comes back. Always last, after a `click` | |

- **`look`, `on`, `at`, `to`** are a text on the page, several texts, `{"around": "text", "pad": 20}`, or `[x, y, width, height]` in page pixels.
  A text finds the smallest thing that holds it, so a row or a card usually needs numbers or `pad`.
- **`look` decides whether it can be read on a phone:** at most 700 page pixels wide in the square and vertical film. Cut to the
  part that matters. It must not cut through a line of text.
- **`beats`** makes a step longer or shorter (half a second each). `close` gets up to three more by itself, so that the music ends on a whole bar.
- **`to` after a card** opens the card up to the whole stage on the way there.
- **`"tall": {...}`, `"wide": {...}`, `"square": {...}`** in a step replace those fields in that shape. For the
  vertical film use the page as a phone shows it: `"tall": {"shot": "screens/phone", "look": [...]}`. Full stage there is 430x764 page pixels.
- **Colours** come from the product: `ink` for the name and the dot, `paper` for the room (light works best), `color` for the ring of a press.
- `"line"` in `product` puts a short line under the name, such as the address. `"music": "song.mp3"` uses your own music.

## 4. Look, then render

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/take.py" take.json --plan                       # the steps, their times, and what is wrong
$UV "${CLAUDE_SKILL_DIR}/scripts/take.py" take.json --sheet sheet.jpg            # four moments of every step; add --size tall or wide
$UV "${CLAUDE_SKILL_DIR}/scripts/take.py" take.json --still 7.4 --out f.png      # one frame at full size
$UV "${CLAUDE_SKILL_DIR}/scripts/take.py" take.json --out take.mp4               # half a minute with a graphics card
$UV "${CLAUDE_SKILL_DIR}/scripts/take.py" take.json --out tall.mp4 --size tall
```

Look at the sheet of every shape you render, then at full-size frames of each screen, and fix before rendering:

- text too small, or a line of text cut by the edge of a card
- the pointer sits on the words you want read: press a free spot of the row by giving `on` as numbers. After a press it stays where it is, so
  the same spot should be free on the next screen too; if it is not, move that screen a little with `look`
- two tables of small numbers in a row: cut each to the three or four rows that matter
- two screens in a row that look the same: a viewer does not notice the press
- a card much smaller than the stage: choose a `look` closer to the shape of the film

The tool checks the finished file itself: every frame there, loudness -14, and the last frame equal to the first, so it loops. Tell the
user that you cannot hear it; they should listen once.

## Rules

- **No cuts.** If something cannot grow out of what was pressed, it does not belong in this film.
- **Do not copy a film.** If the user sends one they like, take the idea, never its words, screens, music or pictures.
- **Nothing invented:** no fake screens, numbers, customers or features.

## Licences

Code: Apache 2.0 (this repo's `LICENSE`). Font: Manrope, SIL OFL 1.1 (`fonts/OFL-Manrope.txt`). The music and effects are computed by
`scripts/sound.py`, so nobody else has rights in them. The clips in the example were made with other skills of this repo.
