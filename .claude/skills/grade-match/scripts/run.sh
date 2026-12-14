#!/usr/bin/env bash
# grade-match: give a clip the colour look of a reference image or reel.
#   run.sh <clip> <reference> <workdir> [strength]   -> look.cube, graded.mp4, out/compare.mp4 (before/after wipe)
set -euo pipefail
CLIP=$(realpath "$1"); REF=$(realpath "$2"); WD=$(realpath -m "$3"); K=${4:-0.85}
SKILL=$(cd "$(dirname "$0")/.." && pwd)
PY=${PY:-$SKILL/.venv/bin/python}
mkdir -p "$WD/out"
"$PY" -I "$SKILL/scripts/match.py" "$CLIP" "$REF" "$WD" --strength "$K"
python3 "$SKILL/scripts/compare.py" "$WD" "$CLIP"
(cd "$WD" && npx --yes hyperframes@latest render --workers 4 --fps 30 -o out/compare_silent.mp4)
ffmpeg -v error -y -i "$WD/out/compare_silent.mp4" -i "$CLIP" -map 0:v -map 1:a -c:v copy -af loudnorm=I=-14:TP=-1:LRA=11 -c:a aac -b:a 192k -shortest -movflags +faststart "$WD/out/compare.mp4"
ffmpeg -v error -y -i "$WD/out/compare.mp4" -vf "fps=2,scale=180:-1,tile=8x3" -frames:v 1 "$WD/out/sheet.jpg"
echo "done: $WD/look.cube  $WD/graded.mp4  $WD/out/compare.mp4"
