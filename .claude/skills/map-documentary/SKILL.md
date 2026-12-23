---
name: map-documentary
description: Turn a socials script and its recorded voiceover into a documentary-style reel built from real maps - a tilted satellite flyover on the real site, ring and pins that pop as the place is named, a printed street-map page with a route drawn like a pen, giant numbers counting up over the ground, public-domain photos, a place-and-date stamp, dark film grain. Use when someone wants a true-story, history, news, crime, disaster or "where did this happen" video, a Vox-style map explainer, or a script with places and numbers turned into video. Free tools only (ffmpeg, whisper, HyperFrames, public map tiles); no AI images or stock footage.
---

# map-documentary

Input: a voiceover (8-60 s) of a script about a real place, and optionally the script JSON that `write-script` saved.
Output: `<workdir>/out/final.mp4`, 1080x1920, 30 fps, -14 LUFS, plus `out/credits.txt` (the map credit lines for the caption).

It is for true stories only. Every place is a real coordinate, every number is one the voice says, nothing is drawn by AI.

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
```
Also needs `ffmpeg` and Node 22.19+ (`npx hyperframes@latest`). Needs internet for the map tiles (and to look places up).

## Before you start: the script and the voice
1. Write the script with the `write-script` skill (or take one the user has). Good shapes: a hook that names the place or the
   number, 5-8 lines, one place or one number per line, a last line that lands. Check every fact against a source; a map
   makes a wrong claim look official.
2. The user records it (a voice note or a clip; the picture is not used). Ask for the script JSON path too.

## Steps
1. **Plan:** `SCRIPT=<script.json> scripts/run.sh plan <voice> <workdir>` (leave `SCRIPT` out to cut by time;
   `MODEL=medium.en` hears numbers better). It writes `plan.json`: one scene per script line, `span` = the words of the
   recording that line covers, printed with their indexes.
2. **Find the places:** `.venv/bin/python -I scripts/geocode.py "<place, country>" ...` prints lat/lon candidates. Pick the one
   the story is about (check the display name), and say what you picked.
3. **Write the scenes** in `plan.json` (this is the main job; see the table). One idea per scene; the scene shows what its
   line says. Open on the biggest thing (a title card or the place itself), not on a map of the whole country.
4. **Maps:** `scripts/run.sh tiles <voice> <workdir>` fetches and stitches the map of every scene (cached; render does it
   too). Wide landscape maps or a `bearing` need more tiles: `MAX_TILES=500`. Zoom 16-17 is a street, 14-15 a district, 11-12 a city. Too many tiles means lower the zoom a level.
5. **Render:** `scripts/run.sh render <voice> <workdir>`. Allow about 13 s of render per second of video on a laptop
   (`WORKERS=6` is faster with spare cores, but every worker holds all the decoded maps: on a 16 GB machine with big
   landscape or `bearing` maps use `WORKERS=2`, or the system runs out of memory).
   `MUSIC=<file>` mixes a CC0 or licensed track 20 dB under the voice.
6. **Check** `<workdir>/out/sheet.jpg` (before a long render, `npx hyperframes@latest snapshot --at <s>,<s>` in the workdir
   shows single frames in seconds): the place or number inside the frame, text clear of the top 250 px and bottom 450 px
   (where the app covers it), every pin and ring where the voice says it, no tile gaps at the edges of a long flyover.

## Scene kinds (plan.json `scenes[]`)
Every scene has `span` and `at` (word indexes); `kind` picks the rest.

| kind | fields |
|---|---|
| `satellite` | `lat`, `lon`, `zoom` (default 16); `to` {lat, lon} for a flyover (else a slow push-in); `tilt` (default 44 to 54 degrees; one number or [from, to]); `scale` [from, to] |
| `atlas` | the same, on a cream printed street map (flat); best for routes and "how far" |
| `number` | `big` ("50,000", "$2.5M", "23%"), `count` (the end value; leave it out for a number that does not count), `count_from`, `unit`; with `lat`/`lon` it sits over dimmed ground, else on black |
| `photo` | `photo` (a file in the workdir, public domain or CC0), `credit` |
| `title` | `title`, `kicker` |

Any scene may add:
- `place` and `date`: the stamp at the top left. `caption` (+ `caption_at`, a word index): one italic line near the bottom.
- `pins`: [{`lat`, `lon`, `label`, `at`}] pop on the word `at`.
- `ring`: {`lat`, `lon`, `radius_m`, `label`, `at`}: a circle of a real size on the ground (a building, a blast radius).
- `route`: [{`lat`, `lon`}, ...] drawn like a pen from `route_at`.
- `big`, `count`, `unit`: a number over any map.
- `dim`: 0-1, darkens the map behind text.

`accent` (top level) is the one colour of rings, pins and routes; default `#E63B2E`.

### Vox look and 16:9 (top level of plan.json)
- `"format": "landscape"` renders 1920x1080 (YouTube) instead of the 1080x1920 reel.
- `"style": "vox"`: a clean explainer look, no grain, soft tilt-shift blur at the top and bottom, the map credit printed
  bottom right, pins as upright dark label chips (`"red": true` for a red one, e.g. a time: "8:46 · Flight 11"), and
  the number in a cream box with red type. In this style a scene adds:
  - `chips`: [{`text`, `at`}]: lines that build up at the bottom left as they are said. In `text`, `[words]` is a light
    box, `*words*` a box with red type, anything else plain white words: `"the [30 km] zone is still *closed*"`. Keep
    them short; they sum up the line, they are not subtitles. A `caption` becomes one more chip line.
  - `blocks`: [{`lat`, `lon`, `w_m`, `d_m`, `h_m`, `label`, `label_side`, `at`, `top`, `rot`, `rise`, `hit_at`, `fall_at`}]:
    a 3D box rising out of the ground on the word `at` (`rise: false`: already standing). `rot` turns the footprint
    (degrees, e.g. a street grid), `hit_at` paints its top band in the accent, `fall_at` sinks it back into the ground,
    `label_side` (`left`/`right`) keeps two labels apart. Use a sourced height and footprint; the on-screen credit adds
    "3D: simplified" by itself.

Any map scene (both styles) may also have:
- `bearing`: degrees, or [from, to]: turns the map around the point the camera looks at, so the camera circles it (two
  buildings in a north-south line stand side by side at about 60-90).
- `movers`: [{`route`: [{lat, lon}, ...], `at`, `until` (a word index; or `dur` in seconds), `hide`}]: a plane flies the
  route, pointing where it goes, and leaves a thin trail; `hide: true` takes it away when it arrives. Credit says
  "routes simplified": draw the real path where it is known, and only as precise as the sources.
- `swarm`: {`box`: [[lat, lon], [lat, lon]], `n`, `at`, `land_at`, `seed`}: `n` planes scattered over the box that land
  (fade) one by one from `land_at`. It shows "a lot", not real positions; say the real number in the voice or a chip.

## Rules that keep it honest
- **Imagery is today's.** A satellite scene shows the site as it is now. The `date` stamp may be the date of the event only if
  the voice or a caption says "today" or "the site now"; never present the picture as footage from that date.
- A ring is a measurement: take `radius_m` from a source, and say so in the script.
- Use the `place` line for the actual place name, not a guess; use `atlas` when the exact spot is uncertain.
- People: no photo of a private person; a public-domain photo needs its `credit`, and a `credits` list goes in the caption.
- Copy `out/credits.txt` into the post caption (the map providers ask for it).

## How the look works
- **Ground:** the map is a flat image on a plane tilted 44-54 degrees in 3D; the camera moves the plane, a black haze hides the far edge.
- **Type:** place stamp in tracked Inter caps over a short accent rule; captions in Instrument Serif italic; the number in
  heavy Inter, tight, counting with the voice. Grain and a soft vignette over everything.
- **Motion:** 0.35 s dissolves between scenes, the ring grows from its centre, pins pop, routes draw, the number lands with a low hit.
- **Sound:** a drone bed, a whoosh into every scene, a hit on every number, a ping on every pin, all synthesised.

## Licences
- **Code:** Apache 2.0 (this repo's `LICENSE`). **Fonts:** Inter and Instrument Serif, SIL OFL 1.1 (`fonts/OFL-*.txt`).
  **Tools:** faster-whisper (MIT), HyperFrames (see its licence).
- **Maps:** the defaults are Esri World Imagery (satellite) and OpenStreetMap tiles (atlas), fetched a few hundred tiles a
  video with a clear User-Agent and credited in `out/credits.txt`. Read each provider's terms before you publish a lot of videos
  or sell the result; to use another source set `SAT_TILES` / `ATLAS_TILES` to a `{z}/{x}/{y}` URL (a MapTiler or Mapbox
  raster URL with your own key works). Place lookups go to OpenStreetMap Nominatim (the place name is the only thing sent).
- **Cost:** no Apify and no model calls inside the skill; the script and the scene list are written by the agent in the session.
