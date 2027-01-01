---
name: cutout-tale
description: Makes a short dark or funny tale as an old paper cut-out cartoon - grim-faced people with huge red noses, jointed arms and legs, crooked houses, snow and a crow that watches everything, moved by hand twelve pictures a second, with a dry storyteller, paper captions and an out-of-tune little band, all made on your computer. Use for "/cutout-tale an old man sells his shadow", "make a cut-out animation", "a grim little fairy tale", "old paper cartoon", or a folk tale, a joke or an odd little story as a vertical film. No footage, no paid API, no AI pictures.
---

# /cutout-tale: a small grim story in cut paper

```
┌──────────────────────┐
│  ~~ wires ~~    (crow│  crooked houses, bare trees, snow, wallpaper: painted, cut out, laid in layers
│      ▄███▄           │
│     (o)<██  a nose   │  people on joints: arms, hands, legs, head, eyes, lids, hat, moustache
│   ══╧═════╧══        │
│   [ a very good hat ]│  two to four words on a strip of paper, with the voice
└──────────────────────┘
```

Input: one line of a story. Output: `film.mp4`, 1080x1920, 30 fps, 20 to 30 seconds, with sound. You write one tale file. The paper, the people, how they move, the print and the band are
already here, and every tale gets its own people.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy --with pillow --with kokoro-onnx --with faster-whisper python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --ready
$UV "${CLAUDE_SKILL_DIR}/scripts/sound.py" --get-voice     # once, 340 MB, only if "voice" is false
```

`"ready": true` means go. It also needs ffmpeg and Google Chrome (or `python3 -m playwright install chromium`). With a speech model on the computer the captions sit on the real words.
`${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a folder of your own, not in the skill.

## 1. The tale

- 45 to 70 words in five to seven short lines, one line for each scene. The first line has 12 words at most and is the whole odd deal: "Old Anton sold his shadow for a very good hat."
- Told dry, as if it were normal. Things get worse in small polite steps. The last line comes back to the first and the last picture says what the voice doesn't.
- One thing carries the tale (a hat, a coat, a bill). It gets the only strong red, and it is in nearly every scene.
- A silent witness watches. The crow is good at it.
- No real person, country, flag, uniform or faith, and no accent that laughs at people.
- Write a new story. Don't retell a film or a book you know. Show the user the words before you make pictures.

## 2. The tale file

Copy `examples/anton.json` (a yard, a room, a kitchen, an office) or `examples/winter.json` (other people, snow, spring) and change it.

**When.** Seconds, or a spoken word: `"chair"`, `"chair+0.3"`, `"4:laughing"` (the word in line 4), `"4:"` (line 4 starts), `"4:end"`, `"end"`.
**Where.** x is left and right, y is down: 0 is where feet stand, a head is near -800, 1080 wide at camera size 1. Things are drawn in the order you write them.
**Moves.** `"keys"` are rows of `[when, value, how long the move takes]`. Quick moves of 0.1 to 0.3 with a rest after them look like a hand moved the paper; slow slides don't.

| `"say"` | a line, or `{"say", "before", "after"}` with pauses in seconds |
|---|---|
| `"people"` | `head` block, egg, tall, slab, cameo · `nose` wedge, bulb, beam, hook, spike · `tash` brush, walrus, pencil, handle · `hat` tall, cap, bowler, scarf · `collar` fur, shirt, lapel, with `tie` or `bow` (a colour) · `mouth: true` for those who laugh or shout |
| | colours: `skin`, `noseCol`, `hairCol`, `hatCol`, `coatCol`, `collarCol` · shape: `wide`, `long` (the coat), `leg`, `thin`, `arm` · `stubble`, `blush` 0 to 1 · `"ink": true` makes a shadow of a person · `"tag": true, "price": "shadow"` hangs a price tag on the hat |
| `"scenes"` | `at`, `air` (the colour of the distance), `camera`: rows of `[when, [x, y, size], how long]`, where a row that takes 0.01 is a cut · `home`: the view the layers are built for · `res`: the largest camera size, so close-ups stay sharp · `stage` |

| On the `"stage"` | |
|---|---|
| `{"part": ...}` | sky, cloud, ground, house, pole, wire, tree, fence, prints, post / wall, floor, rug, window, bars, chair, stool, table, desk, papers, kettle, bowl, lamp, frame, page (`"text"`), jack. With `x`, `y`, `w`, `h`, `col`, `rot`, `seed`; `depth` below 1 is far away, `haze` fades it, `sway` lets it swing |
| `{"who": ...}` | a person or the crow. Keys: `x`, `y`, `size`, `lean`, `head`, `lids` (0 wide open, 3 tired, 6 shut), `look` [x, y], `brow`, `mouth` 0 to 3, `armA`, `armB`, `legA`, `legB` (angles of the joints), `handA`, `handB` (open, fist, point), `hat`, `tash`, `chin`, `flat` (lies on the ground). `"face": -1` turns them round, `"pose"` holds fixed values, `"id"` tells two of the same person apart |
| `"acts"` | `[when, "laugh", {"long": 1.2}]`: laugh, walk (`to`, `step`), bow, nod, shiver, puff, talk, type, wag, pat, wave |
| the crow | `head`, `look`, `lids`, `open` (the beak), `flap` |
| `{"arm": ...}` | an arm from above with somebody's sleeve, which can bring a hat |
| `{"fx": ...}` | snow, smoke, heat, lines, notes |

`"clip": [x, y, w, h]` cuts a person off at a window. `"captionAt": 0.752` is where the strips sit, 0 above and 1 below. `"sounds"` are rows of `[when, name, {"loud", "side"}]`: rustle, caw, snip,
plop, thud, creak, crank, giggle, step, stamp, flutter, bell. `"music"` has `tempo`, `alone` (from here one instrument plays) and `last` (the closing note).

## 3. Faces, plan, stills, film, check

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" tale.json --who --out faces.jpg                   # everybody, big: get the faces right before anything else
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" tale.json --plan                                  # words with seconds, and what a viewer would mind
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" tale.json --stills 0,hat+.3,end-.5 --out look.jpg
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" tale.json --out film.mp4                          # stopped half-way? The same command goes on
$UV "${CLAUDE_SKILL_DIR}/scripts/check.py" film.mp4 --sheet sheet.jpg
```

`--voice me.wav` takes a recording of all the lines in one file, with a short pause after each. Without it the voice is Kokoro; `"voice": {"name": "bm_george", "speed": 0.92}` chooses another.

Look at the faces as a stranger: does each one have a character with the sound off? Then the stills: is the first picture big and odd? Is what the voice says in the picture at that second? Is
somebody's arm, eye or hat moving in every shot? Does a strip cover a face? A film of 28 seconds takes about 4 minutes on a laptop with a graphics card (RTX 4060), and far longer without one
(`--size 540x960`).

## 4. Hand over

The path, the spoken words, and the weakest second. Don't post anything.

## What makes it work

- The faces are the film. Small tired eyes under heavy lids, one enormous nose, a mouth that hardly shows. The lids and the look do the acting, the arms finish the joke.
- Dirty paper, cold colours, one red. If a picture looks new and clean, it is wrong.
- Cut to a face right after the thing happens. Two sizes for each scene are enough.
- A new part goes into `PARTS` in `assets/places.js` with its size in `SIZES`, and into `PARTS` in `scripts/film.py`. Most tales need none.
