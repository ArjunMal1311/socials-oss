---
name: launch-film
description: Make a one-minute launch film for a product, in the style of a cinema trailer with a story - what this part of life used to be, how one thing never got better, "until now", then the real product. Real old photos and films (public domain), a bent old monitor, a metal logo that builds itself, glowing cards, a 3D gallery, a voice, music and sound effects, all made on your computer without credits. 16:9 and vertical. Use for "/launch-film https://myproduct.com", a launch video, a product film, a trailer for an app, a site or a repo.
---

# /launch-film: a story first, then the product

Input: a product URL (or screenshots) and one line about what it does. Output: `film.mp4` (1920x1080, 60 fps, with sound) and
`film-tall.mp4` (1080x1920). The story carries this format. A film with good pictures and no story is a slideshow, so do step 1 properly
and show the user the words before you make pictures.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy --with kokoro-onnx --with soundfile python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --check
$UV "${CLAUDE_SKILL_DIR}/scripts/sound.py" --get-voice     # once, 340 MB, only if "kokoro voice" is false
```

`"ready": true` means go. Without `uv`: `python3 -m pip install playwright numpy scipy kokoro-onnx soundfile`. It also needs ffmpeg and
Google Chrome (or `python3 -m playwright install chromium`). `"fast": false` means no graphics card was found: everything works, but
render with `--fps 30` and expect it to take many times longer. `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a new folder of your
own, not in the skill.

**Read `DESIGN.md` in this folder first:** how product videos that work look, in numbers, and eight questions for the last look at the sheet.

## 1. Write the story (no pictures yet)

First read the product's page and write down, in one plain sentence each: who it is for, what they do today without it, what it does that
they could not do before. Then fill in this sentence three different ways and keep the one a customer would agree with before hearing
about the product:

> **___ kept getting easier (faster, cheaper, better). ___ didn't.**

The second blank is the product's job. Now write 80 to 130 spoken words along these beats:

| Beat | About when | What it does | Scene kinds |
|---|---|---|---|
| 1. A true line about the world | 0 to 5% | 8 words at most. Not the product, not "imagine" | `line` with `flash` |
| 2. It got better, and again | 5 to 15% | Two to four single words, oldest first, each with 3 or 4 fast pictures | `montage` |
| 3. One thing didn't | to 20% | The turn in the thought. It answers the first line | `pinboard` |
| 4. What that is like | to 45% | The viewer's own evening, in "you". Small, exact, a bit funny. Never "businesses struggle with" | `footage`, `screen` |
| 5. Until now | 40 to 55% | Silence, two words, the logo builds itself. The name is said here for the first time | `turn` |
| 6. It does the job | to 75% | Real screens. One verb per sentence: finds, writes, sends | `app`, `halo` |
| 7. What is left for you | one line | The one thing only a person does | `line` with `light`, `halo` |
| 8. Where it belongs | to 95% | The things from beat 2 in a room, and the product as the next one. The last sentence picks up the first | `gallery` |
| 9. Where to get it | 4 s | Four words and the address | `end` |

Read it out loud. Cut every sentence that would fit another product. Say only what the product's page shows; if a feature is planned, leave
it out. **Every number needs a source** in `"facts"`, or the tool refuses the film. A claim about how things used to be needs one just as much;
the tool cannot see those, so check them yourself. Show the words to the user before going on.

**A product that has been around for years** did not arrive just now. Let beat 5 say what is true, such as "There is a better way." (`say` in
the `turn` scene can be anything short), and show in beat 6 what most people do not know it does.

## 2. Find real pictures, films and objects

```bash
F="python3 ${CLAUDE_SKILL_DIR}/scripts/find.py"
$F pictures "Category:Movie cameras" --into found      # a Wikimedia Commons category: always answers
$F pictures "box camera 1900" --into found             # a search in three archives; Openverse allows 10 of these a day
$F pictures "Category:Images from Unsplash" --only "phone|headphones" --into found    # modern colour photos, chosen by their title
$F films "radio" "office" --count 25                   # old American films in the public domain; broad words find more
$F peek SpotNews1937                                   # downloads one film and draws 48 moments of it
$F peek SpotNews1937 --start 90 --end 125              # closer
$F cut SpotNews1937 --at 110.3 --seconds 2.3 --name roof --into clips
$F take found/box-camera-1900-3.jpg --into pics --name kodak
$F objects camera telephone ; $F object Camera_01 --into models        # CC0 3D models for the gallery
```

**Start the films first, in the background:** the archive can take 5 to 15 minutes for one of 100 MB. `films` prints the sizes; one or two films
with many different scenes are enough for all clips. When a category gives nothing, the tool prints the names of some that exist.

You need about 10 to 14 pictures, 3 to 6 film clips and 5 or 6 objects. If there is no 3D object for something from beat 2, take what belongs
to it: a radio, a speaker, a desk lamp. Each command makes a numbered sheet: **look at it, then at every
picture you take.** Moving film beats a photo everywhere it exists. Leave out:

- pictures that only claim to be old: warped hands, melted machines and letters that are not letters mean an AI made them
- a public domain mark that a private person put on someone else's photo; archives, museums and governments are safer
- famous people, brand names in large letters, uniforms and rallies. Look up who is in the picture: a free photo of someone filming can
  turn out to be a dictator's family

Everything `find.py` brings is public domain or CC0 and its origin is kept in `SOURCES.json`. Never take pictures from other films or ads.

## 3. Photograph the product

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" https://myproduct.com --out screens/home --size 1440x2600
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" https://myproduct.com --out screens/phone --size 430x2600 --scale 3   # for the vertical film
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" screens/home --find "Pricing"      # what the film can point the camera at
```

Use the product's real screens, never a drawing of them, and show the thing happening, not a help page about it. If it is behind a login,
ask the user for screenshots of an account with example data.

- **A cookie notice** in the picture: `--click "Reject"` (the words on the button). The tool says when it sees one.
- **An app cut off at the side:** a wider `--size`. Still loading: `--wait 8`. Something that must not be in the picture: `--hide ".chat-bubble"`.
- **An app behind a public demo:** take all screens in one visit, because demo data often changes with every visit:
  `shoot.py https://demo.myproduct.com --click "Try the demo" --out screens/list --next "screens/item=First row" --next "screens/report=Reports"`.
- **A desktop app:** ask the user for screenshots, or use the ones on its page. `shoot.py picture.png --out screens/app` accepts a picture;
  point at it with numbers then.

For the monitor scene in beat 4 write a small HTML page of your own: the messy list, the open tabs, the inbox. Keep it black on white with
large text, and put no real person's data in it.

## 4. Write film.json

Copy `examples/socials/film.json`; it is a complete film. `say` is spoken; scenes take their length from the voice and the cuts
fall on the music by themselves. To render the example itself, copy its folder and fetch what is too big to ship:

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" https://socials.dibbly.xyz --out screens/home --size 1440x2600
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" https://socials.dibbly.xyz --out screens/phone --size 430x2600 --scale 3
$UV "${CLAUDE_SKILL_DIR}/scripts/shoot.py" notes.html --out screens/notes --size 1100x720
$F object Camera_01 filmstrip_projector_8mm Television_01 vintage_video_camera classic_laptop television_02 --into models
```

```json
{"product": {"name": "Socials", "logo": "logo.svg", "icon": "logo.svg", "color": "#d9532c", "ask": "Free on GitHub", "url": "socials.dibbly.xyz"},
 "voice": {"name": "am_michael", "speed": 0.96},
 "facts": [{"claim": "the sentence with the number", "source": "https://..."}],
 "scenes": []}
```

| Kind | Fields |
|---|---|
| `line` | `say`; `text` if the screen shows other words. `flash`: 4 to 6 pictures in the first half second. `light`, `halo` for beat 7 |
| `montage` | `say`, `word` (the big word), `shots`; `each` 0.5 s |
| `pinboard` | `say`, `shots`: 6 prints that land around the words |
| `footage` | `say`, `shots`; `cuts`: the spoken word each next shot starts on; `window: true` for a small picture on black |
| `screen` | The old monitor. `say`, `shot`, `path`, `marks` (yellow marker on a text; `on`: at which word) |
| `turn` | `say` "Until now.", `then` "This is ___." |
| `app` | `say`, `shot`, `path`; `show`: texts that arrive one by one; `click`: a text the pointer presses |
| `halo` | `cards`: `{text, shot, look}`, three of them. `text` is spoken too |
| `gallery` | `say`, `objects`: 5 or 6 names, or `{"model": "Camera_01", "size": 1.35}` for small ones |
| `end` | Uses `ask` and `url` |

- **A shot** is `"pics/a.jpg"` or `{"file": "clips/b.mp4", "focus": [0.5, 0.3], "zoom": 1.2, "from": 1.5}`. `focus` is the point that must stay in
  the picture (0 to 1 across and down); old films are nearly square, so heads need about 0.3.
- **A camera path** is a list of `{"look": ..., "margin": 1.1, "on": "word"}`. `look` is a text on the page, several texts, `{"around": "text", "pad": 40}`, `"page"`,
  or `[x, y, width, height]` in page pixels. `margin` 1 fills the frame, 2 leaves half of it free.
- **`"tall": {...}`** in any scene replaces those fields in the vertical film. `app` nearly always needs it, with the page as a phone
  shows it: `"tall": {"shot": "screens/phone", "path": [...], "show": [...]}`. For `screen` a narrower `look` is enough.
- **The logo** must be an SVG with filled shapes. The square behind the mark is left out by itself. `icon` is the picture on the last card and on
  the block in the gallery: an SVG or PNG with its own background, because the block has the product's `color` and a mark in that colour vanishes.
- **Fine tuning,** in seconds from the start of the scene: `seconds` (shortest length), `lead` and `tail` (silence before and after the voice),
  `showAt` and `showEvery` (when the parts in `show` arrive), `at` and `move` in a camera stop (when it goes, how long it takes), `hold` in `turn`.
  `tilt` `[x, y, z]` in a camera stop leans the screen, in degrees. `turn` in a gallery object is its angle. `"subs": false`: no subtitles.
- **The same words twice on a page:** `--find` prints the other places too. `look`, `show`, `marks` and `click` all accept numbers.
- **Voices:** `am_michael`, `am_adam`, `af_heart`, `af_bella` (American), `bm_george`, `bf_emma` (British). Recordings work too and are better: put
  `01.wav`, `02.wav` ... into a folder, numbered as `--plan` numbers the lines, and set `"voice": {"files": "voice"}`. Your own music: `"music": "song.mp3"`.

## 5. Look, then render

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --plan                       # times, words, and what is wrong
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --sheet sheet.jpg            # every scene on one image; add --tall for the vertical film
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --still 17.5 --out f.png     # one frame at full size
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --out film.mp4               # about 2 minutes with a graphics card
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" film.json --out film-tall.mp4 --tall
```

Look at the sheet, then at one full-size frame of each kind, and fix what is wrong before rendering:

- a head cut off, a word on a face, a caption or a watermark at the edge of an old picture
- a product screen where the text is too small to read on a phone
- one picture standing still for more than 3 seconds: add a second shot and a `cuts` word
- the pictures of a montage look alike: old and new, wide and close must alternate

The tool checks the finished file itself (every frame there, loudness -14). Then look at the finished film once more, a frame every half
second (`ffmpeg -i film.mp4 -vf "fps=2,scale=320:-2,tile=10x16" -frames:v 1 look.jpg`; room for 80 seconds), and tell the user that you cannot hear it: they
should listen to the voice once, above all to the product's name. If it is said wrong, write it as it sounds in `then` and set nothing else.

## Rules

- **The product arrives after 40% of the film.** If the user wants it in the first seconds, this is the wrong format; make a showreel.
- **Do not copy a film.** Someone may send a launch film they like. Take its order of beats, never its words, footage, music or jokes.
- **Nothing invented:** no fake reviews, no customer names, no numbers without a source, no features that do not exist.
- **Tell the user which pictures you used** and where they come from (`SOURCES.json`), so they can check.

## Licences

Code: Apache 2.0 (this repo's `LICENSE`). three.js: MIT (`assets/three/LICENSE`). Fonts: Manrope and Arimo, SIL OFL 1.1 (`fonts/OFL-*.txt`).
Kokoro voice: Apache 2.0, downloaded by you. The music and effects are computed by `scripts/sound.py`, so nobody else has rights in them.
Pictures and films: public domain or CC0, listed in `examples/socials/*/SOURCES.json`. 3D objects: Poly Haven, CC0.
