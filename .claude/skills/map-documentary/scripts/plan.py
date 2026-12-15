"""First-pass plan.json: one scene per line of the script, placed on the recorded voice.

    python -I plan.py <workdir> [--script script.json] [--force]

Reads assets/words.json (from transcribe.py). With --script (the JSON that the write-script skill saves: hook, beats,
close) every line of the script becomes one scene and its span is found by aligning the script's words with what was
actually said, so a re-take that drops or adds a word still lines up. Without --script it cuts the transcript into
scenes of about 3-5 s. Claude then fills in the places (lat, lon, zoom), the numbers and the captions.
"""
import difflib
import json
import re
import sys
from pathlib import Path


def norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
        "eighteen nineteen").split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()


def canon(word: str) -> str:
    """One spelling for a number, so a script that says "seventeen" lines up with a transcript that wrote "17"."""
    n = norm(word)
    if n in ONES:
        return str(ONES.index(n))
    for k, t in enumerate(TENS):
        if n == t:
            return str(20 + 10 * k)
        if n.startswith(t) and n[len(t):] in ONES[1:10]:
            return str(20 + 10 * k + ONES.index(n[len(t):]))
    return n


def script_lines(path: Path) -> list[str]:
    d = json.loads(path.read_text())
    return [x for x in [d.get("hook", ""), *d.get("beats", []), d.get("close", "")] if x and x.strip()]


def align(lines: list[str], words: list[dict]) -> list[list[int]]:
    """For every line, the [first, last] word index in the recording. Lines fill the whole recording without gaps."""
    # Align letter by letter, not word by word: whisper splits and merges words ("Thirty" "-six", "49" ",000",
    # "An" for "And"), and letters line up through all of that.
    said, owner, line_at = "", [], []
    for u, line in enumerate(lines):
        line_at.append(len(said))
        n = "".join(canon(t) for t in line.replace("-", "").split())
        said += n
        owner += [u] * len(n)
    heard, word_of = "", []
    for i, w in enumerate(words):
        n = canon(w["w"].replace("-", ""))
        heard += n
        word_of += [i] * len(n)
    hit = {}
    for a, b, size in difflib.SequenceMatcher(None, said, heard, autojunk=False).get_matching_blocks():
        for k in range(size):
            hit[a + k] = b + k
    first = [None] * len(lines)
    for k, u in enumerate(owner):
        if k in hit and first[u] is None and k - line_at[u] < 12:
            # step back over the line's first letters that were not matched
            first[u] = word_of[max(0, hit[k] - (k - line_at[u]))]
    # a line nothing matched in is merged into the line before it
    starts = []
    for u, f in enumerate(first):
        if f is None:
            continue
        if starts and f <= starts[-1]:
            continue
        starts.append(f)
    if not starts:
        return []
    starts[0] = 0
    return [[f, max(f, (starts[k + 1] - 1) if k + 1 < len(starts) else len(words) - 1)] for k, f in enumerate(starts)]


def by_time(words: list[dict]) -> list[list[int]]:
    spans, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        dur = w["e"] - words[cur[0]]["s"]
        if (dur >= 3.0 and re.search(r"[.!?]$", w["w"])) or dur >= 5.0 or i == len(words) - 1:
            spans.append([cur[0], cur[-1]])
            cur = []
    return spans


def main():
    wd = Path(sys.argv[1])
    out = wd / "plan.json"
    if out.exists() and "--force" not in sys.argv:
        print("plan.json exists; use --force to overwrite")
        return
    words = json.loads((wd / "assets" / "words.json").read_text())
    spans = []
    if "--script" in sys.argv:
        spans = align(script_lines(Path(sys.argv[sys.argv.index("--script") + 1])), words)
        if not spans:
            print("the script did not match the recording; falling back to a cut by time")
    spans = spans or by_time(words)
    scenes = []
    for a, b in spans:
        nums = [i for i in range(a, b + 1) if any(c.isdigit() for c in words[i]["w"])]
        scenes.append({"span": [a, b], "at": nums[0] if nums else a, "kind": "satellite", "place": "", "date": "",
                       "lat": None, "lon": None, "zoom": 16, "caption": "",
                       "_said": " ".join(w["w"] for w in words[a:b + 1])})
    out.write_text(json.dumps({"speed": 1.05, "max_gap": 0.25, "accent": "#E63B2E", "scenes": scenes}, indent=1))
    for i, s in enumerate(scenes):
        print(i, s["span"], s["_said"])
    print(f"wrote {out}: now fill kind, lat, lon, zoom, place, date, caption (and big/count, pins, ring, route) for every scene")


if __name__ == "__main__":
    main()
