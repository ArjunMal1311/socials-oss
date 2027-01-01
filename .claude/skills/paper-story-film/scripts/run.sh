#!/usr/bin/env bash
# paper-story-film: a voice (talking-head clip or audio file) -> paper collage story film.
#   run.sh plan   <voice> <workdir>   transcribe + first-pass plan.json (then write the scenes)
#   run.sh render <voice> <workdir>   cut the voice, compose, render -> <workdir>/out/final.mp4
set -euo pipefail
STEP=$1; CLIP=$(realpath "$2"); WD=$(realpath -m "$3")
SKILL=$(cd "$(dirname "$0")/.." && pwd)
PY=${PY:-$SKILL/.venv/bin/python}
mkdir -p "$WD/assets" "$WD/out"
case "$STEP" in
  plan)
    "$PY" -I "$SKILL/scripts/transcribe.py" "$CLIP" "$WD" ${MODEL:+--model $MODEL}
    "$PY" -I "$SKILL/scripts/plan.py" "$WD" ${FORCE:+--force}
    ;;
  render)
    "$PY" -I "$SKILL/scripts/prep.py" "$CLIP" "$WD"
    "$PY" -I "$SKILL/scripts/photos.py" "$WD"
    mkdir -p "$WD/fonts" && cp "$SKILL"/fonts/*.ttf "$WD/fonts/"
    python3 "$SKILL/scripts/build.py" "$WD"
    (cd "$WD" && npx --yes hyperframes@latest lint && npx --yes hyperframes@latest render --workers 4 --fps 30 -o out/raw.mp4)
    "$PY" -I "$SKILL/scripts/finish.py" "$WD" "$WD/out/raw.mp4" "$WD/out/final.mp4"
    ffmpeg -v error -y -i "$WD/out/final.mp4" -vf "fps=3,scale=180:-1,tile=8x4" -frames:v 1 "$WD/out/sheet.jpg"
    echo "done: $WD/out/final.mp4  (contact sheet: $WD/out/sheet.jpg)"
    ;;
  *) echo "usage: run.sh plan|render <voice> <workdir>"; exit 1 ;;
esac
