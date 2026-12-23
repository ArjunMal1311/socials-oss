---
name: storyboard-edit
description: Have Claude edit a raw talking-head clip end to end, storyboard first - it writes every line you say with what goes on screen and which tool makes it, you approve the table, then it renders the edit - text behind your head (person cut-out), word-timed captions, GitHub repo cards, prompt bars that type, icons Claude draws, a magazine-cover title, a warm grade with a before/after slider, a moody grade with a live grade panel, a recursive zoom with spin and blur, a 3x3 wall of reels downloaded with yt-dlp, whip pans, picture-in-picture and the storyboard itself as a card. Use when someone says "Claude edits my video", "edit this like the Claude-edited reels", "storyboard first", "text behind my head + captions + grade", or gives a talking-head clip and wants the full AI edit. Free tools only (faster-whisper, rembg, ffmpeg, HyperFrames, yt-dlp).
---

# storyboard-edit

Input: one raw talking-head clip (any size; centre-cropped to 9:16). Output: `<workdir>/out/final.mp4`, 1080x1920, 30 fps, -14 LUFS.

The rule this skill is built on: **before anything is edited, write the storyboard and agree on it with the person.** The storyboard is a table with one row per line they say: what is said, what is on screen, and which tool makes it. Nothing renders until they say yes.

## Setup (once)
```bash
cd <this skill folder>
python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt yt-dlp
```
Also needs `ffmpeg` and Node 22.19+ (HyperFrames runs through `npx hyperframes@latest`). The cut-out model (about 170 MB) downloads on first run to `~/.u2net/`.

## Steps
1. **Transcribe and draft:** run `scripts/run.sh plan <clip> <workdir>`.
   - It writes `assets/words.json` (every word, with its index and times) and a first `storyboard.json` with one row per sentence and nothing on screen yet but captions.
   - Fix misheard words in `assets/words.json` by index; names are the usual misses. Set `MODEL=small.en` for a better transcript.
2. **Write the storyboard. This is your job, and it decides how good the edit is.** Fill each row's `show` list from the menu below.
   - Put one idea on screen per line, on the word it's about: a tool name gets its repo card or icon, "behind my head" gets the behind-head words, a colour change gets a grade.
   - Leave some rows as captions only, so the effects land.
   - Put cards in the top third and captions at 61% of the height. Keep the bottom 20% clear, because Instagram covers it.
   - Re-print the table with `scripts/run.sh board <workdir>` (writes `storyboard.md`).
3. **Show `storyboard.md` to the person and wait for a yes.** Change rows until they agree. Don't render before that.
4. **Fetch assets:** `scripts/run.sh assets <workdir>`. This step:
   - gets repo cards (stars and forks) from the GitHub API
   - downloads the wall reels with yt-dlp, which handles Instagram, TikTok, YouTube and most sites (public posts only)
   - copies icons, screenshots and clips into `assets/`
5. **Render:** `scripts/run.sh render <clip> <workdir>`.
   - It cuts the pauses, grades, cuts out the speaker on the rows that need it, builds `index.html` and renders it with HyperFrames.
   - A 35 s clip takes about 6-10 minutes on a CPU.
6. **Check** `<workdir>/out/sheet.jpg` (one frame a second), plus a frame inside every row that has an effect:
   - Words behind the head should be partly covered by the head, not floating above it.
   - Cards shouldn't cover the face for more than a moment.
   - Nothing should sit in the bottom 20%.

## The menu (`show` items)
Every item can take `"at": <word index>` to start on that word (default: the row's first word) and `"dur": <seconds>` (default: to the end of the row).

| type | fields | what it does | in the reel it copies |
|---|---|---|---|
| `behind` | `text` (`\n` splits 2 lines), `style`: `solid` / `outline` / `serif`, optional `colors` per line | Big words behind the speaker's head; the head covers the bottom of them | rembg (person segmentation) + HyperFrames, in place of Remotion |
| `cutout` | - | Speaker on a checkerboard, so the viewer sees the cut-out itself | the segmentation-model beat |
| `repo` | `repo`: `owner/name` | GitHub card: name, Public, description, stars, forks (live numbers) | the openai/whisper and yt-dlp cards |
| `icons` | `files`: SVG/PNG paths, `cross`: true to strike them out, `label` | Icons pop in one by one; a big label next to them makes a tool badge ("FFmpeg") | "ask Claude to draw these as vector graphics" (write the SVGs yourself) |
| `prompt` | `text` | A chat prompt bar types the prompt, then the send button presses | the prompt bars |
| `magazine` | `masthead`, `cover`, optional `kicker`, `issue`, `barcode` | Magazine cover: serif masthead behind the head, cover line, issue line, frame, barcode | the magazine cut |
| `image` | `file` | A screenshot card drops in at the top (a real editor timeline beats a mock-up) | the editor timeline |
| `pip` | `file` | Another clip plays in a big corner card, then shrinks to a thumbnail | the pause-and-play breakdown layout |
| `zoom` | - | The shot shrinks into a picture of itself 3 levels deep, then pushes through with a spin and blur | the recursive zoom |
| `wall` | `reels`: up to 8 URLs or files | 3x3 wall: the shot shrinks into the centre tile, 8 reels pop in around it one per frame | the 3x3 wall of reels |
| `doc` | - | This storyboard as a white doc card that scrolls | the storyboard reveal |

Row-level fields:
- `grade`: `warm` or `moody`. A grade stays on until another row changes it.
- `slider: true`: on a `grade` row, shows the grade with a before/after wipe.
- `panel: true`: on a `grade` row, shows a grade panel whose tone curve and sliders move while the grade comes on. The values are Highlights -35, Blacks +12, Saturation -15, Vignette -40.
- `punch: true`: zooms the row in 12%.
- `whip: true`: adds a whip-pan blur into the row.
- `captions: false`: turns captions off on that row.
- `hl`: word indexes to highlight in red in the captions.

Top-level: `max_gap` (pauses longer than this are cut; default 0.4 s) and `speed` (default 1.0).

## How the look works
- **Captions:** 1-3 words at a time, white Inter Bold with a soft shadow and no box. The reel's own advice is to "lose the green box". They break at punctuation and pauses.
- **Behind-head words:** measured from the cut-out mask on that row, so the text sits on the head whatever the framing.
- **Grades** are done in numpy, the same operations the reel does in FFmpeg:
  - warm: colour balance toward red/yellow, a touch of contrast
  - moody: lift the blacks, pull the highlights down, saturation -15%, soft vignette
- **The cut-out (rembg `u2net_human_seg`)** only runs on rows with `behind`, `magazine` or `cutout`, so the other rows render fast.

## Limits
- The cut-out is trusted for the head and shoulders. Hair the same colour as the wall can leave a halo.
- `zoom` and `wall` replay the row's own shot. They need rows of at least 1.5 s.
- `wall` reels are cut to 4 s and are silent. yt-dlp only gets public posts, so credit the creators whose reels you show.
- Runs on the CPU. Clips over 60 s with many cut-out rows take 15 minutes or more.

## Licences
- Code: Apache 2.0 (this repo's `LICENSE`).
- Fonts: Inter, Playfair Display and Instrument Serif, all SIL OFL 1.1 (`fonts/OFL-*.txt`).
- Tools: rembg (MIT), faster-whisper (MIT), yt-dlp (Unlicense), HyperFrames (see its licence).
