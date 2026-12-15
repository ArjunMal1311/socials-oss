"""Cut the pauses out of the voice, speed it up a touch (pitch kept), and put the scenes on the new timeline.

    python -I prep.py <voice clip or audio> <workdir>

Reads assets/words.json and plan.json. Writes assets/cut.wav and assets/timing.json.
"""
import json
import subprocess
import sys
from pathlib import Path


def main():
    clip, wd = Path(sys.argv[1]), Path(sys.argv[2])
    words = json.loads((wd / "assets" / "words.json").read_text())
    plan = json.loads((wd / "plan.json").read_text())
    speed, gap = plan.get("speed", 1.05), plan.get("max_gap", 0.25)
    segs = []
    for w in words:
        s, e = max(0.0, w["s"] - 0.05), w["e"] + 0.07
        if segs and s - segs[-1][1] <= gap:
            segs[-1][1] = max(segs[-1][1], e)
        else:
            if segs:
                s = max(s, segs[-1][1])
            segs.append([s, e])
    parts = [f"[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.01,afade=t=out:st={max(0, e - s - 0.012):.3f}:d=0.012[a{k}]"
             for k, (s, e) in enumerate(segs)]
    fc = ";".join(parts) + ";" + "".join(f"[a{k}]" for k in range(len(segs))) + f"concat=n={len(segs)}:v=0:a=1[a];[a]atempo={speed}[ao]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-filter_complex", fc, "-map", "[ao]", "-ac", "1", "-ar", "48000",
                    str(wd / "assets" / "cut.wav")], check=True)
    off, table = 0.0, []
    for s, e in segs:
        table.append((s, e, off))
        off += e - s

    def f(t):
        for s, e, o in table:
            if t <= e + 1e-6:
                return round((o + max(0.0, t - s)) / speed, 3)
        return round(off / speed, 3)

    dur = round(off / speed + 0.6, 3)                                   # a short hold on the last scene
    nw = [{**w, "s": f(w["s"]), "e": f(w["e"])} for w in words]
    scenes = []
    for sc in plan["scenes"]:
        a, b = sc["span"]
        scenes.append({**sc, "t0": round(max(0.0, nw[a]["s"] - 0.12), 3), "at_t": nw[sc.get("at", a)]["s"]})
    scenes[0]["t0"] = 0.0
    for k, sc in enumerate(scenes):
        sc["t1"] = scenes[k + 1]["t0"] if k + 1 < len(scenes) else dur
    extra = {k: v for k, v in plan.items() if k in ("format", "style", "credit_sat", "credit_atlas")}
    (wd / "assets" / "timing.json").write_text(json.dumps({"duration": dur, "words": nw, "scenes": scenes,
                                                           "accent": plan.get("accent", "#E63B2E"), **extra}, indent=1))
    print(json.dumps({"duration": dur, "segments": len(segs), "scenes": len(scenes)}))


if __name__ == "__main__":
    main()
