---
name: reel-check
description: Checks a finished reel before it is posted. Finds faults in the file (black first frame, silence, sound level, wrong shape) and shows how the video differs from the reels that did best and worst on the same account. Use for "check this video before I post it", "is this reel ready", "test my new video". It does not predict views.
---

# reel-check

A checklist for a finished video. It costs nothing to run.

**It does not say whether the video will do well.** We tested that: a model saw the first 3 seconds and opening words of
22 posted reels from one account with the views hidden, and had to say which ones did well. Over two rounds it got 26 of 44
right (11 of 22, then 15 of 22), too close to guessing to trust. Two versions of one reel also ended far apart, such as
1,346 and 126 views. So never write "post", "don't post" or a score, and never promise views.

## Before you start

**First reels, or no `why-stuck` folder yet:** leave out `--against` in both commands. The script checks the file only, and the
report needs two sections: "Faults in the file" and "What this cannot tell" (that there was nothing to compare with). It is saved
in `tmp/reel-check/<video>/`.

**To compare with your own reels** it needs a finished `why-stuck` folder, `tmp/why-stuck/<handle>`, with `own.json`,
`look.json` and `video/`. The `why-stuck` skill makes it; that one spends Apify credit and asks before it does.

## Steps

1. Get the facts and pictures:

   ```bash
   uv run --extra whisper --with pillow python .claude/skills/reel-check/scripts/reel_check.py new <video.mp4> --against tmp/why-stuck/<handle>
   ```

2. Open both pictures it names. `opening.jpg` shows the new video's first 3 seconds above the account's best and weakest
   reels. `whole.jpg` shows the whole video.
3. Read what is said, with times. Speech is written down by a model, so a wrong word there is not a fault in the video.
4. Write `report.md` in the same folder:

   ```markdown
   ## Faults in the file
   Every fault the script printed, word for word, or "None".

   ## Different from your best reels
   ### <what differs>
   At 0:00 ... Your reel with [21,198 views](https://www.instagram.com/reel/<code>/) ... One thing to try.

   ## Same as your best reels
   What to leave alone.

   ## What this cannot tell
   That this compares and does not predict, and how many reels it compared.
   ```

   At most 3 differences, each with a time in the video and a link to a compared reel. A difference from a few reels is
   something to try, not a rule. If the weak reels do the same as the best ones, it is not a difference worth naming.
5. Check it, and fix what it names:

   ```bash
   uv run --with pillow python .claude/skills/reel-check/scripts/reel_check.py report <video.mp4> --against tmp/why-stuck/<handle>
   ```

6. Tell the user the faults first, then the differences. If the video changed, run step 1 again.
