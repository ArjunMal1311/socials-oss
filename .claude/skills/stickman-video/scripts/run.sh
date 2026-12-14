#!/usr/bin/env bash
# Runs a command with this skill's Python environment first on PATH, so the bundled skill's `python3` has edge-tts,
# pillow and numpy:  .claude/skills/stickman-video/scripts/run.sh node scripts/edge-tts-narrate.mjs ...
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
[ -x "$HERE/.venv/bin/python3" ] || { echo "not set up: bash $HERE/scripts/setup.sh"; exit 1; }
PATH="$HERE/.venv/bin:$PATH" exec "$@"
