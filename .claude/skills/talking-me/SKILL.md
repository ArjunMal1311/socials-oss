---
name: talking-me
description: Makes a clip of you say new words. You give one old clip where your face is visible and type a sentence; the lips, teeth and jaw are redrawn to match a voice made on your computer or your own recording, with captions, and next to the real clip as proof if you want. Use for "/talking-me", "make me say this", "an avatar of me", "a talking head without filming", "like HeyGen but free", "new words for an old clip", or fixing a sentence you said wrong. Everything runs on your own computer with an Nvidia card, no subscription.
---

# /talking-me: type it, and you say it

```
┌─────────────┬─────────────┐
│ Typed       │ Real me     │   --look pair   new words next to the real clip, 1920x1080
│   (•‿•)     │   (•_•)     │   --look full   only you, 1080x1920
│    ▀▀       │    ▀▀       │   --look wide   only you, 1920x1080
│        "captions"         │
└───────────────────────────┘
```

Input: a clip of a face and the words. Output: a film with sound and captions. The head, hands and room stay as they were filmed; only the mouth and jaw are new.

## 0. Whose face

Only the user's own face, or somebody who said yes to these exact words. Ask when the clip isn't clearly the user. Never a public person, never somebody else's words put into
their mouth, never anyone under 18. The small sign "AI lips and voice" stays on, or the user says it in the post. Refuse the rest and say why in one line.

## 1. Setup, once

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/setup.py" --ready
```

`"ready": true` means go. If not, tell the user what is missing and how big it is (about 2.3 GB of model files from Hugging Face and 3 GB of Python packages, one folder that can
be deleted), wait for a yes, then run `--install`. It needs an Nvidia card (2 GB of its memory are used), ffmpeg, uv and git. Tested on Linux.

```bash
TALK="uv run --no-project --with kokoro-onnx --with soundfile --with faster-whisper --with pillow python ${CLAUDE_SKILL_DIR}/scripts/talk.py"
$TALK --get-voice      # 340 MB, only if the user has no recording of the words
```

## 2. The clip

- One face, bigger than a third of the picture's height, no hand or microphone in front of the mouth, no cuts. As long as the new words, better a second more.
- Look at a sheet of frames and take the calmest part where the face looks at the camera: `--from <second>`. A clip where the person already talks looks more alive than a photo.
- Turned far to the side, dark, or a very fast head: the mouth gets soft. Say so before you render.

## 3. The words

- About 2.5 words a second. 25 to 40 words are a good short.
- Write how people talk. Numbers as words. First sentence: the surprise.
- The user's own recording (`--voice`) sounds more like them than any made voice. Offer it once.

```bash
$TALK me.mp4 --text words.txt --from 56 --look pair --plan     # seconds, captions, problems
$TALK me.mp4 --text words.txt --from 56 --look pair --out talking.mp4
```

`--shift 0` to `1` moves the crop to the left or right. `--label "Typed"` changes the sign. 15 seconds take about a minute and a half on a laptop card.

## 4. Look before you hand over

Take ten frames around the loudest words and look at the teeth, the beard and the edge of the jaw. Listen once with the user: you can't hear it. Say plainly when a part looks
wrong and take another part of the clip.

**Do the lips follow the words?** They must shut on every m, b and p. Look at the frames around two or three of those words. Loudness is no test: loud words are often said with
a small mouth.

## What it uses

The lip sync model is Ditto (Ant Group, Apache-2.0), fetched from its makers at a fixed version. Its two InsightFace files are not used, because they are not free for every use;
MediaPipe (Apache-2.0) finds the face. Voice: Kokoro (Apache-2.0). Font: Inter (OFL).
