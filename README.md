# socials-oss

Find out why reels in your niche work, then turn that into ideas and scripts for your own account.

Website: https://socials.dibbly.xyz

You list the Instagram accounts you learn from. The pipeline fetches their new posts through Apify, keeps the ones that did
well (1,000+ likes, or 1.5x the account's usual views), and has an LLM watch each one and write down why it worked. Those notes become
ranked reel ideas for your niche, and an idea becomes a script in your voice. You mark ideas useful or skip, and the next
batch learns from that.

The model can be the coding agent you already use (Claude Code, Codex, Cursor, ...): no API key, see "Agent mode" below.
Or use Gemini, Claude or any OpenAI-compatible model (OpenRouter, Groq, Ollama, vLLM, ...): one provider, one key.
Reels reach the model as frames plus a timed transcript, made on your machine, so text-and-image models can watch them too.

```
your niche accounts ──refresh──▶ strong posts ──learn──▶ why each worked ──ideas──▶ ranked ideas ──script──▶ script
     (Apify)                    (1.5x usual views)        (LLM, per post)          (you: useful/skip)
```

## Try it in two minutes (no keys)

```bash
git clone https://github.com/ArjunMal1311/socials-oss && cd socials-oss
uv sync                                 # Python 3.11+ and uv: https://docs.astral.sh/uv/
cp .env.example .env
uv run socials demo
```

`socials demo` runs the whole loop on made-up posts with a stand-in model: it creates the tables, loads a sample cooking
profile, ingests six posts, writes the learnings, makes three ideas and a script, and ends with `socials demo ok`.
Nothing leaves your machine.

Or with Docker only: `docker compose run --rm app demo`.

## Use it for your account

1. **Keys.** In `.env` set `APIFY_TOKEN` (a free Apify account gives $5 of credit a month). That is the only key agent
   mode needs. To use an API instead, also set `LLM_PROVIDER` (`gemini`, `anthropic`, `openai`, or `claude-code` with
   no key) and `LLM_API_KEY`, and check it: `uv run socials ai check`.
2. **Profile.** Copy `profiles/example.yaml`, describe your niche, audience and voice, and list 10 to 50 accounts
   to learn from. `uv run socials profile check profiles/my-niche.yaml` names anything too vague; already posting?
   `uv run socials instagram my-niche analyze` reads your own reels first. Load it:
   `uv run socials profile apply profiles/my-niche.yaml`. No accounts yet? Leave `targets:`
   empty and search: `uv run socials utils my-niche targets find "what your niche posts"`, then `targets add` the
   ones you like.
3. **Run the loop.**

   ```bash
   uv run socials utils my-niche refresh --dry-run    # who would be fetched and what it costs
   uv run socials utils my-niche refresh              # fetch new posts (Apify)
   uv run socials utils my-niche learning             # why each strong post worked (LLM)
   uv run socials instagram my-niche ideas            # rank ideas up to your stock
   uv run socials instagram my-niche review           # mark ideas: review useful <id> / review skip <id>
   uv run socials instagram my-niche script <idea-id> # a script for one idea
   ```

## Works with socials: stickman videos

A separate skill in this repo, not part of socials: `.claude/skills/stickman-video` turns a script socials wrote into a
voiced, captioned whiteboard video in which every stick figure is drawn one stroke at a time, rendered on your machine.
It uses the bundled [directing-stickman-videos](https://github.com/doorlessai/stickman-video-director) skill (MIT, by
its authors; style B9 Whiteboard Animation, see `.claude/skills/directing-stickman-videos/VENDORED.md`).

```bash
bash .claude/skills/stickman-video/scripts/setup.sh   # once: its own Python env (edge-tts, pillow, numpy) + Node packages
```

Then open Claude Code in this folder and say "make a stickman video of idea <idea-id> for my-niche". The voice and
renderer cost nothing; the agent session that draws a 20-30 s video is roughly 2.4M cached tokens read and 37k written
(about $2 at API prices, plan usage on a Claude plan).

## Agent mode (no model key)

Open your coding agent in this folder and ask it to "run the pipeline for my-niche". It runs:

```bash
uv run socials agent pipeline my-niche        # refresh -> learning -> ideas, in the background
uv run socials agent next                     # the next task: a prompt, and the frames of a reel to look at
uv run socials agent submit <task-id> answer.json
```

and loops `next` / `submit` until the run prints DONE. The pipeline does everything else (fetching, frames, transcripts,
checks, saving) and runs its usual checks on each answer. Claude Code reads `.claude/skills/agent-mode/SKILL.md`; Codex
and others read `AGENTS.md`. Scripts: `uv run socials agent run instagram my-niche script <idea-id>`.

It needs someone to start the agent, so for an unattended nightly job use an API provider (or `claude-code`).

`scripts/overnight.sh run` does refresh, learn and ideas for every profile in `NIGHTLY_PROFILES`; put it in cron.

## What it costs

| | Typical |
|---|---|
| Apify refresh, 100 accounts | about $0.25 (a free account covers about 20 refreshes a month) |
| Learning, one reel, Gemini 2.5 Flash | well under $0.01 (20 frames + transcript) |
| Ideas and script | a few cents a day |
| Agent mode | nothing extra: it uses your agent plan. A day of 10 reels, one idea run and two scripts is about 300k tokens in and 40k out |

Spending stops on its own when Apify credit drops under `APIFY_MIN_CREDIT_USD`.

You see what you spend. `refresh --dry-run` and `learning` say the expected Apify $ and tokens before they start;
every command ends with what it actually spent (Apify $ as Apify reports it, model calls, tokens in and out, and $,
or "on your Claude plan" for claude-code and agent mode); `uv run socials costs --days 7` totals the ledger in
`data/costs/`.

## Choosing a model

| `LLM_PROVIDER` | Default model | Notes |
|---|---|---|
| `agent` | your agent's model | no key: set by `socials agent run`/`pipeline`; see Agent mode |
| `gemini` | `gemini-3.5-flash` (learning: `gemini-3.5-flash-lite`) | cheapest for learning; `AI_NATIVE_VIDEO=1` sends the video file itself |
| `anthropic` | `claude-sonnet-5-5` | |
| `openai` | none, set `LLM_MODEL` | any OpenAI-compatible server via `LLM_BASE_URL`; `LLM_VISION=0` for text-only models |
| `claude-code` | `sonnet` | no key: runs the `claude` CLI headless on your Claude Code login; uses your plan's usage |

Several keys for one service: run a key gateway and set `LLM_BASE_URL` / `APIFY_BASE_URL` (`docs/providers.md`).

Learning watches the most media, so it can use its own model: `LEARN_PROVIDER`, `LEARN_MODEL`, `LEARN_API_KEY`.
Transcripts come from faster-whisper (`uv sync --extra whisper`, included in the Docker image). Details: `docs/providers.md`.

## More

| | |
|---|---|
| Every command and option | `docs/commands.md` |
| How each stage decides | `docs/how-it-works.md` |
| Which accounts get fetched | `docs/targets.md` |
| Tables | `docs/database.md` |
| Rules for contributors | `CONTRIBUTING.md`, `docs/design-rules.md` |

Also included: an audit of your own posts (`instagram <p> analyze`), a reel performance log you fill from Instagram's
Insights (`utils <p> tracking`), and Claude Code skills and an agent in `.claude/`. socials does not post for you, and
rendering videos is not part of it (the stickman-video skill above is a separate skill).

## Limits

- Instagram only. Posts come from Apify's public scrapers; there is no browser automation and no login.
- Public numbers only: plays, likes and comments. Shares, saves and retention are not public, so "worked" means likes
  or views well above the account's usual.
- Ideas are as good as the accounts you list.

## License

Apache 2.0, see `LICENSE` and `NOTICE`. If you use, fork or build on socials, keep the `NOTICE` file and credit
ArjunMal1311 (link back to this repo) in your own notices, docs or credits.

The bundled `.claude/skills/directing-stickman-videos` keeps its own MIT licence (`LICENSE` in that folder), and each
music and sound file in its audio library keeps its own licence and credit.
