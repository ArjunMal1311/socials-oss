#!/usr/bin/env bash
# Maintainers only: rebuilds the bundled stickman skill in .claude/skills/directing-stickman-videos from its upstream
# repo (https://github.com/doorlessai/stickman-video-director, MIT) at a pinned commit, keeping what style B9 (Whiteboard
# Animation) needs: the skill text, scripts, fonts, B9 references, every sound effect but four large ambience packs,
# and three CC BY music tracks. The audio catalog is rewritten to list only the kept files, so the skill's own
# `audio-library.mjs verify` still passes. Users never run this; the result is committed.
set -euo pipefail
REPO="https://github.com/doorlessai/stickman-video-director.git"
REF="${STICKMAN_REF:-912bd3bc3e2d0e80f8a98a9346e2ffc5ca0d35e8}"
SKILLS="$(cd "$(dirname "$0")/../.." && pwd)"
DEST="$SKILLS/directing-stickman-videos"
KEEP_MUSIC="bgm-easy-lemon bgm-morning bgm-impact-moderato"
DROP_AUDIO="owlish-home-202 the-shop antoine-nature expl0it3r-applause"
DROP_ASSETS="b1 b2 b3 b4 b5 b6 b7 b8 b10"

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
git clone -q --filter=blob:none --no-checkout "$REPO" "$tmp/repo"
git -C "$tmp/repo" sparse-checkout set skills/directing-stickman-videos LICENSE
git -C "$tmp/repo" checkout -q "$REF"
src="$tmp/repo/skills/directing-stickman-videos"

rm -rf "$DEST"; mkdir -p "$DEST"
cp -r "$src"/. "$DEST"/
cp "$tmp/repo/LICENSE" "$DEST/LICENSE"
rm -rf "$DEST/tests" "$DEST/examples" "$DEST/node_modules"
find "$DEST" -name __pycache__ -type d -prune -exec rm -rf {} +
for d in $DROP_ASSETS; do rm -rf "$DEST/assets/$d"; done
for d in $DROP_AUDIO; do rm -rf "$DEST/assets/b-audio-library/audio/$d"; done

KEEP_MUSIC="$KEEP_MUSIC" python3 - "$DEST/assets/b-audio-library" <<'PY'
import json, os, sys
lib = sys.argv[1]
keep_music = set(os.environ["KEEP_MUSIC"].split())
path = os.path.join(lib, "catalog.json")
catalog = json.load(open(path, encoding="utf-8"))
kept, dropped = [], []
for asset in catalog["assets"]:
    is_music = asset["kind"] == "music"
    present = os.path.isfile(os.path.join(lib, asset["path"]))
    (kept if present and (not is_music or asset["id"] in keep_music) else dropped).append(asset)
for asset in dropped:
    file = os.path.join(lib, asset["path"])
    if os.path.isfile(file):
        os.remove(file)
catalog["assets"] = kept
catalog["description"] = (catalog.get("description") or "") + " Trimmed by the stickman-video skill (scripts/vendor.sh) to the files bundled here."
with open(path, "w", encoding="utf-8") as f:
    json.dump(catalog, f, ensure_ascii=False, indent=2)
    f.write("\n")
print(f"audio catalog: kept {len(kept)} assets, dropped {len(dropped)}")
PY
find "$DEST/assets/b-audio-library/audio" -type d -empty -delete

cat > "$DEST/VENDORED.md" <<MD
# Bundled copy

This folder is the \`directing-stickman-videos\` skill by its authors at https://github.com/doorlessai/stickman-video-director,
MIT licensed (see LICENSE here), copied at commit ${REF} and trimmed by the stickman-video skill (\`.claude/skills/stickman-video/scripts/vendor.sh\`).

Kept: the skill text, scripts, references, fonts, the B9 Whiteboard Animation assets, the style previews, and the audio
library minus four large ambience packs (${DROP_AUDIO}) with three music tracks (${KEEP_MUSIC}). Every
kept audio file keeps its own licence and attribution in \`assets/b-audio-library\`.

Removed: the reference films and art of the other B styles (${DROP_ASSETS}), the examples and the tests. Those styles
need the full skill: install it from its repo in place of this folder.
MD
du -sh "$DEST"
