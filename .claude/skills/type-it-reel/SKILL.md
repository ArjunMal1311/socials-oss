---
name: type-it-reel
description: Make a "type it, get it" reel - a phone types a slash command, the animation it makes grows to fill the screen, three times in a row, then a "Comment KEYWORD" card - with an ElevenLabs voice, tap and whoosh sounds and music, all timed to the voice. Use to turn paper-collage, flat-glow or storybook scenes into a finished reel, or when someone sends a reel where a command is typed on a phone and asks for one like it.
---

# type-it-reel: a command typed on a phone, and what it makes

Input: one to four scenes from the `paper-collage`, `flat-glow` and `storybook` skills (keep those folders next to this one).
Output: a 1080x1920, 60 fps MP4 at -14 LUFS, about 30 seconds with three scenes.

## 0. Setup check

`python3 "${CLAUDE_SKILL_DIR}/scripts/render.py" --check` must say `"ready": true`. It needs Playwright, Google Chrome (or its
Chromium) and ffmpeg. The voice, effects and music need `ELEVENLABS_API_KEY` with text to speech and sound effects allowed.

## 1. Make the scenes

One per command, with the style's own skill. Check each on its own first; use topics with a question people already ask.

## 2. Write reel.json

Copy `examples/three-styles.json` next to your scenes. Paths are relative to that file.

- **`segments`**: `scene`, `command`, `topic`, `desc` (small line under the suggestion), `label` (over the animation), `show`
  (seconds the animation stays; at least 0.3 s after its last beat) and `say`.
- **`say`** follows one shape: "Type slash <command>, <topic>, and you get this." The keys are typed while the voice says the
  words, and the card opens on the last word. Write the command in the voice line the way it is said ("paper collage").
- **`close`** must contain the `keyword`. `offer` is the line under it. Only offer something that really exists.
- **`handle`**, **`series`** (small chip at the top left), **`follow`**.
- **`voice`**: `id` (an ElevenLabs voice), `speed` 0.7 to 1.2. Default voice: Liam. Never clone the voice of the reel you are following.
- **`effects`**, **`music`**: the prompts; `gain` in dB. Every cue name in a scene should have an effect here.

## 3. Look, then render

```bash
cd "${CLAUDE_SKILL_DIR}"
python3 scripts/reel.py /path/reel.json --sheet /path/sheet.jpg
python3 scripts/reel.py /path/reel.json --out /path/reel.mp4
```

The sheet already needs the voice (its word times drive the typing), so say the cost first: about 250 characters of voice, and
with the first full render about 45 seconds of sound effects and music. Both are cached; a second run costs nothing.
Only the sound changed? Add `--picture /path/reel.mp4` to keep the picture. Another voice: `--voice <id>` (the reel is timed to it again).

## 4. Check before handing over

- The sheet: no text cut off, each animation finished before its cut, the comment card readable.
- Transcribe the MP4 and compare it with the voice lines.
- The last line `sound:` says about -14 LUFS and a peak under -1 dBTP.

## Rules

- Follow a reel's format, never its artwork, logo, handle, series name or voice.
- Do not post it for the user; hand over the file.

## Licences

Code: Apache 2.0 (this repo's `LICENSE`). Fonts: Inter, JetBrains Mono and EB Garamond, SIL OFL 1.1 (`fonts/OFL-*.txt`). ElevenLabs sound follows the terms of
your own ElevenLabs plan.
