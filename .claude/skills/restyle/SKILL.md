---
name: restyle
description: Redraws any clip in another look, frame by frame, on your own computer - pencil, torn paper, pixels, toy bricks, comic, oil paint, neon, terminal letters, wool - or in a new look made from a few words. Use for "/restyle clip.mp4 oil", "turn this video into a drawing", "my dog in ten looks", "make a look that is burnt into toast", or to add a look to the wall of cats. The clip keeps its movement, length and sound. No paid API and no AI video.
---

# /restyle: the same clip in another look

A look is one small file in `looks/`. It says what colour every point of the picture gets, so the clip keeps its movement, its timing
and its sound, and only the material changes. Ten looks are here. Number 11 is the user's.

`restyle.py` is in `${CLAUDE_SKILL_DIR}/scripts/`. It needs Python 3.9+, ffmpeg, Google Chrome and Playwright (`python3 -m pip install playwright`).
With `uv` nothing has to be installed: `uv run --no-project --with playwright python "${CLAUDE_SKILL_DIR}/scripts/restyle.py" ...`

## 1. Show the looks on their clip

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/restyle.py" clip.mp4 --sheet looks.jpg --at 3
```

Every look on one picture, from second 3 of the clip. Look at it yourself, tell the user which two or three suit the clip and why, and let
them pick. No clip? Use the word `cat` in place of the file: it is a shared clip of a cat pushing a glass of milk off a table.

## 2. Draw the film

```bash
restyle.py clip.mp4 oil                                  # one look
restyle.py clip.mp4 all --names --every 1.2              # every look in turn, with its name on top
restyle.py clip.mp4 all --wall                           # every look side by side
restyle.py clip.mp4 pencil oil --start 4 --seconds 6     # part of the clip, two looks
```

| Time to draw 8 seconds | 1080 wide | `--size 540` |
|---|---|---|
| Laptop with a graphics card (RTX 4060) | 7 s | 4 s |
| No graphics card | about 5 minutes | about 1 minute |

Try `--size 540` first on a slow computer. For "one dog, ten looks", cut on the beat of the music: `--every` is seconds, so 1.2 is two beats at 100 a minute.

## 3. A look that isn't here yet

The user says it in a few words: "stained glass", "sewn on denim", "drawn in sand". Make a new file, for example `denim.glsl`, where the user works.

```glsl
// tiles - a bathroom wall, one colour a tile
// number: 11
// by: the user's name
// relief: .5

vec3 look(vec2 p) {
  float s = 24. * U;                                     // a tile is 24 pixels on a 1080 wide picture
  vec2 cell = floor(p / s), f = abs(p / s - cell - .5);
  float joint = smoothstep(.42, .47, max(f.x, f.y));
  H = 1. - joint;                                        // tiles stand out, joints lie deeper
  return mix(sat(src((cell + .5) * s, s), 1.3), vec3(.85), joint);
}
```

**Read `scripts/kit.glsl` first.** It is short and lists all a look can use: the clip sharp, blurred or painted flat, its drawn lines, the direction
shapes run in, its own 16 colours, noise and strokes. `examples/toast.glsl` is a whole one that started as the words "burnt into toast": 58 lines, with a shape, a material and light. It works by name
like the others (`restyle.py clip.mp4 toast`) but isn't on the wall. Then open the look that is closest and learn from it:

| The new look is ... | Start from |
|---|---|
| drawn with a tool: chalk, ink, crayon | `pencil` |
| made of many equal pieces: mosaic, beads, stitches | `bricks`, `wool` |
| cut or poured in flat areas: stained glass, felt, screen print | `paper`, `comic` |
| laid on in strokes: gouache, icing, clay | `oil` |
| made of light: LEDs, sparklers, a hologram | `neon`, `terminal` |

The lines on top of the file:

| Line | What it does |
|---|---|
| `// redraw: 8` | the hand draws it anew 8 times a second. `F` counts those drawings: use it as a seed. Without this line `F` moves with every frame |
| `// poses: 15` | uses only 15 frames of the clip a second, for a stop-motion feel |
| `// relief: .5` | light falls on the heights you write into `H` |
| `// glow: .5` | bright places shine |
| `// grain: .02` | film grain |

Then try it, look, and change it. Two or three rounds are normal:

```bash
restyle.py --check denim.glsl          # draws it on the cat, writes denim-check.jpg, says what still needs work
restyle.py clip.mp4 denim.glsl         # on the user's clip
```

What makes a look good:
- **Think about the material, not the colour.** What is it made of, how big is one piece, what does light do on it, what would a hand get slightly wrong?
  Toast is bread with bubbles of air that stay pale, a crust, and burns that are darkest where the picture is darkest.
- **Pieces small enough for a face.** At least 12 across a head, or nobody recognises it.
- **Keep the outline and the eyes.** Add `line(p)` where the material hides them.
- **Every size times `U`.** Otherwise the look changes with the size of the picture.
- **Calm.** Places where nothing moves should not flash. Lower `redraw` or use `F` in fewer places.
- **Name it after the material**, never after a brand or a living artist.

## 4. Number 11 is yours

When `--check` says "Ready." and the user is happy, tell them their look can join the others, with their name on it. If they want that:
put the file into `looks/` of a fork of [socials-oss](https://github.com/ArjunMal1311/socials-oss) and open a pull request with the check picture.
Ask before you publish anything in their name. The look is then free for everyone, under this repo's licence.

## Good to know

- It changes how a clip looks, not what happens in it. It does not know what a cat is.
- Clips with clear light and dark work best. A dark, flat clip needs `grade-match` or a phone's own editor first.
- Phone clips in HDR are brought down to normal colours first. More than 30 frames a second becomes 30 or less.
- `cat/` holds the shared clip and its code: open `cat/film.html` in Chrome and the cat plays live.
- Ask whose clip it is if that isn't clear. Restyling someone's video doesn't make it yours.

## Licences

Code, looks and the cat: Apache 2.0 (this repo's `LICENSE`). Font: Inter, SIL OFL 1.1 (`fonts/OFL-Inter.txt`).
