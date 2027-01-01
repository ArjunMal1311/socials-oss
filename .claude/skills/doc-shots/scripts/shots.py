#!/usr/bin/env python3
"""Documentary shots, drawn on this computer: maps, old papers, a ship in the ice. Single clips for an edit, or all of them on one wall.

    shots.py list.json --plan                              # what will be drawn, and what is wrong with the list; draws nothing
    shots.py list.json --sheet look.jpg                    # one picture of every shot
    shots.py list.json --stills ice:2,map:.5 --out look.jpg     # single moments
    shots.py list.json --out clips/ [--only ice,map] [--size 1080x1920]     # every shot as its own clip, without sound
    shots.py list.json --wall wall.mp4                     # all shots on one wall that move at once, with music and sound
    shots.py --kinds                                       # the sixteen kinds of shot and their fields
    shots.py --ready                                       # is everything here that it needs?

Stopped half-way, or --minutes was over? The same command goes on where it was.
"""
import argparse
import asyncio
import base64
import hashlib
import io
import json
import math
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import sound  # noqa: E402

# kind: (what it shows, fields it can't do without, fields it can have)
KINDS = {
    "graph": ("an old sheet on green cloth, a curve draws itself", ["points"], ["title", "note", "marks", "levels", "peak", "sharp", "color", "fill", "cloth"]),
    "notebook": ("a leather notebook opens and a hand writes a year", ["year"], ["lines", "left", "leather", "wood"]),
    "note": ("a note on a nail sways in the draught", ["title"], ["lines", "sign", "wall", "tone"]),
    "photos": ("black and white photos slide over a dark table", ["photos"], ["seed", "film"]),
    "newspaper": ("a newspaper lands on the table, the camera goes to the headline", ["paper", "date", "headline"], ["sub", "body", "photo", "caption", "left", "right", "film"]),
    "wire": ("a telegraph key taps a message in Morse onto a paper strip", ["message"], ["card"]),
    "spread": ("a map with hills on which one land fills with red", ["center", "wide"], ["area", "land", "from", "labels"]),
    "distance": ("a night-blue map: a land lights up, a line runs, the distance counts, a date is typed", ["center", "wide", "from", "to"], ["light", "km", "unit", "date", "dateAt"]),
    "routes": ("an old chart on which routes draw themselves", ["center", "wide", "routes"], ["title", "titleAt", "places", "names", "hills", "polar", "turn", "coast", "shelf", "sea", "landColor", "tone", "compass", "compassAt"]),
    "chapter": ("big worn letters in the dark, a thing swings in the light in front of them", ["title"], ["sub", "thing", "engraved", "film"]),
    "lamp": ("a table under one lamp, a red word burns behind it", [], ["word", "thing"]),
    "timeline": ("a slate wall, a yellow line runs from event to event", ["title", "events"], []),
    "ice": ("a three-master held by the pack ice at dusk", [], ["turn", "film"]),
    "deep": ("a lamp finds a wreck on the sea floor, the depth counts", [], ["depth", "unit", "place"]),
    "town": ("a street of wooden houses, a year stands in the heavy sky", [], ["year", "signs", "film"]),
    "omen": ("a red number in the sky turns into a word, over a smoking island", ["number", "word"], ["film"]),
}
THINGS = {"chapter": {"bell", "compass", "nugget", "key"}, "lamp": {"compass", "nuggets", "key", "bell"}}
EVERY = {"name", "kind", "seconds"}
COLS = 4


class Wrong(Exception):
    """Something in the list the user has to change."""


class List:
    def __init__(self, path):
        self.path = Path(path)
        if not self.path.exists():
            self.path = HERE.parent / "examples" / f"{path}.json"
        if not self.path.exists():
            raise Wrong(f"there is no file {path}. Ready-made: {', '.join(sorted(p.stem for p in (HERE.parent / 'examples').glob('*.json')))}")
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.raw = raw if isinstance(raw, dict) else {"shots": raw}
        self.warnings = []
        self.shots = [self.shot(s, i) for i, s in enumerate(self.raw.get("shots", []))]
        if not self.shots:
            raise Wrong('"shots" is empty')
        names = [s["name"] for s in self.shots]
        for n in names:
            if names.count(n) > 1:
                raise Wrong(f'two shots are called "{n}"')
        years = [s["name"] for s in self.shots if re.search(r"\b1[0-9]{3}\b|\b20[0-9]{2}\b", json.dumps(s))]
        if years and not self.raw.get("facts"):
            self.warnings.append('years but no "facts": write down two sources for every date and number before you publish it')

    def shot(self, s, i):
        s = dict(s)
        kind = s.get("kind")
        s.setdefault("name", f"{kind}-{i + 1}")
        where = f'shot "{s["name"]}"'
        if kind not in KINDS:
            raise Wrong(f'{where}: there is no kind "{kind}". There are {", ".join(KINDS)}')
        if not re.fullmatch(r"[A-Za-z0-9_-]+", s["name"]):
            raise Wrong(f"{where}: a name has letters, digits, - and _ only, it becomes a file name")
        _, need, can = KINDS[kind]
        for k in need:
            if k not in s:
                raise Wrong(f'{where}: a {kind} needs "{k}"')
        odd = sorted(set(s) - EVERY - set(need) - set(can))
        if odd:
            raise Wrong(f'{where}: a {kind} has no "{odd[0]}". It can have {", ".join([*need, *can]) or "nothing more"}')
        s["seconds"] = float(s.get("seconds", 5))
        if not 3 <= s["seconds"] <= 12:
            raise Wrong(f"{where}: 3 to 12 seconds")
        if kind == "spread" and not (s.get("area") or s.get("land")):
            raise Wrong(f'{where}: say what turns red: "area", an outline of [lat, lon], or "land", a point on an island that fills as a whole')
        if s.get("thing") and s["thing"] not in THINGS.get(kind, ()):
            raise Wrong(f'{where}: "thing" is one of {", ".join(sorted(THINGS[kind]))}')
        for p in [*s.get("photos", []), *([s["photo"]] if s.get("photo") else []), *(e["photo"] for e in s.get("events", []) if e.get("photo"))]:
            if p.get("file"):
                f = (self.path.parent / p["file"]).resolve()
                if not f.exists():
                    raise Wrong(f"{where}: there is no picture {f}")
                p["file"] = f.as_uri()
            elif p.get("kind") not in KINDS:
                raise Wrong(f'{where}: a photo is a "file" of yours or a "kind" of shot')
        for k in ("title", "headline", "word", "sub"):
            for line in [s[k]] if isinstance(s.get(k), str) else s.get(k) or []:
                if len(line) > (34 if k == "sub" and kind == "newspaper" else 26) and kind != "graph":
                    self.warnings.append(f'{where}: "{line}" is long, it will be small')
        return s

    def get(self, name):
        for s in self.shots:
            if s["name"] == name:
                return s
        raise Wrong(f'there is no shot "{name}". There are {", ".join(s["name"] for s in self.shots)}')


# ---- the wall
class Wall:
    """Which tile is where, which moment of a shot it shows, and what part of the wall the camera sees."""

    def __init__(self, spec, shots):
        w = spec or {}
        self.order = [n if isinstance(n, dict) else {"shot": n} for n in w.get("order") or [s["name"] for s in shots]]
        by = {s["name"]: s for s in shots}
        for q in self.order:
            if q["shot"] not in by:
                raise Wrong(f'wall: there is no shot "{q["shot"]}"')
        self.rows = COLS
        if len(self.order) != COLS * self.rows:
            raise Wrong(f"wall: it has {COLS * self.rows} tiles and you gave {len(self.order)}. A shot may be there twice, with another \"start\"")
        self.long = [by[q["shot"]]["seconds"] for q in self.order]
        self.start = [float(q.get("start", round((i * .618 % 1) * self.long[i], 2))) for i, q in enumerate(self.order)]
        self.dives = [dict(d) for d in w.get("dives", [])]
        self.go = float(w.get("travel", .62))
        t = None
        for d in self.dives:
            if d.get("shot") not in [q["shot"] for q in self.order]:
                raise Wrong(f'wall: a dive goes to "{d.get("shot")}", which is not on the wall')
            d["tile"] = [q["shot"] for q in self.order].index(d["shot"])
            d["hold"] = float(d.get("hold", 1.8))
            d["at"] = float(d["at"]) if "at" in d else (6. if t is None else t)
            if t is not None and d["at"] < t - 1e-6:
                raise Wrong(f'wall: the dive to "{d["shot"]}" starts before the one above it is over ({t:.1f} s)')
            t = d["at"] + self.go + d["hold"]
            if d["hold"] + self.go * 2 > self.long[d["tile"]]:
                raise Wrong(f'wall: "{d["shot"]}" is shorter than the dive into it')
            if "from" in d:  # the shot is at this second when the camera arrives
                self.start[d["tile"]] = (float(d["from"]) - d["at"] - self.go) % self.long[d["tile"]]
        self.seconds = float(w.get("seconds") or ((t + self.go + 2.2) if t else 15))
        if t and self.seconds < t + self.go:
            raise Wrong(f"wall: {self.seconds:.0f} seconds are not enough for the dives, they end at {t + self.go:.1f}")

    def moment(self, i, t):
        return (t + self.start[i]) % self.long[i]

    def corner(self, i):
        return (i % COLS) / COLS, (i // COLS) / self.rows

    def camera(self, t):
        """-> (left, top, size) of what is seen, as parts of the wall. (0, 0, 1) is all of it, size .25 is one tile."""
        def ease(k):
            k = min(1., max(0., k))
            return k ** 3 * (k * (k * 6 - 15) + 10)
        full, small = (0., 0., 1.), 1 / COLS
        push = .012 * math.sin(math.pi * min(1, t / self.seconds))  # the wall is never quite still
        for i, d in enumerate(self.dives):
            here = (*self.corner(d["tile"]), small)
            after = self.dives[i + 1] if i + 1 < len(self.dives) else None
            a, b, c = d["at"], d["at"] + self.go, d["at"] + self.go + d["hold"]
            if t < a:
                break
            if t < b and (i == 0 or self.dives[i - 1]["at"] + self.go + self.dives[i - 1]["hold"] < a - 1e-6):
                k = ease((t - a) / self.go)
                s = small ** k
                return tuple(q * (1 - s) / (1 - small) for q in here[:2]) + (s,)
            if t < b:
                was = self.corner(self.dives[i - 1]["tile"])
                k = ease((t - a) / self.go)
                s = small + .30 * math.sin(math.pi * k) ** 1.2
                mid = [was[n] + (here[n] - was[n]) * k + small / 2 for n in (0, 1)]
                return tuple(min(1 - s, max(0, m - s / 2)) for m in mid) + (s,)
            if t < c:
                return here
            if after and after["at"] <= c + 1e-6:
                continue
            k = ease((t - c) / self.go)
            if k < 1:
                s = small ** (1 - k)
                return tuple(q * (1 - s) / (1 - small) for q in here[:2]) + (s,)
        return (push / 2, push / 2, 1 - push) if push else full


# ---- drawing
def frames_dir(work, shot, size, samples, fps):
    code = b"".join(f.read_bytes() for f in sorted((HERE.parent / "assets").rglob("*.js")) if "three" not in f.parts)
    key = hashlib.sha1(json.dumps([shot, size, samples, fps], sort_keys=True).encode() + code).hexdigest()[:10]
    return work / f"{shot['name']}-{size[0]}-{key}"


class Browser:
    def __init__(self, cpu=False):
        self.cpu = cpu

    async def __aenter__(self):
        from playwright.async_api import async_playwright

        from browser import chrome
        self.play = await async_playwright().start()
        self.b, card, self.slow = await chrome(self.play, self.cpu)
        print(f"drawing on {card}" + (" (slow: try --size 640x360 --samples 6)" if self.slow else ""), flush=True)
        return self

    async def __aexit__(self, *_):
        await self.b.close()
        await self.play.stop()

    async def open(self, shot, size, samples):
        pg = await self.b.new_page(viewport={"width": 400, "height": 300})
        pg.set_default_timeout(600000)
        pg.said = []
        pg.on("pageerror", lambda e: pg.said.append(str(e)))
        pg.on("console", lambda m: pg.said.append(m.text) if m.type == "error" else None)
        await pg.goto((HERE.parent / "assets" / "page.html").as_uri())
        try:
            await pg.wait_for_function("window.loaded === true", timeout=30000)
            await pg.evaluate("([s, w, h, n]) => start(s, w, h, n)", [shot, *size, samples])
        except Exception as e:
            sys.exit(f"{shot['name']} could not start: {(pg.said or [str(e)])[0][:1200]}")
        return pg

    async def frame(self, pg, t):
        got = base64.b64decode(await pg.evaluate("t => frame(t)", t))
        if pg.said:
            sys.exit(f"Something could not be drawn, so it is missing from the picture: {pg.said[0][:900]}")
        return got


async def draw(shots, a, work):
    """Every picture of every shot into its own folder. shots: [(shot, size, samples)]. True when all are there."""
    todo = [(s, z, n, frames_dir(work, s, z, n, a.fps)) for s, z, n in shots]
    todo = [q for q in todo if not (q[3] / "done").exists()]
    if not todo:
        return True
    t0 = time.time()
    async with Browser(a.cpu) as b:
        for i, (s, size, n, d) in enumerate(todo):
            d.mkdir(parents=True, exist_ok=True)
            count, t1 = round(s["seconds"] * a.fps), time.time()
            pg = await b.open(s, size, n)
            for k in range(count):
                f = d / f"{k:05d}.jpg"
                if not f.exists():
                    f.with_suffix(".part").write_bytes(await b.frame(pg, k / a.fps))
                    f.with_suffix(".part").rename(f)
                if a.minutes and time.time() - t0 > a.minutes * 60:
                    print(f"{s['name']}: {k + 1} of {count} pictures, {len(todo) - i - 1} more shots to go")
                    return False
            (d / "done").write_text("")
            await pg.close()
            print(f"{s['name']}: {count} pictures in {time.time() - t1:.0f} s", flush=True)
    return True


BT709 = "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"


def encoder(fps, out, crf=17, rate="24M"):
    return ["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-", "-vf", BT709, "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-maxrate", rate, "-bufsize", "40M", "-g", str(fps), "-bf", "2", "-movflags", "+faststart", str(out)]


def clip(d, out, fps):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", str(d / "%05d.jpg"), "-vf", BT709, "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-movflags", "+faststart", str(out)], check=True)


def travel(first, last, size):
    """How many pixels the fastest corner of the picture moves between two places of the camera."""
    W, H = size
    (l0, t0, s0), (l1, t1, s1) = first, last
    return max(math.hypot(((l0 + u * s0 - l1) / s1 - u) * W, ((t0 + v * s0 - t1) / s1 - v) * H) for u in (0, 1) for v in (0, 1))


def compose(wall, t, dirs, size, fps, shutter=0):
    """One picture of the wall. While the camera travels, many moments are laid over each other, as an open shutter
    does: one for every few pixels of the way, so the blur is smooth and never a row of copies."""
    import numpy as np
    from PIL import Image
    W, H = size
    way = travel(wall.camera(t - shutter / 2 / fps), wall.camera(t + shutter / 2 / fps), size) * 1920 / max(W, H) if shutter else 0
    n = 1 if way < 1.5 else min(48, max(4, math.ceil(way / 5)))
    cams = [wall.camera(t + ((j + .5) / n - .5) * shutter / fps) for j in range(n)]
    keep, total = {}, None
    for left, top, s in cams:
        page = Image.new("RGB", (W, H))
        tw, th = W / COLS / s, H / wall.rows / s
        for i, (folders, long) in enumerate(zip(dirs, wall.long)):
            cx, cy = wall.corner(i)
            x0, y0 = (cx - left) / s * W, (cy - top) / s * H
            x1, y1 = x0 + tw, y0 + th
            if x1 <= 0 or y1 <= 0 or x0 >= W or y0 >= H:
                continue
            a, b, c, d = max(0, round(x0)), max(0, round(y0)), min(W, round(x1)), min(H, round(y1))
            if c <= a or d <= b:
                continue
            k = min(round(long * fps) - 1, int(wall.moment(i, t) * fps + .5) % round(long * fps))
            folder = folders[-1] if tw > W * .42 else folders[0]
            pic = keep.get((i, folder))
            if pic is None:
                pic = Image.open(folder / f"{k:05d}.jpg")
                if tw < pic.width / 2 + 1:
                    pic.draft("RGB", (math.ceil(tw), math.ceil(th)))
                pic = keep[(i, folder)] = pic.convert("RGB")
            fx, fy = pic.width / tw, pic.height / th
            box = (max(0, (a - x0) * fx), max(0, (b - y0) * fy), min(pic.width, (c - x0) * fx), min(pic.height, (d - y0) * fy))
            page.paste(pic.resize((c - a, d - b), Image.LANCZOS if len(cams) == 1 else Image.BILINEAR, box=box), (a, b))
        if len(cams) == 1:
            return page
        arr = np.asarray(page, np.float32)
        total = arr if total is None else total + arr
    return Image.fromarray((total / len(cams) + .5).astype(np.uint8))


def write_wall(L, wall, a, dirs):
    n, tmp = round(wall.seconds * a.fps), Path(a.wall).with_suffix(".silent.mp4")
    enc = subprocess.Popen(encoder(a.fps, tmp), stdin=subprocess.PIPE)
    for k in range(n):
        buf = io.BytesIO()
        compose(wall, k / a.fps, dirs, (a.w, a.h), a.fps, shutter=.6).save(buf, "JPEG", quality=96, subsampling=0)
        enc.stdin.write(buf.getvalue())
    enc.stdin.close()
    if enc.wait():
        sys.exit("ffmpeg could not write the wall")
    wav = Path(a.wall).with_suffix(".wav")
    sound.wall(L, wall, wav)
    sound.join(tmp, wav, a.wall, wall.seconds)
    tmp.unlink()
    wav.unlink()
    print(f"{a.wall}  {wall.seconds:.1f} s, {sound.loudness(a.wall):.1f} LUFS")


async def stills(L, moments, a):
    from PIL import Image
    pics = []
    async with Browser(a.cpu) as b:
        for name, times in moments:
            pg = await b.open(L.get(name), (a.w, a.h), a.samples)
            pics += [Image.open(io.BytesIO(await b.frame(pg, t))) for t in times]
            await pg.close()
    if len(pics) == 1:
        pics[0].save(a.out, quality=94)
    else:
        c = min(len(pics), 4 if a.w >= a.h else 8)
        w = min(a.w, 1920 // c)
        h = round(w * a.h / a.w)
        sheet = Image.new("RGB", (w * c, h * -(-len(pics) // c)))
        for i, p in enumerate(pics):
            sheet.paste(p.resize((w, h), Image.LANCZOS), (i % c * w, i // c * h))
        sheet.save(a.out, quality=92)
    print(a.out)


def ready():
    have = {"ffmpeg": bool(shutil.which("ffmpeg"))}
    for k in ("playwright", "numpy", "PIL"):
        try:
            __import__(k)
            have[k] = True
        except ImportError:
            have[k] = False
    print(json.dumps({"ready": all(have.values()), **have}, indent=1))


def moments(text):
    out = []
    for q in re.findall(r"[^:,]+:[\d.,]+", text):
        name, times = q.split(":")
        out.append((name.strip(), [float(x) for x in times.split(",") if x]))
    if not out:
        raise Wrong('--stills wants "name:seconds", for example ice:2,map:.5,3')
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("list", nargs="?")
    for k in ("plan", "kinds", "ready", "cpu"):
        p.add_argument(f"--{k}", action="store_true")
    p.add_argument("--stills")
    p.add_argument("--sheet")
    p.add_argument("--wall")
    p.add_argument("--only", help="names of shots, with commas")
    p.add_argument("--out")
    p.add_argument("--size", default="1920x1080")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--samples", type=int, default=24, help="light samples in each picture: 8 is a sketch, 24 is clean")
    p.add_argument("--minutes", type=float, default=0, help="stop drawing after about this long; the same command goes on")
    p.add_argument("--work", help="folder for the single pictures (default: .doc-shots next to the result)")
    a = p.parse_args()
    if a.ready:
        return ready()
    if a.kinds:
        for k, (what, need, can) in KINDS.items():
            print(f"{k:10} {what}\n{'':10} needs: {', '.join(need) or 'nothing'}" + (f"; can have: {', '.join(can)}" if can else ""))
        return None
    if not a.list:
        p.error("which list?")
    a.w, a.h = map(int, a.size.split("x"))
    try:
        L = List(a.list)
        wall = Wall(L.raw.get("wall"), L.shots) if a.wall or a.plan and "wall" in L.raw else None
        chosen = [L.get(n.strip()) for n in a.only.split(",")] if a.only else L.shots
        at = moments(a.stills) if a.stills else []
        for n, _ in at:
            L.get(n)
    except Wrong as e:
        sys.exit(f"WRONG: {e}")
    if a.plan:
        for s in L.shots:
            print(f"{s['name']:12} {s['kind']:10} {s['seconds']:4.1f} s  {KINDS[s['kind']][0]}")
        if wall:
            print(f"wall: {wall.seconds:.1f} s, dives: " + (", ".join(f"{d['shot']} at {d['at']:.1f} s" for d in wall.dives) or "none"))
        print("\n".join(f"look at: {w}" for w in L.warnings) or "Ready.")
        return None
    if a.sheet or at:
        a.out = a.sheet or a.out or "stills.jpg"
        if a.sheet and a.size == "1920x1080":
            a.w, a.h = 960, 540
        return asyncio.run(stills(L, at or [(s["name"], [s["seconds"] * .78]) for s in chosen], a))
    if a.wall:
        work = Path(a.work or Path(a.wall).resolve().parent / ".doc-shots")
        on = {q["shot"] for q in wall.order}
        big = {d["shot"] for d in wall.dives}
        small = (a.w // 2, a.h // 2)
        jobs = [(s, small, max(8, a.samples * 2 // 3)) for s in L.shots if s["name"] in on - big] + [(s, (a.w, a.h), a.samples) for s in L.shots if s["name"] in big]
        if not asyncio.run(draw(jobs, a, work)):
            return print("not finished: run the same command again to go on")
        where = {s["name"]: [frames_dir(work, s, z, n, a.fps)] for s, z, n in jobs}
        return write_wall(L, wall, a, [where[q["shot"]] for q in wall.order])
    out = Path(a.out or "clips")
    out.mkdir(parents=True, exist_ok=True)
    work = Path(a.work or out / ".doc-shots")
    jobs = [(s, (a.w, a.h), a.samples) for s in chosen]
    if not asyncio.run(draw(jobs, a, work)):
        return print("not finished: run the same command again to go on")
    for s, z, n in jobs:
        clip(frames_dir(work, s, z, n, a.fps), out / f"{s['name']}.mp4", a.fps)
        print(out / f"{s['name']}.mp4")
    return None


if __name__ == "__main__":
    main()
