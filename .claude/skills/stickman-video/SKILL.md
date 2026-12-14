---
name: stickman-video
description: Make a whiteboard stickman explainer video from a socials idea or script, end to end - pick the idea, write the script, turn it into a brief, then draw, voice and render it with the bundled directing-stickman-videos skill. Use when the user asks for a stickman video, a whiteboard animation, a stick figure explainer, or to turn a script into a video without filming.
---

# Stickman video from a socials script

This skill is not part of socials; it uses socials' scripts. socials writes the script. The bundled skill `.claude/skills/directing-stickman-videos` draws, voices and captions it on
this machine. That skill is by its authors at https://github.com/doorlessai/stickman-video-director (MIT, see its LICENSE
and VENDORED.md). The bundled copy carries style **B9 Whiteboard Animation**. Never publish the video: hand the user the file.

## 0. Costs first

State these before you start, and the real numbers after (see "Costs" in CLAUDE.md):
- script: one model call through the configured provider; `socials costs` shows it after.
- brief (`scripts/make_brief.py` in this skill): nothing.
- video: the voice (edge-tts) and the B9 renderer need no paid API. The cost is this agent session, which does the drawing.
  Tested 23-24 s reels took 6-8 minutes and 38-44 turns. That was about 2.4M cached tokens read and 37k written, about $2
  at API prices. On a Claude plan it is plan usage, not a bill.

## 1. Set up once

If `.claude/skills/stickman-video/.venv` or `.claude/skills/directing-stickman-videos/node_modules` is missing, run
`bash .claude/skills/stickman-video/scripts/setup.sh`. It needs uv, Node 20+ and ffmpeg, and prints what is missing. It
keeps this skill's own Python environment (edge-tts, pillow, numpy), apart from socials'. Run every command of the
bundled skill through `.claude/skills/stickman-video/scripts/run.sh` (for example `run.sh node scripts/edge-tts-narrate.mjs
...`), so its `python3` has those packages.

## 2. Get a script

The profile must be ready first: `socials profile check` prints `ready` (see "Set up a profile" in CLAUDE.md).
- **The user gave an idea id.** If it has no script yet, write one with the write-script skill, or run
  `uv run socials instagram <p> script <idea-id>`.
- **"the next idea".** Run `uv run socials instagram <p> review --status all` and take the top `accepted` or `new` idea.
  Then do as above.
- **The user pasted their own script.** Save it as JSON with `hook`, `beats` and `close` in `tmp/scripts/`, and use
  `--file` below. Keep their words unchanged.

A stickman video is narrated, so keep the script's spoken lines. Lines like `[screen: ...]` become drawing notes.

## 3. Make the brief

```
uv run python .claude/skills/stickman-video/scripts/make_brief.py <p> <idea-id>   # or: <p> --file tmp/scripts/<x>.json
    [--ratio 9:16] [--language English] [--unattended]
```

It writes `tmp/stickman/<id>/brief.md` and `narration.txt`, and prints the length. Show the user the narration.

## 4. Render

Follow the `directing-stickman-videos` skill (its SKILL.md and `references/b9-live-sketch.md`). Use the brief as the
request and work in `tmp/stickman/<id>/`. The result is `tmp/stickman/<id>/out/final.mp4`, with `NOTES.md` beside it.

Two exceptions to that skill's defaults:
- **Music.** Its B9 default, Tiptoes by Myuu, is not in the bundle and cannot be downloaded unattended. Use a track from
  the bundled library: `.claude/skills/stickman-video/scripts/run.sh node .claude/skills/directing-stickman-videos/scripts/audio-library.mjs list --kind music`.
  Easy Lemon is warm and voiceover-friendly. Put its attribution in the report, because CC BY needs it in the caption.
- **Other styles.** Another style needs the full skill from its repo in place of the bundled folder. Say so; do not
  fake a style.

Report the skill's own checks: stroke schedule, frame review and loudness. Say what it could not check: watching and
listening at normal speed is the user's job.

## 5. Report

Give the video path, length and style, the music credit line, and the costs from step 0 with the real numbers. Never post it.
