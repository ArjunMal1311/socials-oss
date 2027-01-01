"""Cut the pauses, speed up a touch, frame 9:16 with a zoom per beat, apply the colour look.

    python -I prep.py <clip> <workdir>

Reads assets/words.json and plan.json. Writes assets/cut.mp4, assets/cut.wav, assets/face.mp4 (1080x1920, 30 fps) and
assets/timing.json (words and beats on the new timeline; every plan field is passed through).

plan.json fields used here:
  speed (1.1), max_gap (0.2)  pauses longer than max_gap are cut
  frame_x (0.5)               where the face is across the source (0-1), for the 9:16 crop
  look                        {"contrast": 1.1, "sat": 1.0, "gain": [r, g, b], "lift": [r, g, b], "vignette": 0.0}
  beats                       [{"span": [first, last], "zoom": 1.0, ...}] - the zoom changes on a hard cut at every beat
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

W, H, FPS = 1080, 1920, 30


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
        s, e = max(0.0, w["s"] - 0.05), w["e"] + 0.07
        if segs and s - segs[-1][1] <= max_gap:
            segs[-1][1] = max(segs[-1][1], e)
        else:
            if segs:
                s = max(s, segs[-1][1])
            segs.append([s, e])
    return segs


def main():
    clip, wd = Path(sys.argv[1]), Path(sys.argv[2])
    words = json.loads((wd / "assets" / "words.json").read_text())
    plan = json.loads((wd / "plan.json").read_text())
    speed = plan.get("speed", 1.1)
    segs = segments(words, plan.get("max_gap", 0.2))
    parts, labels = [], ""
    for k, (s, e) in enumerate(segs):
        parts.append(f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS,fps={FPS}[v{k}];[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,"
                     f"afade=t=in:d=0.01,afade=t=out:st={max(0, e - s - 0.012):.3f}:d=0.012[a{k}]")
        labels += f"[v{k}][a{k}]"
    fc = ";".join(parts) + f";{labels}concat=n={len(segs)}:v=1:a=1[v][a];[v]{sdr(clip)}setpts=PTS/{speed},fps={FPS}[vo];[a]atempo={speed}[ao]"
    cut = wd / "assets" / "cut.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-filter_complex", fc, "-map", "[vo]", "-map", "[ao]",
                    "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-c:a", "aac", "-b:a", "192k", str(cut)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(cut), "-vn", "-ac", "1", "-ar", "48000", str(wd / "assets" / "cut.wav")], check=True)
    off, table = 0.0, []
    for s, e in segs:
        table.append((s, e, off))
        off += e - s

    def f(t):
        for s, e, o in table:
            if t <= e + 1e-6:
                return round((o + max(0.0, t - s)) / speed, 3)
        return round(off / speed, 3)

    dur = round(off / speed, 3)
    nw = [{**w, "s": f(w["s"]), "e": f(w["e"])} for w in words]
    beats = [{**b, "t0": round(max(0.0, nw[b["span"][0]]["s"] - 0.04), 3)} for b in plan.get("beats", [{"span": [0, len(words) - 1]}])]
    beats[0]["t0"] = 0.0
    for k, b in enumerate(beats):
        b["t1"] = beats[k + 1]["t0"] if k + 1 < len(beats) else dur

    info = probe(cut)
    sw, sh = info["width"], info["height"]
    cw0, ch0 = (sh * W / H, sh) if sw / sh > W / H else (sw, sw * H / W)
    fx = float(plan.get("frame_x", 0.5))
    bx = min(max(0.0, fx * sw - cw0 / 2), sw - cw0)
    by = (sh - ch0) / 2
    lk = plan.get("look", {})
    con, sat, vig = float(lk.get("contrast", 1.08)), float(lk.get("sat", 1.0)), float(lk.get("vignette", 0.0))
    gain = np.array(lk.get("gain", [1, 1, 1]), np.float32)
    lift = np.array(lk.get("lift", [0, 0, 0]), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vmask = (1 - vig * np.clip(((xx / W - 0.5) ** 2 + (yy / H - 0.45) ** 2) * 2.2, 0, 1))[..., None]
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(cut), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", str(wd / "assets" / "face.mp4")],
                           stdin=subprocess.PIPE)
    n, fsize = 0, sw * sh * 3
    while True:
        buf = dec.stdout.read(fsize)
        if len(buf) < fsize:
            break
        t = n / FPS
        z = next((b.get("zoom", 1.0) for b in beats if b["t0"] <= t < b["t1"]), 1.0)
        cw, ch = cw0 / z, ch0 / z
        x0, y0 = bx + (cw0 - cw) * 0.5, by + (ch0 - ch) * 0.32
        fr = np.asarray(Image.frombuffer("RGB", (sw, sh), buf).resize((W, H), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch)), np.float32) / 255
        lum = fr @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        fr = lum[..., None] + (fr - lum[..., None]) * sat
        fr = ((fr - 0.5) * con + 0.5) * gain + lift
        fr = np.clip(fr * vmask, 0, 1)
        enc.stdin.write((fr * 255).astype(np.uint8).tobytes())
        n += 1
    enc.stdin.close(); enc.wait(); dec.wait()
    extra = {k: v for k, v in plan.items() if k not in ("beats", "speed", "max_gap", "look", "frame_x")}
    (wd / "assets" / "timing.json").write_text(json.dumps({**extra, "fps": FPS, "duration": dur, "words": nw, "beats": beats}, indent=1))
    print(json.dumps({"frames": n, "duration": dur, "segments": len(segs), "beats": len(beats)}))


if __name__ == "__main__":
    main()
