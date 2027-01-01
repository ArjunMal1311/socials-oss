---
name: talking-character
description: Makes a made-up clay character say your words - a vertical film of a hand-made face that talks to the camera, with lips that really follow the sounds of the voice, blinks, looks, hands that hold things, captions and sound, all made on your own computer. Three characters are ready (a young woman in a workshop at night, an old sea captain in a cabin, a fox in a raincoat at a bus stop), a new one is one entry in a file, and one can be pressed into the next in front of the camera. Use for "/talking-character your words", "make a talking avatar", "a character that says my script", "a faceless video with a presenter", or when somebody wants to be in a video without filming themselves. No camera, no paid API, no AI video, no real person's face or voice.
---

# /talking-character: somebody who doesn't exist says your words

```
┌──────────────────────┐
│   a little set       │  a workshop at night, a ship's cabin, a bus stop in the rain: far away and soft
│      ▄▄███▄▄         │
│     ( ◉   ◉ )        │  clay: thumb prints, light that goes through an ear, eyes that look somewhere for a reason
│      \  ‿  /   ✋     │  a mouth with lips, teeth and a tongue; hands that hold a page, a pencil, a cup
│      "your words"    │  one or two words at a time, with the voice
│   ▓▓▓ wool, cloth ▓▓ │
└──────────────────────┘
```

Input: your words, up to about 60 seconds. Output: `film.mp4`, 1080x1920, 30 fps, with voice, sound and captions.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy --with pillow --with kokoro-onnx python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --ready
$UV "${CLAUDE_SKILL_DIR}/scripts/sound.py" --get-voice     # once, 340 MB, only if "voice" is false
```

`"ready": true` means go. It also needs ffmpeg and Google Chrome (or `python3 -m playwright install chromium`). `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a folder of
your own, not in the skill.

## 1. The short way: words in, film out

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --say "Your words. Every sentence is a line." --who fox --out film.mp4
```

`--who` is `maker`, `captain` or `fox`; `--place` is `workshop`, `cabin` or `stop`. That is a whole film. The rest of this page makes it a good one.

## 2. The words

- Write for the ear: short sentences, the surprising one first (10 words at most), one idea. 20 to 30 seconds hold best, a minute is the limit for one face.
- If the user brings a script, keep their words. If they bring a topic, write the words, show them, and wait for a yes before you draw.
- Facts in a lesson need a source: put them into `"facts"` and tell the user which ones you could not back.
- Never let the character claim to be a real person, a customer, a patient or a doctor who used something. A made-up face that says "this cured me" is a lie. The film may say that it's made up; that is a good first line.

## 3. The scene file

Copy `examples/exist.json` (three characters, one turns into the next) or `examples/keys.json` (a new character made from one entry).

**When.** Seconds or a spoken word: `"words"`, `"words+0.3"`, `"3:words"` (the word in line 3), `"3:"` (line 3 starts), `"3:end"`, `"end"`. Change a sentence and the picture moves with it.

| `"say"`: one entry for each sentence | |
|---|---|
| `say`, `who` | the words, and who says them. A new `who` presses the last one into the next, in the picture, in 0.8 seconds |
| `mood` | `calm`, `dry`, `warm`, `sly`, `proud`, `wide` (surprised), `stern`, `sad` |
| `before`, `after`, `speed` | seconds of silence; 1.1 is faster |

| `"who"`: a name and what is different about them | |
|---|---|
| `is` | who they start from: `maker`, `captain`, `fox` |
| `voice`, `speed`, `place` | any English voice of the model: `af_` and `am_` are American women and men, `bf_` and `bm_` British |
| `skin`, `shade`, `blush`, `lips`, `hair`, `iris`, `browColor` | colours. `shade` is the skin in a shadow, `blush` the cheeks |
| `style`, `hat`, `beard`, `glasses`, `earring`, `freckles` | `bun`, `bob`, `short`, `none`; `captain`; `{"long": 1}`; a colour or `false` |
| `top`, `color`, `apron` | `sweater`, `coat`, `raincoat` |
| `face` | 1 is normal: `jaw`, `cheeks`, `nose`, `chin`, `lips`, `long`, and `age` from 0 to 1 |

| `"acts"` | |
|---|---|
| `hand` | `at`, `until`, `side` (`left`, `right`), `hold`: `paper` (with the words of `"paper"` typed on it), `pencil`, `cup`, `spyglass`, or nothing for an open hand; `move` [x, y, z] while it is up; `to` [x, y, z] for another place in front of the body |
| `hand` with a page of its own | `"hold": "paper", "size": 82, "words": [["6:lesson", "your lesson"], ["6:story", "your story"]]`: every line is typed on the page at its moment |
| `look` | `at`, `until`, `to` [right, up]: the eyes go first, the head follows. Let them look at what the hand holds |
| `turn` | `at`, `until`, `yaw`, `pitch`, `roll`, and `x` to step aside and make room for a page |
| `face`, `wink`, `shake` | `brow`, `frown`, `worry`, `squint`, `open`; one eye (`side`); the head says no |
| `pull` | fingers take the `nose` or a `cheek` (`what`), pull it out like clay and let it snap back |

Blinks, breathing, nods on stressed words and small looks come by themselves. **The camera** is rows of `{"at", "from", "to", "fov"}` that glide; 7.6 away is close, 11 leaves room for hands.
`"captionAt": 0.745` is where the words sit; keep them off the mouth and off the thing in the hand.

## 4. Plan, look, film, check

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --plan                                  # seconds, and how close the lips are to every m, b and p
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --mouths mouths.jpg --samples 12        # the face at rest, m, f, o, a, ee
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --stills 0,words+.2,end-.3 --samples 12 --out look.jpg
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --out film.mp4                         # stopped half-way? The same command goes on
$UV "${CLAUDE_SKILL_DIR}/scripts/check.py" film.mp4 --sheet sheet.jpg
```

Look at the stills as a stranger with a thumb on the screen: is there a big face that looks at you in the first picture? Does a hand hide the mouth while it speaks? Then watch it once
with sound. `--minutes 2` stops after about two minutes and goes on at the next call.

A film of 20 seconds takes about 3 minutes on a laptop with a graphics card (RTX 4060), a sheet of six stills about 15 seconds. Without a graphics card make stills only: `--size 540x960 --samples 6`.

## 5. Hand over

The path, the spoken words, and the weakest second. Say that the person in it is made up, and that some platforms ask for a mark on made-up people who look real; this one is clay. Don't post anything.

## Why the mouth works

- The voice model knows how long it speaks every sound. `scripts/sound.py` asks it, then listens to the finished file and moves all times until loud sounds sit on loud places.
- `scripts/mouth.py` turns each sound into a mouth, lets neighbours pull at each other, and never gives way for three things: shut lips at m, b, p, the lip under the teeth at f and v, round lips at o, u, w.
- In `assets/head.js` the lips are the edge of a real hole in the face, so cheeks and chin move with them. Body, eyes and hands hold each pose for two pictures, as in a film shot by hand. The mouth and the camera don't.

## Something new

A colour, a face, a voice: an entry in `"who"`. New hair goes into `STYLES`, a hat into `HATS`, clothes into `CLOTHES`, an animal into `SPECIES` in `assets/people.js`; a place into `PLACES` in
`assets/places.js`; a thing to hold into `THINGS`, `TURN` and `HOME` in `assets/hands.js` and `HOLDS` in `scripts/film.py`. Look with `--stills` after every step.

Never build a real person's face, and don't try to copy a real voice: there is no way to do it here, on purpose. The drawing library is three.js (MIT, licence in `assets/three`), the letters are
Inter (OFL, licence in `fonts`), the voices Kokoro (Apache 2.0). Characters, sets and sounds are made by the code in this folder.
