---
name: map-timeline
description: Turn a map, a few pictures and a list of dates into a vertical history reel (1080x1920 MP4) - the camera flies into a place on the map, the pictures land on it, the shot becomes a taped photo print with a caption, then a timeline draws itself date by date. Use for "/map-timeline", "how did this place change", history, news or company-story timelines. The user attaches their own map, pictures and sound.
---

# /map-timeline: a place, then its story in dates

A video uses the user's own map, pictures and sound, **so ask for them first.** `example/` holds a NASA world map and six
public-domain pictures to try the skill with; `example/CREDITS.md` says where each one is from. No sound ships with it.

## 1. Ask for their files

Ask for these in one message, and wait for the answer:

1. **A map picture** (required): a satellite image, an old map or a screenshot, 2000 px or wider so the close-up stays sharp.
2. **1 to 4 pictures** (required): PNGs with a clear background look like cut-outs, normal photos get a white border.
3. **The place name, and a caption** of up to 28 characters.
4. **3 to 7 dates**, each with a label of up to 34 characters, and where each fact comes from.
5. **A sound file** (optional): music or a voiceover. Without one the video is silent.

Ask whether they may use each file, and who to credit. Never fill a gap with a picture from the web, a drawn stand-in or a date from
memory. If they only want to try it, or have no map, use the files in `example/`. If they have no pictures, point them to places with free ones (Wikimedia Commons, NASA, the Library of Congress) and let
them choose. Each file has its own licence there, so they should check its page.

## 2. Setup check

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/render.py" --check
```

It needs ffmpeg, Google Chrome (or `python3 -m playwright install chromium`) and Playwright (`python3 -m pip install playwright`). With
`uv`, no install is needed: `uv run --no-project --with playwright python "${CLAUDE_SKILL_DIR}/scripts/render.py" ...`.

## 3. Write the spec

Look at the map picture and find the place on it. Save `timeline.json` next to their files; paths are relative to it.

```json
{
  "map": "map.jpg",
  "focus": [0.27, 0.4],
  "zoom": 3,
  "place": "Washington",
  "pictures": ["capitol.png", {"src": "crowd.jpg", "x": 0.3, "y": 0.72, "w": 0.5}],
  "caption": "how did we get here?",
  "dates": [
    {"year": "1958", "label": "NASA is founded"},
    {"year": "1969", "label": "First people on the Moon"},
    {"year": "1981", "label": "First Space Shuttle flight"}
  ],
  "sound": "music.mp3"
}
```

| Field | What it does |
|---|---|
| `focus` | Where the place is on the map picture: `[across, down]`, 0 to 1 from the top left |
| `zoom` | How close the camera gets, 1 to 8 (default 3). Lower it if the map looks soft |
| `pictures` | A path, or `{src, x, y, w}` to place it: centre and width as a share of the frame. Default: spread around the place |
| `dates` | Shown in the order given. `year` is text, so "44 BC" or "9:41" work |
| `accent` | The one colour of the ring, line and dots. Default `#d8432b` |
| `paper` | Background colour of the second half. Default `#e9dfcc` |
| `font`, `hand` | Fonts installed on this computer, for the dates and the caption |

## 4. Look, then render

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/render.py" timeline.json --sheet sheet.jpg
python3 "${CLAUDE_SKILL_DIR}/scripts/render.py" timeline.json --out timeline.mp4
```

Open the sheet first. Check that the ring sits on the right place, no picture hides it, the caption fits and every date is readable.
If something is missing, the script lists it: ask the user for that file instead of replacing it.

To try it with no files of your own: `python3 "${CLAUDE_SKILL_DIR}/scripts/render.py" "${CLAUDE_SKILL_DIR}/example/timeline.json" --out example.mp4`

## 5. Hand over

Give the MP4 path, the source of each date, and a credit line for each picture. Do not post it for them, and do not commit their
files to a repo.

## Licence

Code: Apache 2.0 (this repo's `LICENSE`). Pictures in `example/`: public-domain sources, see its `CREDITS.md`. The user's files keep their own licences.
