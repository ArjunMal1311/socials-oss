"""First-pass plan from words.json. Claude reviews it (key words, card title and rows matter most).

    python -I plan.py <workdir> [--force]

Rules (from the reversed edit):
  - a beat is about 2 s of speech (1.4-2.6 s), ending after a strong word; the look changes on every beat
  - order: speaker, speaker, cards, speaker, button, speaker, cards ... - a scene without you roughly every third beat,
    never first or last
  - the key word ("big") is the strongest word of the beat: it lands in serif italic, the words before it in small sans
  - speaker beats get a cream card behind your head (title = the key words, rows = short phrases you say, lit as said)
"""
import json
import re
import sys
from pathlib import Path

STOP = set("""a an the and or but so if then than that this these those to of in on at by for with from as is are was were be been
am do does did have has had i you he she it we they me him her us them my your his its our their what which who how when where there
here just very really not no all any some can could will would should about into over up out also too only own it's i'm you're
that's there's don't like get got one thing things now""".split())


def norm(w):
    return re.sub(r"[^\w'$%]", "", w).lower()


def score(w):
    n = norm(w)
    return 0 if not n or n in STOP else len(n) + (3 if any(c.isdigit() for c in n) else 0) + (2 if w[:1].isupper() and w != "I" else 0)


def main():
    wd = Path(sys.argv[1])
    out = wd / "plan.json"
    if out.exists() and "--force" not in sys.argv:
        print("plan.json exists; use --force to overwrite")
        return
    words = json.loads((wd / "assets" / "words.json").read_text())
    beats, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        dur = w["e"] - words[cur[0]]["s"]
        if (dur >= 1.4 and (re.search(r"[.,!?]$", w["w"]) or score(w["w"]) >= 6)) or dur >= 2.6:
            beats.append(cur)
            cur = []
    if cur:
        (beats[-1].extend(cur) if beats else beats.append(cur))
    order = ["speaker", "speaker", "cards", "speaker", "button", "speaker", "cards"]
    groups = []
    for bi, b in enumerate(beats):
        k = max(b, key=lambda i: (score(words[i]["w"]), i))
        mode = order[bi % len(order)] if 0 < bi < len(beats) - 1 else "speaker"
        g = {"span": [b[0], b[-1]], "big": [k], "mode": mode, "zoom": 1.0}
        clean = lambda ix: " ".join(re.sub(r"[^\w'$%.-]", "", words[i]["w"]).rstrip(".") for i in ix)
        if mode == "speaker":
            g["pill"] = clean(b[:3])
            if bi % 2 == 0:
                g["card"] = {"title": clean([k]).capitalize(), "rows": [clean(b[:2]), clean(b[-2:])]}
        elif mode == "cards":
            g["cards"] = [clean([i]) for i in b if score(words[i]["w"]) >= 4][:3] or [clean([k])]
            g["search"] = clean(b[b.index(k) + 1:]) if b.index(k) < len(b) - 1 else clean(b)
        groups.append(g)
    (out).write_text(json.dumps({"speed": 1.1, "max_gap": 0.25, "grade": "warm", "bg_dim": 0.55, "bg_sat": 0.55, "tint": "#7B5CFF",
                                 "tint_mix": 0.5, "color": "#8E72FF", "caption_y": 0.71, "groups": groups}, indent=1))
    for g in groups:
        a, b = g["span"]
        print(f'{g["mode"]:8s} | ' + " ".join(("[" + words[i]["w"] + "]") if i in g["big"] else words[i]["w"] for i in range(a, b + 1)))


if __name__ == "__main__":
    main()
