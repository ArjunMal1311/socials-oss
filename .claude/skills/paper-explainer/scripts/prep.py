"""Cut the pauses and make the footage card (no cut-out needed for this look).

    python -I prep.py <clip> <workdir>

Reads assets/words.json and plan.json. Writes to assets/:
  cut.mp4 / cut.wav   pauses over plan.max_gap cut, sped up by plan.speed (pitch kept), 30 fps
  card.mp4            the same footage cropped 4:5 around the face, 600x750, a touch warm
  timing.json         words + sections on the new timeline
"""
import json
import subprocess
import sys
from pathlib import Path

FPS = 30


def probe(clip):
    """The first video stream's facts, as a dict (JSON, because HDR files break ffprobe's comma output)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,color_transfer",
                        "-of", "json", str(clip)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)["streams"][0]


def sdr(clip):
    """Filters that turn an HDR clip (many phones record it) into normal colours; empty for a normal clip."""
    trc = probe(clip).get("color_transfer")
    if trc not in ("arib-std-b67", "smpte2084"):
        return ""
    if " zscale " not in subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout:
        print("note: this is an HDR clip and your ffmpeg has no zscale filter, so colours will look washed out", file=sys.stderr)
        return "format=yuv420p,"
    return (f"zscale=min=bt2020nc:tin={trc}:pin=bt2020:rin=tv:t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,"
            "tonemap=mobius:param=0.8:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,sidedata=mode=delete,")


def segments(words, max_gap):
    segs = []
    for w in words:
        s, e = max(0.0, w["s"] - 0.06), w["e"] + 0.08
        if segs and s - segs[-1][1] <= max_gap:
            segs[-1][1] = max(segs[-1][1], e)
        else:
            if segs:
                s = max(s, segs[-1][1])
            segs.append([s, e])
    return segs


def remap(words, segs, speed):
    off, table = 0.0, []
    for s, e in segs:
        table.append((s, e, off))
        off += e - s

    def f(t):
        for s, e, o in table:
            if t <= e + 1e-6:
                return round((o + max(0.0, t - s)) / speed, 3)
        return round(off / speed, 3)

    return [{**w, "s": f(w["s"]), "e": f(w["e"])} for w in words], round(off / speed, 3)


def main():
    clip, wd = Path(sys.argv[1]), Path(sys.argv[2])
    words = json.loads((wd / "assets" / "words.json").read_text())
    plan = json.loads((wd / "plan.json").read_text())
    speed = plan.get("speed", 1.1)
    segs = segments(words, plan.get("max_gap", 0.25))
    parts, labels = [], ""
    for k, (s, e) in enumerate(segs):
        parts.append(f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS,fps={FPS}[v{k}];[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS[a{k}]")
        labels += f"[v{k}][a{k}]"
    fc = ";".join(parts) + f";{labels}concat=n={len(segs)}:v=1:a=1[v][a];[v]{sdr(clip)}setpts=PTS/{speed},fps={FPS}[vo];[a]atempo={speed}[ao]"
    cut = wd / "assets" / "cut.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-filter_complex", fc, "-map", "[vo]", "-map", "[ao]",
                    "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-c:a", "aac", "-b:a", "192k", str(cut)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(cut), "-vn", "-ac", "1", "-ar", "48000", str(wd / "assets" / "cut.wav")], check=True)
    y = plan.get("card_y", 0.16)        # where the 4:5 crop starts, as a share of the height (portrait clips)
    crop = f"crop='if(gt(iw/ih,0.8),ih*0.8,iw)':'if(gt(iw/ih,0.8),ih,iw*1.25)':'if(gt(iw/ih,0.8),(iw-ih*0.8)/2,0)':'if(gt(iw/ih,0.8),0,min(ih-iw*1.25,ih*{y}))'"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(cut), "-an", "-vf",
                    f"{crop},scale=600:750,colorbalance=rs=.03:bs=-.04:rm=.02:bm=-.03,eq=contrast=1.04:saturation=1.05",
                    "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p", str(wd / "assets" / "card.mp4")], check=True)
    nwords, dur = remap(words, segs, speed)
    secs = []
    for g in plan["groups"]:
        secs.append({**g, "t0": nwords[g["span"][0]]["s"], "t1": nwords[g["span"][1]]["e"]})
    for k in range(len(secs) - 1):
        secs[k]["t1"] = secs[k + 1]["t0"]
    secs[0]["t0"], secs[-1]["t1"] = 0.0, dur
    (wd / "assets" / "timing.json").write_text(json.dumps({"fps": FPS, "duration": dur, "words": nwords, "groups": secs,
                                                           "color": plan.get("color", "#D4553F")}, indent=1))
    print(json.dumps({"duration": dur, "segments": len(segs), "sections": len(secs)}))


if __name__ == "__main__":
    main()
