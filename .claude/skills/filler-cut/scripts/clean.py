"""Find fillers, false starts and long pauses, cut them out, and write a report.

    python -I clean.py <clip> <workdir> [--max-pause 0.3] [--keep-pause 0.12]

Reads assets/words.json (and plan.json if present: {"remove": [word indexes], "keep": [word indexes]} to overrule).
Writes assets/clean.mp4, assets/clean.wav and assets/report.json:
  {"cuts": [{"kind": "filler"|"repeat"|"pause", "text": "...", "t0": s, "t1": s}], "segments": [[orig_start, orig_end, clean_start]],
   "words": [...clean words on the new timeline], "duration": s, "orig_duration": s}
Rules: filler words (um, uh, er, ah, hmm, erm); a word or phrase of up to 3 words said twice in a row (the first take goes);
pauses longer than --max-pause are shortened to --keep-pause.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

FILLERS = {"um", "umm", "uh", "uhh", "er", "erm", "ah", "hmm", "mm"}


def norm(w):
    return re.sub(r"[^\w']", "", w).lower()


def main():
    clip, wd = Path(sys.argv[1]), Path(sys.argv[2])
    a = sys.argv
    max_pause = float(a[a.index("--max-pause") + 1]) if "--max-pause" in a else 0.3
    keep_pause = float(a[a.index("--keep-pause") + 1]) if "--keep-pause" in a else 0.12
    words = json.loads((wd / "assets" / "words.json").read_text())
    plan = json.loads((wd / "plan.json").read_text()) if (wd / "plan.json").exists() else {}
    drop, cuts = set(plan.get("remove", [])), []
    for i, w in enumerate(words):
        if norm(w["w"]) in FILLERS:
            drop.add(i)
    n = [norm(w["w"]) for w in words]
    for size in (3, 2, 1):
        for i in range(len(words) - 2 * size + 1):
            if any(j in drop for j in range(i, i + 2 * size)):
                continue
            if n[i:i + size] == n[i + size:i + 2 * size] and all(n[i:i + size]):
                drop.update(range(i, i + size))
    drop -= set(plan.get("keep", []))
    # group dropped words into cuts
    i = 0
    while i < len(words):
        if i in drop:
            j = i
            while j + 1 < len(words) and j + 1 in drop:
                j += 1
            kind = "filler" if all(norm(words[k]["w"]) in FILLERS for k in range(i, j + 1)) else "repeat"
            t0 = words[i - 1]["e"] if i > 0 else max(0.0, words[i]["s"] - 0.05)
            t1 = words[j + 1]["s"] if j + 1 < len(words) else words[j]["e"]
            cuts.append({"kind": kind, "text": " ".join(words[k]["w"] for k in range(i, j + 1)), "t0": round(t0, 3), "t1": round(t1, 3)})
            i = j + 1
        else:
            i += 1
    kept = [k for k in range(len(words)) if k not in drop]
    for a_, b_ in zip(kept, kept[1:]):
        gap = words[b_]["s"] - words[a_]["e"]
        if gap > max_pause and not any(c["t0"] <= words[a_]["e"] + 0.01 and c["t1"] >= words[b_]["s"] - 0.01 for c in cuts):
            cuts.append({"kind": "pause", "text": f"{gap:.1f} s pause", "t0": round(words[a_]["e"] + keep_pause / 2, 3), "t1": round(words[b_]["s"] - keep_pause / 2, 3)})
    cuts.sort(key=lambda c: c["t0"])
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(clip)], capture_output=True, text=True).stdout)
    segs, pos = [], 0.0
    for c in cuts:
        if c["t0"] > pos:
            segs.append([pos, c["t0"]])
        pos = max(pos, c["t1"])
    if pos < dur:
        segs.append([pos, dur])
    parts, labels, out_segs, ct = [], "", [], 0.0
    for k, (s, e) in enumerate(segs):
        parts.append(f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS,fps=30[v{k}];[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,"
                     f"afade=t=in:d=0.008,afade=t=out:st={max(0, e - s - 0.01):.3f}:d=0.01[a{k}]")
        labels += f"[v{k}][a{k}]"
        out_segs.append([round(s, 3), round(e, 3), round(ct, 3)])
        ct += e - s
    fc = ";".join(parts) + f";{labels}concat=n={len(segs)}:v=1:a=1[v][a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "14",
                    "-preset", "fast", "-c:a", "aac", "-b:a", "192k", str(wd / "assets" / "clean.mp4")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wd / "assets" / "clean.mp4"), "-vn", "-ac", "1", "-ar", "48000", str(wd / "assets" / "clean.wav")], check=True)

    def m(t):
        for s, e, c0 in out_segs:
            if s - 1e-3 <= t <= e + 1e-3:
                return round(c0 + t - s, 3)
        return None

    cw = [{**w, "s": m(w["s"]), "e": m(w["e"])} for k, w in enumerate(words) if k not in drop and m(w["s"]) is not None]
    rep = {"cuts": cuts, "segments": out_segs, "words": cw, "duration": round(ct, 3), "orig_duration": round(dur, 3),
           "removed": round(dur - ct, 3)}
    (wd / "assets" / "report.json").write_text(json.dumps(rep, indent=1))
    for c in cuts:
        print(f'{c["kind"]:7s} {c["t0"]:6.2f}-{c["t1"]:6.2f}  {c["text"]}')
    print(f"{dur:.2f} s -> {ct:.2f} s ({len(cuts)} cuts)")


if __name__ == "__main__":
    main()
