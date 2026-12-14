# Contributing

## Set up

```bash
uv sync --extra dev
cp .env.example .env
uv run socials demo          # should end with "socials demo ok"
uv run pytest                # no database or keys needed
uv run ruff check --select F src tests
```

## Where code goes

| Change | Place |
|---|---|
| A pipeline stage or step | `src/socials/pipeline/<stage>/`, with a command in `src/socials/cli.py` |
| A table or query | a storage class in `src/socials/db/` |
| A model provider | `src/socials/ai/providers/` (see `docs/providers.md`) |
| A prompt | `src/socials/pipeline/prompts/` |
| Measuring reels | `src/socials/reels/tracking/` |
| HTTP clients, parsing, paths | `src/socials/ai/`, `apify/` or `utils/` |

`ai/ db/ apify/ utils/` never import `pipeline/ reels/ nightly/`.

## Rules

- Read `docs/design-rules.md`. The short version: write a "done" marker only after the write it records succeeded;
  keep prompts niche-agnostic; never hardcode a model id; never bypass the Apify credit guard.
- A bug fix comes with a test that fails without it. Tests mock HTTP and the database.
- If the demo data needs a new field, update `src/socials/demo/data.py` and the demo provider so `socials demo` passes.
- Comment the why: a module docstring that says what the file does, a one-line docstring on non-trivial functions, and
  a comment on any rule that looks arbitrary.
- No browser automation, no scraping with a logged-in account, no features that follow, like, comment or message.

## Pull requests

One change per pull request, tests and `socials demo` passing, and a description of the behaviour change. For a prompt
change, include a before/after on the demo data or on a niche of your own.
