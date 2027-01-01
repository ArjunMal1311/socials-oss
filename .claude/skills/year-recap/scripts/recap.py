"""Build the recap: you from behind, the year glowing on your back, your clips popping up around you.

Two styles. A plan with "clips" is a tunnel: tiles are born small around the year and fly past the camera, one of them fills the
screen when the music opens up, every moment flashes by full screen, and you are back. A plan with "tiles" is a wall: every tile
keeps its place and the clip inside it changes.

recap.py check                      is everything installed
recap.py frames <work> [plan.json]  six frames of the video on one picture, to look at before rendering
recap.py moments <work> [plan.json] every full-screen moment with its number, as it will be cut: beginning, middle and end
recap.py render <work> [plan.json]  -> <work>/out/recap.mp4 and <work>/out/recap-sheet.jpg
recap.py alive <work> [plan.json]   how much moves in every moment of the finished video, and which ones stand still
recap.py sound <work> [plan.json]   only the sound of the finished video again
"""
import argparse
import calendar
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cutout import cut_photo  # noqa: E402
from follow import steady  # noqa: E402
from index import clip_of, load  # noqa: E402  (registers HEIC too)
from sound import RATE, soundtrack  # noqa: E402

FONTS = Path(__file__).resolve().parents[1] / "fonts"
cv2.setNumThreads(1)  # the frames themselves run in parallel

# Where every tile ends up: centre and size as a share of the frame, in the order they pop in.
# The middle column between them stays free for the person and the year.
LAYOUTS = {
    "9:16": [(.128, .272, .300, .120), (.822, .110, .390, .166), (.150, .440, .286, .204), (.872, .268, .292, .124),
             (.186, .112, .404, .164), (.846, .440, .270, .196), (.118, .606, .276, .118), (.836, .640, .368, .156),
             (.520, .058, .270, .112), (.196, .782, .412, .170), (.862, .806, .306, .138), (.462, .222, .296, .116),
             (.548, .916, .372, .156)],
    "4:3": [(.112, .240, .212, .270), (.870, .240, .240, .240), (.158, .690, .200, .200), (.828, .690, .260, .270),
            (.730, .885, .258, .230), (.330, .118, .190, .186), (.594, .168, .288, .236), (.095, .470, .176, .180),
            (.300, .900, .254, .190), (.808, .410, .174, .170), (.512, .930, .174, .150), (.796, .546, .186, .182)],
}
LAYOUTS["1:1"] = LAYOUTS["4:3"]
LAYOUTS["4:5"] = LAYOUTS["9:16"]
GRADES = {  # shadows, middle and highlights the picture is pulled towards, brightness, colour kept
    "teal": ((1, 4, 10), (46, 118, 132), (138, 194, 210), .62, .36),
    "night": ((4, 6, 14), (52, 74, 112), (198, 212, 232), .92, .62),
    "warm": ((16, 9, 6), (124, 92, 66), (238, 212, 176), .78, .60),
    "dusk": ((3, 6, 14), (70, 92, 112), (224, 200, 186), .90, .60),  # like teal, but skin and clothes keep more colour
    "sunset": ((4, 6, 20), (52, 50, 84), (255, 170, 96), 1.22, .36),  # for a moving scene with a low sun: violet water, burning sky
    "bright": None,  # its own colours, lifted: for a clip by lamplight or in the shade
    "none": None,
}
TURNS = {"": "", "left": "transpose=2,", "right": "transpose=1,", "over": "hflip,vflip,"}  # for a clip that was filmed sideways
TITLES = {"brush": ("KaushanScript.ttf", "#f6eea6"), "serif": ("InstrumentSerif-Italic.ttf", "#ffffff"),
          "poster": ("Anton.ttf", "#ff5a3c")}


def run(cmd):
    r = subprocess.run([str(c) for c in cmd], stdin=subprocess.DEVNULL, capture_output=True)
    if r.returncode:
        raise SystemExit(f"{cmd[0]} failed: {r.stderr.decode()[-600:]}")
    return r.stdout


def info(path):
    d = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,duration,color_transfer:format=duration", "-of", "json", path]))
    s = d["streams"][0]
    return float(s.get("duration") or d["format"]["duration"]), s.get("color_transfer", "")


def to_sdr(transfer):
    """Phones film HDR by default; without this it comes out grey."""
    if transfer not in ("arib-std-b67", "smpte2084"):
        return ""
    return "zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,"


def ease(x):
    x = min(max(x, 0), 1)
    return x * x * (3 - 2 * x)


# ---------- the plan ----------

def read_plan(work, path):
    file = next((f for f in (Path(path or work / "plan.json"), work / (path or "plan.json")) if f.exists()), None)
    if file is None:
        raise SystemExit(f"there is no {path or 'plan.json'} in {work}: write one with draft.py")
    try:
        plan = json.loads(file.read_text())
    except json.JSONDecodeError as e:
        raise SystemExit(f"{file}, line {e.lineno}: {e.msg}")
    plan["style"] = "tunnel" if "clips" in plan else "wall"
    tunnel = plan["style"] == "tunnel"
    plan.setdefault("text", "2026")
    plan.setdefault("shape", "9:16")
    plan.setdefault("seconds", 13 if tunnel else 8.5)
    plan.setdefault("fps", 60)
    plan.setdefault("ending", 1.9 if tunnel else 1.5)  # the first picture comes back, so it loops
    a, b = map(int, plan["shape"].split(":"))
    w = 1080 if a <= b else 1440
    plan["size"] = (w, round(w * b / a / 2) * 2)
    if plan["shape"] not in LAYOUTS:
        raise SystemExit(f"shape must be one of {', '.join(LAYOUTS)}")
    known = {i["id"]: i for i in load(work)}
    if plan["hero"]["id"] not in known:
        raise SystemExit(f"hero: there is no {plan['hero']['id']} in index.json")
    if tunnel:
        full = lambda c: {"id": c} if isinstance(c, str) else c
        plan["clips"] = [full(c) for c in plan["clips"]]
        every = list(plan["clips"])
        if "moments" in plan:
            plan["moments"] = [full(c) for c in plan["moments"]]
            for m in plan["moments"]:
                if "stack" in m:
                    m["stack"] = [full(c) for c in m["stack"]]
                every += [m, *m.get("stack", [])]
        never = sorted({c["id"] for c in [plan["hero"], *every]} & set(plan.get("never", [])))
        if never:
            raise SystemExit(f"never: {', '.join(never)} must not be in this video, but the plan uses it")
        gone = sorted({c["id"] for c in every if c["id"] not in known})
        if gone:
            raise SystemExit(f"clips: there is no {', '.join(gone)} in index.json")
        wrong = sorted({c["id"] for c in every if c.get("turn", "") not in TURNS or not .25 <= c.get("speed", 1) <= 8})
        if wrong:
            raise SystemExit(f"{', '.join(wrong)}: turn is left, right or over, and speed is between 0.25 and 8")
        lost = sorted({m["in"] for m in plan.get("moments", []) if m.get("in") and m["in"] not in MOVES})
        if lost:
            raise SystemExit(f"in: {', '.join(lost)} is not one of {', '.join(MOVES)}")
        if len(plan["clips"]) < 16:
            raise SystemExit(f"{len(plan['clips'])} clips: a tunnel needs at least 16, better 35 to 45")
        return plan, known
    slots = plan.get("layout") or LAYOUTS[plan["shape"]]
    if len(plan["tiles"]) > len(slots):
        raise SystemExit(f"{len(plan['tiles'])} tiles, but {plan['shape']} has room for {len(slots)}")
    plan["slots"] = slots
    seen = {}
    for n, tile in enumerate(plan["tiles"]):
        tile[:] = [{"id": c} if isinstance(c, str) else c for c in tile]
        for c in tile:
            if c["id"] not in known:
                raise SystemExit(f"tile {n + 1}: there is no {c['id']} in index.json")
            if c["id"] in seen:
                print(f"note: {c['id']} is in tile {seen[c['id']]} and tile {n + 1}")
            seen[c["id"]] = n + 1
    return plan, known


def beats(path, start, seconds):
    """Beat times of a song from `start`, by looking at where its loudness jumps."""
    raw = run(["ffmpeg", "-v", "error", "-ss", start, "-t", max(seconds, 20), "-i", path, "-ac", 1, "-ar", 11025, "-f", "f32le", "-"])
    x = np.frombuffer(raw, np.float32)
    hop = 128
    n = (len(x) - 1024) // hop
    if n < 400:
        return []
    win = np.lib.stride_tricks.sliding_window_view(x, 1024)[::hop][:n] * np.hanning(1024)
    spec = np.log1p(40 * np.abs(np.fft.rfft(win, axis=1)))
    jump = np.maximum(np.diff(spec, axis=0), 0).sum(1)
    jump = np.maximum(jump - np.convolve(jump, np.ones(60) / 60, "same"), 0)
    rate = 11025 / hop
    best = max(((sum(np.dot(jump[:-round(k * lag)], jump[round(k * lag):]) for k in (1, 2, 4)) * math.exp(-.5 * (math.log2(bpm / 118) / .8) ** 2), bpm, lag)
                for bpm in np.arange(70, 180, .5) for lag in [60 / bpm * rate]))
    lag = best[2]
    phase = max(np.arange(0, lag, .5), key=lambda p: jump[np.minimum(np.round(np.arange(p, len(jump) - 1, lag)).astype(int), len(jump) - 1)].sum())
    first = float(phase / rate) + .93 * 1024 / 11025  # a hit is noticed when it enters the end of the window
    print(f"song: about {best[1]:.0f} beats a minute")
    return [t for t in (first + k * lag / rate for k in range(-1, 400)) if 0 <= t <= seconds]


def schedule(plan):
    """When each tile pops in, and when the clip inside it changes: never two at once, on the beat if there is a song."""
    leave = plan["seconds"] - plan["ending"]
    count = len(plan["tiles"])
    song = plan.get("music")
    grid = beats(song["file"], song.get("from", 0), plan["seconds"]) if song else []
    if not grid:
        step = 60 / plan.get("bpm", 120)
        grid = [k * step for k in range(int(plan["seconds"] / step) + 1)]
    half = sorted(grid + [(a + b) / 2 for a, b in zip(grid, grid[1:])])
    rows = []
    for n, tile in enumerate(plan["tiles"]):
        start = n * .075
        k = len(tile)
        cuts = [start]
        for j in range(1, k):
            want = leave * (j + ((n * 5 % count) / count - .5) * .75) / k
            near = min(half, key=lambda b: abs(b - want))
            cuts.append(max(near, cuts[-1] + .5))
        rows.append((start, cuts + [plan["seconds"]]))
    return rows


def opening(path, start, seconds):
    """Where a song opens up: the biggest lasting jump in loudness in the middle of the part that is used."""
    x = np.frombuffer(run(["ffmpeg", "-v", "error", "-ss", start, "-t", seconds, "-i", path, "-ac", 1, "-ar", 8000, "-f", "f32le", "-"]), np.float32)
    n = len(x) // 400
    loud = 20 * np.log10(np.sqrt((x[:n * 400].reshape(n, 400) ** 2).mean(1)) + 1e-5)  # twenty values a second
    want = [i for i in range(n) if .3 * seconds <= i / 20 <= .62 * seconds and i + 14 < n]
    return max(want, key=lambda i: loud[i:i + 14].mean() - loud[i - 24:i].mean()) / 20 if want else seconds / 2


def tunnel_times(plan):
    """The timetable of a tunnel: a burst of tiles, a steady stream, the drop, full-screen flashes on the beat, and back to you."""
    if "times" in plan:
        return plan["times"]
    secs, song = plan["seconds"], plan.get("music")
    grid = beats(song["file"], song.get("from", 0), secs) if song and "bpm" not in plan else []  # a bpm in the plan wins: some songs only swell
    beat = float(np.median(np.diff(grid))) if len(grid) > 4 else 60 / plan.get("bpm", 120)
    if len(grid) <= 4:
        first = plan.get("beat_from", 0)
        grid = [first + k * beat for k in range(int((secs - first) / beat) + 1)]
    drop = plan.get("drop") or (opening(song["file"], song.get("from", 0), min(16, secs - plan["ending"] + 1.9)) if song else min(grid, key=lambda b: abs(b - secs * .5)))
    fill = min((b for b in grid if b > drop + .25), default=drop + .4)
    end = min(grid, key=lambda b: abs(b - (secs - plan["ending"])))
    clips = plan["clips"]
    births = [.05 + n * .08 for n in range(min(14, len(clips)))]
    late = len(clips) - len(births)
    births += [float(b) for b in np.linspace(births[-1] + .25, drop - .45, late)] if late else []
    if plan.get("moments"):  # a list of its own: what fills the screen, in which order and for how many beats
        lengths = [m.get("hold", .5) for m in plan["moments"]]
        room = round((end - fill) / beat)
        if abs(sum(lengths) - room) > .01:
            raise SystemExit(f"the holds of the moments add up to {sum(lengths):g} beats, but there is room for {room}")
        unit, order = (end - fill) / room, list(range(len(lengths)))
        starts = [fill + unit * sum(lengths[:k]) for k in order]
    else:
        full = [n for n, c in enumerate(clips) if c.get("full", True) is not False]
        first = next((n for n, c in enumerate(clips) if c["id"] == plan.get("through")), full[0])  # the one that rushes at the camera
        count = max(1, round((end - fill) / (plan.get("flash") or beat / 2)))
        order = [full[int(k * len(full) / count) if count <= len(full) else k % len(full)] for k in range(count)]
        order = [first] + [n for n in order if n != first][-(count - 1):] if count > 1 else [first]
        starts = [fill + k * (end - fill) / count for k in range(len(order))]
    plan["times"] = dict(drop=drop, fill=fill, end=end, beat=beat, births=births, through=drop - .75, flashes=list(zip(starts, order)))
    print(f"tiles fly until {drop:.2f} s, the screen is full at {fill:.2f}, {len(order)} full-screen moments, back to you at {end:.2f}")
    return plan["times"]


def travel(t, drop):
    """How far the camera has moved at time t: steady, then much faster into the drop."""
    u = max(0, t - (drop - .35))
    return .15 * t + 2.2 * u ** 2.6


def tunnel_layout(plan):
    """Where every tile is born. Everything moves straight away from the year, so a tile that starts beside it never covers it."""
    if "places" in plan:
        return plan["places"]
    (W, H), t = plan["size"], tunnel_times(plan)
    cx, cy = plan.get("year", {}).get("at", [.5, .47])
    unit, rng = min(W, .8 * H), np.random.default_rng(plan.get("seed", 7))
    half = plan.get("year", {}).get("width", .33) / 2 + .015
    tall = plan.get("year", {}).get("width", .33) * W * .19 / H + .008
    free = [(cx - half, cy - tall, cx + half, cy + tall), (cx - .10, cy - .13, cx + .10, cy)]  # the year, and the head above it
    out = []
    for n, (born, c) in enumerate(zip(t["births"], plan["clips"])):
        now = travel(born, t["drop"])
        z = [.96, .50, .82, .44, .70, .98, .58, .90, .48, .76, .62, .94, .54, .86][n % 14] if n < 14 else 1 + rng.uniform(-.07, .07)
        w = .148 * unit * rng.uniform(.86, 1.22) * (.80 if c.get("upright") else 1)
        h = w * (1.32 if c.get("upright") else .67)
        others = []
        for o in out:
            zo = o["z"] - (now - o["from"])
            if zo > .16:
                others.append((cx + o["x"] / zo, cy + o["y"] / zo, o["w"] / zo / W, o["h"] / zo / H))
        best = None
        for _ in range(140):
            x, y = rng.uniform(.07, .93), rng.uniform(.07, .93)
            if z > .85:  # far away means close to the middle
                x, y = cx + (x - .5) * .92, cy + (y - .5) * .74
            a, b = w / z / W, h / z / H
            if any(x - a / 2 < f[2] and x + a / 2 > f[0] and y - b / 2 < f[3] and y + b / 2 > f[1] for f in free):
                continue
            over = sum(max(0, min(x + a / 2, o[0] + o[2] / 2) - max(x - a / 2, o[0] - o[2] / 2)) *
                       max(0, min(y + b / 2, o[1] + o[3] / 2) - max(y - b / 2, o[1] - o[3] / 2)) for o in others) / (a * b)
            near = min((math.hypot(x - o[0], (y - o[1]) * H / W) for o in others), default=1)
            score = min(near, .35) - .5 * over
            if best is None or score > best[0]:
                best = (score, x, y)
        _, x, y = best
        out.append(dict(x=(x - cx) * z, y=(y - cy) * z, z=z, w=w, h=h, born=born, **{"from": now}))
    for o in out:  # until when it can be seen
        s = o["born"]
        while s < t["fill"]:
            z = o["z"] - (travel(s, t["drop"]) - o["from"])
            if z < .05 or abs(o["x"]) / z - o["w"] / z / W / 2 > max(cx, 1 - cx) + .03 or abs(o["y"]) / z - o["h"] / z / H / 2 > max(cy, 1 - cy) + .03:
                break
            s += .05
        o["gone"] = min(s, t["fill"])
    plan["places"] = out
    return out


# ---------- pictures ----------

def cut(job):
    """One clip as a small video of exactly the size it needs, kept so a second render is quick."""
    src, still, start, need, w, h, focus, speed, turn, fps, out = job
    if out.exists():
        return out
    tmp = out.with_suffix(".part.mp4")
    enc = ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", tmp]
    fx, fy = focus
    if still:
        im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
        if turn:
            im = im.rotate({"left": 90, "right": -90, "over": 180}[turn], expand=True)
        big = ImageOps.fit(im, (w * 2, h * 2), Image.LANCZOS, centering=(fx, fy))
        png = out.with_suffix(".png")
        big.save(png)
        n = max(1, round(need * fps))
        run(["ffmpeg", "-v", "error", "-y", "-i", png, "-vf",
             f"zoompan=z='1+0.08*on/{n}':x='(iw-iw/zoom)*{fx}':y='(ih-ih/zoom)*{fy}':d={n}:s={w}x{h}:fps={fps}", *enc])
        png.unlink()
    else:
        dur, transfer = info(src)
        start = min(start, max(0, dur - .3))
        slow = min(max(need / max(dur - start, .1), 1 / speed), 2.2)  # a clip that is too short plays slower
        run(["ffmpeg", "-v", "error", "-y", "-threads", "4", "-ss", f"{start:.3f}", "-t", f"{need / slow + .2:.3f}", "-i", src, "-map", "0:v:0", "-vf",
             f"{to_sdr(transfer)}{TURNS[turn]}setpts={slow:.4f}*(PTS-STARTPTS),scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
             f"crop={w}:{h}:(iw-ow)*{fx}:(ih-oh)*{fy},fps={fps},tpad=stop_mode=clone:stop_duration={need:.3f},setsar=1", "-t", f"{need:.3f}", *enc])
    tmp.rename(out)
    return out


def reader(path, w, h):
    p = subprocess.Popen(["ffmpeg", "-v", "quiet", "-threads", "1", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, bufsize=w * h * 3)
    last = None
    try:
        while True:
            raw = p.stdout.read(w * h * 3)
            if len(raw) == w * h * 3:
                last = np.frombuffer(raw, np.uint8).reshape(h, w, 3)
            elif last is None:
                raise SystemExit(f"{path} has no picture")
            yield last
    finally:  # the last frames of a clip are often not needed
        p.stdout.close()
        p.terminate()
        p.wait()


def grade_table(name):
    if name not in GRADES:
        raise SystemExit(f"grade must be one of {', '.join(GRADES)}")
    if name == "bright":
        return np.uint8([min(255, 255 * min(1, i / 255 * 1.04) ** .80) for i in range(256)])
    if GRADES[name] is None:
        return None
    dark, mid, light, gain, keep = GRADES[name]
    x = np.arange(256) / 255
    tint = np.stack([np.interp(x * gain, [0, .5, 1], [dark[c], mid[c], light[c]]) for c in (2, 1, 0)], 1).astype(np.float32)
    return tint, gain, keep


def grade(im, table):
    if table is None:
        return im
    if isinstance(table, np.ndarray):
        x = cv2.LUT(im, table).astype(np.float32)
        grey = x.mean(2, keepdims=True)
        return np.clip(grey + (x - grey) * 1.14, 0, 255).astype(np.uint8)
    tint, gain, keep = table
    grey = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    toned = tint[grey]
    return np.clip(toned * (1 - keep) + im.astype(np.float32) * gain * keep, 0, 255).astype(np.uint8)


def year_font(text, want):
    """Heavy, tight letters, as wide as asked."""
    def at(size):
        f = ImageFont.truetype(str(FONTS / "Inter.ttf"), size)
        f.set_variation_by_axes([32, 800])
        return f, sum(f.getlength(c) for c in text) - .062 * size * (len(text) - 1)
    size = round(100 * want / at(100)[1])
    return size, *at(size)


def draw_year(plan):
    """The year with two layers of glow: where it is in the frame, and how strong at every point."""
    W, H = plan["size"]
    opts = plan.get("year", {})
    cx, cy = opts.get("at", [.5, .47])
    size, f, length = year_font(plan["text"], opts.get("width", .33) * W)
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    x = cx * W - length / 2
    top, bottom = f.getbbox(plan["text"])[1], f.getbbox(plan["text"])[3]
    y = cy * H - (top + bottom) / 2
    for ch in plan["text"]:
        d.text((x, y), ch, font=f, fill=255)
        x += f.getlength(ch) - .062 * size
    sharp = np.asarray(mask, np.float32) / 255
    near = np.asarray(mask.filter(ImageFilter.GaussianBlur(size * .045)), np.float32) / 255
    far = np.asarray(mask.filter(ImageFilter.GaussianBlur(size * .22)), np.float32) / 255
    a = np.clip(1 - (1 - sharp) * (1 - .55 * near) * (1 - .42 * far), 0, 1)
    ys, xs = np.where(a > .004)
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    return box, a[box[1]:box[3], box[0]:box[2], None]


def title_layer(text, style, w, h, at=(.5, .5)):
    name, colour = TITLES[style]
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    lines, size = text.split("\n"), round(h * (.30 if style == "poster" else .27))
    while size > 10:
        f = ImageFont.truetype(str(FONTS / name), size)
        if max(f.getlength(x) for x in lines) <= w * .80:
            break
        size -= 2
    d = ImageDraw.Draw(im)
    step = size * (1.12 if style == "poster" else .96)
    x0, y = w * at[0], h * at[1] - step * (len(lines) - 1) / 2
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ds = ImageDraw.Draw(shadow)
    for n, x in enumerate(lines):
        ds.text((x0, y + n * step), x, font=f, fill=(0, 0, 0, 190), anchor="mm")
        d.text((x0, y + n * step), x, font=f, fill=colour, anchor="mm")
    out = Image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(size * .16)), im)
    if style == "brush":
        out = out.rotate(6, Image.BICUBIC)
    a = np.asarray(out, np.float32)
    return a[..., 2::-1], a[..., 3:] / 255


def place(frame, tile, cx, cy, w, h, white):
    """Put a tile at a position between pixels, so slow movement does not shake."""
    H, W = frame.shape[:2]
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    a, b, c, d = max(0, math.floor(x0)), max(0, math.floor(y0)), min(W, math.ceil(x1)), min(H, math.ceil(y1))
    if c <= a or d <= b:
        return
    th, tw = tile.shape[:2]
    sx, sy = w / tw, h / th
    m = np.float32([[sx, 0, x0 - a + (sx - 1) / 2], [0, sy, y0 - b + (sy - 1) / 2]])
    im = cv2.warpAffine(tile, m, (c - a, d - b), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    if white > 0:
        im += (255 - im) * white
    ex = np.clip(np.minimum(np.arange(a, c) + 1 - x0, x1 - np.arange(a, c)), 0, 1)
    ey = np.clip(np.minimum(np.arange(b, d) + 1 - y0, y1 - np.arange(b, d)), 0, 1)
    k = (ey[:, None] * ex[None, :])[..., None].astype(np.float32)
    part = frame[b:d, a:c]
    part[:] = (part * (1 - k) + im * k + .5).astype(np.uint8)


def place_tilted(frame, tile, cx, cy, w, h, lean, white, light):
    """A tile in the tunnel: its outer side is a little closer to the camera, so it is a little taller."""
    H, W = frame.shape[:2]
    corners = []
    for ex, ey in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)):
        g = 1 - .17 * (lean[0] * ex + lean[1] * ey)
        corners.append((cx + ex * w / g, cy + ey * h / g))
    q = np.float32(corners)
    a, b = max(0, math.floor(q[:, 0].min()) - 1), max(0, math.floor(q[:, 1].min()) - 1)
    c, d = min(W, math.ceil(q[:, 0].max()) + 1), min(H, math.ceil(q[:, 1].max()) + 1)
    if c - a < 2 or d - b < 2:
        return
    th, tw = tile.shape[:2]
    if w < tw * .85:  # shrink first, or fine detail flickers
        tw, th = max(8, round(w * 1.08)), max(8, round(h * 1.08))
        tile = cv2.resize(tile, (tw, th), interpolation=cv2.INTER_AREA)
    m = cv2.getPerspectiveTransform(np.float32([(-.5, -.5), (tw - .5, -.5), (tw - .5, th - .5), (-.5, th - .5)]), q - np.float32([a + .5, b + .5]))
    im = cv2.warpPerspective(tile, m, (c - a, d - b), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) * light
    k = cv2.warpPerspective(np.ones((th, tw), np.float32), m, (c - a, d - b), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)[..., None]
    if white > 0:
        im += (255 - im) * white
    part = frame[b:d, a:c]
    part[:] = (part * (1 - k) + im * k + .5).astype(np.uint8)


def line_layer(plan, text, size=.036):
    """A small line under the year. Same kind of answer as draw_year."""
    W, H = plan["size"]
    cx, cy = plan.get("year", {}).get("at", [.5, .47])
    px = round(size * min(W, .8 * H))
    f = ImageFont.truetype(str(FONTS / "Inter.ttf"), px)
    f.set_variation_by_axes([14, 700])
    y = cy * H + plan.get("year", {}).get("width", .33) * W * .165 + px * .72
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).text((cx * W, y), text, font=f, fill=255, anchor="mm")
    glow = np.asarray(mask.filter(ImageFilter.GaussianBlur(px * .30)), np.float32) / 255
    a = np.clip(1 - (1 - np.asarray(mask, np.float32) / 255) * (1 - .5 * glow), 0, 1)
    ys, xs = np.where(a > .004)
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    return box, a[box[1]:box[3], box[0]:box[2], None]


def said(t, start, stop, k, count):
    """How strong the k-th of the closing lines is at time t: one after the other, and slower when there is more time."""
    room = (stop - start) / count
    begin, leave = start + k * room, start + (k + 1) * room
    calm = min(1, max(0, (room - 2.2) / 3))
    wait = .1 if k else .25 + .65 * calm
    return ease((t - begin - wait) / (.35 + .55 * calm)) * ease((leave - t - .03) / (.22 + .5 * calm))


def lighten(frame, layer, much=1.):
    (x0, y0, x1, y1), a = layer
    part = frame[y0:y1, x0:x1]
    part[:] = (part + (255 - part.astype(np.float32)) * a * much + .5).astype(np.uint8)


MOVES = ("left", "right", "up", "down", "zoom", "spin")


def arrive(before, im, how, since, length=.24):
    """How a moment comes in: the last picture and the new one are swept past the camera together, or it rushes in from close by.
    Afterwards it keeps gliding a little, so that a photo never stands still."""
    H, W = im.shape[:2]
    u = min(1, since / length)
    left = (1 - u) ** 3  # how much of the way is still to go
    speed = 3 * (1 - u) ** 2 / length / 60  # the share of the screen it moves in one frame
    glide = .035 * math.exp(-since * 2.2)

    def put(pic, scale, x=0., y=0., turn=0.):
        m = cv2.getRotationMatrix2D((W / 2, H / 2), turn, scale)
        m[:, 2] += (x * W, y * H)
        return cv2.warpAffine(pic, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

    if how in ("zoom", "spin"):
        turn = {"zoom": 0, "spin": 9}[how]
        out = put(im, 1.03 + .55 * left + glide, turn=turn * left)
        if u < 1:  # smeared towards the middle, as when a lens is pushed in
            strong = .16 * (1 - u) ** 2
            out = np.mean([put(out, 1 + strong * k / 6).astype(np.float32) for k in range(6)], axis=0)
            if before is not None and u < .5:
                k = 1 - u / .5
                out = out * (1 - k) + put(before, 1 + .5 * (1 - left)).astype(np.float32) * k
            out = out.astype(np.uint8)
        return out
    dx, dy = {"left": (1, 0), "right": (-1, 0), "up": (0, 1), "down": (0, -1)}[how]
    new = put(im, 1.08, dx * glide, dy * glide)
    if u >= 1:
        return new
    out = np.empty_like(new)
    size = W if dx else H
    at = round(left * size)
    old = new if before is None else before
    axis = 1 if dx else 0
    strip = np.concatenate([old, new] if dx + dy > 0 else [new, old], axis=axis)  # both pictures side by side, the camera swings over them
    begin = size - at if dx + dy > 0 else at
    out = strip[:, begin:begin + W] if dx else strip[begin:begin + H]
    blur = round(speed * size * .7)
    return cv2.blur(out, (blur, 1) if dx else (1, blur)) if blur > 1 else np.ascontiguousarray(out)


# ---------- the video ----------

class Recap:
    def __init__(self, work, plan, known, times=None):
        self.plan, self.known, (self.W, self.H) = plan, known, plan["size"]
        W, H, fps = self.W, self.H, plan["fps"]
        cache = work / "cuts"
        cache.mkdir(exist_ok=True)
        jobs, self.tiles = [], []

        def job(item, clip, need, w, h, start, focus, speed=1, turn=""):
            still = clip is None
            src = Path(item["path"]) if still else clip
            key = hashlib.md5(json.dumps([str(src), src.stat().st_size, still, round(start, 3), round(need, 3), w, h, focus, fps, 3] + ([speed, turn] if speed != 1 or turn else [])).encode()).hexdigest()[:16]
            jobs.append((src, still, start, need, w, h, focus, speed, turn, fps, cache / f"{key}.mp4"))
            return jobs[-1][-1]

        def moment(c, need, w, h, focus=None):
            item = known[c["id"]]
            clip = None if c.get("still") else clip_of(item, work)
            f = c.get("focus", .5) if focus is None else focus
            tall = item["w"] / item["h"] if c.get("turn") in ("left", "right") else item["h"] / item["w"]
            f = f if isinstance(f, list) else ([.5, f] if tall > h / w else [f, .5])
            return job(item, clip, need, w, h, c.get("from", 0), f, c.get("speed", 1), c.get("turn", ""))

        def title(c, w, h):
            return title_layer(c["title"], c.get("style", "brush"), w, h, c.get("title_at", (.5, .5))) if c.get("title") else None

        self.prepare(moment, title)

        hero, item = plan["hero"], known[plan["hero"]["id"]]
        clip = None if hero.get("still") or hero.get("behind") else clip_of(item, work)
        self.hero_still = self.hero_path = self.front = None
        self.scene = []
        if hero.get("follow"):
            self.follow(hero, item, clip, cache)
        elif clip is None or info(clip)[0] < plan["seconds"] * .6:
            self.hero_still = cv2.cvtColor(np.asarray(ImageOps.exif_transpose(Image.open(item["path"])).convert("RGB")), cv2.COLOR_RGB2BGR)
            self.hw, self.hh = self.hero_still.shape[1], self.hero_still.shape[0]
        else:
            self.hw, self.hh = item["w"], item["h"]
            self.hero_path = job(item, clip, plan["seconds"] + .1, self.hw // 2 * 2, self.hh // 2 * 2, hero.get("from", 0), [.5, .5])
        if hero.get("behind"):
            self.front = cut_photo(item["path"], hero, cache)
            k = self.front[..., 3:].astype(np.float32) / 255
            self.front[..., :3] = (self.front[..., :3] * k + .5).astype(np.uint8)
            self.behind(hero["behind"], job, known, work)
        if hero.get("sound") and clip:
            if run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", clip]).strip():
                plan["sound_from"] = (str(clip), hero.get("from", 0))
            else:
                print("note: the background clip has no sound")
        jobs = list({j[-1]: j for j in jobs}.values())  # the same cut twice is made once
        with ThreadPoolExecutor(5) as pool:
            for n, _ in enumerate(pool.map(cut, jobs), 1):
                if n % 10 == 0 or n == len(jobs):
                    print(f"clips ready: {n}/{len(jobs)}", flush=True)
        self.table = grade_table(hero.get("grade", "teal"))
        self.scene_table = grade_table(hero.get("behind", {}).get("grade", hero.get("grade", "teal")))
        self.halves = {}
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        cx, cy = plan.get("year", {}).get("at", [.5, .47])
        r = np.hypot((x - cx * W) / W, (y - cy * H) / H * .9)
        dark = 1 - np.clip(1.06 - .62 * r ** 1.6, .4, 1)
        spot = np.exp(-(np.abs((x - cx * W) / W / .2) ** 4 + np.abs((y - (cy + .018) * H) / H / .062) ** 4))  # behind the words
        self.vignette = ((1 - dark * hero.get("edges", 1)) * (1 - spot * hero.get("shade", 0)))[..., None].astype(np.float32)
        self.year_box, self.year = draw_year(plan)
        self.centre = (cx * W, cy * H)

    def prepare(self, moment, title):
        W, H = self.W, self.H
        self.rows = schedule(self.plan)
        for tile, slot, (_, cuts) in zip(self.plan["tiles"], self.plan["slots"], self.rows):
            w, h = round(slot[2] * W * 1.05 / 2) * 2, round(slot[3] * H * 1.05 / 2) * 2
            self.tiles.append((w, h, [(a, moment(c, b - a + .1, w, h), title(c, w, h)) for c, a, b in zip(tile, cuts, cuts[1:])]))

    def shown_from(self):
        """The stretches of time in which the background can be seen."""
        return [(0, self.plan["seconds"])]

    def behind(self, b, job, known, work):
        """The moving scene behind the cut-out person. Its last stretch runs up to the exact frame the first one starts with, so the loop has no jump."""
        item = known.get(b["id"]) or next((i for i in load(work) if i["id"] == b["id"]), None)
        clip = item and clip_of(item, work)
        if not clip:
            raise SystemExit(f"behind: {b['id']} is not a clip in index.json")
        speed, start, share = b.get("speed", 1), b.get("from", 0), b.get("size", 1)
        need = share * max(self.W, self.H * self.hw / self.hh) * 1.5  # wide enough for the end of the zoom, never wider than it was filmed
        w = round(min(need, item["w"]) / 2) * 2
        h = round(w * item["h"] / item["w"] / 2) * 2
        parts = self.shown_from()
        length = info(clip)[0]
        lead = (parts[-1][1] - parts[-1][0] if len(parts) > 1 else LOOP) * speed
        if start < lead:
            print(f"note: behind starts at {lead:.1f} s instead of {start} s, the loop needs what comes before")
            start = lead
        if start + parts[0][1] * speed > length + .05:
            raise SystemExit(f"behind: {b['id']} is {length:.1f} s long, but {start + parts[0][1] * speed:.1f} s are needed; lower its speed or start earlier")
        self.scene = [(0, parts[0][1], job(item, clip, parts[0][1] + .1, w, h, start, [.5, .5], speed))]
        back = parts[-1][0] if len(parts) > 1 else parts[0][1] - LOOP
        self.scene.append((back, self.plan["seconds"], job(item, clip, self.plan["seconds"] - back + .1, w, h, start - lead, [.5, .5], speed)))
        self.scene_size = (w, h)

    def follow(self, hero, item, clip, cache):
        """A real clip of someone who walks: they stay under the year, and the end runs back into the beginning."""
        parts, at = self.shown_from(), self.plan.get("year", {}).get("at", [.5, .47])
        if len(parts) < 2 or clip is None:
            raise SystemExit("follow needs a clip as the hero and a plan with \"clips\"")
        done = steady(item, clip, hero["follow"], (self.W, self.H), at, self.plan["fps"], parts[0][1] + .1, parts[1][1] - parts[1][0], cache, to_sdr(info(clip)[1]))
        self.scene, self.scene_size = [(*part, path) for part, path in zip(parts, done)], (self.W, self.H)
        self.hw, self.hh = self.W, self.H
        self.plan["hero"] = {"zoom": [1.02, 1.13], **hero, "back": list(at)}  # it was put there already

    def scene_frames(self):
        """What is behind the person, frame by frame; None while something else fills the screen."""
        w, h = self.scene_size
        live = [None, None]
        for n in range(round(self.plan["seconds"] * self.plan["fps"])):
            t, got = n / self.plan["fps"], [None, None]
            for i, (a, b, path) in enumerate(self.scene):
                if a - 1e-6 <= t < b:
                    live[i] = live[i] or reader(path, w, h)
                    got[i] = next(live[i])
            if got[0] is not None and got[1] is not None:
                k = ease((t - self.scene[1][0]) / LOOP)
                yield cv2.addWeighted(got[0], 1 - k, got[1], k, 0)
            else:
                yield got[0] if got[0] is not None else got[1]

    def zoom_at(self, t, z0, z1):
        return z0 + (z1 - z0) * t / self.plan["seconds"]

    def hero_frame(self, im, t):
        """The picture behind everything: the point between the shoulders stays under the year while the camera moves in."""
        h = self.plan["hero"]
        z0, z1 = (h.get("zoom", [1, 1.08]) + [None])[:2] if isinstance(h.get("zoom"), list) else (h.get("zoom", 1), h.get("zoom", 1) * 1.07)
        base = max(self.W / self.hw, self.H / self.hh)
        z = self.zoom_at(t, z0, z1)
        keys = h["back"] if isinstance(h["back"][0], list) else [[0, *h["back"]]]
        ts = [k[0] for k in keys]
        bx, by = (float(np.interp(t, ts, [k[i] for k in keys])) for i in (1, 2))

        def corner(s):
            tx, ty = self.centre[0] - bx * self.hw * s, self.centre[1] - by * self.hh * s
            return min(0, max(self.W - self.hw * s, tx)), min(0, max(self.H - self.hh * s, ty))  # never show past the edge of the picture

        def draw(im, s, tx, ty, border=cv2.BORDER_REPLICATE):
            m = np.float32([[s, 0, tx + (s - 1) / 2], [0, s, ty + (s - 1) / 2]])
            return cv2.warpAffine(im, m, (self.W, self.H), flags=cv2.INTER_LINEAR if s < 1 else cv2.INTER_CUBIC, borderMode=border)

        def fine(im, name, s):
            if s >= .6:
                return im, s
            if name not in self.halves:
                self.halves[name] = cv2.resize(im, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
            return self.halves[name], s * 2

        if self.front is None:
            s = base * z
            tx, ty = corner(s)
            if self.hero_still is not None:
                im, s = fine(im, "still", s)
            out = draw(im, s, tx, ty)
        else:  # what is far away comes closer more slowly than the person
            b, first = h["behind"], z0
            s = base * (first + (z - first) * b.get("depth", .3))
            tx, ty = corner(s)
            ax, ay = b.get("at", [0, 0])
            out = draw(im, s * b.get("size", 1) * self.hw / im.shape[1], tx + ax * self.hw * s, ty + ay * self.hh * s)
            out = grade(out, self.scene_table)
            s = base * z
            tx, ty = corner(s)
            im, s = fine(self.front, "front", s)
            over = draw(im, s, tx, ty)
            person = grade(over[..., :3], self.table).astype(np.float32)
            k = 1 - over[..., 3:].astype(np.float32) / 255
            return (np.minimum(out * k + person, 255) * self.vignette).astype(np.uint8)
        return (grade(out, self.table) * self.vignette).astype(np.uint8)

    def compose(self, t, hero, shown):
        p = self.plan
        frame = self.hero_frame(hero, t)
        x0, y0, x1, y1 = self.year_box
        part = frame[y0:y1, x0:x1]
        part[:] = (part + (255 - part.astype(np.float32)) * self.year + .5).astype(np.uint8)
        leave = p["seconds"] - p["ending"]
        cx, cy = self.centre
        for (start, _), slot, got in zip(self.rows, p["slots"], shown):
            if t < start or got is None:
                continue
            im, title = got
            if title is not None:
                im = (im * (1 - title[1]) + title[0] * title[1]).astype(np.uint8)
            grow = t / leave
            out = max(0, (t - leave + .12) / .75)
            push = 1 + 2.6 * out ** 2.6
            d = (.60 + .40 * grow) * push
            size = (.74 + .26 * grow) * (1 + .7 * out ** 2.6)
            x = cx + (slot[0] * self.W - cx) * d
            y = cy + (slot[1] * self.H - cy) * d
            white = 1 - ease((t - start - .05) / .30)
            place(frame, im, x, y, slot[2] * self.W * size, slot[3] * self.H * size, white)
        return frame

    def frames(self):
        """All frames in order. Clips are read one frame at a time, so a long recap needs no more memory."""
        fps, total = self.plan["fps"], round(self.plan["seconds"] * self.plan["fps"])
        hero = self.scene_frames() if self.front is not None else reader(self.hero_path, self.hw // 2 * 2, self.hh // 2 * 2) if self.hero_path else None
        live = [[None, -1] for _ in self.tiles]
        with ThreadPoolExecutor(8) as pool:
            batch = []
            for n in range(total):
                t = n / fps
                shown = []
                for (w, h, parts), state in zip(self.tiles, live):
                    k = max((i for i, part in enumerate(parts) if part[0] <= t + 1e-6), default=-1)
                    if k < 0:
                        shown.append(None)
                        continue
                    if k != state[1]:
                        state[0], state[1] = reader(parts[k][1], w, h), k
                    shown.append((next(state[0]), parts[k][2]))
                batch.append(pool.submit(self.compose, t, next(hero) if hero else self.hero_still, shown))
                if len(batch) >= 16:
                    yield batch.pop(0).result()
            for b in batch:
                yield b.result()


class Tunnel(Recap):
    def prepare(self, moment, title):
        p, W, H, unit = self.plan, self.W, self.H, min(self.W, .8 * self.H)
        self.t = tunnel_times(p)
        self.places = tunnel_layout(p)
        for c, o in zip(p["clips"], self.places):
            w = round(.50 * unit * (.76 if c.get("upright") else 1) / 2) * 2
            h = round(w * (1.32 if c.get("upright") else .67) / 2) * 2
            self.tiles.append((w, h, moment(c, o["gone"] - o["born"] + .1, w, h), title(c, w, h)))
        cuts = [a for a, _ in self.t["flashes"]] + [self.t["end"]]
        if p.get("moments"):
            full = [{**p["moments"][n], "full": p["moments"][n].get("focus", .5)} for _, n in self.t["flashes"]]
        else:
            full = [p["clips"][n] for _, n in self.t["flashes"]]
        self.full = []
        self.arrivals = [(c["in"], min(.24, .55 * (b - a))) if c.get("in") else None for a, b, c in zip(cuts, cuts[1:], full)]
        for a, b, c in zip(cuts, cuts[1:], full):  # one clip, or wide ones on top of each other that come in one by one
            bands = [{**c, "full": c.get("full", .5)}, *({**x, "full": x.get("focus", .5)} for x in c.get("stack", []))]
            h = round(H / len(bands) / 2) * 2
            hs = [h] * (len(bands) - 1) + [H - h * (len(bands) - 1)]
            self.full.append((a, [(a + k * self.t["beat"] / 2, h, moment(x, max(.2, b - a - k * self.t["beat"] / 2) + .1, W, h, x["full"])) for k, (x, h) in enumerate(zip(bands, hs))]))
        through = dict(full[0])  # the one that comes out of the year and is the first to fill the screen
        early = self.t["fill"] - self.t["through"]
        begin = max(0, through.get("from", 0) - early * through.get("speed", 1))
        self.through = moment({**through, "from": begin}, early + .1, W // 2 * 2, H // 2 * 2, through.get("full", .5))
        lines = p.get("closing") or []
        self.closing = [line_layer(p, x, .046) for x in ([lines] if isinstance(lines, str) else lines)]  # several come one after the other
        self.days = {}

    def shown_from(self):
        return [(0, self.t["fill"]), (self.t["end"], self.plan["seconds"])]

    def zoom_at(self, t, z0, z1):
        end, secs, fill = self.t["end"], self.plan["seconds"], self.t["fill"]
        if t < end:  # closer and closer, with a rush when the music opens up
            return z0 + (z1 - z0) * min(t, fill) / fill + .5 * z0 * max(0, (t - self.t["drop"] + .35) / (fill - self.t["drop"] + .35)) ** 2.6 * (t <= fill)
        return z0 * (1.05 - .05 * ease((t - end) / (secs - end)))  # lands where it started

    def day(self, t):
        """Which day of the year the newest tile is from."""
        when = [datetime.fromisoformat(self.known[c["id"]]["when"]) for c in self.plan["clips"]]
        n = np.interp(t, self.t["births"], [w.timetuple().tm_yday for w in when])
        text = f"{round(float(n))}/{366 if calendar.isleap(when[-1].year) else 365}"
        if text not in self.days:
            self.days[text] = line_layer(self.plan, text)
        return self.days[text]

    def compose(self, t, hero, shown):
        p, W, H, (cx, cy), times = self.plan, self.W, self.H, self.centre, self.t
        tiles, front, full = shown
        if full is not None:  # one moment after the other, full screen
            im, since, strong, how, before = full
            if how:
                return arrive(before, im, how[0], since, how[1])
            s = 1.07 - .05 * min(1, since / .14)
            m = np.float32([[s, 0, W / 2 * (1 - s)], [0, s, H / 2 * (1 - s)]])
            frame = cv2.warpAffine(im, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            if strong and since < .05:
                k = round(W * .006)
                frame = np.dstack([np.roll(frame[..., 0], -k, 1), frame[..., 1], np.roll(frame[..., 2], k, 1)])
            return frame
        frame = self.hero_frame(hero, t)
        back = t >= times["end"]
        dim = 1 - (1 - p.get("dim", .52)) * (ease(t / .9) if not back else 1 - ease((t - times["end"]) / .5))
        if dim < 1:
            frame = (frame * np.float32(dim)).astype(np.uint8)
        lighten(frame, (self.year_box, self.year))
        if back:
            for k, line in enumerate(self.closing):
                much = said(t, times["end"], p["seconds"], k, len(self.closing))
                if much > 0:
                    lighten(frame, line, much)
            return frame
        if p.get("counter"):
            lighten(frame, self.day(t), ease((t - .3) / .4))
        moved = travel(t, times["drop"])
        order = sorted((o["z"] - (moved - o["from"]), n) for n, o in enumerate(self.places) if tiles[n] is not None)
        for z, n in reversed(order):  # the far ones first
            if z < .05:
                continue
            o, (im, title) = self.places[n], tiles[n]
            if title is not None:
                im = (im * (1 - title[1]) + title[0] * title[1]).astype(np.uint8)
            age = t - o["born"]
            grow = .72 + .28 * ease(age / .16)
            x, y = o["x"] / z, o["y"] / z
            lean = (min(max(x / .5, -1), 1), min(max(y / .5, -1), 1) * .5)
            place_tilted(frame, im, cx + x * W, cy + y * H, o["w"] / z * grow, o["h"] / z * grow, lean, 1 - ease((age - .05) / .30), .80 + .20 * min(1, max(0, (1 - z) / .4)))
        if front is not None:
            u = (t - times["through"]) / (times["fill"] - times["through"])
            w = .11 * (1.0 / .11) ** (u ** 1.9)
            x, y = cx + (W / 2 - cx) * u ** 2, cy + (H / 2 - cy) * u ** 2
            grow = .72 + .28 * ease(u / .16)
            place(frame, front, x, y, W * w * grow, H * w * grow, 1 - ease((t - times["through"] - .05) / .30))
        return frame

    def bands(self, parts, readers, t):
        if len(parts) == 1:
            return next(readers[0])
        out = []
        for (start, h, _), r in zip(parts, readers):
            if t < start - 1e-6:
                out.append(np.zeros((h, self.W, 3), np.uint8))
                continue
            im, white = next(r), 1 - ease((t - start) / .16)
            out.append((im + (255 - im.astype(np.float32)) * white).astype(np.uint8) if white > 0 else im)
        return np.vstack(out)

    def frames(self):
        fps, total = self.plan["fps"], round(self.plan["seconds"] * self.plan["fps"])
        hero = self.scene_frames() if self.scene else reader(self.hero_path, self.hw // 2 * 2, self.hh // 2 * 2) if self.hero_path else None
        live, front, full, last, before, shown = {}, None, None, -1, None, None
        on_beat = lambda a: abs((a - self.t["fill"]) / self.t["beat"] - round((a - self.t["fill"]) / self.t["beat"])) < .08
        with ThreadPoolExecutor(8) as pool:
            batch = []
            for n in range(total):
                t = n / fps
                tiles, centre, whole = [None] * len(self.tiles), None, None
                if t < self.t["fill"]:
                    for k, ((w, h, path, title), o) in enumerate(zip(self.tiles, self.places)):
                        if o["born"] <= t < o["gone"]:
                            live.setdefault(k, None)
                            if live[k] is None:
                                live[k] = reader(path, w, h)
                            tiles[k] = (next(live[k]), title)
                        elif live.get(k):
                            live.pop(k).close()
                    if t >= self.t["through"]:
                        front = front or reader(self.through, self.W // 2 * 2, self.H // 2 * 2)
                        centre = next(front)
                elif t < self.t["end"]:
                    k = max(i for i, (a, _) in enumerate(self.full) if a <= t + 1e-6)
                    if k != last:
                        full, last, before = [reader(path, self.W, h) for _, h, path in self.full[k][1]], k, shown
                    shown = self.bands(self.full[k][1], full, t)
                    whole = (shown, t - self.full[k][0], on_beat(self.full[k][0]), self.arrivals[k], before)
                batch.append(pool.submit(self.compose, t, next(hero) if hero else self.hero_still, (tiles, centre, whole)))
                if len(batch) >= 16:
                    yield batch.pop(0).result()
            for b in batch:
                yield b.result()


def sheet(video, out, seconds, picks=12):
    run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", f"fps={picks / seconds:.4f},scale=360:-2,tile={picks // 2}x2", "-frames:v", "1", "-q:v", "3", out])


LOOP = .7  # how long the end of the background melts into its beginning, when it can be seen all the time

STYLES = {"tunnel": Tunnel, "wall": Recap}


def frames(a, work):
    plan, known = read_plan(work, a.plan)
    plan["fps"] = 12
    r = STYLES[plan["style"]](work, plan, known)
    if plan["style"] == "tunnel":
        t = plan["times"]
        moments = (.5, 1.6, t["drop"] * .6, t["drop"] - .15, (t["drop"] + t["fill"]) / 2 + .05, t["end"] + .9)
    else:
        moments = (.35, .9, plan["seconds"] * .36, plan["seconds"] * .6, plan["seconds"] - plan["ending"] - .1, plan["seconds"] - plan["ending"] + .45)
    want = [round(x * plan["fps"]) for x in moments]
    got = [f for n, f in enumerate(r.frames()) if n in want]
    s = 640 / plan["size"][0]
    row = np.hstack([cv2.resize(f, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) for f in got])
    cv2.imwrite(str(work / "frames.jpg"), row, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(work / "frames.jpg")


def moments(a, work):
    plan, known = read_plan(work, a.plan)
    if plan["style"] != "tunnel":
        raise SystemExit("moments are part of a plan with \"clips\"")
    r, cells = Tunnel(work, plan, known), []
    ends = [x for x, _ in r.full[1:]] + [r.t["end"]]
    listed = plan.get("moments") or [plan["clips"][n] for _, n in r.t["flashes"]]
    high = round(150 * r.H / r.W)

    def cell(n):
        (begin, parts), stop, rows = r.full[n], ends[n], []
        for start, h, path in parts:
            cap, row = cv2.VideoCapture(str(path)), []
            for share in (.04, .5, .94):
                cap.set(cv2.CAP_PROP_POS_FRAMES, int((stop - start) * share * plan["fps"]))
                ok, im = cap.read()
                row.append(cv2.resize(im if ok else np.zeros((h, r.W, 3), np.uint8), (150, max(1, round(high * h / r.H))), interpolation=cv2.INTER_AREA))
            rows.append(np.hstack(row))
        im = np.vstack(rows)
        out = np.zeros((high + 24, 454, 3), np.uint8)
        out[20:20 + min(high, len(im)), :450] = im[:high]
        c = listed[r.t["flashes"][n][1]] if not plan.get("moments") else listed[n]
        text = f"{n + 1}: {c['id']} from {c.get('from', 0):g}  {stop - begin:.2f}s" + (f" +{len(parts) - 1}" if len(parts) > 1 else "") + ("" if known[c["id"]]["kind"] == "video" else "  PHOTO")
        cv2.putText(out, text, (3, 14), 0, .46, (74, 216, 255), 1, cv2.LINE_AA)
        return out

    with ThreadPoolExecutor(4) as pool:
        cells = list(pool.map(cell, range(len(r.full))))
    cells += [np.zeros_like(cells[0])] * (-len(cells) % 5)
    cv2.imwrite(str(work / "moments.jpg"), np.vstack([np.hstack(cells[k:k + 5]) for k in range(0, len(cells), 5)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(work / "moments.jpg")


ALIVE, STILL = 40, 6  # per cent of the width a second: what the liveliest recaps have in the middle, and what the eye takes for a photo


def alive(a, work):
    """Optical flow inside every full-screen moment, never across a cut."""
    plan, _ = read_plan(work, a.plan)
    if plan["style"] != "tunnel":
        raise SystemExit("alive looks at the full-screen moments of a plan with \"clips\"")
    video = work / "out" / f"{plan.get('name', 'recap')}.mp4"
    if not video.exists():
        raise SystemExit(f"{video} is not there yet: use render")
    t, w = tunnel_times(plan), 144
    h, fps = round(w * plan["size"][1] / plan["size"][0]), 30
    begin = t["fill"]
    raw = run(["ffmpeg", "-v", "error", "-ss", f"{begin:.3f}", "-t", f"{t['end'] - begin:.3f}", "-i", video, "-an", "-vf", f"fps={fps},scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"])
    f = np.frombuffer(raw[:len(raw) // (w * h) * w * h], np.uint8).reshape(-1, h, w)
    starts = [x for x, _ in t["flashes"]]
    listed = plan.get("moments") or plan["clips"]

    def much(n):
        q = cv2.calcOpticalFlowFarneback(f[n], f[n + 1], None, .5, 3, 17, 3, 5, 1.1, 0)
        return float(np.percentile(np.hypot(q[..., 0], q[..., 1]), 75)) / w * 100 * fps

    with ThreadPoolExecutor(6) as pool:
        flow = list(pool.map(much, range(len(f) - 1)))
    rows = []
    for k, (a0, b0) in enumerate(zip(starts, [*starts[1:], t["end"]])):
        late = .06 if not listed[t["flashes"][k][1]].get("in") else min(.25, .6 * (b0 - a0))
        inside = [v for n, v in enumerate(flow) if a0 + late <= begin + n / fps and begin + (n + 1) / fps <= b0 - .01]
        if inside:
            rows.append((float(np.mean(inside)), k + 1, listed[t["flashes"][k][1]]["id"]))
    middle = float(np.median([x[0] for x in rows]))
    dead = [x for x in rows if x[0] < STILL]
    print(json.dumps({"middle": round(middle, 1), "wanted": ALIVE, "standing still": len(dead), "alive": middle >= ALIVE and not dead}))
    print("least movement: " + ", ".join(f"{n}: {i} ({v:.0f})" for v, n, i in sorted(rows)[:8]))


def score(plan):
    """When something can be heard, for sound.py."""
    if plan["style"] == "tunnel":
        t, at = tunnel_times(plan), plan.get("year", {}).get("at", [.5])[0]
        return dict(seconds=plan["seconds"], drop=t["drop"], end=t["end"], bpm=60 / t["beat"], pops=[(o["born"], at + o["x"] / o["z"]) for o in tunnel_layout(plan)],
                    clicks=[(a, .5) for a, _ in t["flashes"][1:]] + [(t["end"], .5)])
    rows, sides, leave = schedule(plan), [s[0] for s in plan["slots"]], plan["seconds"] - plan["ending"]
    return dict(seconds=plan["seconds"], drop=leave, end=leave, bpm=plan.get("bpm", 120), pops=[(r[0], x) for r, x in zip(rows, sides)],
                clicks=[(a, x) for (_, cuts), x in zip(rows, sides) for a in cuts[1:-1]])


def save_sound(plan, path, music):
    x = soundtrack(score(plan), music)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((x * 32767).astype("<i2").tobytes())
    return path


def loudness(args):
    said = subprocess.run(["ffmpeg", "-hide_banner", *map(str, args), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", said)[-1])


LIMIT = "alimiter=limit=0.80:level=false:attack=2:release=60"


def audio_for(plan, work):
    """What ffmpeg needs for the sound: the skill's own, a song or the background clip under its effects, the effects alone, or silence."""
    secs, song, own = plan["seconds"], plan.get("music"), plan.get("sound", "own")
    if own not in ("own", "effects", "none"):
        raise SystemExit('sound must be "own", "effects" or "none"; a song goes into "music"')
    src = [song["file"], song.get("from", 0)] if song else plan.get("sound_from")
    if own == "none" and not src:
        return ["-f", "lavfi", "-t", secs, "-i", "anullsrc=r=48000:cl=stereo"], "[1:a]anull[a]", "silent"
    if src:
        part = ["-ss", src[1], "-t", secs, "-i", src[0]]
        out = min(plan.get("fade", .5), secs / 2)
        fade = f"afade=t=in:d=0.05,afade=t=out:st={secs - out:g}:d={out:g}"
        gain = f"aresample=48000,volume={-14 - loudness(part):.2f}dB,{fade}"
        what = "the song" if song else "the sound of the background clip"
        if own == "none":
            return part, f"[1:a]{gain},{LIMIT}[a]", what
        fx = save_sound(plan, work / "effects.wav", False)
        return [*part, "-i", fx], f"[1:a]{gain}[m];[2:a]volume=-9dB[f];[m][f]amix=inputs=2:duration=first:normalize=0,{LIMIT}[a]", f"{what} with its own effects"
    path = save_sound(plan, work / "sound.wav", own == "own")
    if own == "effects":
        return ["-i", path], f"[1:a]volume=-6dB,{LIMIT}[a]", "only the effects: add a song in the app"
    return ["-i", path], f"[1:a]volume={-14 - loudness(['-i', path]):.2f}dB,{LIMIT}[a]", "its own sound, no licence needed"


def put_sound(plan, work, video, out):
    """The same picture with the sound the plan asks for."""
    audio, mix, what = audio_for(plan, work)
    new = out.with_suffix(".new.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-i", video, *audio, "-filter_complex", mix, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-t", plan["seconds"], "-movflags", "+faststart", new])
    new.replace(out)
    return what


def sound(a, work):
    plan, _ = read_plan(work, a.plan)
    if plan.get("music"):
        raise SystemExit("with a song the changes move onto its beat: use render")
    if plan["hero"].get("sound"):
        raise SystemExit("the background clip's own sound is added by render")
    video = work / "out" / f"{plan.get('name', 'recap')}.mp4"
    if not video.exists():
        raise SystemExit(f"{video} is not there yet: use render")
    what = put_sound(plan, work, video, video)
    print(f"{video}\nsound: {what}")


def render(a, work):
    plan, known = read_plan(work, a.plan)
    r = STYLES[plan["style"]](work, plan, known)
    out = work / "out"
    out.mkdir(exist_ok=True)
    name = plan.get("name", "recap")
    video, (W, H) = out / f"{name}.mp4", plan["size"]
    audio, mix, what = audio_for(plan, work)
    p = subprocess.Popen([str(x) for x in ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", plan["fps"], "-i", "-", *audio,
                          "-filter_complex", f"[0:v]scale=out_color_matrix=bt709:out_range=tv[v];{mix}", "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                          "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", video]],
                         stdin=subprocess.PIPE)
    total = round(plan["seconds"] * plan["fps"])
    for n, f in enumerate(r.frames(), 1):
        p.stdin.write(f.tobytes())
        if n % 120 == 0:
            print(f"frame {n}/{total}", flush=True)
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg could not write the video")
    sheet(video, out / f"{name}-sheet.jpg", plan["seconds"])
    if plan.get("music"):  # to post with the song from the app's own library, at the same place
        plain = {k: v for k, v in plan.items() if k != "music"}
        put_sound({**plain, "sound": "effects"}, work, video, out / f"{name}-no-song.mp4")
    print(f"{video}\n{out / f'{name}-sheet.jpg'}\n{len(plan['clips']) if 'clips' in plan else sum(map(len, plan['tiles']))} clips, {plan['seconds']} s, sound: {what}")


def check(a, work):
    missing = [x for x in ("ffmpeg", "ffprobe") if not shutil.which(x)]
    if not missing and "zscale" not in run(["ffmpeg", "-v", "error", "-filters"]).decode():
        print("note: this ffmpeg has no zscale, so HDR phone clips cannot be used")
    print(json.dumps({"ready": not missing, "missing": missing}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("do", choices=["check", "frames", "moments", "render", "alive", "sound"])
    p.add_argument("work", nargs="?", default=".")
    p.add_argument("plan", nargs="?")
    a = p.parse_args()
    {"check": check, "frames": frames, "moments": moments, "render": render, "alive": alive, "sound": sound}[a.do](a, Path(a.work).expanduser().resolve())
