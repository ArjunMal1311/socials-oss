"""First-pass storyboard, and the readable table made from it.

    python -I plan.py <workdir> [--force]     words.json -> storyboard.json (one row per sentence) + storyboard.md
    python -I plan.py <workdir> --md          storyboard.json -> storyboard.md only (after you edit the rows)

A row is one line the speaker says. The agent fills in `show` (what is on screen) per row; the person
approves storyboard.md before anything is rendered.
"""
import json
import re
import sys
from pathlib import Path

TOOLS = {
    "caption": "faster-whisper word times + HyperFrames",
    "behind": "rembg person cut-out + HyperFrames",
    "cutout": "rembg person cut-out",
    "repo": "GitHub API card",
    "icons": "SVGs drawn by Claude",
    "prompt": "HyperFrames prompt bar",
    "magazine": "rembg cut-out + serif masthead",
    "image": "your screenshot",
    "pip": "your clip",
    "zoom": "HyperFrames recursive zoom",
    "wall": "yt-dlp reels + 3x3 grid",
    "doc": "this storyboard as a card",
}


def describe(e):
    t = e["type"]
    if t == "behind":
        return f'"{e["text"].replace(chr(10), " / ")}" behind the head ({e.get("style", "solid")})'
    if t == "cutout":
        return "speaker cut out on a checkerboard"
    if t == "repo":
        return f'GitHub card {e["repo"]}'
    if t == "icons":
        return (f'icons {", ".join(Path(f).stem for f in e["files"])}' + (" crossed out" if e.get("cross") else "")
                + (f' + "{e["label"]}"' if e.get("label") else ""))
    if t == "prompt":
        return f'prompt bar types "{e["text"][:60]}"'
    if t == "magazine":
        return f'magazine cover, masthead "{e["masthead"]}"'
    if t == "image":
        return f'screenshot card {Path(e["file"]).name}'
    if t == "pip":
        return f'clip {Path(e["file"]).name} in a corner card'
    if t == "zoom":
        return "shot shrinks into itself 3 deep, push through with spin + blur"
    if t == "wall":
        return f'3x3 wall, {len(e.get("reels", []))} reels around the shot'
    if t == "doc":
        return "the storyboard itself as a doc card"
    return t


def to_md(sb):
    words = sb["words"]
    lines = [f'# {sb.get("title", "Storyboard")}', "", "| # | time | says | on screen | tools |", "|---|---|---|---|---|"]
    for r in sb["rows"]:
        t = words[r["from"]]["s"]
        shows = [describe(e) for e in r["show"]]
        tools = [TOOLS.get(e["type"], e["type"]) for e in r["show"]]
        if r.get("grade"):
            shows.append(f'grade {r["grade"]}' + (" with before/after slider" if r.get("slider") else "")
                         + (" + grade panel" if r.get("panel") else ""))
            tools.append("numpy grade (curves, saturation, vignette)")
        if r.get("punch"):
            shows.append("punch-in")
        if r.get("whip"):
            shows.append("whip pan in")
        if r.get("captions", True):
            tools.append(TOOLS["caption"])
        lines.append(f'| {r["n"]} | {t:.1f} | {r["says"]} | {"; ".join(shows) or "captions only"} | {", ".join(dict.fromkeys(tools))} |')
    return "\n".join(lines) + "\n"


def main():
    wd = Path(sys.argv[1])
    sbp = wd / "storyboard.json"
    if "--md" in sys.argv:
        sb = json.loads(sbp.read_text())
        sb["words"] = json.loads((wd / "assets" / "words.json").read_text())
        (wd / "storyboard.md").write_text(to_md(sb))
        print((wd / "storyboard.md").read_text())
        return
    if sbp.exists() and "--force" not in sys.argv:
        sys.exit(f"{sbp} exists; pass --force to overwrite it")
    words = json.loads((wd / "assets" / "words.json").read_text())
    rows, start = [], 0
    for i, w in enumerate(words):
        end_sentence = re.search(r"[.!?]$", w["w"]) or i == len(words) - 1
        long_gap = i + 1 < len(words) and words[i + 1]["s"] - w["e"] > 0.6
        if end_sentence or long_gap:
            rows.append({"n": len(rows) + 1, "from": start, "to": i,
                         "says": " ".join(x["w"] for x in words[start:i + 1]),
                         "show": [], "grade": None, "slider": False, "panel": False,
                         "punch": False, "whip": False, "captions": True, "hl": []})
            start = i + 1
    sb = {"title": "Storyboard", "max_gap": 0.4, "speed": 1.0, "rows": rows}
    sbp.write_text(json.dumps(sb, indent=1))
    (wd / "storyboard.md").write_text(to_md({**sb, "words": words}))
    print(f"{len(rows)} rows -> {sbp}")
    print(" ".join(f"{i}:{w['w']}" for i, w in enumerate(words)))


if __name__ == "__main__":
    main()
