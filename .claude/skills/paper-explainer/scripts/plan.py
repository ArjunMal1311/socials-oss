"""First-pass plan from words.json. Claude reviews and edits it.

    python -I plan.py <workdir> [--force]

Rules (from the reversed edit):
  - a section is 2.4-4 s of speech: a small grey lead-in, a few big words, an optional small grey tail
  - one or two key words per section get a hand mark: coral serif italic with a drawn underline ("ul"),
    a yellow highlighter swipe ("hl") or a drawn circle ("circle")
  - the footage card alternates right and left; leave it out (null) only when the big text needs the full width
"""
import json
import re
import sys
from pathlib import Path

STOP = set("""a an the and or but so if then than that this these those to of in on at by for with from as is are was were be been
being am do does did have has had i you he she it we they me him her us them my your his its our their what which who whom why how
when where there here just very really not no yes all any some can could will would should may might must about into over under up
down out off again also too only own same both each few more most other such like get got it's i'll i'm that's there's don't
says said say thing things lot""".split())
MARKS = ["ul", "hl", "circle"]


def norm(w):
    return re.sub(r"[^\w'$]", "", w).lower()


def score(words, i):
    w, n = words[i]["w"], norm(words[i]["w"])
    if not n or n in STOP:
        return 0
    start = i == 0 or re.search(r"[.!?]$", words[i - 1]["w"])
    return len(n) + (4 if w[:1].isupper() and not start and w != "I" else 0) + (3 if any(c.isdigit() for c in n) else 0)


def sections(words):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        dur = w["e"] - words[cur[0]]["s"]
        gap = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 9
        if (dur >= 2.4 and (gap > 0.25 or re.search(r"[.,!?]$", w["w"]))) or dur >= 4.0:
            out.append(cur)
            cur = []
    if cur:
        if out and len(cur) < 3:
            out[-1] += cur
        else:
            out.append(cur)
    return out


def main():
    wd = Path(sys.argv[1])
    out = wd / "plan.json"
    if out.exists() and "--force" not in sys.argv:
        print("plan.json exists; use --force to overwrite")
        return
    words = json.loads((wd / "assets" / "words.json").read_text())
    groups = []
    for si, s in enumerate(sections(words)):
        n = len(s)
        nl = min(4, max(0, n // 3)) if n >= 5 else 0
        body = s[nl:]
        k = max(body[:6], key=lambda i: (score(words, i), -i))
        big_end = min(body[-1], max(k, body[0] + 1), body[0] + 5)
        g = {"span": [s[0], s[-1]],
             "lead": [s[0], s[nl - 1]] if nl else None,
             "big": [body[0], big_end],
             "tail": [big_end + 1, s[-1]] if big_end < s[-1] else None,
             "keys": [{"i": k, "mark": MARKS[si % 3]}],
             "card": ["right", "left"][si % 2]}
        groups.append(g)
    plan = {"speed": 1.1, "max_gap": 0.25, "color": "#D4553F", "card_y": 0.16, "groups": groups}
    out.write_text(json.dumps(plan, indent=1))
    print(" ".join(f"{i}:{w['w']}" for i, w in enumerate(words)))
    txt = lambda r: " ".join(words[i]["w"] for i in range(r[0], r[1] + 1)) if r else ""
    for gi, g in enumerate(groups):
        print(f"s{gi} card={g['card']} | ({txt(g['lead'])}) {txt(g['big']).upper()} ({txt(g['tail'])}) "
              f"keys={[(words[x['i']]['w'], x['mark']) for x in g['keys']]}")


if __name__ == "__main__":
    main()
