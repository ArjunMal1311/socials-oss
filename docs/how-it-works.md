# How it works

Each stage reads from and writes to the database only (SQLite, or Postgres when `POSTGRES_DB` is set), so any stage can be re-run alone, and a stage records a post or batch
as done only after its write succeeded.

| Stage | Code | Reads | Writes |
|---|---|---|---|
| refresh | `pipeline/refresh/` | Apify dataset | `posts`, `accounts` |
| learn | `pipeline/learn/instagram_learning.py` | new strong posts, their media | `learning` |
| ideas | `pipeline/ideas/idea_generator.py` | unreviewed learnings, your verdicts | `ideas`, `learning_reviews`, `instagram_niche_brain` |
| script | `pipeline/script/` | one idea, profile, niche brain, your posts | `scripts` |
| analyze | `pipeline/analyze/` | your own posts | `posts.video_context`, `creator_profile_analyses` |

## Profile

`creator_context` (niche, offer, audience, voice, formats, topics, off-limits) is the only place a niche lives. Every
prompt gets it through `normalize_creator_context` + `render_context_block`; the prompts themselves are niche-agnostic.
`learning_prompt` is derived from it when the profile is applied.

## Learn

Select posts not learned yet, by a tracked account, inside the age window and over the bar, strongest first, up to
`--limit`. For each: download the reel (yt-dlp) or use the image urls, turn video into frames and a timed transcript
(`docs/providers.md`), and ask the learning model for a JSON answer: why it works, the hook, a timed breakdown of what
is on screen and said, the reusable idea, and any tool or product it centres on. Calls run in parallel (`AI_WORKERS`).
A call that fails on expired Instagram media is retried once with a fresh download.

## Ideas

1. Stock check: open ideas against `reels_per_day x stock_days`. A full stock stops here with no model call.
2. The prompt gets the profile, the weak spots from your latest self-audit, and your last 10 useful and 15 skipped ideas
   as "more like these" and "not these".
3. Unreviewed learnings go in batches of 40. The model ranks them into ideas with six sub-scores and a share block
   (who would send this to whom, and the line they'd type). Code checks each idea: share block present and specific, no
   numbers that aren't in the source, not a repeat of an existing idea (`properties.global.idea_gate`: enforce, flag or off).
4. The best ideas are saved up to what the stock is missing. The batch's learnings are marked reviewed only after the
   save worked and only when the model judged them. An empty answer is not a failure; the batch waits for the next run.
5. The niche brain (a running summary of what is trending in the niche) is updated when it is a week old.

## Script

`socials instagram <p> script <idea-id>` runs a small graph (`pipeline/script/graph.py`): load the idea, its learning,
the profile, the niche brain and the spoken transcripts of your recent posts → build the prompt (talking-head or
silent-visual, from your observed format) → generate → validate (share block, numbers grounded in the source, off-limits
topics) → save, or refuse with the reasons. A refused script leaves the idea unscripted.

Agents can write scripts themselves and save them with `save_skill_script.py`, which runs the same checks
(`.claude/skills/write-script/`).

## Analyze

Stage 1 describes each of your posts (spoken words, on-screen text, talking-head or silent-visual, content shape).
Stage 2 scores them against the rule set for their format and writes the profile audit: patterns in the best posts and
the three improvements that matter most.
