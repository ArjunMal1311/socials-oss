---
name: buddy-film
description: Make a 35-second launch film from nothing but a description of the product. A small character with two eyes (a ball, a ghost, your logo) drops between the words, sits on your windows, becomes the search button and the face in the chat, smashes a pile of work, and ends as the logo. Big words in the product's colours, real screens if you have them, music and sounds made on your computer. 16:9, vertical and square. Use for "/buddy-film We make ...", a launch video from a description, an animated product video for X, or when there is no website or screen to show yet.
---

# /buddy-film: describe the product, get the film

Input: one or two sentences about the product. A URL, a logo or screens make it better, but none is needed. Output: `film.mp4` (1920x1080, 60 fps, with
sound, 30 to 40 seconds) and the same film vertical and square. There is no voice, so it works muted.

If it should be loud and fast, use `engraved-film`. If you have hard numbers against another product, use `head-to-head`. If it needs a story with a voice, use `launch-film`. If one walk through real screens
says it all, use `one-take`.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --check
```

`"ready": true` means go. Without `uv`: `python3 -m pip install playwright numpy scipy`. It also needs ffmpeg and Google Chrome (or
`python3 -m playwright install chromium`). `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a new folder of your own, not in the skill.

**Then read `DESIGN.md` in this folder.** It is short, and the tool checks half of it.

## 1. From the description to a brief

Fill this in from what the user said, and from the product's page if there is one. Ask only for what you cannot find, in one message. Without an answer,
take what is in brackets.

| | Question | If nobody says |
|---|---|---|
| Name | as it is written | must be known |
| Sentence | after the film, somebody tells a friend: "it ___" | write it from the description |
| Who | who uses it, in two words | from the description |
| Before, after | what they stop doing, what they do instead | from the description |
| Three things | what it does, each with a verb | from the description |
| Colour | the product's colour as `#rrggbb` | from the page; else one that fits and is not purple |
| Real things | a URL, screens, something it made | none; say in your answer that a real screen would make it stronger |
| Where to get it | address, or "coming in March" | leave it out |

Show the user the film as a list of what the screens say, one line each, before you make anything. That is the script; changing it is free now.

**Only what is true.** No numbers, customers or features that nobody told you about. The tool refuses a number that has no source in `"facts"`. Something the
product does not do yet is not in the film. The night scene is only for products that really work on while the laptop is closed.

## 2. Choose the scenes

9 to 12 scenes. `meet` is always first and `end` always last. Between them, take the ones that show what this product does:

| Scene | What happens | Good for | Fields |
|---|---|---|---|
| `meet` | A word or two, the buddy drops between them and the name, things fly out | always first | `say` ("Introducing"), `cards` (4 to 8) |
| `swap` | What you do less of, then what you do instead, in a selection box | before and after | `old`, `new` |
| `split` | A sentence on the left, the proof on the right | the main thing it does | `say`, and one of: `show` (a real screen, `mark` lifts out a part) · `icons` with `title`, `sub` (tools it works with) · `notes` (two, `title` and `text`) |
| `chips` | The buddy in the middle, around it what people ask and what is done | many small jobs | `chips` (`"✓ Sent"` is a done one), `icons` |
| `dot` | An empty white frame; the buddy is the bullet of one sentence | a breath, half a sentence | `say` |
| `phone` | The colour fills the frame; a phone with a chat or a real screen | talking to it, an app | `say`, `chat` (`{"me": ...}`, `{"it": ...}`) with `status`, or `show` |
| `desk` | One to three windows with named pointers at work | real screens, what it made | `windows` (`shot` or `clip`, `title`, `by`, `click`), `say` before it |
| `type` | One word fills the frame, the sentence goes on, becomes a search, and the answers jump out | ask and get | `say` (3 to 6 words), `out` (icons, clips or screens, 4 to 6) |
| `link` | What you do once, a wire, what you have from then on | set up once, connect | `from`, `to` |
| `pile` | A huge word disappears under work, the buddy hits it, one word is left on the full colour | the work that goes away. The turn | `word`, `cards` (4 to 7), `then` |
| `relay` | Steps report one after the other, then it asks, and you press | the user stays in charge | `say`, `steps` (2 to 4, `who` and `text`), `ask`, `button`, `end` |
| `night` | You close the laptop, the light goes out, and it works until morning | works on its own. The turn | `say` (two lines), `clock` (`["21:40", "7:15"]`), `label`, `done` (2 or 3), `icons`, `show` (what is on the laptop) |
| `call` | One sentence with a ring of small marks around it | trust, privacy, who decides | `say`, `marks` |
| `end` | The buddy and the name become the logo, one line, a button | always last | `say`, `url` |

Orders that work:

- **It does work for you** (agents, automation): meet, split, swap, dot, chips, type, phone, night, relay, call, end
- **You use it** (apps, tools): meet, swap, split with a screen, chips, dot, phone, desk, type, pile, relay, end
- **It connects things** (platforms, developer tools): meet, swap, split with icons, link, type, desk, dot, phone, pile, call, end

Take one turn, `pile` or `night`; both only if they say different things. Put a `dot` or `phone` between scenes on the light ground. `"bg": "white"` or `"color"` changes
the ground of any other scene.

## 3. Write film.json

Copy one of the two examples: `examples/described/film.json` was written from one sentence, without a single picture;
`examples/socials/film.json` uses real screens and clips.

```json
{"product": {"name": "Mailmoth", "color": "#0f7b55", "ink": "#101613"},
 "buddy": {"shape": "ghost"},
 "facts": [{"claim": "answers in 40 seconds", "source": "their status page, 12 Dec"}],
 "scenes": [
  {"do": "meet", "say": "Say hi to", "cards": [{"title": "Where is my order?"}, {"icon": "mail", "look": "color"}, {"title": "Reply ready", "button": "Send"}]},
  {"do": "swap", "old": "Less copy, paste.", "new": "More shop."},
  {"do": "phone", "say": "It asks when\nit's not sure", "chat": [{"it": "Mia wants a new bulb. Send one for free?"}, {"me": "Yes, today"}]},
  {"do": "end", "say": "Support mail for small shops."}]}
```

- **The buddy** is `ball`, `tile`, `play`, `drop`, `ghost` or `flower`: take the one closest to the logo, or to what the product does. It has the product's colour,
  or give it another `color`. Or `{"logo": "logo.svg"}`, a square picture; `"eyes": [0, 0]` puts eyes on it, from -1 to 1 across and down.
  Do not make a black ball with white eyes for an AI product: that film exists.
- **A card** is a text, or `{"title"}`, `{"title", "rows", "done"}`, `{"title", "value"}`, `{"title", "button"}`, `{"icon"}`, or a picture. `"look": "dark"` or `"color"`. Cards are what
  the customer handles all day: real subjects of mails, names of files, steps. Not "Feature 1".
- **An icon** is one of: check, x, mail, chat, heart, play, star, bell, calendar, chart, doc, folder, search, lock, bolt, globe, person, camera, music, cart, code,
  pen, clock, back, question, phone, plus, film. Or a file of yours, such as the logo of a tool it really works with: `"icons/slack.svg"`.
- **A picture** is `{"shot": "screens/home", "look": ...}`, `{"clip": "a.mp4", "from": 2}` or `{"pic": "photo.jpg"}`. `look` is the part of the screen: a text on the page,
  several texts, `{"around": "text", "pad": 20}` or `[x, y, width, height]` in page pixels. The `mark` of a `split` is written the same way.
- **`\n`** breaks a line. **`beats`** makes a scene longer (half a second each); the tool knows good lengths. **`"tall": {...}`** in a scene replaces fields in the vertical film, `"square"` and `"wide"` too.
- **Your own music:** `"music": "song.mp3"` next to `scenes`; 120 beats a minute fits the cuts. **Your own font:** `"font": "Inter.ttf"` in `product`.

Real screens come from the page itself:

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" https://myproduct.com --out screens/home --size 1440x2600
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" https://myproduct.com --out screens/phone --size 430x2600 --scale 3
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" screens/home --find "Pricing"      # where a text is, in page pixels
```

A cookie notice: `--click "Reject"`. Still loading: `--wait 8`. An app behind a login: ask the user for screenshots with example data; `shoot.py picture.png --out screens/app` accepts them.

## 4. Look, then render

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --plan                       # the scenes, their times, and what breaks DESIGN.md
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --sheet sheet.jpg            # four moments of every scene, and what cannot be read
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --still 7.4 9 --out f.png    # these moments at full size
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --out film.mp4               # about a minute with a graphics card
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --out tall.mp4 --size tall   # and --size square
```

`WRONG` stops the film. `look at` is a rule of DESIGN.md that this film breaks: fix it, or know why not. Then look at the sheet of every shape yourself and answer the eight
questions at the end of DESIGN.md. The usual fixes are fewer words, a shorter card, or another scene.

The tool checks the finished file: every frame there, nothing frozen, loudness -14. Tell the user that you cannot hear it; they should listen once.

Give the user the three films, the list of what the screens say, and what you assumed. If there was no real screen in it, say which one would help most.

## Licences

Code: Apache 2.0 (this repo's `LICENSE`). Font: Inter Tight, SIL OFL 1.1 (`fonts/OFL-InterTight.txt`). The icons are drawn in `assets/kit.js`, the music and effects are computed by
`scripts/sound.py`, so nobody else has rights in them. The clips in the example were made with other skills of this repo.
