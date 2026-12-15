#!/usr/bin/env bash
# map-documentary: a recorded voiceover (+ the script it reads) -> a satellite-map documentary reel.
#   run.sh plan   <voice> <workdir>   transcribe + plan.json (SCRIPT=<script.json> lines the scenes up with the script)
#   run.sh tiles  <voice> <workdir>   fetch the map for every scene (cached; also done by render)
#   run.sh render <voice> <workdir>   cut the voice, fetch maps, compose, render -> <workdir>/out/final.mp4
# Optional: MAX_TILES=<n> (default 220) for very wide maps; MUSIC=<file> mixes a licensed or CC0 track under the voice; MODEL=medium.en hears numbers better.
set -euo pipefail
STEP=$1; CLIP=$(realpath "$2"); WD=$(realpath -m "$3")
SKILL=$(cd "$(dirname "$0")/.." && pwd)
PY=${PY:-$SKILL/.venv/bin/python}
mkdir -p "$WD/assets" "$WD/out"
case "$STEP" in
  plan)
    "$PY" -I "$SKILL/scripts/transcribe.py" "$CLIP" "$WD" ${MODEL:+--model $MODEL}
    "$PY" -I "$SKILL/scripts/plan.py" "$WD" ${SCRIPT:+--script "$(realpath "$SCRIPT")"} ${FORCE:+--force}
    ;;
  tiles)
    "$PY" -I "$SKILL/scripts/tiles.py" "$WD" --max-tiles "${MAX_TILES:-220}"
    ;;
  render)
    "$PY" -I "$SKILL/scripts/prep.py" "$CLIP" "$WD"
    "$PY" -I "$SKILL/scripts/tiles.py" "$WD" --max-tiles "${MAX_TILES:-220}"
    mkdir -p "$WD/fonts" && cp "$SKILL"/fonts/*.ttf "$WD/fonts/"
    python3 "$SKILL/scripts/build.py" "$WD"
    (cd "$WD" && npx --yes hyperframes@latest lint && npx --yes hyperframes@latest render --workers "${WORKERS:-4}" --fps 30 -o out/raw.mp4)
    "$PY" -I "$SKILL/scripts/finish.py" "$WD" "$WD/out/raw.mp4" "$WD/out/final.mp4" ${MUSIC:+"$(realpath "$MUSIC")"}
    ffmpeg -v error -y -i "$WD/out/final.mp4" -vf "fps=3,scale=180:-1,tile=8x4" -frames:v 1 "$WD/out/sheet.jpg"
    echo "done: $WD/out/final.mp4  (contact sheet: $WD/out/sheet.jpg, credits: $WD/out/credits.txt)"
    ;;
  *) echo "usage: run.sh plan|tiles|render <voice> <workdir>"; exit 1 ;;
esac
