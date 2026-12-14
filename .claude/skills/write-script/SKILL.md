---
name: write-script
description: Write an Instagram reel script for a profile from one of its ideas (by id, or "the next idea"), grounded in the idea's source post, the profile's creator_context, its own recent posts and the niche brain, then save it with save_skill_script. Use when the user asks for a script for an idea or for "the next idea" of a profile.
---

# Write a script

A script is hook, 2-4 beats and a close, spoken aloud in the creator's voice. Every claim in it comes from a source you
read in step 1, or from a run of the tool the creator did; nothing is invented.

## 1. Read everything first

Run from the repo root. `<p>` is the profile slug. If the user named none, ask.

- **The idea.** `uv run socials instagram <p> review --status all` lists ideas; take the id the user gave or the top
  `new`/`accepted` one. Read its row and its source learning:
  `ideas` (core_topic, hook_draft, description, share) joined to `learning` on `learning_id`
  (short_explanation, long_explanation, video_breakdown, tool_data, post_url). Query `data/socials.db` (`sqlite3`,
  or `uv run python -c` with the `sqlite3` module), or `psql "$POSTGRES_DB"` when POSTGRES_DB is set. Name the
  columns; never `SELECT *` on `learning`.
- **creator_context**: `SELECT prompts->'creator_context' FROM creators WHERE slug = '<p>'`. Voice, audience, formats and
  `content_strategy.off_limits` all apply.
- **own_posts**: the spoken transcripts of the creator's last 5-6 posts:
  `posts.video_context->>'full_transcript'` where `author_handle` is the profile's `handle`. Write in that cadence.
  If `reports/reels/<p>/reference-scripts-*.md` exists, that file is the style source instead (list it as
  `reference_scripts`).
- **niche_brain**: the latest `instagram_niche_brain.trends` for the profile.
- **lessons**: `reports/reels/<p>/lessons.md` if it exists (what worked and flopped on this account).
- **similar reels**: the 3+ best reels on the same topic, with url, plays and their hook. `topic_scan` finds them
  (`uv run python -m socials.pipeline.research.topic_scan --profile <p> --topic "<t>" --query "<q>"`; it spends Apify
  credit, so ask first). For a `creator`-track script also take the spoken script of 2+ of them.

## 2. Write it

- Pick a track: `creator` (follows the opening, beats and close of one similar reel, named in `shape_from`; no gaps
  allowed) or `research` (built from the creator's own run; a number they still have to measure is written
  `[FILL: what]` and filled in after the run).
- Hook: the first line, said in under 3 seconds, plus `on_screen_hook` (the text on screen). Then beats, then close.
- Match `creator_context.voice` exactly. Never borrow another profile's tone, and never copy another creator's lines.
- Share block: `driver` (social_currency | practical_utility | relatability | perspective_flip | high_arousal),
  `recipient` (a specific person, 3+ words), `sendLine` (what they would type, 4+ words), `portableFact` (a fact or
  number the video says).
- If the idea already has a script from this skill, show that one instead of writing another.

## 3. Save it

Write the JSON to `tmp/scripts/<idea-id>.json` and run
`uv run python -m socials.pipeline.script.save_skill_script <p> tmp/scripts/<idea-id>.json`.

```json
{
  "idea_id": "<uuid>",
  "topic": "<core topic>",
  "track": "creator",
  "hook": "<spoken first line>",
  "on_screen_hook": "<text on screen>",
  "beats": ["<line>", "<line>"],
  "close": "<last line>",
  "share": {"driver": "practical_utility", "recipient": "<who>", "sendLine": "<message>", "portableFact": "<fact>"},
  "findings": "<what the sources say, with the numbers you used>",
  "sources": ["<url>"],
  "similar_reels": [{"url": "<url>", "plays": 120000, "hook": "<their hook>"}],
  "shape_from": "<one similar_reels url>",
  "source_transcripts": [{"url": "<url>", "plays": 120000, "text": "<their spoken script>"}],
  "style_from": ["<url of an own post you read>"],
  "context_used": ["creator_context", "lessons", "own_posts", "niche_brain"],
  "style": "talking_head"
}
```

The saver refuses a script whose share block fails, that breaks the off-limits list or that skipped a source, and it
flags numbers that are not in `findings`; it prints why. Fix the script, not the check. `context_waived` / `research_waived` exist only
for when the user says to skip a source; put their reason there.

Report the hook, the track and the saved script id. Never publish anything.
