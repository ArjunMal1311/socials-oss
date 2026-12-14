#!/usr/bin/env bash
# One-time setup: Python deps, .env, the tables (a local SQLite file, data/socials.db), then the demo.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

command -v uv >/dev/null || { echo "Install uv first: https://docs.astral.sh/uv/getting-started/installation/"; exit 1; }
uv sync --extra whisper
[ -f .env ] || { cp .env.example .env; echo "Created .env from .env.example"; }
uv run socials db init
uv run socials demo
