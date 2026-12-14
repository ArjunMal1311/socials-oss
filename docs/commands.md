# Commands

Everything is `socials <group> [profile] <command> [options]` (`uv run socials ...` from a checkout, or `./socials`).
`<p>` is a profile slug from your profile file.

## Setup

| Command | What it does |
|---|---|
| `socials costs [--days N]` | what runs spent: Apify $, model calls, tokens in/out, $ (ledger in `data/costs/`) |
| `socials demo` | the whole loop on made-up data with a stand-in model; needs no keys and no database server |
| `socials db init` | create the tables (every command also creates what it needs) |
| `socials ai check` | text, JSON and image calls on your configured model, plus the learning model if it differs |
| `socials profile check <file.yaml>` | what is missing or vague in the profile's description of your content; `ready` when it is specific enough |
| `socials profile apply <file.yaml>` | load or update a profile: niche, settings, accounts to learn from (creates the tables if needed) |
| `socials profile export <slug> [--out file]` | write a profile back out as YAML |

## Agent mode

| Command | What it does |
|---|---|
| `socials agent pipeline <profile>` | refresh, learning and ideas in the background, with your coding agent as the model |
| `socials agent run <command...>` | any other command the same way, e.g. `socials agent run instagram <profile> script <idea-id>` |
| `socials agent next [--wait S]` | prints the next task; exit 0 task, 2 still busy (run again), 3 done |
| `socials agent submit <id> <file\|->` | hands in the answer for a task |
| `socials agent status` | what the run is doing and the end of its log |

## The loop

| Step | Command | What it does |
|---|---|---|
| refresh | `socials utils <p> refresh [--dry-run] [--max-profiles N] [--max-post-age-days N]` | Apify fetches the accounts on the fetch list (`docs/targets.md`); new posts that clear the bar are saved |
| learn | `socials utils <p> learning [--limit N] [--max-post-age-days N]` | one model call per saved post: why it worked, a timed breakdown, the reusable idea |
| ideas | `socials instagram <p> ideas` | ranks unreviewed learnings into ideas, up to the stock |
| review | `socials instagram <p> review [list\|useful\|skip\|posted] [ids...]` | mark ideas; the next ideas run shows the model your useful and skipped ones |
| script | `socials instagram <p> script <idea-id>` | a script for one idea, in your voice; refused if its share block fails |

Stock: ideas are made only while open ideas (new, useful, scripted in the last 14 days) are fewer than
`reels_per_day x stock_days` (profile settings, default 2 x 7). `python -m socials.pipeline.ideas.stock <p>` prints it.

Posts older than `--max-post-age-days` are skipped by refresh and learning: 3 days normally, 30 while the profile has
no learnings yet, so a first run finds posts even from accounts that post weekly.

## Nightly

`scripts/overnight.sh run [--date YYYY-MM-DD] [--dry-run]` runs refresh, learning and ideas for each slug in
`NIGHTLY_PROFILES` whose stock is short. A failed step is recorded and the next one still runs. Report:
`reports/overnight-<date>.md`. `scripts/overnight.sh report` prints it. Cron: `0 3 * * * /path/to/repo/scripts/overnight.sh run`.

## Accounts to learn from

`socials utils <p> targets [list|add|remove] [usernames...]`, or `targets find "<phrase>" [...]` to search for accounts. See `docs/targets.md`.

## Your own posts

`socials instagram <p> analyze [--from-file <dataset.json>] [--count N] [--limit N] [--rerun]` (without
`--from-file` it fetches your latest posts with Apify first, under $0.01) reads your own posts from
an Apify `instagram-profile-scraper` dataset, describes each one (spoken words, on-screen text, format) and writes a
profile audit: what your best posts share and the three things to fix first. Scripts use it to match how your posts
perform today.

## Tracking

`socials utils <p> tracking add <post-url> [--idea ID] [--label L] [--views N --likes N --saves N --shares N ...]`
logs a reel you posted (`reports/reels/<p>/reels.jsonl`). `tracking summary` compares reels by idea, style and hook
type; `tracking ideas` lists recent ideas and scripts to link; `tracking compare <label>` puts one reel against the rest.
The numbers come from your reel's Insights in the Instagram app; you type them in with `tracking add`.

## Research helpers

- `python -m socials.pipeline.research.topic_scan --profile <p> --topic "<t>" --query "<q>"`: Instagram reel search
  through Apify, then how the top reels on a topic are framed (layout, text, face).
- `python -m socials.apify.apify_runs credits`: Apify credit used and left this month.

## Saving a script written elsewhere

`python -m socials.pipeline.script.save_skill_script <p> <script.json>` checks and saves a script written by an agent
(the `write-script` skill in `.claude/skills/`), and moves its idea to scripted.
