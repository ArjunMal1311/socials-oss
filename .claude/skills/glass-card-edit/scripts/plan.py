"""First-pass plan from words.json. Claude reviews and edits it (the key words matter most).

    python -I plan.py <workdir>          # writes plan.json only if it does not exist
    python -I plan.py <workdir> --force  # overwrite

Rules (from the reversed edit):
  - a beat is 1.1-2 s of speech, ending right after a strong word when it can; the look changes on every beat
  - four kinds of beat, in this order by default: card (glass phone card behind your head), trend (glowing line + arrow tile),
    orb (gold orb with glass cards fanning out), trend, word (one heavy word over your head to close)
  - the key word is the strongest word of the beat; it turns gold script in the captions
"""
import json
import re
import sys
from pathlib import Path

STOP = set("""a an the and or but so if then than that this these those to of in on at by for with from as is are was were be been
being am do does did have has had i you he she it we they me him her us them my your his its our their what which who whom why how
when where there here just very really not no yes all any some can could will would should may might must shall about into
over under up down out off again also too only own same both each few more most other such nor yeah okay ok like gonna wanna got get
it's i'll i'm i've i'd you're you'll you've we're we'll they're they've that's there's here's what's don't doesn't didn't isn't
aren't wasn't can't won't let's says said say start started thing things stuff lot expect would
someone something everyone anything incredibly makes make love one""".split())


def norm(w):
    return re.sub(r"[^\w'$]", "", w).lower()


def score(words, i):
    w = words[i]["w"]
    n = norm(w)
    if not n or n in STOP:
        return 0
    start = i == 0 or re.search(r"[.!?]$", words[i - 1]["w"])
    return len(n) + (4 if w[:1].isupper() and not start and w != "I" else 0) + (3 if any(c.isdigit() for c in n) else 0)


def beats(words):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        dur = w["e"] - words[cur[0]]["s"]
        gap = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 9
        strong = score(words, i) >= 5 or (i + 1 < len(words) and score(words, i) >= 4 and score(words, i + 1) == 0)
        end = (dur >= 1.1 and (gap > 0.25 or re.search(r"[.,!?]$", w["w"]) or strong)) or dur >= 2.0
        if end and any(score(words, j) for j in cur):
            out.append(cur)
            cur = []
    if cur:
        if out:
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
    for bi, b in enumerate(beats(words)):
        k = max(b, key=lambda i: (score(words, i), -i))
        big = [k]
        for j in (k + 1, k - 1):
            if words[j]["w"].startswith("-") if j in b else True:
                continue                     # pair with a strong neighbour ("ten years", "shift command")
            if j in b and score(words, j) >= 4 and len(norm(words[k]["w"]) + norm(words[j]["w"])) <= 14:
                big = sorted([k, j])
                break
        mode = ["card", "trend", "orb", "trend", "card"][bi % 5]
        g = {"span": [b[0], b[-1]], "big": big, "mode": mode, "zoom": 1.0}
        if mode == "orb":
            g["cards"] = []
        groups.append(g)
    if groups:
        groups[-1]["mode"] = "word"                    # close on one heavy word over you
    strong = sorted({words[i]["w"].strip(".,") for g in groups for i in g["big"]}, key=len, reverse=True)
    for g in groups:
        if g["mode"] == "orb":
            g["cards"] = strong[:6]                    # Claude: replace with the 4-6 words the viewer should keep
    plan = {"speed": 1.1, "max_gap": 0.25, "grade": "studio", "room_mix": 0.15, "studio": [[150, 28, 56], [34, 5, 14]],
            "color": "#E8B85C", "caption_y": 0.76, "groups": groups}
    out.write_text(json.dumps(plan, indent=1))
    for i, w in enumerate(words):
        print(f"{i}:{w['w']}", end=" ")
    print()
    for gi, g in enumerate(groups):
        text = " ".join(words[i]["w"] for i in range(g["span"][0], g["span"][1] + 1))
        key = " ".join(words[i]["w"] for i in g["big"]).upper()
        print(f"g{gi} {g['mode']:8} z{g['zoom']} | [{key}] {text}")


if __name__ == "__main__":
    main()
