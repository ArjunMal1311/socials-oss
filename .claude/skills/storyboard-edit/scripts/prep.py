"""Cut, frame, grade and cut out the speaker, following storyboard.json.

    python -I prep.py <clip> <workdir>

Writes to assets/:
  cut.mp4 / cut.wav     pauses over storyboard.max_gap cut, sped up by storyboard.speed (pitch kept), 30 fps
  bg.mp4                1080x1920 centre-cropped, punch-ins, graded row by row (a grade stays on until the next one)
  plain.mp4             the same frames without the grade (only when a row has a before/after slider)
  person.webm           speaker cut out with alpha (rembg u2net_human_seg) on rows that need it, transparent elsewhere
  seg_<n>.mp4           row n of bg.mp4 on its own (zoom and wall rows replay the shot inside cards)
  plain_<n>.mp4         row n of plain.mp4 (slider rows)
  timing.json           words and rows on the new timeline, each row with t0, t1 and head_top
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from rembg import new_session, remove

W, H, FPS = 1080, 1920, 30
NEEDS_PERSON = {"behind", "magazine", "cutout"}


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
        s, e = max(0.0, w["s"] - 0.08), w["e"] + 0.12
        if segs and s - segs[-1][1] <= max_gap:
            segs[-1][1] = max(segs[-1][1], e)
        else:
            if segs:
                s = max(s, segs[-1][1])
            segs.append([s, e])
    return segs


def cut(clip, wd, segs, speed):
    parts, labels = [], ""
    for k, (s, e) in enumerate(segs):
        parts.append(f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS,fps={FPS}[v{k}];[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS[a{k}]")
        labels += f"[v{k}][a{k}]"
    fc = ";".join(parts) + f";{labels}concat=n={len(segs)}:v=1:a=1[v][a];[v]{sdr(clip)}setpts=PTS/{speed},fps={FPS}[vo];[a]atempo={speed}[ao]"
    out = wd / "assets" / "cut.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-filter_complex", fc, "-map", "[vo]", "-map", "[ao]",
                    "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-c:a", "aac", "-b:a", "192k", str(out)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vn", "-ac", "1", "-ar", "48000", str(wd / "assets" / "cut.wav")], check=True)
    return out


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


# ---- grades (what the reel does in FFmpeg: colour balance for warm; curves, saturation, vignette for moody) ----
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
R2 = ((xx / W - 0.5) ** 2 + (yy / H - 0.47) ** 2)[..., None] / 0.5


def warm(x):
    y = x * np.array([1.07, 1.01, 0.86], np.float32) + np.array([0.025, 0.012, 0.0], np.float32)
    return np.clip((y - 0.5) * 1.04 + 0.5, 0, 1)


def moody(x):
    y = 0.047 + x * 0.953                                         # lift the blacks (+12)
    y = y - 0.16 * np.clip((y - 0.5) / 0.5, 0, 1) ** 1.6          # pull the highlights down (-35)
    luma = (y * np.array([0.299, 0.587, 0.114], np.float32)).sum(-1, keepdims=True)
    y = luma + (y - luma) * 0.85                                  # saturation -15%
    y = y * np.array([1.0, 0.99, 0.95], np.float32)               # a little warmth in the shadows
    return np.clip(y * (1 - 0.42 * R2), 0, 1)                     # soft vignette


GRADES = {"warm": warm, "moody": moody, None: lambda x: x, "none": lambda x: x}


def main():
    clip, wd = Path(sys.argv[1]), Path(sys.argv[2])
    a = wd / "assets"
    words = json.loads((a / "words.json").read_text())
    sb = json.loads((wd / "storyboard.json").read_text())
    segs = segments(words, sb.get("max_gap", 0.4))
    cutmp4 = cut(clip, wd, segs, sb.get("speed", 1.0))
    nwords, dur = remap(words, segs, sb.get("speed", 1.0))

    rows = sb["rows"]
    for r in rows:
        r["t0"] = nwords[r["from"]]["s"]
    for k, r in enumerate(rows):
        r["t1"] = rows[k + 1]["t0"] if k + 1 < len(rows) else dur
    rows[0]["t0"] = 0.0
    state = None                                                  # grade in force on each row, and the one before it
    for r in rows:
        if r.get("grade"):
            r["grade_from"], state = state, r["grade"]
        r["grade_now"] = state
    any_slider = any(r.get("slider") for r in rows)

    info = probe(cutmp4)
    sw, sh = info["width"], info["height"]
    if sw / sh > W / H:
        cw0, ch0 = sh * W / H, sh
    else:
        cw0, ch0 = sw, sw * H / W
    bx, by = (sw - cw0) / 2, (sh - ch0) / 2
    sess = new_session("u2net_human_seg")
    if cw0 < sw - 2:                                              # wider than 9:16: centre the crop on the speaker, not the frame
        xs = []
        for k in range(5):
            ts = dur * (k + 0.5) / 5
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(cutmp4), "-frames:v", "1", "-f", "rawvideo",
                                  "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
            if len(raw) < sw * sh * 3:
                continue
            m = np.asarray(remove(Image.frombuffer("RGB", (sw, sh), raw).resize((sw // 4, sh // 4)), session=sess, only_mask=True)) > 128
            top = m[: m.shape[0] // 2]                            # upper half: head and shoulders
            cols = np.where(top.any(0))[0]
            if len(cols):
                xs.append(float((top.sum(0) * np.arange(top.shape[1])).sum() / max(1, top.sum())) * 4)
        if xs:
            bx = float(np.clip(np.median(xs) - cw0 / 2, 0, sw - cw0))
            print(f"speaker at x={np.median(xs):.0f} of {sw}; crop starts at {bx:.0f}")

    def enc(name, rgba=False):
        if rgba:
            args = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "6M", "-deadline", "realtime", "-cpu-used", "6", "-auto-alt-ref", "0"]
        else:
            args = ["-c:v", "libx264", "-crf", "14", "-preset", "fast", "-g", "30", "-pix_fmt", "yuv420p"]
        return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba" if rgba else "rgb24", "-s", f"{W}x{H}",
                                 "-r", str(FPS), "-i", "-", *args, str(a / name)], stdin=subprocess.PIPE)

    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(cutmp4), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    e_bg, e_p = enc("bg.mp4"), enc("person.webm", rgba=True)
    e_plain = enc("plain.mp4") if any_slider else None
    chest = np.clip((np.arange(H, dtype=np.float32) / H - 0.62) / 0.10, 0, 1)[:, None]
    blank = np.zeros((H, W, 4), np.uint8).tobytes()
    tops = {r["n"]: [] for r in rows}
    n, fsize, k = 0, sw * sh * 3, 0
    while True:
        buf = dec.stdout.read(fsize)
        if len(buf) < fsize:
            break
        t = n / FPS
        while k + 1 < len(rows) and t >= rows[k + 1]["t0"]:
            k += 1
        r = rows[k]
        z = 1.12 if r.get("punch") else 1.0
        fr = Image.frombuffer("RGB", (sw, sh), buf)
        cw, ch = cw0 / z, ch0 / z
        x0, y0 = bx + (cw0 - cw) * 0.5, by + (ch0 - ch) * 0.3
        fr = fr.resize((W, H), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))
        x = np.asarray(fr, np.float32) / 255.0
        g = GRADES[r["grade_now"]](x)
        if r.get("grade") and r.get("panel"):                      # the grade comes on as the panel's sliders move
            p = min(1.0, max(0.0, (t - r["t0"]) / max(0.3, 0.7 * (r["t1"] - r["t0"]))))
            g = GRADES[r.get("grade_from")](x) * (1 - p) + g * p
        g8 = (g * 255).astype(np.uint8)
        e_bg.stdin.write(g8.tobytes())
        if e_plain:
            e_plain.stdin.write(np.asarray(fr).tobytes())
        if any(e["type"] in NEEDS_PERSON for e in r["show"]):
            m = remove(fr.resize((540, 960), Image.BILINEAR), session=sess, only_mask=True)
            mm = np.asarray(m)[:, 135:405] > 128
            rws = np.where(mm.sum(1) > 12)[0]
            if len(rws):
                tops[r["n"]].append(rws[0] / 960)
            al = np.asarray(m.resize((W, H), Image.BILINEAR), np.float32) / 255.0
            if not any(e["type"] == "cutout" for e in r["show"]):
                al = np.maximum(al, chest)                         # solid below the chest so text never shows through the body
            e_p.stdin.write(np.dstack([g8, (al * 255).astype(np.uint8)]).tobytes())
        else:
            e_p.stdin.write(blank)
        n += 1
        if n % 90 == 0:
            print(f"frame {n} / {int(dur * FPS)}", flush=True)
    for p in (e_bg, e_p, e_plain):
        if p:
            p.stdin.close()
            p.wait()
    dec.wait()

    for r in rows:
        r["head_top"] = round(float(np.median(tops[r["n"]])), 3) if tops[r["n"]] else 0.22
        types = {e["type"] for e in r["show"]}
        span = ["-ss", f"{r['t0']:.3f}", "-t", f"{r['t1'] - r['t0']:.3f}"]
        if types & {"zoom", "wall"}:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(a / "bg.mp4"), *span, "-c:v", "libx264", "-crf", "16",
                            "-preset", "fast", "-g", "30", "-pix_fmt", "yuv420p", str(a / f"seg_{r['n']}.mp4")], check=True)
        if r.get("slider"):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(a / "plain.mp4"), *span, "-c:v", "libx264", "-crf", "16",
                            "-preset", "fast", "-g", "30", "-pix_fmt", "yuv420p", str(a / f"plain_{r['n']}.mp4")], check=True)
    (a / "timing.json").write_text(json.dumps({"fps": FPS, "duration": dur, "words": nwords, "rows": rows,
                                               "title": sb.get("title", "Storyboard")}, indent=1))
    print(json.dumps({"frames": n, "duration": dur, "segments": len(segs)}))


if __name__ == "__main__":
    main()
