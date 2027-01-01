"""Cut, frame, grade and cut out the speaker, and swap the room for a coloured studio backdrop (glass-card-edit).

    python -I prep.py <clip> <workdir>

Reads assets/words.json and plan.json. Writes to assets/:
  cut.mp4 / cut.wav   pauses over plan.max_gap cut, sped up by plan.speed (pitch kept), 30 fps
  bg.mp4              1080x1920, centre-cropped to 9:16, per-group zoom, graded (plan.grade: a preset name or "none"), darkened by plan.bg_dim
  person.webm         the same frames with alpha: speaker cut out (rembg u2net_human_seg), opaque below the chest
  timing.json         words + groups on the new timeline, and head_top (share of height where the head starts)
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from rembg import new_session, remove

W, H, FPS = 1080, 1920, 30
SKILL = Path(__file__).resolve().parent.parent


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
    for i, w in enumerate(words):
        s, e = max(0.0, w["s"] - 0.06), w["e"] + 0.08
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


class Grade:
    def __init__(self, name):
        p = SKILL / "presets" / f"{name}.json"
        self.coef = np.array(json.loads(p.read_text()), np.float32) if name != "none" and p.exists() else None
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.r2 = (((xx / W - 0.5) ** 2 + (yy / H - 0.45) ** 2) / 0.5).reshape(-1, 1)

    def __call__(self, rgb):
        if self.coef is None:
            return rgb
        b = rgb.reshape(-1, 3).astype(np.float32) / 255.0
        r, g, bb = b[:, 0:1], b[:, 1:2], b[:, 2:3]
        base = np.hstack([np.ones_like(r), r, g, bb, r * r, g * g, bb * bb, r * g, g * bb, r * bb])
        out = np.hstack([base, base * self.r2]) @ self.coef
        return (np.clip(out, 0, 1) * 255).astype(np.uint8).reshape(H, W, 3)


def main():
    clip, wd = Path(sys.argv[1]), Path(sys.argv[2])
    words = json.loads((wd / "assets" / "words.json").read_text())
    plan = json.loads((wd / "plan.json").read_text())
    segs = segments(words, plan.get("max_gap", 0.25))
    cutmp4 = cut(clip, wd, segs, plan.get("speed", 1.1))
    nwords, dur = remap(words, segs, plan.get("speed", 1.1))

    groups = []
    for g in plan["groups"]:
        idx = list(g["span"])                                # [first, last] word of the beat
        start = g["big"][0] if g.get("mode", "behind") == "behind" else g["span"][0]   # a behind beat starts on its word
        groups.append({**g, "t0": round(max(0.0, nwords[start]["s"] - 0.04), 3), "t1": nwords[max(idx)]["e"]})
    for k in range(len(groups) - 1):
        groups[k]["t1"] = groups[k + 1]["t0"]
    groups[0]["t0"], groups[-1]["t1"] = 0.0, dur

    info = probe(cutmp4)
    sw, sh = info["width"], info["height"]
    if sw / sh > W / H:                                   # centre-crop to 9:16
        cw0, ch0 = sh * W / H, sh
    else:
        cw0, ch0 = sw, sw * H / W
    bx, by = (sw - cw0) / 2, (sh - ch0) / 2

    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(cutmp4), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc_bg = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", str(wd / "assets" / "bg.mp4")], stdin=subprocess.PIPE)
    enc_p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                              "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "6M", "-deadline", "realtime", "-cpu-used", "6",
                              "-auto-alt-ref", "0", str(wd / "assets" / "person.webm")], stdin=subprocess.PIPE)
    sess = new_session("u2net_human_seg")
    grade = Grade(plan.get("grade", "studio"))
    bg_dim = float(plan.get("bg_dim", 0.9))
    room_mix = float(plan.get("room_mix", 0.15))           # how much of the real room shows through the backdrop
    c_in, c_out = (np.array(plan.get("studio", [[150, 28, 56], [34, 5, 14]])[k], np.float32) for k in (0, 1))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.clip(np.sqrt(((xx / W - 0.5) / 0.75) ** 2 + ((yy / H - 0.4) / 0.62) ** 2), 0, 1)[..., None] ** 1.2
    studio = c_in * (1 - d) + c_out * d                     # radial studio light, brightest just above the head
    studio_tint = (c_in / max(1.0, float(c_in.max())))
    ramp = np.clip((np.arange(H, dtype=np.float32) / H - 0.62) / 0.10, 0, 1)[:, None]   # opaque below the chest
    tops, n, fsize = [], 0, sw * sh * 3
    while True:
        buf = dec.stdout.read(fsize)
        if len(buf) < fsize:
            break
        t = n / FPS
        z = next((g["zoom"] for g in groups if g["t0"] <= t < g["t1"]), 1.0)
        fr = Image.frombuffer("RGB", (sw, sh), buf)
        cw, ch = cw0 / z, ch0 / z
        x0, y0 = bx + (cw0 - cw) * 0.5, by + (ch0 - ch) * 0.3
        fr = fr.resize((W, H), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))
        m = remove(fr.resize((540, 960), Image.BILINEAR), session=sess, only_mask=True)
        if n % 5 == 0:                                    # head top per beat, on the frame as shown
            mm = np.asarray(m)[:, 135:405] > 128
            rows = np.where(mm.sum(1) > 12)[0]
            if len(rows):
                gi = next((k for k, gg in enumerate(groups) if gg["t0"] <= t < gg["t1"]), len(groups) - 1)
                tops.append((gi, rows[0] / 960))
        m_raw = np.clip((np.asarray(m.resize((W, H), Image.BILINEAR), np.float32) / 255.0 - 0.12) / 0.88, 0, 1) ** 1.4
        a = np.maximum(m_raw, ramp)                       # tighter edge (no bright halo), solid below the chest
        g = grade(np.asarray(fr)).astype(np.float32)
        lum = g @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        dark = studio * (1 - room_mix) + (lum[..., None] * bg_dim) * room_mix * studio_tint   # the room becomes a studio backdrop
        lit = g * m_raw[..., None] + dark * (1 - m_raw[..., None])           # you stay lit, the room stays dark even where the layer is solid
        enc_bg.stdin.write(dark.astype(np.uint8).tobytes())
        enc_p.stdin.write(np.dstack([lit.astype(np.uint8), (a * 255).astype(np.uint8)]).tobytes())
        n += 1
        if n % 90 == 0:
            print(f"frame {n} / {int(dur * FPS)}", flush=True)
    for p in (enc_bg, enc_p):
        p.stdin.close()
        p.wait()
    dec.wait()
    head_top = round(float(np.median([v for _, v in tops])), 3) if tops else 0.20
    for gi, g in enumerate(groups):
        vals = [v for k, v in tops if k == gi]
        g["head_top"] = round(float(np.median(vals)), 3) if vals else head_top
    (wd / "assets" / "timing.json").write_text(json.dumps(
        {"fps": FPS, "duration": dur, "head_top": head_top, "words": nwords, "groups": groups,
         "color": plan.get("color", "#E8B85C"), "caption_y": plan.get("caption_y", 0.76)}, indent=1))
    print(json.dumps({"frames": n, "duration": dur, "segments": len(segs), "head_top": head_top}))


if __name__ == "__main__":
    main()
