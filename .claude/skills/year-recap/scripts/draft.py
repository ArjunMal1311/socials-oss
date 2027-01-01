"""Write a first plan.json from what moves.py found: tiles from the whole year, and full-screen moments whose holds add up to the beats there are.

draft.py <work> --hero v0123 [--seconds 28] [--song song.mp3 --song-from 42.5] [--drop 6.5] [--bpm 120] [--text 2026] [--not v0007,p0031]

It is a draft. It knows where most happens, not who is in it: look at "recap.py moments" and swap what does not belong, by number.
"""
import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from index import load  # noqa: E402
from recap import tunnel_times  # noqa: E402

TILES, FEWEST = 60, 16
PATTERN = [.5, .5, 1, .5, 1]  # beats: most moments are quick, a few can be looked at


def outings(items, gap=90):
    """Which outing every item belongs to: a pause of more than an hour and a half starts a new one."""
    out, n, before = {}, -1, None
    for i in sorted(items, key=lambda i: i["when"]):
        t = datetime.fromisoformat(i["when"])
        if before is None or (t - before).total_seconds() > gap * 60:
            n += 1
        out[i["id"]], before = n, t
    return out


def spread(rows, group, count, taken=(), most=2):
    """The best rows, but round after round one of every outing, so that no day fills the year. Never two seconds of a clip that are close together, and a clip at most twice."""
    chosen, taken = [], list(taken)
    turn, left = 1, list(rows)
    while left and len(chosen) < count:
        seen, rest = {}, []
        for r in left:
            g = group[r["id"]]
            if any(r["id"] == t["id"] and abs(r["at"] - t["at"]) < 1.5 for t in taken) or sum(r["id"] == c["id"] for c in chosen) >= most:
                continue
            if seen.get(g) or len(chosen) >= count:
                rest.append(r)
                continue
            seen[g] = True
            chosen.append(r)
            taken.append(r)
        left, turn = rest, turn + 1
    return chosen


def holds(beats):
    """Lengths in beats: a long first and last moment, the pattern between them, and exactly as many beats as there are."""
    first, last = 1.5, 2
    out, room = [], round((beats - first - last) * 2) / 2
    while room > 0:
        h = min(PATTERN[len(out) % len(PATTERN)], room)
        out.append(h)
        room -= h
    return [first, *out, last]


def mixed(rows, group):
    """An order in which neighbours come from different outings and different times of the year."""
    rows = sorted(rows, key=lambda r: (r["when"], r["at"]))
    step = next((k for k in range(max(2, round(len(rows) * .38)), len(rows) + 2) if math.gcd(k, len(rows)) == 1), 1)
    order = [rows[(n * step) % len(rows)] for n in range(len(rows))]
    for n in range(1, len(order) - 1):
        if group[order[n]["id"]] == group[order[n - 1]["id"]]:
            other = next((k for k in range(n + 1, len(order)) if group[order[k]["id"]] != group[order[n - 1]["id"]]), None)
            if other:
                order[n], order[other] = order[other], order[n]
    return order


def draft(work, a):
    items = {i["id"]: i for i in load(work) if not i.get("skip")}
    never = [x for x in (a.never or "").split(",") if x]
    if a.hero not in items:
        raise SystemExit(f"--hero: there is no {a.hero} in index.json")
    if not (work / "moves.json").exists():
        raise SystemExit("moves.json is not there yet: run moves.py first")
    away = {a.hero, *never}
    rows = [r for r in json.loads((work / "moves.json").read_text()) if r["id"] in items and r["id"] not in away]
    good = [r for r in rows if r["j"] < 6 and r.get("light", 99) > 55] or rows  # much shaking is a blur, and dark is nothing at all
    tall = lambda r: items[r["id"]]["h"] >= 1.2 * items[r["id"]]["w"]
    good.sort(key=lambda r: -r["m"] / (1 + .5 * r["j"]) * (1 if tall(r) else .6))  # a wide clip loses its sides when it fills the screen
    group = outings(items.values())

    seconds = a.seconds
    ending = 6 if seconds >= 20 else 1.9
    plan = {"text": a.text, "shape": a.shape, "seconds": seconds, "ending": ending, "fade": 2.5 if ending > 3 else .5, "fps": 60, "counter": True, "never": never,
            "hero": {"id": a.hero, "back": [.5, .45], "zoom": [1.1, 1.2], "grade": "teal"}, "year": {"at": [.5, .46], "width": .33}}
    if a.song:
        plan["music"] = {"file": str(Path(a.song).expanduser().resolve()), "from": a.song_from}
    if a.drop or not a.song:
        plan["drop"] = a.drop or 6.5
    if a.bpm or not a.song:
        plan["bpm"] = a.bpm or 120
    t = tunnel_times({**plan, "clips": [{"id": "x"}] * 20})
    lengths = holds(round((t["end"] - t["fill"]) / t["beat"]))

    big = spread(good, group, len(lengths))
    if len(big) < len(lengths):  # a small folder: fewer moments that stay longer
        if len(big) < 8:
            raise SystemExit(f"only {len(big)} lively seconds in the videos: this needs at least 8, better 40. More videos, or a shorter --seconds")
        beats, n = sum(lengths), len(big)
        lengths = [max(.5, int(beats / n * 2) / 2)] * n
        for k in range(round((beats - sum(lengths)) * 2)):
            lengths[(k * 3 + n - 1) % n] += .5
    small = spread(good, group, TILES, big)
    order = mixed(big, group)
    tiles = [{"id": r["id"], "from": r["at"], **({"upright": True} if tall(r) else {})} for r in small]
    if len(tiles) < TILES:  # photos only fly past small
        photos = sorted((i for i in items.values() if i["kind"] == "photo" and i["id"] not in away and i.get("light", 99) > 40), key=lambda i: -i.get("sharp", 0))
        photos = spread([{"id": i["id"], "at": 0, "when": i["when"]} for i in photos], group, TILES - len(tiles))
        tiles += [{"id": r["id"], "still": True, **({"upright": True} if tall(r) else {})} for r in photos]
    if len(tiles) < FEWEST:  # the same clips again, at the second that fills the screen later
        tiles += [{"id": r["id"], "from": r["at"], **({"upright": True} if tall(r) else {})} for r in big[:FEWEST - len(tiles)]]
    if len(tiles) < FEWEST:
        raise SystemExit(f"only {len(tiles)} clips and photos: a recap needs at least {FEWEST}")
    plan["clips"] = sorted(tiles, key=lambda c: items[c["id"]]["when"])
    plan["moments"] = [{"id": r["id"], "from": r["at"], "hold": h} for r, h in zip(order, lengths)]
    return plan


def write(plan, path):
    """One clip on a line, so that it can be read and changed by hand."""
    parts = [f" {json.dumps(k)}: " + ("[\n" + ",\n".join("  " + json.dumps(c, ensure_ascii=False) for c in v) + "\n ]" if k in ("clips", "moments") else json.dumps(v, ensure_ascii=False))
             for k, v in plan.items()]
    path.write_text("{\n" + ",\n".join(parts) + "\n}\n")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("work")
    p.add_argument("--hero", required=True, help="the clip or photo of the person from behind")
    p.add_argument("--seconds", type=float, default=28)
    p.add_argument("--song")
    p.add_argument("--song-from", type=float, default=0, help="the second of the song at which the video begins")
    p.add_argument("--drop", type=float, help="the second of the video at which the song opens up")
    p.add_argument("--bpm", type=float)
    p.add_argument("--text", default="2026")
    p.add_argument("--shape", default="9:16")
    p.add_argument("--not", dest="never", help="ids that must never be in it, like v0007,p0031")
    p.add_argument("--plan", default="plan.json")
    p.add_argument("--force", action="store_true", help="write over a plan that is already there")
    a = p.parse_args()
    work = Path(a.work).expanduser().resolve()
    path = work / a.plan
    if path.exists() and not a.force:
        raise SystemExit(f"{path} is already there; give another name with --plan, or --force to write over it")
    plan = draft(work, a)
    write(plan, path)
    videos = sum("still" not in c for c in plan["clips"])
    print(f"{path}: {len(plan['clips'])} tiles ({videos} videos), {len(plan['moments'])} full-screen moments, {plan['seconds']:g} s")
    print("now set hero (back, zoom, grade, or behind / follow), then look at: recap.py moments <work>")


if __name__ == "__main__":
    main()
