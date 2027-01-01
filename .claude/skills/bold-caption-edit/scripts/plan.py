"""First-pass plan from words.json. Claude reviews it (key words and names matter most).

    python -I plan.py <workdir> [--force]

Rules (bold-caption style):
  - captions come 1-3 words at a time (a "chunk"), never more than about 0.9 s on screen; a chunk ends early at , . ! ?
  - one key word in some chunks gets the highlight colour (the word that carries the meaning: a number, a name, a strong noun or verb)
  - the shot punches in or out on a hard cut every 2-3 s ("beats"), alternating 1.0 and about 1.2 zoom
"""
import json
import re
import sys
from pathlib import Path

STOP = set("""a an the and or but so if then than that this these those to of in on at by for with from as is are was were be been
am do does did have has had i you he she it we they me him her us them my your his its our their what which who how when where there
here just very really not no all any some can could will would should about into over up out also too only own it's i'm you're
that's there's don't like get got one thing things""".split())


def norm(w):
    return re.sub(r"[^\w'$%]", "", w).lower()


def score(w):
    n = norm(w)
    if not n or n in STOP:
        return 0
    return len(n) + (3 if any(c.isdigit() for c in n) else 0) + (2 if w[:1].isupper() and w != "I" else 0)


def main():
    wd = Path(sys.argv[1])
    out = wd / "plan.json"
    if out.exists() and "--force" not in sys.argv:
        print("plan.json exists; use --force to overwrite")
        return
    words = json.loads((wd / "assets" / "words.json").read_text())
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        dur = w["e"] - words[cur[0]]["s"]
        if len(cur) == 3 or dur > 0.8 or re.search(r"[.,!?]$", w["w"]) or i == len(words) - 1:
            chunks.append(cur)
            cur = []
    plan_chunks, n_key = [], 0
    for c in chunks:
        k = max(c, key=lambda i: score(words[i]["w"]))
        key = k if score(words[k]["w"]) >= 6 else None
        n_key += key is not None
        plan_chunks.append({"span": [c[0], c[-1]], "key": key})
    beats, cur, t0 = [], [], None
    for c in plan_chunks:
        if t0 is None:
            t0 = words[c["span"][0]]["s"]
        cur.append(c)
        if words[c["span"][1]]["e"] - t0 >= 2.2:
            beats.append([cur[0]["span"][0], cur[-1]["span"][1]])
            cur, t0 = [], None
    if cur:
        if beats:
            beats[-1][1] = cur[-1]["span"][1]
        else:
            beats.append([cur[0]["span"][0], cur[-1]["span"][1]])
    plan = {"speed": 1.1, "max_gap": 0.15, "caption_y": 0.75, "colors": ["#FFE11F", "#38F27A"],
            "beats": [{"span": b, "zoom": [1.0, 1.22][k % 2]} for k, b in enumerate(beats)], "chunks": plan_chunks}
    out.write_text(json.dumps(plan, indent=1))
    for c in plan_chunks:
        a, b = c["span"]
        print(" ".join(("[" + words[i]["w"] + "]") if i == c["key"] else words[i]["w"] for i in range(a, b + 1)), end=" | ")
    print(f"\n{len(plan_chunks)} chunks, {n_key} key words, {len(beats)} beats")


if __name__ == "__main__":
    main()
