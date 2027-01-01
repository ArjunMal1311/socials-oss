#!/usr/bin/env python3
"""Turn film.json into an engraved film: old footage, 3D things and a landscape cut in thin lines, in your product's colours, around your real screens.

    python3 scripts/film.py film.json --plan                       # scenes, times, numbers without a source, and what breaks DESIGN.md
    python3 scripts/film.py film.json --sheet sheet.jpg            # four moments of every scene on one image: look before rendering
    python3 scripts/film.py film.json --still 7.4 9 --out f.png    # these moments at full size
    python3 scripts/film.py film.json --out film.mp4               # 1920x1080, 60 fps, with sound
    python3 scripts/film.py film.json --out tall.mp4 --size tall   # tall 1080x1920, square 1080x1080
    python3 scripts/film.py --check                                # what this computer has

Options: --from 5 --to 9 renders a part, --fps 30 is a quick draft, --silent leaves the sound out.
Needs Python 3.9+, Playwright with Chrome, ffmpeg, numpy and scipy. SKILL.md explains film.json, DESIGN.md the rules.
"""
import argparse
import asyncio
import base64
import colorsys
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True                                   # keep the skill's folder clean
import sound                                                     # noqa: E402
from browser import chrome                                       # noqa: E402
from shoot import find                                           # noqa: E402

BEAT = .5                                                        # 120 beats a minute; every scene starts on a beat
SIZES = {"wide": [1920, 1080], "tall": [1080, 1920], "square": [1080, 1080]}
ICONS = tuple("check x mail chat heart play star bell calendar chart doc folder search lock bolt globe person camera music cart code pen clock back question phone plus film".split())
THINGS = tuple("camera tv clapper bulb globe gears temple key megaphone clock vault letters".split())
NEEDS = {"flip": ["say", "pics"], "world": ["show"], "ring": ["around"], "burst": ["pics"], "fan": ["say", "cards"], "ask": ["say"], "tunnel": [], "type": ["say"], "count": ["value", "say", "cards"],
         "open": ["show", "press"], "name": ["strip"], "end": []}
GROUND = {"flip": "light", "world": "second", "ring": "dark", "burst": "pictures", "fan": "dark", "ask": "dark", "tunnel": "color", "type": "color", "count": "second", "open": "light", "name": "dark", "end": "light"}
HEADS = {"count": ["value", "say"], "end": ["url", "say"], "tunnel": [], "burst": [], "open": []}
AMOUNT = {"flip": ("pics", 3, 8), "world": ("show", 3, 15), "ring": ("around", 5, 9), "burst": ("pics", 4, 12), "fan": ("cards", 3, 9), "count": ("cards", 2, 4), "name": ("strip", 3, 12)}
SMALLEST = {"wide": 70, "tall": 58, "square": 52}                # a headline smaller than this cannot be read on a phone


class Wrong(Exception):
    pass


def size_of(f):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(f)], capture_output=True, text=True, check=True).stdout
    return [int(x) for x in out.strip().strip("x").split("x")[:2]]


def luminance(h):
    h = h.lstrip("#")
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    v = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
    return .2126 * r + .7152 * g + .0722 * b


def opposite(h):
    """A second colour across the wheel, deep enough to stand behind white words and black lines."""
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    hue, _, sat = colorsys.rgb_to_hls(r, g, b)
    r, g, b = colorsys.hls_to_rgb((hue + .47) % 1, .27, max(.45, min(.8, sat)))
    return "#" + "".join(f"{round(v * 255):02x}" for v in (r, g, b))


def contrast(a, b):
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + .05) / (y + .05)


class Film:
    def __init__(self, path, shape="wide"):
        self.file = Path(path).resolve()
        self.dir, self.shape, self.size = self.file.parent, shape, SIZES[shape]
        try:
            raw = json.loads(self.file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise Wrong(f"{path} is not valid JSON: {e}") from None
        self.problems, self.warnings, self.pages, self.clips = [], [], {}, {}
        self.product, self.facts, self.music = {"ink": "#17130f", "paper": "#f6efe2", **raw["product"]}, raw.get("facts", []), raw.get("music")
        for k in ("name", "color"):
            if not self.product.get(k):
                raise Wrong(f'product has no "{k}"')
        for k in ("color", "second", "ink", "paper"):
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", self.product.get(k, "#000000")):
                raise Wrong(f'product "{k}" must look like #d9532c, not {self.product[k]}')
        self.product.setdefault("second", opposite(self.product["color"]))
        if self.product.get("font"):
            self.product["font"] = self.path(self.product["font"]).as_uri()
        if self.product.get("mark"):
            self.product["mark"] = self.picture({"pic": self.product["mark"]})
        self.scenes = [{**{k: v for k, v in s.items() if k not in SIZES}, **s.get(shape, {})} for s in raw["scenes"]]
        self.build()

    def path(self, name):
        if not (self.dir / name).exists():
            raise Wrong(f"there is no file {name} next to {self.file.name}")
        return (self.dir / name).resolve()

    def page(self, name):
        if name not in self.pages:
            pic = next((p for p in (self.dir / f"{name}.png", self.dir / f"{name}.jpg") if p.exists()), None)
            if not pic:
                raise Wrong(f"there is no {name}.png: make it with scripts/shoot.py")
            d = json.loads(self.path(f"{name}.json").read_text(encoding="utf-8"))
            self.pages[name] = {**d, "url": pic.as_uri(), "scale": size_of(pic)[0] / d["size"][0]}
        return self.pages[name]

    def box(self, shot, what, pad=0):
        """[x, y, width, height] in pixels of the picture, from a text on the page, several texts, or numbers."""
        d = self.page(shot)
        if what == "page":
            what = [0, 0, *d["size"]]
        if isinstance(what, dict):
            return self.box(shot, what["around"], what.get("pad", 0))
        if isinstance(what, list) and all(isinstance(x, (int, float)) for x in what):
            b = what
        else:
            got = []
            for w in [what] if isinstance(what, str) else what:
                i = find(d["items"], w)
                if not i:
                    raise Wrong(f'"{w}" is not on the page {shot}. Look with: python3 scripts/shoot.py {shot} --find "..."')
                got.append(i["box"])
            x, y = min(b[0] for b in got), min(b[1] for b in got)
            b = [x, y, max(b[0] + b[2] for b in got) - x, max(b[1] + b[3] for b in got) - y]
        return [round(v * d["scale"], 1) for v in (b[0] - pad, b[1] - pad, b[2] + 2 * pad, b[3] + 2 * pad)]

    def picture(self, m):
        """A real screen, a clip or a picture file, ready for the page."""
        more = {k: m[k] for k in ("at", "zoom") if k in m}
        if m.get("shot"):
            d = self.page(m["shot"])
            return {**more, "url": d["url"], "crop": self.box(m["shot"], m.get("look", "page"), m.get("pad", 0)), "full": [round(v * d["scale"]) for v in d["size"]]}
        if m.get("clip"):
            key = f'{m["clip"]}@{m.get("from", 0)}'
            self.clips[key] = {"file": str(self.path(m["clip"])), "from": m.get("from", 0)}
            return {**more, "clip": key}
        if m.get("pic"):
            f = self.path(m["pic"])
            return {**more, "url": f.as_uri(), "size": [100, 100] if f.suffix == ".svg" else size_of(f)}
        raise Wrong('a picture needs "shot", "clip" or "pic"')

    def thing(self, x):
        """One of the 3D things that are engraved on the spot, or None for a picture."""
        if x.get("thing") and x["thing"] not in THINGS:
            raise Wrong(f'there is no thing "{x["thing"]}". There are: {", ".join(THINGS)}')
        return {"thing": x["thing"]} if x.get("thing") else None

    def small(self, x):
        """Something for the ring: the name of an icon, a file, or a clip."""
        if isinstance(x, dict):
            return self.picture(x)
        if "." in x:
            return {"pic": self.picture({"pic": x})}
        if x not in ICONS:
            raise Wrong(f'there is no icon "{x}". Use a file (icons/mail.svg) or one of: {", ".join(ICONS)}')
        return x

    def card(self, x):
        x = dict(x)
        if any(x.get(k) for k in ("shot", "clip", "pic")):
            x["media"] = self.picture(x)
            for k in ("shot", "clip", "pic", "look", "from", "at", "zoom"):
                x.pop(k, None)
        elif not x.get("title"):
            raise Wrong('a card needs "title", "shot", "clip" or "pic"')
        if x.get("icon"):
            x["icon"] = self.small(x["icon"])
        return x

    def build(self):
        t, scenes = 0., self.scenes
        for i, s in enumerate(scenes):
            kind = s.get("do")
            if kind not in NEEDS:
                raise Wrong(f'scene {i + 1}: "do" must be one of {", ".join(NEEDS)}')
            missing = [k for k in NEEDS[kind] if not s.get(k)]
            if missing:
                self.problems.append(f'scene {i + 1} ({kind}) needs "{missing[0]}"')
                s["d"] = 2
            try:
                if not missing:
                    self.scene(s, kind)
                    s["d"] = s.get("beats", self.beats(s, kind)) * BEAT
            except (Wrong, KeyError, TypeError) as e:
                self.problems.append(f'scene {i + 1} ({kind}): {e if isinstance(e, Wrong) else f"check {e}"}')
                s["d"] = 2
            s.update(t0=t, t1=t + s["d"])
            t = s["t1"]
        if scenes[0]["do"] != "flip" or scenes[-1]["do"] != "end":
            self.problems.append('the first scene must be "flip" and the last one "end"')
        extra = -round(t / BEAT) % 4 * BEAT                       # whole bars, so the music ends where the film does
        scenes[-1]["d"] += extra
        scenes[-1]["t1"] = self.seconds = t + extra
        self.rules()

    def beats(self, s, kind):
        if kind == "flip":
            return math.ceil(len(s["pics"]) * .3 / BEAT) + 4
        if kind == "burst":
            return max(3, math.ceil((len(s["pics"]) * .27 + .3) / BEAT))
        if kind in ("ask", "type"):                              # typing, then a moment to read and press
            return max(5, math.ceil((len(s["say"]) * .053 + 1.9) / BEAT))
        if kind == "name":
            return 4 + math.ceil(len((s.get("say") or "").split()) / 2)
        return {"world": 5, "ring": 4, "fan": 5, "tunnel": 3, "count": 5, "open": 5, "end": 8}[kind]

    def scene(self, s, kind):
        if kind in AMOUNT:
            k, least, most = AMOUNT[kind]
            if not least <= len(s[k]) <= most:
                raise Wrong(f'"{k}" needs {least} to {most} things, not {len(s[k])}')
        if kind in ("flip", "burst"):
            s["pics"] = [self.thing(x) or self.picture(x) for x in s["pics"]]
            if kind == "flip" and len(s["say"].split()) < 3:
                raise Wrong('"say" needs at least three words: they arrive one by one over the pictures')
        if kind == "world":
            s["show"] = [self.card(x) for x in s["show"]]
        if kind in ("fan", "count", "name"):
            k = AMOUNT[kind][0]
            s[k] = [kind == "name" and self.thing(x) or self.card(x) for x in s[k]]
            if kind == "name" and not all(x.get("media") or x.get("thing") for x in s[k]):
                raise Wrong('"strip" takes screens, clips, pictures and things only')
        if kind == "ring":
            s["around"] = [self.small(x) for x in s["around"]]
        if kind == "ask" and (len(s.get("rows", [])) > 4 or not all(isinstance(r, list) and len(r) == 2 for r in s.get("rows", []))):
            raise Wrong('"rows" is up to four pairs: [["Country", "India"], ...]')
        if kind == "count":
            s["value"] = str(s["value"])
        if kind == "open":
            show = s["show"]
            if not show.get("shot"):
                raise Wrong('"show" must be a real screen: {"shot": "screens/home", "look": ...}')
            s["press"] = self.box(show["shot"], s["press"])
            s["show"] = self.picture(show)

    # ---- DESIGN.md, the part a computer can check
    def words(self, s):
        """Every text of a scene that somebody will read, as (where, text)."""
        for k in ("say", "value", "url"):
            if isinstance(s.get(k), str):
                yield k, s[k]
        for k in ("chips", "tags"):
            yield from ((k, x) for x in s.get(k, []))
        yield from (("rows", v) for r in s.get("rows", []) for v in r)
        for k in ("cards", "show") if s["do"] != "open" else ():
            for x in s.get(k, []):
                yield from ((k, x[q]) for q in ("title", "sub", "text", "value", "note", "badge") if isinstance(x.get(q), str))

    def rules(self):
        S, warn = self.scenes, self.warnings.append
        for i, s in enumerate(S):
            kind = s["do"]
            for k in [] if kind in ("type", "end") else HEADS.get(kind, ["say"]):
                for x in s[k] if isinstance(s.get(k), list) else [s.get(k)]:
                    if not isinstance(x, str):
                        continue
                    if len(x.split()) > 7 and kind != "end":
                        warn(f'scene {i + 1}: "{x}" has {len(x.split())} words; 7 is the most anyone reads here, 2 to 5 is best')
                    if x.count("\n") > 1:
                        warn(f"scene {i + 1}: more than two lines")
            for k, x in self.words(s):
                for n in re.findall(r"\d[\d.,:]*", re.sub(r"\b[23]D\b", "", x or "")):
                    if not any(n.strip(".,:") in f.get("claim", "") and f.get("source") for f in self.facts):
                        self.problems.append(f'scene {i + 1}: "{x}" has the number {n} without a source. Add it to "facts" as {{"claim": "...{n}...", "source": "..."}} or take it out')
            if i and kind == S[i - 1]["do"]:
                warn(f"scenes {i} and {i + 1} are both {kind}: change one, or the film feels stuck")
        for k in {s["do"] for s in S}:
            if sum(s["do"] == k for s in S) > (2 if k in ("burst", "fan", "ask") else 1):
                warn(f'"{k}" comes too often: every kind of scene is strongest the first time')
        g = [GROUND[s["do"]] for s in S if s["do"] in GROUND]
        for i in range(len(g) - 2):
            if len(set(g[i:i + 3])) == 1:
                warn(f"scenes {i + 1} to {i + 3} all stand on the same ground: put another kind in between")
                break
        for i, s in enumerate(S):
            bare = [x["title"] for x in s.get("cards", []) if not any(x.get(k) for k in ("media", "text", "value"))]
            if len(bare) > 1 and s["do"] == "fan":
                warn(f'scene {i + 1}: the cards "{bare[0]}" and "{bare[1]}" have only a title: add a picture, a "text" or a "value", or they look empty')
            if s["do"] == "tunnel" and i + 1 < len(S) and S[i + 1]["do"] not in ("type", "count", "open"):
                warn(f"scene {i + 1}: a tunnel ends with a press, so something has to answer it: type, count or open")
        if not any(s["do"] in ("world", "burst") for s in S):
            warn("without a world or a burst this is hardly an engraved film")
        if not 20 <= self.seconds <= 45:
            warn(f"{self.seconds:.0f} seconds; 25 to 40 fit this format")
        p = self.product
        if contrast(p["ink"], p["paper"]) < 7:
            warn("the ink is too light to read on the paper: take a nearly black version of it")
        for k in ("color", "second"):
            if contrast(p["ink"], p[k]) < 2.6:
                warn(f'"{k}" is so dark that the engraved lines disappear on it: make it a little lighter')
        if contrast(p["color"], p["second"]) < 1.12 and p["color"][1:3] == p["second"][1:3]:
            warn("the two colours are hard to tell apart: take one from the other side of the colour wheel")
        real = [x for s in S if s["do"] not in ("flip", "burst") for k in ("show", "cards", "strip") for x in (s.get(k) if isinstance(s.get(k), list) else [s.get(k)]) if x and (x.get("media") or x.get("url"))]
        if not real:
            warn("nothing real is shown: one screen of the product or one thing it made is worth more than any drawing")
        for c in self.facts:
            if not c.get("source"):
                self.problems.append(f'the fact "{c.get("claim")}" has no source')

    def for_page(self, frames, fps, shutter):
        return {"size": self.size, "product": self.product, "scenes": json.loads(json.dumps(self.scenes)), "seconds": self.seconds, "fps": fps, "shutter": shutter, "clips": frames}


def judge(film, looks):
    """What the page says can be read at every moment, checked against DESIGN.md."""
    W, H = film.size
    out, seen, over = [], {}, {}
    for t, r in looks:
        k = next((i for i, s in enumerate(film.scenes) if t < s["t1"]), len(film.scenes) - 1)
        for w in r["words"]:
            if w["role"] == "deco":
                continue
            m = seen.setdefault((k, w["role"], w["text"]), {"n": 0, "out": 0, **w, "size": 0})
            m["n"] += 1
            m["out"] += not (w["x"] >= 14 and w["x"] + w["w"] <= W - 14 and w["y"] >= 10 and w["y"] + w["h"] <= H - 10)
            m["size"] = max(m["size"], w["size"])
        read = [w for w in r["words"] if w["role"] != "deco"] if film.scenes[k]["do"] not in ("world", "fan", "count") else []
        for i, a in enumerate(read):
            for b in read[i + 1:]:
                if min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]) > 12 and min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]) > .3 * min(a["h"], b["h"]):
                    over[k, a["text"], b["text"]] = over.get((k, a["text"], b["text"]), 0) + 1
    step = looks[1][0] - looks[0][0] if len(looks) > 1 else .1
    for (k, role, text), m in seen.items():
        kind, name = film.scenes[k]["do"], f'scene {k + 1}: "{text}"'
        if role == "head":
            if m["size"] < SMALLEST[film.shape] and kind != "end":
                out.append(f"{name} is only {m['size']:.0f} px high: use fewer words")
            need = .25 + .1 * len(text.split())                  # after the last letter has arrived; people read along while it comes in
            if m["n"] * step < need:
                out.append(f"{name} can be read for only {m['n'] * step:.1f} s, it needs {need:.1f}: more beats or fewer words")
            if m["out"] > 2:
                out.append(f"{name} runs out of the frame")
        elif kind in ("world", "fan", "count", "name"):
            continue                                             # cards that slide past are seen, not read
        elif m["size"] < 22:
            out.append(f"{name} is tiny ({m['size']:.0f} px): shorten it")
        c = contrast(m["color"], m["bg"])
        if c < (3 if m["size"] > 60 else 4):
            out.append(f"{name} is hard to read on its ground (contrast {c:.1f})")
    out += [f'scene {k + 1}: "{a}" and "{b}" lie on top of each other' for (k, a, b), n in over.items() if n * step > .4]
    return out


def cut_clips(film, tmp):
    """Every clip as pictures, 30 a second, at most 8 seconds of it. Three at a time."""
    out, jobs = {}, []
    for k, (name, c) in enumerate(film.clips.items()):
        d = Path(tmp, f"c{k}")
        d.mkdir()
        w, h = size_of(c["file"])
        z = min(1, 900 / max(w, h))
        jobs.append((name, d, ["ffmpeg", "-v", "error", "-ss", str(c["from"]), "-i", c["file"], "-an", "-t", "8", "-vf", f"fps=30,scale={round(w * z / 2) * 2}:{round(h * z / 2) * 2}", "-q:v", "3", "-threads", "2", f"{d}/%04d.jpg"]))
    for k in range(0, len(jobs), 3):
        for x in [subprocess.Popen(j[2]) for j in jobs[k:k + 3]]:
            if x.wait():
                sys.exit("ffmpeg could not read one of the clips")
    for name, d, _ in jobs:
        files = sorted(d.glob("*.jpg"))
        if not files:
            sys.exit(f'{name} has no pictures after "from"')
        w, h = size_of(files[0])
        out[name] = {"frames": d.as_uri(), "count": len(files), "w": w, "h": h}
    return out


async def pages(p, data, n, cpu):
    b, card, slow = await chrome(p, cpu)
    sounds = []

    async def one():
        pg = await b.new_page(viewport={"width": 640, "height": 640})
        pg.set_default_timeout(600000)
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.goto((HERE.parent / "assets" / "page.html").as_uri())
        try:
            await pg.wait_for_function("window.loaded === true", timeout=20000)
            sounds[:] = await pg.evaluate("f => start(f)", data)
        except Exception as e:
            sys.exit(f"The film could not start: {errors[0] if errors else str(e)[:600]}")
        return pg
    print(f"drawing on {card}" + (" (slow: use --fps 30)" if slow else ""), flush=True)
    return b, [await one() for _ in range(n)], sounds


async def ask(film, jobs, cpu, shutter=1):
    """Runs (javascript, argument) pairs on the page, three at a time."""
    from playwright.async_api import async_playwright
    with tempfile.TemporaryDirectory(prefix="film-") as tmp:
        data = film.for_page(await asyncio.to_thread(cut_clips, film, tmp), 60, shutter)
        async with async_playwright() as p:
            b, pgs, _ = await pages(p, data, min(3, len(jobs)), cpu)
            out = [None] * len(jobs)

            async def work(k):
                for i in range(k, len(jobs), len(pgs)):
                    out[i] = await pgs[k].evaluate(*jobs[i])
            await asyncio.gather(*[work(k) for k in range(len(pgs))])
            await b.close()
    return out


async def render(film, a, silent):
    from playwright.async_api import async_playwright
    first, last = a.start or 0, min(film.seconds, a.end or film.seconds)
    n, t0 = round((last - first) * a.fps), time.time()
    with tempfile.TemporaryDirectory(prefix="film-") as tmp:
        data = film.for_page(await asyncio.to_thread(cut_clips, film, tmp), a.fps, 8 if a.fps > 30 else 10)
        async with async_playwright() as p:
            b, pgs, sounds = await pages(p, data, a.tabs, a.cpu)
            enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-", "-vf",
                                    "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709", "-c:v", "libx264", "-preset", "medium",
                                    "-crf", "16", "-maxrate", "20M", "-bufsize", "32M", "-g", str(a.fps * 2), "-movflags", "+faststart", str(silent)], stdin=subprocess.PIPE)
            done, written = {}, 0

            async def work(k):
                for i in range(k, n, len(pgs)):
                    while i > written + 40:
                        await asyncio.sleep(.02)
                    done[i] = base64.b64decode(await pgs[k].evaluate("t => frame(t)", first + i / a.fps))

            async def write():
                nonlocal written
                while written < n:
                    if written not in done:
                        await asyncio.sleep(.004)
                        continue
                    await asyncio.to_thread(enc.stdin.write, done.pop(written))
                    written += 1
                    if written % max(1, n // 5) == 0 and written < n:
                        print(f"{written} of {n} frames, about {(time.time() - t0) / written * (n - written):.0f} s left", flush=True)
            await asyncio.gather(write(), *[work(k) for k in range(len(pgs))])
            enc.stdin.close()
            await b.close()
            if enc.wait():
                sys.exit("ffmpeg could not write the film")
    print(f"picture: {n} frames in {time.time() - t0:.0f} s")
    return sounds


def flashes(out, fps):
    """(share of the frame, second) where light and dark swap more than three times a second. WCAG 2.3.1 allows that on less than a quarter: it can cause seizures."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-an", "-vf", "scale=32:18:flags=area,format=rgb24", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.uint8).reshape(-1, 18 * 32, 3) / 255
    light = np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4) @ (.2126, .7152, .0722)
    turns, last, up = np.zeros(light.shape), light[0].copy(), np.ones(light.shape[1], bool)
    for i, x in enumerate(light):                                 # a turn: at least a tenth lighter or darker than the last peak or low
        turn = np.where(up, last - x, x - last) >= .1
        turns[i] = turn & (np.minimum(x, last) < .8)
        last = np.where(turn, x, np.where(up, np.maximum(last, x), np.minimum(last, x)))
        up ^= turn
    total = np.vstack([np.zeros(light.shape[1]), np.cumsum(turns, 0)])
    n = min(round(fps), len(light))
    share = (total[n:] - total[:-n] > 7).mean(1)                  # two turns are one flash; the first one only begins it
    return float(share.max()), float(share.argmax() / fps)


def inspect(out, want, fps, whole, silent):
    """Look at the finished file: all frames there, nothing frozen, sound at the right level."""
    r = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=codec_type,nb_read_packets", "-of", "json", str(out)], capture_output=True, text=True, check=True).stdout)["streams"]
    frames, bad = int(next(s for s in r if s["codec_type"] == "video")["nb_read_packets"]), []
    if frames != round(want * fps):
        bad.append(f"{frames} frames, expected {round(want * fps)}")
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-an", "-vf", "scale=480:-2,freezedetect=n=0.0004:d=1.3", "-f", "null", "-"], capture_output=True, text=True).stderr
    for at, d in zip(re.findall(r"freeze_start: ([\d.]+)", log), re.findall(r"freeze_duration: ([\d.]+)", log)):
        if whole and float(at) + float(d) < want - 2:
            bad.append(f"nothing moves for {float(d):.1f} s from {float(at):.1f} s on")
    if not silent:
        log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af", "ebur128=peak=true", "-vn", "-f", "null", "-"], capture_output=True, text=True).stderr
        i, peak = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)[-1])
        print(f"sound: {i:.1f} LUFS, peak {peak:.1f} dB")
        if whole and (not -16 < i < -12.5 or peak > -.5):
            bad.append(f"loudness is off: {i} LUFS, peak {peak} dB")
    share, at = flashes(out, fps)
    if share >= .25:
        bad.append(f"{share:.0%} of the frame flashes more than three times a second at {at:.1f} s, which can cause seizures: fewer pictures, or more beats for that scene")
    for b in bad:
        print("WRONG:", b)
    return not bad


def check():
    r = {"ffmpeg": bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), "playwright": False, "browser": False, "numpy and scipy": False}
    try:
        import numpy  # noqa: F401
        import scipy  # noqa: F401
        r["numpy and scipy"] = True
    except ImportError:
        pass
    try:
        from playwright.async_api import async_playwright
        r["playwright"] = True

        async def go():
            async with async_playwright() as p:
                b, card, slow = await chrome(p)
                await b.close()
                return card, not slow
        r["draws on"], r["fast"] = asyncio.run(go())
        r["browser"] = True
    except (ImportError, SystemExit):
        pass
    r["ready"] = all(r[k] for k in ("ffmpeg", "playwright", "browser", "numpy and scipy"))
    print(json.dumps(r, indent=1))
    return 0 if r["ready"] else 1


def sheet(film, out, cpu):
    ts = [s["t0"] + s["d"] * q for s in film.scenes for q in (.1, .36, .62, .88)]
    w = {"square": 270, "wide": 420, "tall": 200}[film.shape]
    looks = [round(i * .1, 2) for i in range(int(film.seconds * 10))]
    got = asyncio.run(ask(film, [("t => frame(t)", t) for t in ts] + [("t => read(t)", t) for t in looks], cpu))
    with tempfile.TemporaryDirectory() as tmp:
        for i, x in enumerate(got[:len(ts)]):
            name = f"{i // 4 + 1} {film.scenes[i // 4]['do']}  " if i % 4 == 0 else ""
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "-", "-vf", f"scale={w}:-2,drawtext=text='{name}{ts[i]:.1f}':x=6:y=5:fontsize=16:fontcolor=lime:box=1:boxcolor=black@.6", "-q:v", "2", f"{tmp}/{i:03d}.jpg"], input=base64.b64decode(x), check=True)
        cols = 8 if film.shape != "wide" else 4
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/%03d.jpg", "-vf", f"tile={cols}x{-(-len(ts) // cols)}:padding=5:color=0x444444", "-frames:v", "1", "-q:v", "2", out], check=True)
    for x in judge(film, list(zip(looks, got[len(ts):]))):
        print("look at:", x)
    print("look at:", out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("film", nargs="?")
    p.add_argument("--out")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--sheet")
    p.add_argument("--still", type=float, nargs="+")
    p.add_argument("--size", choices=SIZES, default="wide")
    p.add_argument("--fps", type=int, default=60)
    p.add_argument("--from", dest="start", type=float)
    p.add_argument("--to", dest="end", type=float)
    p.add_argument("--tabs", type=int, default=3)
    p.add_argument("--silent", action="store_true")
    p.add_argument("--cpu", action="store_true", help="draw without a graphics card")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    if a.check:
        sys.exit(check())
    if not a.film:
        p.error("give a film.json")
    try:
        film = Film(a.film, a.size)
    except (Wrong, OSError, KeyError) as e:
        sys.exit(f"WRONG: {f'film.json needs {e}' if isinstance(e, KeyError) else e}")
    if a.plan or film.problems:
        for i, s in enumerate(film.scenes):
            says = " / ".join(x.replace("\n", " ") for k in HEADS.get(s["do"], ["say"]) for x in (s[k] if isinstance(s.get(k), list) else [s.get(k)]) if isinstance(x, str))
            print(f"{i + 1:3}  {s['t0']:5.1f} - {s['t1']:5.1f}  {s['do']:6} {says}")
        print(f"     {film.seconds:.0f} seconds, {len(film.clips)} clips, {len(film.facts)} facts")
        for f in film.facts:
            print(f"     fact: {f.get('claim')}  <-  {f.get('source')}")
    for w in film.warnings:
        print("look at:", w)
    if film.problems:
        sys.exit("\n".join(["", *("WRONG: " + x for x in film.problems)]))
    if a.sheet:
        sheet(film, a.sheet, a.cpu)
    if a.still:
        f = Path(a.out or "still.png")
        for t, x in zip(a.still, asyncio.run(ask(film, [("t => frame(t)", t) for t in a.still], a.cpu, 8))):
            g = f if len(a.still) == 1 else f.with_name(f"{f.stem}-{t:g}{f.suffix}")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "-", str(g)], input=base64.b64decode(x), check=True)
            print("look at:", g)
        return
    if a.out:
        first, want = a.start or 0, min(film.seconds, a.end or film.seconds) - (a.start or 0)
        with tempfile.TemporaryDirectory(prefix="film-") as tmp:
            pic, wav = Path(tmp, "p.mp4"), Path(tmp, "s.wav")
            sounds = asyncio.run(render(film, a, pic))
            if a.silent:
                shutil.copy(pic, a.out)
            else:
                sound.mix(film, sounds, wav)
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(pic), "-ss", str(first), "-t", str(want), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", str(a.out)], check=True)
        ok = inspect(a.out, want, a.fps, want == film.seconds, a.silent)
        print(f"{'film' if ok else 'NOT GOOD YET'}: {a.out}  ({want:.1f} s, {'x'.join(map(str, film.size))}, {a.fps} fps{', silent' if a.silent else ''})")
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
