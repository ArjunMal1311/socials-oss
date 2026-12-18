---
name: overlay-fx
description: Six edits drawn over a talking-head clip, one command each - /search-hook (the viewer's question types into a search card, then the answer lands), /logo-drop (every brand named lands as its logo tile, behind the hair), /mind-map (a list draws itself above the head, one icon per word), /show-proof (the real page slides in with the key line marked), /lyric-captions (big captions light up word by word) and /video-wall (pull back to a wall of your own videos). The person is cut out, so graphics sit behind or in front of them. Use when someone asks for any of these, or "make this clip look like those Claude-edited reels".
---

# overlay-fx

One engine (`fx.py`), six effects. Run every command from this folder with `uv run` (it installs numpy, pillow,
onnxruntime, faster-whisper and cairosvg the first time). Needs `ffmpeg`.

## Steps (same for every effect)
1. **Find the moment.** `uv run fx.py prep <clip> --start 0 --seconds 60 --name scan` then read the word times, or use any
   transcript you have. Pick a few seconds that suit the effect (table below).
2. **Prep it.** `uv run fx.py prep <clip> --start S --seconds D --name <name> [--work DIR]` cuts the piece, cuts the person
   out (Robust Video Matting; the 15 MB model downloads once to `~/.cache/overlay-fx`), finds the head and writes word times.
   It prints every word with its time, in seconds from `--start`.
3. **Write the config** `<name>.json` (fields below). Times come from the printed words.
4. **Look first.** `uv run fx.py render <work>/<name> <name>.json --stills 0.3,1.2,2.5` writes `<effect>-stills.jpg`.
   Open it. Check: nothing covers the eyes or mouth, every word is readable at phone size, each thing lands on its word.
5. **Render.** `uv run fx.py render <work>/<name> <name>.json` writes `<effect>.mp4` (1080x1920, 60 fps, the clip's sound).
   Render one effect at a time: each one holds full-size frames, and several at once can fill 16 GB of memory.

## The six
| Effect | Needs | Config |
|---|---|---|
| `search-hook` | any opening line | `question` (how people really type it, lower case), `suggestions` (3 real searches, the first leads to the answer), `answer` (5 words max, *stars* = accent), `answer_at`, `cps` (typing speed, 26); white card on the chest by default, `theme: dark` for the old look, `top` to move it |
| `logo-drop` | 1-4 brands named | `logos: [{name, at, slug?, bg?, fg?, grad?, file?}]`, `size` (300), `slots` (tile centres, [x, y]), `grad` (two or more hex colours for a gradient tile); tiles land two by two beside the head, in front. `zoom: 1.0` works best. Logos are Simple Icons (CC0, still each brand's trademark); `file` for one that is not there. Never draw a logo |
| `mind-map` | 2-4 things listed | `title` (two words, *stars* = serif accent), `nodes: [{label, icon, at}]`; icons: send, trash, card, lock, code, chat, hook, play. First two nodes sit either side of the head, the next two on the chest, hanging off the side ones; `pos`, `title_size`, `title_y`, `plain_title: true` for an all-white title |
| `show-proof` | a real page | `image` (a screenshot you took), `crop: [x0,y0,x1,y1]`, `at`, optional `mark` box to sweep a highlight. Fills the width from the top edge down to the forehead and sits behind the head (`behind: false` puts it in front); `bleed: false` for a card with `url` |
| `lyric-captions` | any line | `accent` (words in yellow), optional `lines` (the line breaks, as text); left-aligned on the chest, the line before moves up and fades; `align: center`, `size`, `y` |
| `video-wall` | 8+ of your own videos | `videos` (paths) or `folder`, `pull_at`, `pull`, `offset`, `dim` (0.8 darkens the other videos so yours stands out), `views` (one real count per video, e.g. "18.3K", drawn on its tile). Leave `views` out when you have no real counts: never invent one |

Common: `zoom` (person size on a landscape clip, default 1.25), `seconds` (cut the render shorter).

## Layout
A landscape clip puts the person, cut out, across the bottom of a dark frame, with the graphics in the space above and
beside the head. A portrait clip keeps its own picture. The first frames are always the plain clip.

## Rules
- True things only: real words, real pages, real logos. Never invent a number, a quote or a search result the video does not back.
- Nothing over the face. If a still shows it, move the slot (`slots` for logo-drop, `pos` for mind-map, `top`/`y` for the others) or pick another moment.
- Shoot for it: a mid shot (desk, waist up) with space above the head gives every effect room; a close-up pushes them onto the face.

Fonts: Inter and Instrument Serif (SIL OFL, texts in `fonts/`). Cut-out model: Robust Video Matting (GPL-3.0, downloaded,
not shipped).
