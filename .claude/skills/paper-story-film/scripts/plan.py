"""First-pass plan from words.json: one scene per sentence or half-sentence (about 2.5-4 s), each a plain "word" scene with
the strongest word (numbers first) as the big word. Claude then rewrites it: picks the kind of every scene (people, paper, count,
bars, word), the slip and sub lines (only words you actually say), and the numbers.

    python -I plan.py <workdir> [--force]
"""
import json
import re
import sys
from pathlib import Path


def score(w):
    n = re.sub(r"[^\w%.]", "", w)
    return (10 if any(c.isdigit() for c in n) else 0) + len(n)


def main():
    wd = Path(sys.argv[1])
    out = wd / "plan.json"
    if out.exists() and "--force" not in sys.argv:
        print("plan.json exists; use --force to overwrite")
        return
    words = json.loads((wd / "assets" / "words.json").read_text())
    scenes, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        dur = w["e"] - words[cur[0]]["s"]
        if (dur >= 2.5 and re.search(r"[.,!?]$", w["w"])) or dur >= 4.0 or i == len(words) - 1:
            k = max(cur, key=lambda j: score(words[j]["w"]))
            scenes.append({"span": [cur[0], cur[-1]], "at": k, "kind": "word", "big": re.sub(r"[^\w%.,$-]", "", words[k]["w"]).strip(".,").capitalize(),
                           "slip": " ".join(words[j]["w"] for j in cur[:k - cur[0]][-4:]).strip(",. ").lower(), "sub": ""})
            cur = []
    out.write_text(json.dumps({"speed": 1.1, "max_gap": 0.2, "accent": "#233B6E", "scenes": scenes}, indent=1))
    for s in scenes:
        print(s["span"], s["big"], "|", s["slip"])


if __name__ == "__main__":
    main()
