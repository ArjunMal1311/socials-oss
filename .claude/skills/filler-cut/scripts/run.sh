#!/usr/bin/env bash
# filler-cut: cut fillers, false starts and long pauses out of a talking-head clip.
#   run.sh find   <clip> <workdir>   transcribe with fillers kept, list what would be cut (edit plan.json to overrule)
#   run.sh render <clip> <workdir>   cut -> assets/clean.mp4 (the clean clip) + out/preview.mp4 (clean clip with the cut timeline)
set -euo pipefail
STEP=$1; CLIP=$(realpath "$2"); WD=$(realpath -m "$3")
SKILL=$(cd "$(dirname "$0")/.." && pwd)
PY=${PY:-$SKILL/.venv/bin/python}
mkdir -p "$WD/assets" "$WD/out"
case "$STEP" in
  find)
    "$PY" -I "$SKILL/scripts/transcribe.py" "$CLIP" "$WD" ${MODEL:+--model $MODEL}
    ;;
  render)
    cp "$CLIP" "$WD/assets/orig.mp4"
    "$PY" -I "$SKILL/scripts/clean.py" "$CLIP" "$WD"
    mkdir -p "$WD/fonts" && cp "$SKILL"/fonts/*.ttf "$WD/fonts/"
    python3 "$SKILL/scripts/build.py" "$WD"
    (cd "$WD" && npx --yes hyperframes@latest render --workers 4 --fps 30 -o out/raw.mp4)
    ffmpeg -v error -y -i "$WD/out/raw.mp4" -i "$WD/assets/clean.wav" -map 0:v -map 1:a -c:v libx264 -crf 16 -preset medium -pix_fmt yuv420p \
      -af loudnorm=I=-14:TP=-1:LRA=11 -c:a aac -b:a 192k -shortest -movflags +faststart "$WD/out/final.mp4"
    ffmpeg -v error -y -i "$WD/out/final.mp4" -vf "fps=3,scale=180:-1,tile=8x4" -frames:v 1 "$WD/out/sheet.jpg"
    echo "done: $WD/assets/clean.mp4  $WD/out/final.mp4"
    ;;
  *) echo "usage: run.sh find|render <clip> <workdir>"; exit 1 ;;
esac
