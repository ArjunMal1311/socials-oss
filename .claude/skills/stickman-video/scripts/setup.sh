#!/usr/bin/env bash
# One-time setup for the stickman-video skill. It keeps its own Python environment in .claude/skills/stickman-video/.venv
# (edge-tts voice, pillow, numpy) so socials' own environment is never touched, and installs the Node packages of the
# bundled directing-stickman-videos skill. Needs uv, Node 20+ and ffmpeg.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SKILL="$(cd "$HERE/.." && pwd)/directing-stickman-videos"
[ -f "$SKILL/SKILL.md" ] || { echo "the bundled skill is missing: git checkout -- .claude/skills"; exit 1; }
for tool in uv node npm ffmpeg ffprobe; do
  command -v "$tool" >/dev/null || { echo "missing: $tool (install it, then run this again)"; exit 1; }
done
major="$(node -p 'process.versions.node.split(".")[0]')"
[ "$major" -ge 20 ] || { echo "Node 20 or newer is needed (found $(node --version))"; exit 1; }
[ -x "$HERE/.venv/bin/python3" ] || uv venv --quiet "$HERE/.venv"
uv pip install --quiet --python "$HERE/.venv/bin/python3" "edge-tts>=7" pillow numpy
(cd "$SKILL" && npm ci --silent --no-audit --no-fund)
"$HERE/scripts/run.sh" python3 -c "import edge_tts, PIL, numpy"
"$HERE/scripts/run.sh" node "$SKILL/scripts/audio-library.mjs" verify >/dev/null
echo "stickman skill ready: $SKILL"
echo "Run its commands through $HERE/scripts/run.sh (for example: run.sh node scripts/edge-tts-narrate.mjs ...)."
