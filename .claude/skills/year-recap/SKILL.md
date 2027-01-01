---
name: year-recap
description: Turn a folder of someone's own photos and videos into the "2026 recap" edit that creators sell as a VN or CapCut template - the person from behind with the year glowing on their back, walking down a street or standing in front of a real moving lake, their clips flying past the camera like a tunnel of memories, one clip rushing in when the song opens up, 40 to 50 moments full screen on the beat, and back to them with a last line. Claude looks through the folder, finds the liveliest seconds, writes the whole plan itself, checks that nothing stands still, and renders 60 fps with ffmpeg and Python, no editing app and no template. Works with thousands of files, WhatsApp videos, HDR phone clips, motion and live photos, with its own sound or timed to a song. Use for "/year-recap <folder>", a year recap, 2026 in pictures, a birthday, trip or month recap, a recap for a friend, or "make this recap template with my photos". Vertical, 4:5, square and 4:3.
---

# /year-recap: your year around you

Input: a folder of photos and videos. Output: `<work>/out/recap.mp4`, 28 seconds, 60 fps, with sound. The folder is only read, never changed.
About 10 minutes of the computer's time for 60 videos, 20 for a few thousand files, plus your looking.

## 0. Start

```bash
PY="uv run --no-project --with pillow --with pillow-heif --with numpy --with opencv-python-headless python"
S="${CLAUDE_SKILL_DIR}/scripts"          # this skill's folder
$PY "$S/recap.py" check
```

`"ready": true` means go. Without `uv`: `python3 -m pip install pillow pillow-heif numpy opencv-python-headless` and `PY=python3`. It also needs ffmpeg.
Choose a new work folder (`<work>`) with about 2 GB free, outside the photo folder and outside any repo. Run one heavy step at a time: a render uses the whole computer.

Ask in one short message, and go on with what you get:

1. Where are the photos and videos? (Unpack a zip first. Several folders are fine.)
2. Which song, and do you have the file? Without one the skill makes its own sound, or they add a song in Instagram or TikTok afterwards.
3. Is there a photo or clip of you **from behind**? Anything or anyone that must **not** be in it?

Tell them once: the video is made on their computer, but you look at small versions of their pictures to choose.

## 1. Look through the folder

```bash
$PY "$S/index.py" scan "<folder>" ["<another folder>"] <work>
$PY "$S/moves.py" <work>                                                       # the seconds with the most movement
$PY "$S/index.py" sheets <work> --name vid                                     # every video, 108 on a sheet
$PY "$S/index.py" sheets <work> --kind p --camera --best 2 --name photo        # the 2 sharpest photos of every outing
```

Then **look at every sheet** in `<work>/sheets`. On the `moves` sheets every clip has three frames of a lively second, `m` for how much moves and `j` for how much the camera shakes.
Each picture has a number (`v0123`, `p0456`). `--camera` leaves out what came in through chats, `--month 01,02` narrows it down.
New files later? Scan again with all folders: what has a number keeps it.

```bash
$PY "$S/index.py" look <work> v0123 p0456     # ten frames of each with their seconds, plus date and rough place
```

## 2. The opening: the person from behind

This one picture decides whether the video works. The person is from behind or turned away, whole or nearly whole, with quiet space around them. Three ways, best first:

| What they have | How | Section |
|---|---|---|
| A clip in which they **walk away** from the camera, 14 seconds or two parts of 7 | `follow`: they stay under the year while the street moves | "They walk" |
| A photo or short clip from behind, and another clip from the **same place** | cut them out and put the clip behind them | "Something moves behind them" |
| Only a photo | a slow zoom; it is the weakest, so ask for ten seconds of video first | `"hero": {"id": "p2210", "still": true, ...}` |

**Be sure it is them.** A folder is full of friends and strangers from behind. Find out what they wore that day from a selfie of the same hour, and watch the whole clip, not one
frame. (The best back shot in our first folder was a fisherman.) **Show the user two to four choices with numbers and let them pick**, before you render anything. Nobody from behind?
Ask them to film ten seconds: phone on something steady, walk away from it.

## 3. The first plan

```bash
$PY "$S/draft.py" <work> --hero v0043 --not v0017,p0031                                          # with its own sound
$PY "$S/draft.py" <work> --hero v0043 --not v0017 --song song.mp3 --song-from 42.5 --drop 6.5    # timed to a song
```

It writes `<work>/plan.json`: 60 tiles from the whole year in the order of the dates, and 40 to 50 full-screen moments whose lengths add up to the beats there are. `--not` is kept as
`never`: the plan stops when one of them slips back in. `--seconds 13` makes a short one.
**A draft knows where most happens, not who is in it.** Set the hero (section 5), then look at every moment:

```bash
$PY "$S/recap.py" moments <work>    # <work>/moments.jpg: every full-screen moment with a number, as it will be cut
```

## 4. Make it theirs

Swap moments in `plan.json` until every one is worth a full screen. This is the part people watch twice.

- **Friends and faces first.** Half of the moments with people: somebody laughs, the glasses touch, a hug, a dance. The person's own face in 5 to 8. Places, food, roads and animals between them.
- **Videos, not photos, fill the screen,** joined by hard cuts on the beat. That is what makes it feel alive. Photos only fly past as small tiles.
- **The best second of a clip,** not its start: `look` shows the seconds. `"focus": 0.3` moves the crop when a face is cut off.
- **Every kind of day.** Not two of the same evening in a row, and a clip twice at most.
- **Long and short:** `hold` 0.5 for most, 1 for a face or a laugh, 1.5 to 3 for the first, the happiest and the last. The holds have to add up; if they do not, the error says how many
  beats there are. Put fireworks or the biggest moment where the song swells a second time.
- **The first moment is the rush:** it comes out of the year and fills the screen. Take something that moves forward: a bike, a boat, a road.
- **End on friends:** wide clips of a group on top of each other: `{"id": "v0418", "hold": 3, "stack": ["v0756", "v0143"]}`.
- **Leave out**, unless the user asks for it: documents, tickets, screens with messages, screen recordings, work screens and client names, addresses, anything medical, bare skin, children,
  and people who are clearly upset or drunk. **Look at every moment big:** a toilet behind a mirror selfie, a cemetery sign and number plates were hidden in small tiles.
- **The last line** (`closing`): offer four or five short ones as text and let them choose. A year is not always a thank-you: "okay, next.", "still here", the name of a city.

When the user wants something out, show the board with numbers and what would come in, then render. Say how many moments show other people's faces, so that they can ask them.

## 5. The plan

```json
{"text": "2026", "shape": "9:16", "seconds": 28, "ending": 6, "fade": 2.5, "counter": true, "closing": "thank you", "never": ["v0017"],
 "hero": {"id": "p2210", "still": true, "back": [0.36, 0.48], "zoom": [1.41, 1.56], "grade": "teal"},
 "year": {"at": [0.5, 0.46], "width": 0.33},
 "clips": [{"id": "v1093", "from": 1.2, "focus": 0.35, "title": "Lisbon"}, {"id": "v1007", "from": 4, "upright": true}, {"id": "p0025", "still": true}],
 "moments": [{"id": "v0808", "from": 2.4, "hold": 1.5}, {"id": "v0073", "from": 6, "hold": 1}]}
```

**The hero**

- `back`: the point between the shoulders, as a share of the picture's width and height. It stays under the year while the camera moves in.
- `zoom`: start and end; 1 fills the frame. The person should be about half the height. Zoom in until `back` can sit in the middle.
- `grade`: `teal` (daylight by water, grass, sky), `night` (dark rooms), `dusk`, `warm`, `bright` (its own colours, lifted: a clip by lamplight), `none`. `from` for a clip; `"sound": true` keeps its sound.
- `edges`: how dark the corners get, 1 by default. For a **bright** picture use 0.2 together with `"dim": 0.92` and grade `bright` or `none`, and put the year on something dark: a shirt, not the sky.
- `shade`: 0 to 1, a soft shadow behind the year and the small line. About 0.6 when they sit on a printed shirt or anything busy.

**A clip** in `clips` or `moments`

- `from` in seconds; `focus` 0 to 1, which part stays (0 the top or left); `speed` 0.25 to 8: a road at night, clouds or a boat get 2 to 4; `"still": true` uses the photo, not the clip in it.
- `"upright": true` in `clips` for faces, or the wide tile cuts off a chin.
- `"turn": "left"`, `"right"` or `"over"` when it was filmed sideways: faces must stand upright on `moments.jpg`.
- `title`: on 3 to 5 tiles, one or two words: a real place, a festival, a thing they did. `style` is `brush`, `serif` or `poster`; `title_at` `[0.5, 0.2]` moves it off a face. Name a place
  only when `look` or the user tells you where it was.
- `in`: only when there are too few videos and a **photo** has to fill the screen: `left`, `right`, `up`, `down`, `zoom` or `spin` swings it in, with `"hold": 1`. It looks like an effect:
  rarely, and never on a clip.

**The whole video**

- `counter`: the day of the year under the year, from the real dates. `closing`: the line that takes its place at the end; a list of two shows them one after the other.
- `ending`: how long the person stays at the end. 6 lets the song breathe out, and `fade` is how long it gets quiet. Shorter than 3 feels cut off.
- `dim`: how dark the background gets behind the tiles (0.52). `seed`: another number gives another arrangement. `text` can be anything short: "24", "Bali".
- Without `moments`, `flash` sets the seconds per full-screen moment. **Short ones flicker.** Tell the user, and use holds of 1 or more for people who are sensitive to flashing light.

### They walk

```bash
$PY "$S/follow.py" grid  <work> v0043 --at 18                          # a second in which the back is easy to see
$PY "$S/follow.py" track <work> v0043 --at 18 --box .40,.37,.67,.58    # left, top, right, bottom, read from the grid
```

The box goes around the back of what they wear, without the head and the arms; a print or stripes help. It prints where they can be followed, and `follow.jpg` shows green boxes where it holds.

```json
"hero": {"id": "v0043", "grade": "bright", "edges": 0.2, "shade": 0.6, "follow": {"at": 18, "box": [0.40, 0.37, 0.67, 0.58], "from": 16.4, "end": 4.4}}, "dim": 0.92
```

- `from`: where the opening starts; it needs about 7 seconds. Take the stretch with the most colour. Without `end`, the 6 seconds **before** it are the ending, and the video loops without a cut.
- `end`: another stretch for the ending, when those seconds are not good. It melts into the beginning.
- `zoom` (1.24): the room for following. Raise it when they drift out of the middle. `back`: the point that stays under the year, when it should not be the top of the box.

### Something moves behind them

Cut the person out and put a clip behind them, **from the same place and best from the same hour**: the water with a boat, clouds, a street, waves. It has to be steady and long enough:
the error says how many seconds are missing. Do not put somebody in a place where they never were.

```json
"hero": {"id": "p2210", "still": true, "back": [0.36, 0.48], "zoom": [1.41, 1.56], "grade": "dusk",
         "keep": [[[0.33, 0.40], [0.37, 0.41], [0.40, 0.55], [0.38, 0.72], [0.33, 0.72]], [[0, 0.74], [1, 0.55], [1, 1], [0, 1]]],
         "drop": [[[0, 0.3], [0.28, 0.4], [0.28, 0.6], [0, 0.7]], [[0.45, 0.42], [0.7, 0.42], [0.7, 0.55], [0.45, 0.6]]],
         "behind": {"id": "v1200", "from": 3.6, "speed": 1.4, "size": 0.82, "at": [-0.01, 0.08], "grade": "sunset"}}
```

```bash
$PY "$S/cutout.py" grid <work>    # the photo with a grid, to read the points from
$PY "$S/cutout.py" cut <work>     # the cut on green, whole and close: look at it, move points, repeat
```

- `keep`: rough shapes of what is surely in front, the person and the ground they stand on, a tree. `drop`: what is surely behind, sky and water. Stay a little inside the
  edges; hair, glasses, fingers and leaves are found from the colours. Something eaten? Add it to `keep`. Old sky left? Add it to `drop`.
- `size`: how wide the clip is, as a share of the photo's width. `at`: where its top left corner goes. Put its horizon where the photo's was, and keep what does not belong there outside the frame.
- `grade` gives the clip its own colours: `sunset` when the sun is low, otherwise the same as the person.

### Sound

- **Without any setting** the skill makes its own: a pop for every tile, warm chords that open up, a rush of air. Nobody has to be credited.
- **With a song file:** choose a part that is quiet for about 6 seconds and then opens. The printed line says at which second "the screen is full": it is only right when the song opens there.
  Otherwise set `drop` (the second of the video), and for a song that swells without a clear beat also `bpm` and `beat_from` (the second of one beat).
- **To post with a song from Instagram or TikTok,** use the `-no-song.mp4` that is written next to it: only the pops and the rush. The user adds the song in the app, where it is licensed,
  and moves it until it opens up as the clip fills the screen. Tell them that second.

## 6. Render and check

```bash
$PY "$S/recap.py" frames <work>    # six pictures of the video side by side: the opening, the tiles, the rush, the end
$PY "$S/recap.py" render <work>    # one to two minutes
$PY "$S/recap.py" alive <work>     # how much moves in every moment, and the numbers of those that stand still
$PY "$S/recap.py" sound <work>     # only its own sound again, 5 seconds
```

Every command takes the name of another plan in the work folder at the end: `render <work> friend.json`. Set `"name"` in it, or it writes over the first video.

1. `alive` must say `"alive": true`: at least 40 in the middle and nothing that stands still. Swap the numbers it names, or take another second of the same clip.
2. The person is easy to see at the start and at the end, the year sits on the back, and the small line can be read.
3. With `behind`: no light rim around the person, nothing of the old background left. With `follow`: they stay in the middle.
4. 15 to 25 tiles at the same time, and no title on a face.
5. In the full-screen part no head is cut off and nothing is a blur, a wall or an empty road.

You cannot hear the sound: tell the user to listen once. Then give them the file with its full path, say which opening you chose and how many moments show other people, and offer to swap
any of them by number.

## How the look works

Taken from nine recap reels of this kind, compared frame by frame, and from what the first people changed in theirs:

- **Depth.** Tiles are born small near the middle and fly past the camera, the near ones faster. Tiles that only sit there feel flat.
- **Full from the start.** 14 tiles in the first second, each a white card that clears in 0.35 s. Then a steady stream.
- **One big moment on the song.** Where it opens up, the camera speeds up and one clip fills the screen.
- **Then the moments, full screen,** on the beat, one or two to a beat, so that the movement can be seen.
- **Nothing stands still.** The place behind the person moves, every tile is a clip, and the eye notices a photo at once.
- **A quiet end:** the first picture again, a few words, and the song plays on. So the video loops.

The year is heavy and tight, a third of the width, white with two glows. It never moves, and everything flies away from it, so nothing covers it.

**The first style** still exists: a plan with `"tiles"` (13 lists of 3 clips; 12 in 4:3 and 1:1) keeps every tile in its place and changes the clip inside. It is calmer, needs
fewer clips and takes 8.5 seconds. `examples/wall.json` and `examples/tunnel.json` are complete plans.

## Licences

- **Code:** Apache 2.0 (this repo's `LICENSE`).
- **Sound:** made by this skill's own code, no samples and no song.
- **Fonts:** Inter, Kaushan Script, Instrument Serif and Anton, SIL OFL 1.1 (`fonts/OFL-*.txt`).
- **Tools:** ffmpeg, OpenCV (Apache 2.0), Pillow (MIT-CMU), pillow-heif (BSD), NumPy (BSD).
