"""First-pass plan from words.json. Claude reviews and edits it.

    python -I plan.py <workdir> [--force]

Rules (from the reversed edit):
  - a new poster scene on every phrase, 1-3 s each (never longer)
  - each scene: label = the first few words (small, spaced caps), big = the key words (1-2), sub = what follows (small italic)
  - backdrops rotate sunset, glow, burst, city, teal so no two neighbours match
"""
import json
import re
import sys
from pathlib import Path

STOP = set("""a an the and or but so if then than that this these those to of in on at by for with from as is are was were be been
being am do does did have has had i you he she it we they me him her us them my your his its our their what which who whom why how
when where there here just very really not no yes all any some can could will would should about into over up out off again also too
only own same each more most other such like get got it's i'll i'm that's there's don't says said say thing things lot""".split())
BGS = ["sunset", "glow", "burst", "city", "teal"]


def norm(w):
    return re.sub(r"[^\w'$]", "", w).lower()


def score(words, i):
    w, n = words[i]["w"], norm(words[i]["w"])
    if not n or n in STOP:
        return 0
    start = i == 0 or re.search(r"[.!?]$", words[i - 1]["w"])
    return len(n) + (4 if w[:1].isupper() and not start and w != "I" else 0) + (3 if any(c.isdigit() for c in n) else 0)


def main():
    wd = Path(sys.argv[1])
    out = wd / "plan.json"
    if out.exists() and "--force" not in sys.argv:
        print("plan.json exists; use --force to overwrite")
        return
    words = json.loads((wd / "assets" / "words.json").read_text())
    phrases, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        dur = w["e"] - words[cur[0]]["s"]
        gap = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 9
        if (dur >= 1.0 and (gap > 0.25 or re.search(r"[.,!?]$", w["w"]))) or dur >= 2.4:
            phrases.append(cur)
            cur = []
    if cur:
        phrases.append(cur)
    groups = []
    for pi, p in enumerate(phrases):
        k = max(p, key=lambda i: (score(words, i), -i))
        bigr = [k, k + 1] if k + 1 in p and score(words, k + 1) >= 4 else [k, k]
        groups.append({"span": [p[0], p[-1]], "label": [p[0], k - 1] if k > p[0] else None, "big": bigr,
                       "sub": [bigr[1] + 1, p[-1]] if bigr[1] < p[-1] else None, "bg": BGS[pi % len(BGS)], "zoom": 1.0})
    plan = {"speed": 1.1, "max_gap": 0.25, "grade": "film", "solid_from": 1.0, "caption_y": 0.80, "groups": groups}
    out.write_text(json.dumps(plan, indent=1))
    print(" ".join(f"{i}:{w['w']}" for i, w in enumerate(words)))
    txt = lambda r: " ".join(words[i]["w"] for i in range(r[0], r[1] + 1)) if r else ""
    for gi, g in enumerate(groups):
        print(f"s{gi} {g['bg']:6} | ({txt(g['label'])}) {txt(g['big']).upper()} ({txt(g['sub'])})")


if __name__ == "__main__":
    main()
