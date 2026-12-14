"""First-pass plan from words.json. Claude reviews and edits it (the key words matter most).

    python -I plan.py <workdir>          # writes plan.json only if it does not exist
    python -I plan.py <workdir> --force  # overwrite

Rules (from the reversed edit):
  - a phrase is 2-6 words, ending at a pause > 0.3 s, a sentence end, or the key word
  - each phrase ends on its key word: lead = the words before it (small white), big = the key word
  - a group holds two phrases: the first goes top (big word behind the head), the second goes waist
  - zoom alternates 1.0 / 1.12, a whip blur every third group change
"""
import json
import re
import sys
from pathlib import Path

STOP = set("""a an the and or but so if then than that this these those to of in on at by for with from as is are was were be been
being am do does did have has had i you he she it we they me him her us them my your his its our their what which who whom why how
when where there here just very really really not no yes all any some can could will would should may might must shall about into
over under up down out off again also too only own same both each few more most other such nor yeah okay ok like gonna wanna got get
it's i'll i'm i've i'd you're you'll you've we're we'll they're they've that's there's here's what's don't doesn't didn't isn't
aren't wasn't can't won't let's one two three says said say start started started thing things stuff lot""".split())


def norm(w):
    return re.sub(r"[^\w']", "", w).lower()


def score(w):
    n = norm(w["w"])
    if not n or n in STOP:
        return 0
    return len(n) + (3 if w["w"][:1].isupper() else 0) + (2 if any(c.isdigit() for c in n) else 0)


def phrases(words):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        gap = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 9
        end = gap > 0.3 or re.search(r"[.!?]$", w["w"]) or len(cur) >= 6
        if end and (len(cur) >= 2 or gap > 0.6 or i + 1 == len(words)):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    res, carry = [], []
    for p in out:
        p = carry + p
        carry = []
        while p:
            if all(score(words[i]) == 0 for i in p):        # only filler left: hand it to the next phrase
                carry = p
                break
            k = max(p, key=lambda i: (score(words[i]), -i))  # best word, ties -> earlier
            res.append({"lead": [p[0], k - 1] if k > p[0] else None, "big": k})
            p = [i for i in p if i > k]                      # the rest makes its own phrase(s)
    if carry and res:                                        # trailing filler joins the last phrase's lead
        res.append({"lead": [carry[0], carry[-2]] if len(carry) > 1 else None, "big": carry[-1]})
    return res


def main():
    wd = Path(sys.argv[1])
    out = wd / "plan.json"
    if out.exists() and "--force" not in sys.argv:
        print("plan.json exists; use --force to overwrite")
        return
    words = json.loads((wd / "assets" / "words.json").read_text())
    ph = phrases(words)
    groups, i = [], 0
    while i < len(ph):
        g = {"top": ph[i], "zoom": 1.0 if len(groups) % 2 == 0 else 1.12}
        nxt = ph[i + 1] if i + 1 < len(ph) else None
        if nxt and (nxt["lead"] is None or nxt["lead"][1] - nxt["lead"][0] < 4):
            g["waist"] = nxt
            i += 2
        else:
            i += 1
        if len(groups) % 3 == 2:
            g["whip_after"] = True
        groups.append(g)
    if groups:
        groups[-1].pop("whip_after", None)
    plan = {"speed": 1.1, "max_gap": 0.25, "grade": "moody", "color": "#D4F062", "waist_y": 0.765, "groups": groups}
    out.write_text(json.dumps(plan, indent=1))
    for gi, g in enumerate(groups):
        line = []
        for slot in ("top", "waist"):
            if slot in g:
                s = g[slot]
                lead = " ".join(words[j]["w"] for j in range(s["lead"][0], s["lead"][1] + 1)) if s["lead"] else ""
                line.append(f"{slot}: {lead} [{words[s['big']]['w'].upper()}]")
        print(f"g{gi} z{g['zoom']}{' whip' if g.get('whip_after') else ''} | " + " | ".join(line))


if __name__ == "__main__":
    main()
