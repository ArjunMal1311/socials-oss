---
name: news-map
description: Turns a headline into a finished vertical news map film with a voice - a satellite map seen from above, countries filled with their flag, a camera that dives and whips from place to place, paper strips with the claims of each side, glowing words and arrows, a wall calendar, planes, ships, smoke, a "But why?" card, captions and tense music, all made on your computer. Use for "/news-map this headline", "a news map video about ...", "explain this conflict on a map", "one of those satellite map news videos". Checks every fact in two sources and says who claims what. No map service, no footage, no paid API and no AI video.
---

# /news-map: the headline on a satellite map

```
┌──────────────────────┐
│ ┌──────────────────┐ │  paper strips: what each side says
│ │ Washington: ...  │ │
│ └──────────────────┘ │
│  ★★★▒▒▒▒▒▒▒▒▒▒▒▒▒    │  a country in its flag, cut along the real coast
│  ★★★▒▒▒┌──────┐▒     │
│        │  28  │      │  something that stands on the map and throws a shadow
│        └──────┘  ▄▄  │
│      "captions"      │  two to four words with the voice
│  ~ ~ ~ sea ~ ~ ~     │
└──────────────────────┘
```

Input: a headline. Output: `film.mp4`, 1080x1920, 30 fps, 20 to 30 seconds, with sound. You write one scene file. The map, the coasts, the camera, the voice, the captions and the sound are already here.

## 0. Setup check

```bash
UV="uv run --no-project --with playwright --with numpy --with scipy --with pillow --with kokoro-onnx --with faster-whisper python"
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" --ready
$UV "${CLAUDE_SKILL_DIR}/scripts/sound.py" --get-voice     # once, 340 MB, only if "voice" is false
```

`"ready": true` means go. It also needs ffmpeg and Google Chrome (or `python3 -m playwright install chromium`). `${CLAUDE_SKILL_DIR}` is this skill's folder. Work in a folder of your own, not in the skill.

## 1. Facts first

1. Search the news for the headline and open the pages. A search result is not a source.
2. Write down who, what, where, when and every number. Each one needs **two good sources** that don't copy each other. One source only: leave it out.
3. **Who says it?** In a conflict most sentences are claims. "Washington says", "Cuba says". What only one side says is never told as a fact, also not on a strip or in a glowing word.
4. People were hurt or killed: say it plainly, with who counted. No cheering words, no explosion sounds, nothing gory. There are none in this skill.
5. Search once more right before you publish. News grows old in hours, so say the date in the film.
6. Put each claim into `"facts"`: `{"claim": "...", "who": "the US says", "from": ["https://...", "https://..."]}`. Show the user the words and the sources before you make pictures.

**The words.** 60 to 90 words, seven or so lines. The first sentence is the news, in ten words. Then what happened, then what each side says, then a short "But why?", then the reasons, the newest step, and a last question
that is really open. Short main clauses. No "follow for more". No sentences copied from a newspaper.

## 2. The scene file

Copy `examples/cuba-strike.json` and change it. One row is one thing on the map.

**When.** Seconds, or a spoken word: `"cuba"`, `"cuba+0.3"`, `"5:off"` (the word in line 5), `"5:"` (line 5 starts), `"5:end"`, `"end"`. The picture stays on the voice when you change a sentence.
**Where.** `[latitude, longitude]`, or a name from `"places"`. `"shift": [right, up]` moves a thing on the picture, 1 is the width of the picture. `size` is counted in widths of the picture too.
**Captions.** They break by themselves into two to four words. A `|` in a spoken line sets the breaks by hand. They step aside for labels. Written one way, said another: `"voice": {"sounds": {"28": "twenty-eighth"}}`.

| | |
|---|---|
| `"camera"` | rows of `at` and what changes: `look` (a place), `wide` (how many degrees of the map fill the width: 60 a continent, 20 a country, 5 a city and its coast), `tilt` (0 straight down, 35 leans back), `turn`. Two rows close together make a dive or a whip, two far apart a slow drift. It never stands still |
| `"flags"` | `{"is": "cuba", "at": ...}`: the country in its flag, it slams in. At 0 it is there from the start. Ready: see `assets/countries.json`. Another country: `"parts": [{"of": [[lat, lon] inside each piece of land], "border": [[lat, lon], ...]}]`, the border drawn from corner points, its sea side may run far out. A flag that isn't drawn here: `"is": {"stripes": ["#...", "#..."], "way": "across"}` |
| `"islands"` | `{"at": [lat, lon], "km": 560}`: the area the camera comes close to. It gets light shallow water and a fine coast. One in a film |
| `"strips"` | paper with your own sentence, 12 words at most: `spot`, `says`, `size`, `color` white, black or red, `turn`, `side` (where it flies in from). Words between `*stars*` are marked. Several with the same `spot` and different `shift` make a stack |
| `"flyers"` | a strip that flies across: `spot`, `from` and `to` (both as shifts), `until` |
| `"calendars"` | a wall calendar: `leaves` of `top`, `big`, `low`; a leaf that `goes` is torn off, one with `cross` is crossed out |
| `"words"` | big letters that drop in one by one: `style` `glow` (with a `tone`) or `block` (white on red) |
| `"arrows"` | a glowing arrow `from` a place `to` a place, `bow` to the left or right |
| `"movers"` | `is` plane, jet, ship or warship, `from`, `to`, `until` |
| `"smokes"` | smoke over a `spot`, `fire` 0 to 1 at its foot. Only where reporters saw it |
| `"lines"` | a glowing line along a `path`: a front, a border, a ring around an island |
| `"chips"` | a small white label with capitals. `dot: false` leaves out the point |
| `"titles"` | the map goes out of focus and one short question stands in front of it |
| `"hits"` | moments at which the picture shakes a little; flags do it by themselves |
| `"captionAt"` | how high the captions stand, 0.752 at first. Rows of `[when, height]` when something lies there |

**Voice.** Kokoro's `am_michael` by default. Your own: `film.py scene.json --voice take.wav`, one recording of all lines, or a folder with one file for each. `"voice": {"speed": 1.1}` makes a slow reader quicker.

## 3. Look, then make the film

```bash
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --plan                              # words with their seconds, and what a viewer would mind
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --stills 0,2:jets,end-1 --out look.jpg
$UV "${CLAUDE_SKILL_DIR}/scripts/film.py" scene.json --out film.mp4                      # 2 to 4 minutes with a graphics card; stopped? run it again, it goes on
$UV "${CLAUDE_SKILL_DIR}/scripts/check.py" film.mp4 --sheet look.jpg
```

Look at one still for every line at full size, then ask:

1. Is something new on the picture every one to two seconds?
2. Can every strip be read in the time it is there? Does anything cover it?
3. Do the captions stand free: not on a label, not on a small coloured island? Move the camera a little north or south, that is easier than moving the caption.
4. Is the first picture already the news: flags, something that flies?
5. Would both sides agree that the film says correctly what they said?

## 4. What it can't do

Borders come from a few corner points, good at the size of a country, not at the size of a street. The satellite picture has 15 points for a degree, so come no closer than about 4 degrees. Four flags are drawn, others only
as stripes. It draws no faces and takes no photos: for a person, use a strip with what they said.

## Files

`scripts/film.py` words to seconds, pieces to a film. `scripts/sound.py` voice, music, noises. `scripts/check.py` looks at the finished film. `scripts/bake.py` traces the coasts, only needed for another map picture.
`assets/map.js` the ground and the flags, `assets/things.js` what flies and glows, `assets/draw.js` everything drawn by hand, `assets/lens.js` light, blur and film.

Map picture: NASA Blue Marble, public domain. Lakes: Natural Earth, public domain. three.js: MIT, in `assets/three/`. Fonts: SIL Open Font License, in `fonts/`. The voice Kokoro: Apache 2.0.
