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

`socials instagram <p> winners refresh [--handle H] [--limit 50] [--yes]` saves your own reels with their plays (about
$0.13 for 50). From then on each idea run is shown your best ones and scores every idea 0-3 against them; `review` shows it.
`winners` alone prints the list.

## Tracking

`socials utils <p> tracking add <post-url> [--idea ID] [--label L] [--views N --likes N --saves N --shares N ...]`
logs a reel you posted (`reports/reels/<p>/reels.jsonl`). `tracking summary` compares reels by idea, style and hook
type; `tracking ideas` lists recent ideas and scripts to link; `tracking compare <label>` puts one reel against the rest.
`tracking sync` pulls the numbers from Instagram when the profile has a token (`docs/publishing.md`), and `summary` does it
first by itself (`--no-sync` skips it). Without a token, type them in from the Instagram app with `tracking add`.

## Posting (optional)

`socials instagram <p> publish check|run|test|mark|autodm`: post finished reels to your own account and set up
comment-keyword DMs. `run` only lists what is ready until you add `--yes`. Setup and options: `docs/publishing.md`.

## Research helpers

Both print the Apify cost and stop until you add `--yes`.

- `socials utils <p> voices --topic "<t>" --query "<q>" [--query ...] [--language en]`: what other creators already say about
  a topic, where they disagree and what nobody says (about $0.11 a query, two model calls). A script saved with the
  `write-script` skill is checked against this file. Needs `uv sync --extra whisper` to hear the reels.
- `socials utils <p> hooks <handle> [...] [--reels 30]`: an account's best and worst reels cut into pictures of the first
  3 seconds and the whole reel, with the words (about $0.08 an account). The `hook-study` skill reads them.
- `python -m socials.pipeline.research.topic_scan --profile <p> --topic "<t>" --query "<q>"`: Instagram reel search
  through Apify, then how the top reels on a topic are framed (layout, text, face).
- `.claude/skills/why-stuck/scripts/why_stuck.py own|top|look|check <workdir>`: the numbers, opening frames and report check
  behind the `why-stuck` skill. Paid steps print their cost and stop unless `--yes` is given.
- `.claude/skills/reel-check/scripts/reel_check.py new|report <video.mp4> [--against <why-stuck folder>]`: faults in a finished
  video and how it differs from the account's best and weakest reels. Free.
- `python -m socials.apify.apify_runs credits`: Apify credit used and left this month.

## Saving a script written elsewhere

`python -m socials.pipeline.script.save_skill_script <p> <script.json>` checks and saves a script written by an agent
(the `write-script` skill in `.claude/skills/`), and moves its idea to scripted.
