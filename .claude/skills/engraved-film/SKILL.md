---
name: engraved-film
description: Make a 30-second launch film that looks like an old copper engraving come alive. Old film and photos flip into line engravings in the product's two colours, 3D things (camera, key, vault, globe) are cut in thin lines, real screens turn above an engraved landscape, a question is typed and pressed, and the web address is circled in pencil. Fast cuts on a house beat, music and sounds made on your computer. 16:9, vertical and square. Use for "/engraved-film", a launch video with vintage engravings or old paintings, a bold product video for X, or a film from only a description.
---

# /engraved-film: your product, cut in copper

Input: what the product does, and if there are any its page, logo, screens or clips. Output: `film.mp4` (1920x1080, 60 fps, with sound, about 30 seconds) and the
same film vertical and square. There is no voice, so it works muted.

This is the loud one: about 25 pictures in 30 seconds. For something calm with a character, use `buddy-film`. For a story with a voice, `launch-film`. For numbers
against another product, `head-to-head`. For one quiet walk through real screens, `one-take`.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --check
```

`"ready": true` means go. Without `uv`: `python3 -m pip install playwright numpy scipy`. It also needs ffmpeg and Google Chrome (or
`python3 -m playwright install chromium`). `"fast": false` means there is no graphics card: it still works, but a film takes far longer. `${CLAUDE_SKILL_DIR}` is
this skill's folder. Work in a new folder of your own, not in the skill.

**Then read `DESIGN.md` in this folder.** It is short, and the tool checks half of it.

## 1. The question

The whole film is one question and its answer. Find the question first: the one a customer asks out loud before they need this product. It opens the film, a
shorter one is typed in the middle, and the address answers it.

| Product | Opens with | Typed in the middle |
|---|---|---|
| finds and scripts reels | What will you film today? | Which one is yours? |
| keeps track of keys | Who has the spare key? | Who has the shed key? |
| finds grants | Who will pay for it? | Which ones fit us? |

The last word of the opening gets picked with the pointer, so it should be the word that matters.

Ask only for what you can't find, in one message: name, colour, address, what it does, and real things to show. Show the user the words of all the screens as a list
before you make anything. Changing them is free now.

**Only what is true.** No numbers, customers or features that nobody told you about. The tool refuses a number that has no source in `"facts"`.

## 2. Choose the scenes

8 to 12 scenes. `flip` is always first and `end` always last.

| Scene | What happens | Good for | Fields |
|---|---|---|---|
| `flip` | The question grows word by word over fast pictures. Each is a photo, then an engraving, and the interesting spot is always in the same place | always first | `say` (3 to 6 words), `pics` (4 to 6) |
| `world` | An engraved landscape with a sun; your screens and cards turn above it | what it is | `say`, `show` (5 to 7 cards) |
| `ring` | Badges fall into a ring, turn, and are pulled into the logo | who or what it works with | `say` (2 to 4 words), `around` (6 to 9 icons or logos) |
| `burst` | A picture every quarter of a second, no words | energy, after a calm scene | `pics` (6 to 8, half of them 3D things) |
| `fan` | A hand of cards goes past | what it found or made | `say`, `cards` (4 to 6), `tags` (2) |
| `ask` | A short question is typed between rows, and sent | the turn | `say`, `rows` (up to 4 pairs), `tags` |
| `tunnel` | Turning squares swallow the frame until you press the logo | "it works on it". Needs an answer after it | nothing |
| `type` | A real command or request is typed on paper waves, and sent | the thing somebody really writes | `say` |
| `count` | A number runs up next to a pile of cards | how much there is | `value`, `say`, `chips` (2 or 3), `cards` (2 to 4) |
| `open` | A real page fills the frame, and its button gets pressed | a product with a page | `show` (a `shot`), `press` (the text on the button) |
| `name` | The logo and the name between two running film strips | before the end | `say`, `strip` (5 to 8) |
| `end` | The landscape again, the address, a pencil ring | always last | `url`, `say` |

Orders that work:

- **It finds something** (search, marketplaces, tools): flip, world, ring, burst, fan, ask, tunnel, type, count, open, name, end
- **Short, or without pictures:** flip, world, ring, burst, ask, tunnel, count, name, end
- **It makes something:** flip, burst, world, type, tunnel, count, fan, open, name, end

## 3. Pictures

- **Old film moves, so it is better than an old photo.** The ten `old-*.mp4` in `examples/socials/clips/` are public domain and yours to use: a cameraman on a roof, laughing
  children, a television, a newsroom, a mail bag, typing hands. Their sources are in `SOURCES.json` there.
- **Other topics:** `scripts/find.py` looks for paintings, photos and films that anyone may use and notes the source of each one. Ask the user before you download.

  ```bash
  $UV "${CLAUDE_SKILL_DIR}/scripts/find.py" pictures "Category:Paintings of markets" --into pics
  $UV "${CLAUDE_SKILL_DIR}/scripts/find.py" films "harvest"                                   # then: peek <film>
  $UV "${CLAUDE_SKILL_DIR}/scripts/find.py" cut <film> --at 212 --seconds 4 --into clips
  ```
- **One big thing per picture:** a face, a hand, a hat. Set `"at": [x, y]` to it, from 0 to 1 across and down; that spot lands inside the selection box. A crowd or a
  street turns into noise when it is engraved.
- **3D things** need no picture: `{"thing": "key"}`. There are camera, tv, clapper, bulb, globe, gears, temple, key, megaphone, clock, vault, letters. Take what belongs to the
  product; a globe for "global" says nothing. They work in `flip`, `burst` and `strip`, and carry the logo where there is room for one.
- **No recognisable living person** in an advertisement without their yes, also when the picture itself is free.
- **Real screens** come from the page itself:

  ```bash
  $UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" https://myproduct.com --out screens/home --size 1440x2600
  $UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" https://myproduct.com --out screens/phone --size 430x2600 --scale 3
  $UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" screens/home --find "Pricing"      # where a text is, in page pixels
  ```

  A cookie notice: `--click "Reject"`. An app behind a login: ask the user for screenshots with example data; `shoot.py picture.png --out screens/app` accepts them.

## 4. Write film.json

Copy one of the two examples: `examples/described/film.json` was written from one sentence, without a single picture;
`examples/socials/film.json` uses real screens, clips and old film.

```json
{"product": {"name": "Keyring", "color": "#e8a317", "second": "#1d5f8a", "mark": "logo.svg"},
 "facts": [{"claim": "used in 900 houses", "source": "their status page, 29 December"}],
 "scenes": [
  {"do": "flip", "say": "Who has the spare key?", "pics": [{"clip": "old-type.mp4", "from": 1, "at": [0.72, 0.18]}, {"thing": "key"}, {"pic": "door.jpg"}]},
  {"do": "world", "say": "Every key, in one place", "show": [{"shot": "screens/home", "look": [100, 0, 1240, 700]}, {"title": "Bike shed", "sub": "with Mia", "icon": "person"}]},
  {"do": "open", "show": {"shot": "screens/home", "look": [100, 0, 1240, 700]}, "press": "Get started"},
  {"do": "end", "url": "keyring.example", "say": "Free for one house"}]}
```

- **Colours:** `color` is the product's. `second` stands behind white words and black lines: a deep colour from the other side of the colour wheel. Leave it out and the tool
  picks one. `ink` (almost black) and `paper` (cream) can be changed too. Two colours and no third one: that is the look.
- **The mark** is one flat shape, SVG or PNG with a see-through background. It gets coloured, engraved, stamped on the badges and pressed. A logo inside a coloured tile: take
  the shape without its tile. No logo: the first letter is used.
- **A picture** is `{"clip": "a.mp4", "from": 2}`, `{"pic": "photo.jpg"}` or `{"shot": "screens/home", "look": ...}`. `look` is the part of the screen: a text on the page, several texts,
  `{"around": "text", "pad": 20}` or `[x, y, width, height]` in page pixels. `zoom` goes closer.
- **A card** is a picture, or `{"title", "sub", "text", "value", "note", "icon"}`, or both. Write what a customer sees in the product, not "Feature 1".
- **An icon** is one of: check, x, mail, chat, heart, play, star, bell, calendar, chart, doc, folder, search, lock, bolt, globe, person, camera, music, cart, code,
  pen, clock, back, question, phone, plus, film. Or a file of yours, such as the logo of a tool it really works with: `"icons/slack.svg"`.
- **`beats`** makes a scene longer (half a second each); the tool knows good lengths. **`"tall": {...}`** in a scene replaces fields in the vertical film, `"square"` and `"wide"` too.
  `open` usually needs it, with the phone screen.
- **`via`** changes how a scene comes in: `blocks`, `iris`, `dots`, `tile`, `grow` or `cut`. The normal one fits nearly always.
- **Your own music:** `"music": "song.mp3"` next to `scenes`; 120 beats a minute fits the cuts. **Your own font:** `"font": "Inter.ttf"` in `product`.

## 5. Look, then render

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --plan                       # the scenes, their times, and what breaks DESIGN.md
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --sheet sheet.jpg            # four moments of every scene, and what cannot be read
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --still 0 0.4 8.7 --out f.png # these moments at full size
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --out film.mp4               # about a minute with a graphics card
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --out tall.mp4 --size tall   # and --size square
```

`WRONG` stops the film. `look at` is a rule of DESIGN.md that this film breaks: fix it, or know why not. Then look at the sheet of every shape yourself, answer the eight
questions at the end of DESIGN.md, and check three things that belong to this look:

1. **Second 0** is the still picture people see on X. Is it a strong engraving with the first word on it? If not, put another picture first.
2. **Every flip:** is the thing you meant inside the selection box, and can you tell what it is once it is engraved?
3. **Read only the big words in order.** If they don't make one thought, the pictures are only noise.

The tool checks the finished file: every frame there, nothing frozen, loudness -14, and that no large part of the frame flashes more than three times a second, which can cause seizures.
Don't switch that last one off; use fewer pictures or more beats. Tell the user that you cannot hear the film; they should listen once.

Give the user the three films, the list of what the screens say, and what you assumed.

## Licences

Code: Apache 2.0 (this repo's `LICENSE`). Fonts: Manrope and JetBrains Mono, SIL OFL 1.1 (`fonts/OFL-*.txt`). three.js: MIT (`assets/three/LICENSE`). The engraving, the landscape, the 3D things and the
icons are drawn by `assets/`, music and effects are computed by `scripts/sound.py`, so nobody else has rights in them. The old films in the example are public domain (`SOURCES.json`); the
new clips there were made with other skills of this repo.
