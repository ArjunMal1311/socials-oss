---
name: duo-explainer
description: Turn an idea (a tool, site, app or trick) into a finished vertical reel where two AI cartoon characters explain it as question and answer over Minecraft parkour, with real screenshots of the tool and one word at a time on screen. Use when someone gives a topic and wants a cartoon Q&A explainer, a two-character reel, or a video like the talking cartoons over Minecraft parkour. Free tools only.
---

# duo-explainer

The user gives an idea. You research it, write a short Q&A script, pick the screenshots, and run one command. It downloads the gameplay, builds the cards, voices both characters, sets the pace, renders a 1080x1920 60 fps reel and checks it. It will not render without sources, and it exits with `FAIL: <reason>` until every check passes.

**Type decoded from:** https://www.instagram.com/reel/DdshHpFpqdi/ by @imaginetechz (3.1M views). We rebuilt it from its frames with free tools and use none of their footage, characters, voices or text.
**Example:** [duo.mp4](https://github.com/ArjunMal1311/socials-skills/blob/main/skills/duo-explainer/examples/duo.mp4) (kept out of this repo for size).

## Setup (once)

```bash
python3 -m venv .venv && .venv/bin/pip install pillow numpy kokoro-onnx soundfile "yt-dlp[default]"
```
Also needs `ffmpeg`, Google Chrome or Chromium, and Node 22.19+. The voices run through `npx hyperframes@latest tts`; on first use it downloads the Kokoro voice model into `~/.cache/hyperframes/` (outside this folder).

Run every command below **from this skill folder**, with `.venv/bin/python`. Reel folders can live anywhere; pass their path.

## From idea to reel

Make one folder per reel, named after it (for example `excalidraw/`). The reel file gets the folder's name. `keyword` in script.json is not drawn; it is a note so the last card, the caption and any DM keyword match.

**1. Research.** Find the idea's own pages: official site, GitHub repo, docs, pricing. Save each one:
```bash
.venv/bin/python duo.py page excalidraw https://plus.excalidraw.com
```
This writes `pages/<name>.txt` (the page's text) and `pages/<name>.png` (a 1080x2200 screenshot; the bottom may be blank, and parts that fade in on click may show faded). If a page times out twice, it says so: use another page with the same facts. Read the text. **Every fact in the script must be in one of these text files**: numbers, prices, what is free, what needs an account. If a page needs a login or gives no text, use another page. Never write a fact from memory.

**2. Script.** Write `script.json` in the folder:
```json
{"keyword": "EXCALIDRAW",
 "sources": ["https://plus.excalidraw.com", "https://github.com/excalidraw/excalidraw"],
 "lines": [
  {"who": "A", "text": "Wait, is there a free whiteboard that doesn't need an account?", "card": "FREE\nWHITEBOARD?"},
  {"who": "B", "text": "Excalidraw. Free, open source, and you just start drawing.",
   "card": {"page": "https://plus.excalidraw.com", "crop": [0, 220, 1080, 860]}}
 ]}
```
- A (the boy) asks the short question a viewer would ask. B (the girl) answers in one sentence. They take turns, 8 to 10 lines, under 110 words.
- Open with a question about a problem or a "wait, is this free?" moment. End with where to get it (the site name), said and on the last card.
- Say numbers as words ("a hundred thirty seven thousand"), so the voice reads them right.
- `sources`: every page a fact came from.
- `card`: a short text card (two lines at most), or a screenshot card `{"page": url, "crop": [x0, y0, x1, y1]}`. Use screenshots for the points where the tool is shown.

**3. Crops.** Look at each `pages/*.png` and pick the part that proves the line: the name and headline, the star count, the price, the install command. Crops are in the screenshot's pixels: at least 500 wide, 150 to 700 tall. Each card is scaled to fill a 940x640 area, so a tight crop around one number or line makes it big; a tall crop of a whole section makes everything small. Crop to the line that proves the point, not the whole block.

**4. Render.**
```bash
.venv/bin/python duo.py render excalidraw
```
The first run downloads one gameplay video (300-550 MB, a few minutes) into `~/.cache/duo-explainer/` (change with the `DUO_CACHE` environment variable); later reels cut a new piece from it.

**5. Check.** A `FAIL:` message names the fix: a missing source, a bad crop, a script that is too long, or a pace that won't settle. Make the fix and run it again. On `PASS`, look at `sheet.jpg` (8 frames). Every card must be readable, and the word on screen must match the line. Then hand over:
- the reel: `<folder>/<folder>.mp4`
- `report.json`: length, pace, loudness
- a caption: what the tool is, the one command or link, and the line `Gameplay: Orbital - No Copyright Gameplay`

## Options
- Own characters: `"a": "a.png", "b": "b.png"` in script.json (transparent PNGs). To make new ones, generate on the FLUX.1-schnell Hugging Face space with this prompt, change the person, and keep the style words: *2D cartoon character sticker, full body standing pose, <person>, thick clean black outlines, flat cel shading, adult animated sitcom style, centered on a plain pure white background, no text*. Then run `cutout.py raw.png a.png`.
- Own footage: `"background": "clip.mp4"`.
- Voices: `VOICES` in `make.py` (ours: `am_puck` for A, `af_heart` for B). Others include `am_michael`, `am_fenrir`, `af_bella`, `af_nicole`, `bm_george`, `bm_fable` and `bf_emma`.

## What render checks
| Check | Rule |
|---|---|
| Sources | every URL in `sources` was saved with `duo.py page` |
| Script | A and B take turns, under 110 words, every line has a card |
| Cards | the crop is inside the screenshot and big enough to read |
| Pace | 3.9 to 4.5 words a second; it re-voices up to 6 times to get there |
| Pauses | none over 0.35 s |
| Loudness | -15 to -13 LUFS |
| Video | 1080x1920 at 60 fps |

## Limits and licences
- The characters do not move their mouths; the one talking slides in and bounces with the voice.
- Caption timing is estimated from word length, so watch once with sound.
- Footage: Orbital - No Copyright Gameplay (free to use, monetization allowed). Credit them, and never re-upload the gameplay on its own.
- Anton font: SIL OFL (`fonts/OFL-Anton.txt`). Kokoro and FLUX.1 schnell: Apache 2.0. Screenshots show other people's pages: use them to point at the tool, nothing more.
