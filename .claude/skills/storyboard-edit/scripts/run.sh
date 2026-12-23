#!/usr/bin/env bash
# storyboard-edit: raw talking-head clip -> storyboard you approve -> edited reel.
#   run.sh plan   <clip> <workdir>   transcribe + first-pass storyboard.json / storyboard.md (one row per line)
#   run.sh board  <workdir>          re-print storyboard.md after editing storyboard.json
#   run.sh assets <workdir>          GitHub cards, wall reels (yt-dlp), icons, screenshots, clips -> assets/
#   run.sh render <clip> <workdir>   cut, grade, cut-out, compose, render -> <workdir>/out/final.mp4
set -euo pipefail
STEP=$1
SKILL=$(cd "$(dirname "$0")/.." && pwd)
PY=${PY:-$SKILL/.venv/bin/python}
case "$STEP" in
  plan)
    CLIP=$(realpath "$2"); WD=$(realpath -m "$3"); mkdir -p "$WD/assets" "$WD/out"
    "$PY" -I "$SKILL/scripts/transcribe.py" "$CLIP" "$WD" ${MODEL:+--model $MODEL}
    "$PY" -I "$SKILL/scripts/plan.py" "$WD" ${FORCE:+--force}
    ;;
  board)  WD=$(realpath "$2"); "$PY" -I "$SKILL/scripts/plan.py" "$WD" --md ;;
  assets) WD=$(realpath "$2"); "$PY" -I "$SKILL/scripts/assets.py" "$WD" ;;
  render)
    CLIP=$(realpath "$2"); WD=$(realpath "$3")
    "$PY" -I "$SKILL/scripts/prep.py" "$CLIP" "$WD"
    mkdir -p "$WD/fonts" && cp "$SKILL"/fonts/*.ttf "$WD/fonts/"
    python3 "$SKILL/scripts/build.py" "$WD"
    (cd "$WD" && npx --yes hyperframes@latest lint && npx --yes hyperframes@latest render --workers 4 --fps 30 -o out/raw.mp4)
    python3 "$SKILL/scripts/finish.py" "$WD" "$WD/out/raw.mp4" "$WD/out/final.mp4"
    ffmpeg -v error -y -i "$WD/out/final.mp4" -vf "fps=1,scale=180:-1,tile=8x5" -frames:v 1 "$WD/out/sheet.jpg"
    echo "done: $WD/out/final.mp4  (contact sheet: $WD/out/sheet.jpg)"
    ;;
  *) echo "usage: run.sh plan|board|assets|render ..."; exit 1 ;;
esac
