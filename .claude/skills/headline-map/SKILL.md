---
name: headline-map
description: Turns a headline or a question into a finished vertical map film with a voice - one globe with raised land on a dark desk, that turns to where the news is, dives down to an island and out again. True day and night for the given minute, clocks and dates that are always right, a line of midnight that sweeps the earth while cities light up, flight lines, counters, fireworks, captions and sound, all made on your computer. Use for "/headline-map who gets New Year first", "a map video about this news", "where is this happening", "show this headline on a globe". No map service, no footage, no paid API and no AI video.
---

# /headline-map: the globe turns to where the news is

```
┌──────────────────────┐
│   AFTER KIRITIMATI   │  a true number that runs with the time
│     +8:30 hours      │
│ ┌───────┐ .-"|"-.    │
│ │ INDIA │/   |::::\  │  the line of midnight: behind it the new day, gold
│ │ 00:00 │────*:::::| │  a plate with the clock and the date of that place
│ │ 1 JAN │\   |::::/  │  raised land, deep sea, city lights, air at the edge
│ └───────┘ '-.|.-'    │
│      "captions"      │  one or two words at a time, with the voice
│  ──┬───┬───┬───┬──   │  the desk, with its ring of 24 hours
└──────────────────────┘
```

Input: a headline or a question. Output: `film.mp4`, 1080x1920, 30 fps, 20 to 28 seconds, with sound. You write one scene file. The globe, 500 cities with their time zones, the sun, the clocks,
the camera, the captions, the voice and the sound are already here.
Not for stories in which people have just been killed: a glossy globe is the wrong tone.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy --with pillow --with kokoro-onnx --with faster-whisper python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --ready
$UV "${CLAUDE_SKILL_DIR}/scripts/sound.py" --get-voice     # once, 340 MB, only if "voice" is false
```

`"ready": true` means go. It also needs ffmpeg and Google Chrome (or `python3 -m playwright install chromium`). "exact word times" is optional: with a speech model on the computer the captions
sit on the real words. `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a folder of your own, not in the skill.

## 1. The story and its facts

1. Search the news for the headline. Open the pages; a search result is not a source.
2. Write down who, what, where, when and every number. Each one needs **two good sources** that don't copy each other: an agency, an office, a paper of record. One source only: leave it out, or say
   "reported by ...". Sources disagree: use the careful wording ("more than fifteen thousand").
3. Look for the "only" and the "first" in your sentence and try to break it. "The last town to get the new year is Pago Pago" sounds right, but the island of Niue gets it in the same minute.
   So the film says "one of the last towns".
4. Write 50 to 70 words. The first sentence has 10 words at most and says the surprising thing. One place in every sentence. The last sentence ends the thought. No "follow for more".
5. Put each claim with its sources into `"facts"` and show the user the words and the sources before you make pictures.

## 2. The scene file

Copy `examples/first-2027.json` (midnight, clocks, two islands of its own) or `examples/longest-flight.json` (a flight line, a counter) and change it.

**When, in the film.** Seconds or a spoken word: `"japan"`, `"japan+0.3"`, `"5:door"` (the word in line 5), `"5:"` (line 5 starts), `"5:end"`, `"end"`. The picture stays on the voice when you change
a sentence. **When, in the world.** `"2026-12-31T10:00Z"` (the Z is UTC), or `"midnight Japan"`, `"midnight Japan +0.8 min"` when the film has a `"front"`.
**Where.** A city from `assets/cities.json`, a name from your `"places"`: `{"Japan": [36.0, 138.4, "Asia/Tokyo"]}`, or `[latitude, longitude]`.

| | |
|---|---|
| `"clock"` | `[[film moment, real moment], ...]`. Day, night, city lights and every clock follow from it. Let it stand still while a place is named, let it run in between |
| `"camera"` | rows of `at` and what changes: `look` (a place), `km` away, `tilt` (0 straight down, 60 leans to the horizon), `turn` (which way is up: 0 north, 90 east), `lift` (moves the picture up), `wide` (the lens in degrees). 18 000 to 25 000 km shows the whole globe on its desk, 100 to 500 km a small island |
| `"pins"` | a plate for a place: `place`, `at`, `until`, `card` (where the plate stands, 0 to 1), `clock: true` for time and date, or a `note`; `name` if it should say something else. Two at once: two places side by side |
| `"front"` | `{"midnight": "2027-01-01"}`: the line where this day begins, reaching each named place when its clocks say so. Or `{"from": place, "at": real moment, "kmh": 1100}`: something that spreads out from a place |
| `"parties"` | fireworks at a `place`, `until`, `size`, `gap`, `spread`. They start at that place's midnight by themselves, and the tool refuses them earlier |
| `"arcs"` | a line through the air: `from`, `to`, `at`, `until`, `long` (seconds it takes), `high`, `color` |
| `"areas"` | lights up a country: `shapes`: lists of corners `[lat, lon]`, `at`, `until`, `color`. The coast comes from the map, so on islands a loose ring around them is enough. Only a border on land has to be followed. Draw one only if the story needs it. At most 3 |
| `"counters"` | a big number: `says`, `at`, `until`, and `to` with `unit` (counts up), or `since` (a real moment: shows the hours that have passed) |
| `"lines"`, `"notes"` | a line over the ground through a `path` of places; a small word at a `spot` |
| `"islands"` | an island the world map is too coarse for: `at`, `km` (width of the square), `is`: `atoll` or `volcano`, `rise` (how much higher than real), `parts` with `outline`, `lagoon`, `peaks` `[lat, lon, metres]`, and `towns`, `roads`, `pools`. At most 2 |
| `"light"`, `"lamps"`, `"glow"`, `"edge"`, `"clouds"`, `"moon"`, `"moonNear"`, `"captionAt"` | brightness, city lights, shine, the line of the front, clouds near islands, where the night light comes from, height of the captions |

**How to build it**

- First frame: the place itself, close, with something that already moves. No title, no fade in, no spinning globe.
- Every sentence is shown: name a place and be there. Two seconds without news are too long.
- Going far: first up, then across, then down. Give the camera a row for each, or it flies low over empty sea.
- Keep the plate, the thing it shows and the captions apart. The captions stand at 0.735 of the height; a plate between 0.13 and 0.62 is safe. Leave the lower fifth free.
- Between two short names in the voice give `"after": 0.5` to the line, so the eye can arrive.
- Last picture: everything the last sentence says, in one frame, still for two seconds.

**The voice** is one entry: `"voice": {"name": "af_heart", "speed": 1.0}`. Another Kokoro name, or your own recordings with `"files": "voice"` (`voice/01.wav`, one per line), and the film moves with it.
`"sounds"` says how to read a name, the captions keep the real spelling: `{"Kiritimati": "Kirissmus"}`. Listen to every name.

## 3. Plan, stills, film, check

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --plan                          # words with seconds, every clock with its zone, and what a viewer would mind
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --stills 0,4:+0.4,end-.6 --samples 6 --wide 1900 --out look.jpg
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --out film.mp4                 # stopped half-way? The same command goes on
$UV "${CLAUDE_SKILL_DIR}/scripts/check.py" film.mp4 --sheet sheet.jpg
```

`--plan` lists every clock the film shows. Compare each one with a second source (a world clock page) before you publish. Then look at one picture for every half second and three at full size.
`--minutes 2` stops after about two minutes and goes on at the next call. `--sound out.wav` makes only the sound.
On a laptop with a graphics card (RTX 4060) a film of 24 seconds takes about 4 minutes. Without one, make stills only.

## 4. Hand over

The path, the spoken words, every claim with its two sources, every time that is shown, and the weakest second. Say what is true and what is not:

- True: places, distances, the clocks and dates (from the time zone database), where it is day and night in that minute, how far apart things are.
- Made for the eye: land is raised about ten times too high, the air is thicker, the sea has a shine. City lights stand at 500 real cities, the small ones around them are scattered. The line of
  midnight is a smooth curve that crosses each **named** place in the right minute; between them real time zones jump in steps. Small islands are modelled from outlines, simplified.

Don't post anything.

## Where the map comes from

Coasts and lakes: Natural Earth. Relief: NOAA ETOPO1. Colours: NASA Blue Marble. All three are in the public domain. `scripts/bake.py` shows how `assets/map` was made from them. The list of cities was
written for this skill. Three.js is MIT (`assets/three/LICENSE`), the Inter typeface has the Open Font License (`fonts/OFL-Inter.txt`), the Kokoro voice is Apache 2.0.
