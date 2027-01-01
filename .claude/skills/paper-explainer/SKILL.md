---
name: paper-explainer
description: Turn a raw talking-head clip into an explainer on warm cream paper - your footage in a tilted card, every word you say rising in as big type, key words marked by hand (coral serif underline, yellow highlighter, drawn circle, drawn arrows), and the camera gliding down one tall board between sections. Use when someone gives a talking-head or interview clip and asks for a whiteboard / paper / explainer-style edit, "big text with my video in a card", or a clean editorial look. Free tools only (ffmpeg, whisper, HyperFrames); no cut-out model needed.
---

# paper-explainer

Input: one raw clip with speech (any size). Best at 8-30 s. Output: `<workdir>/out/final.mp4`, 1080x1920, 30 fps, -14 LUFS.

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (HyperFrames runs through `npx hyperframes@latest`).

## Steps
1. **Plan:** `scripts/run.sh plan <clip> <workdir>` (`MODEL=small.en` hears names better). It writes `<workdir>/plan.json` and prints every word with its index and the planned sections.
2. **Review the plan. This decides how good the explainer is.**
   - **Fix misheard words** in `<workdir>/assets/words.json` by index. Check product names against a source ("ArtCraft Launcher", not "Artcraft").
   - **One section = one idea, 2-4 s of speech:** `lead` (small grey lead-in, up to ~6 words), `big` (the words that matter, 2-8), `tail` (small grey follow-up, drawn arrow before it). `lead` and `tail` can be `null`. The three ranges follow each other and together cover `span`.
   - **Mark one key word per section** (two at most) inside `big`: `ul` (coral serif italic + drawn underline) for names and new terms, `hl` (yellow highlighter) for the action or the claim, `circle` (drawn ink circle) for one short word you point at ("AI", "Linux"). Mix them.
   - **`card`**: `right` or `left`, alternating. `null` only when `big` is long enough to need the full width.
3. **Render:** `scripts/run.sh render <clip> <workdir>` - cuts pauses, speeds up 1.1x, crops the footage card (4:5, `card_y` moves the crop down), builds `index.html`, renders. A 12 s clip takes about 3 minutes.
4. **Check** `<workdir>/out/sheet.jpg`: your face inside the card, no word clipped at the right edge, every section readable while it is on screen.

## plan.json
```json
{"speed": 1.1, "max_gap": 0.25, "color": "#D4553F", "card_y": 0.16,
 "groups": [{"span": [0, 6], "lead": [0, 4], "big": [5, 6], "tail": null, "keys": [{"i": 5, "mark": "ul"}], "card": "right"}]}
```

## How the look works (the reverse-engineered rules)
- **Paper:** warm cream (#F3EEE6) with a soft lighter centre; no other background.
- **Board and camera:** sections sit one under another on a tall board; as a section starts, the camera glides down to it in 0.5 s (ease in-out), so the last lines of the previous section slide away at the top.
- **Type:** big words in Inter 800, tight tracking (-0.045em), near-black, ~100 px; each rises 46 px into place as it is said. Lead-ins and tails in Inter 700 grey at 44 px.
- **Marks:** coral Instrument Serif italic for underlined and circled words; the underline and circle draw on in 0.3-0.4 s right after the word lands; the highlighter swipes left to right behind the word; a hand-drawn arrow draws down into the tail.
- **Card:** your footage, cropped 4:5, rounded corners, deep soft shadow, tilted 3 degrees toward the text; it slides between right and left with the camera.

## Limits
- No captions beyond the big type; very fast talkers may need shorter sections.
- The card crop is fixed per clip (`card_y`); if your face moves a lot, widen it by lowering `card_y`.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`).
- **Fonts:** Inter and Instrument Serif, SIL OFL 1.1 (`fonts/OFL-*.txt`).
- **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
