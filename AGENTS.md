# Notes for coding agents (Codex, Cursor, Claude Code, ...)

Read `CLAUDE.md` for the layout and rules of this repo.

## Running the pipeline with you as the model

No API key is needed: the pipeline hands each model call to you as a task.

```bash
uv run socials agent pipeline <profile>     # refresh -> learning -> ideas
uv run socials agent next                   # exit 0 task, 2 waiting (run again), 3 done
uv run socials agent submit <task-id> <answer-file>
```

Loop `next` -> answer -> `submit` until `next` prints DONE. A task's pictures are frames of a reel in order: open each
image file before answering. Answer only in the format the prompt asks for (`answer: JSON only` = one JSON value).
Full instructions: `.claude/skills/agent-mode/SKILL.md`.

## Work only in this folder

Everything about a profile comes from this folder and from what the user tells you in the conversation. Do not read
other folders, other repos, notes or databases on the machine to fill a profile or its accounts, even when they look
relevant. Accounts to learn from come only from `targets find` or from handles the user gives you.

## Set up a profile before the first run

Ideas are only as specific as the profile. Before any refresh, make sure `profiles/<slug>.yaml` says clearly what
the reels are, then run `uv run socials profile check profiles/<slug>.yaml` and fix every line it prints.

1. Ask: "Do you already post on this account?"
2. **Already posting:** put their handle in `creator_context.instagram_handle`, apply the profile, then run
   `uv run socials instagram <slug> analyze` (fetches their latest posts: one Apify profile, under $0.01, then
   about 15k tokens per post). Read the report it prints and fill the profile from what they actually post:
   subject, how it is shot (face, voiceover, music only, screen), length, language, tone, topics. Show the user the
   filled fields and ask "is this what you want to keep making, or change?" before going on.
3. **Not posting yet:** ask, one short message, and wait for the answers:
   - What will one reel show? (subject, and how: your face, voiceover, music and text only, screen recording)
   - Who should watch and save it, and what do they want from it?
   - Language on screen and in voice; rough length.
   - 3 or more topics you'd post about, and anything you won't post.
   - Optional: 1-3 reels or accounts that look like what you want.
   Write the answers into the profile in the user's own words, show it, and get a yes.
4. `uv run socials profile check profiles/<slug>.yaml` prints `ready`. Then `profile apply`, then accounts
   (`targets find`), then the pipeline.

## Costs: say them before and after every run

- **Before** a command that spends (refresh, learning, ideas, script, `targets find`, `agent pipeline`), tell the user
  what it will cost: Apify $ from `refresh --dry-run` (about $0.0025 an account) or `targets find` (about $0.02 a
  phrase), and model tokens (learning: about 15k in and 1-2k out per reel). Say whether tokens are billed per token
  (an API key) or come out of their plan (claude-code, agent mode).
- **After**, give the numbers from the "cost of this command" block the command prints: Apify $, model calls, tokens
  in/out, and $ (or "on your plan"). For a multi-step run, add them up, or run `uv run socials costs`.

## A profile with no accounts yet

`uv run socials utils <p> targets` prints "no accounts yet" (or refresh says "no tracked accounts to fetch"):

1. Read `profiles/<p>.yaml`: niche, what they make, `core_topics`. Write 3 to 6 short search phrases the way someone
   would type them into Instagram search ("pondicherry travel", "travel diary india"), narrow rather than broad.
2. `uv run socials utils <p> targets find "<phrase>" "<phrase>" ...` (about $0.02 a phrase; it adds nothing).
3. From the list, keep accounts whose best reel matches what the profile makes (open the caption and link; drop
   generic news, meme and giveaway pages). Show the user your shortlist with one line of reason each.
4. Run `targets add` only for the accounts the user approves. Then the pipeline as usual.

## A stickman video from a script

A separate skill, not part of socials: follow `.claude/skills/stickman-video/SKILL.md`. It reads the script socials saved
and renders it with the bundled `.claude/skills/directing-stickman-videos` (MIT, B9 Whiteboard Animation). Say the cost
first (no paid API; the agent session does the drawing).

Never run `publish run --yes` or `publish autodm --activate` without the user's yes to that exact reel or message, and leave `review useful/skip` to them.
