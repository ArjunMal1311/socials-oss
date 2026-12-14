# Models and providers

One provider, one key. Every step (learning, ideas, scripts, the self-audit) goes through `socials.ai.client`, which
picks the adapter from `.env`. Nothing retries on another model or key: a failed call is reported and the post or batch
is left for the next run.

## Settings

| Variable | Meaning |
|---|---|
| `LLM_PROVIDER` | `gemini`, `anthropic`, `openai` or `claude-code` |
| `LLM_API_KEY` | the key; `GEMINI_API_KEY`, `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` also work |
| `LLM_MODEL` | model id; defaults `gemini-3.5-flash` (`gemini-3.5-flash-lite` for learning, unless a model is set) and `claude-sonnet-5-5`; required for `openai` |
| `LLM_BASE_URL` | `openai` only: any OpenAI-compatible server |
| `LLM_VISION` | `0` for a text-only model: learning then uses the caption and transcript |
| `LLM_MAX_TOKENS` | `anthropic`: longest answer (default 16000) |
| `LEARN_PROVIDER`, `LEARN_MODEL`, `LEARN_API_KEY`, `LEARN_BASE_URL` | a different model for the steps that watch reels |
| `AI_WORKERS` | posts analysed at the same time (default 4) |

`socials ai check` sends a text, a JSON and an image request to each configured model and says which work.

## How a reel reaches the model

Most models cannot take a video file, so `socials.ai.reel_digest` turns each reel into:

- frames: one every `max(2 s, duration / REEL_MAX_FRAMES)`, at most `REEL_MAX_FRAMES` (20), `REEL_FRAME_WIDTH` (512 px) wide,
  each labelled with its time;
- a transcript with timestamps from faster-whisper (`WHISPER_MODEL`, default `base`; install with `uv sync --extra whisper`).

The model gets both plus the caption, so a timed breakdown ("0-2 s: face close-up, text 'stop doing this'") works on any
vision model. With `LLM_PROVIDER=gemini` and `AI_NATIVE_VIDEO=1`, videos up to 18 MB go to Gemini as the file instead.
Without faster-whisper the transcript is skipped and the frames and caption still go.

## Examples

```bash
# Gemini (cheapest for learning)
LLM_PROVIDER=gemini
LLM_API_KEY=...

# Claude
LLM_PROVIDER=anthropic
LLM_API_KEY=...

# OpenRouter, any model it serves
LLM_PROVIDER=openai
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=google/gemini-2.5-flash
LLM_API_KEY=...

# Local model with Ollama, text only
LLM_PROVIDER=openai
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=llama3.1
LLM_API_KEY=ollama
LLM_VISION=0

# Claude through your Claude Code login: no key (needs the `claude` CLI, logged in)
LLM_PROVIDER=claude-code
LLM_MODEL=sonnet                # any model name the CLI takes

# Claude for ideas and scripts, Gemini for watching reels
LLM_PROVIDER=anthropic
LLM_API_KEY=...
LEARN_PROVIDER=gemini
LEARN_API_KEY=...
```

## Claude Code as the model

`LLM_PROVIDER=claude-code` sends each request as one headless `claude -p` turn: its own short system prompt, no tools,
no MCP servers, no saved session, images inline. About 1.7k tokens of overhead a call. It counts against your Claude plan,
and it is slower than an API key (a reel takes about 30 s to learn). `CLAUDE_CODE_BIN` points at the binary if it is not
on PATH. Your global Claude Code hooks still run on each call.

## Agent mode

`socials agent run ...` / `socials agent pipeline <profile>` start the command in the background with `SOCIALS_AGENT=1`,
which sends every stage to the `agent` provider whatever `.env` says. Each call becomes a folder in `data/agent/tasks/`
(`prompt.md`, `images/NN.jpg`, `meta.json`); `socials agent next` claims the oldest and prints it, `socials agent submit`
writes `answer.txt`, and the waiting pipeline reads it, deletes the folder and goes on. Several agents (or subagents) can
answer at once: a claim is an exclusive file. `AGENT_DIR` moves the folder; `AGENT_TASK_TIMEOUT` (default 1800 s) is
how long a call waits. A learning task is about 2k tokens of text plus 20 frames (about 12k tokens on Claude);
`REEL_MAX_FRAMES=10` halves the frames.

## Several keys (optional)

socials uses one key per service and never rotates keys itself. To pool several Gemini keys or Apify accounts, run a
key gateway on your machine (any proxy that swaps in a real key; gw is one) and point socials at it:

```
LLM_BASE_URL=http://127.0.0.1:8080/gemini     # gemini, anthropic and openai all read LLM_BASE_URL
LLM_API_KEY=dummy                             # the gateway puts in a real key
APIFY_BASE_URL=http://127.0.0.1:8080/apify
APIFY_TOKEN=dummy
```

With `APIFY_BASE_URL` set, socials skips its own credit check (one account's credit says nothing about a pool) and
sends the `x-gw-key-id` header it got when starting a run on every call that polls or downloads that run, so they
reach the same account.

## Adding a provider

Write a class in `src/socials/ai/providers/` that subclasses `Provider`: declare `capabilities` (images, video,
json_mode) and implement `complete(parts, expect_json, timeout, max_retries, log)`, returning `(text, total_tokens)` and
raising `ProviderError` on failure. The model id and key are on `self.cfg`. Register the class in `_BY_NAME` in
`providers/__init__.py` and add its name and default model to `socials/ai/config.py`. Use `post_json` from `providers/base.py` for HTTP; it retries 408, 429 and 5xx with
`Retry-After`. Add tests to `tests/providers/test_providers.py` with the HTTP call mocked.
