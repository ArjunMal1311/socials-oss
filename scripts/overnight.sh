#!/usr/bin/env bash
# The nightly run (src/socials/nightly/runner.py): refresh -> learn -> ideas for every account short of ideas.
#   scripts/overnight.sh run [--date YYYY-MM-DD] [--dry-run]    report in reports/overnight-<date>.md
#   scripts/overnight.sh report [--date YYYY-MM-DD]             rewrite the report from results.json
# One run at a time (flock); the machine is kept awake while it runs. Cron: one line, e.g.
#   0 3 * * * /path/to/repo/scripts/overnight.sh run      (accounts: NIGHTLY_PROFILES in .env)
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
export PYTHONPATH="$ROOT/src"
export PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
PY="${PY:-$ROOT/.venv/bin/python}"
mkdir -p "$ROOT/tmp/overnight"
LOG="$ROOT/tmp/overnight/cron.log"

awake() {   # keep the machine from sleeping while the command runs, when the system allows it
  if systemd-inhibit --what=sleep:idle --who=overnight --why="socials nightly run" true 2>/dev/null; then
    systemd-inhibit --what=sleep:idle --who=overnight --why="socials nightly run" "$@"
  else
    "$@"
  fi
}

case "${1:-}" in
  run)
    exec 9>"$ROOT/tmp/overnight.lock"
    flock -n 9 || { echo "[overnight.sh] $(date +%T) already running" >>"$LOG"; exit 0; }
    awake "$PY" -m socials.nightly.runner run "${@:2}" >>"$LOG" 2>&1
    ;;
  report)
    "$PY" -m socials.nightly.runner report "${@:2}"
    ;;
  *)
    echo "usage: $0 run [--date D] [--dry-run] | report [--date D]" >&2
    exit 2
    ;;
esac
