#!/usr/bin/env python3
"""Turn film.json into a launch film: voice, music, effects and picture.

    python3 scripts/film.py film.json --plan                       # the scenes with their times, and everything that is wrong
    python3 scripts/film.py film.json --sheet sheet.jpg            # one picture of every scene: look at this before rendering
    python3 scripts/film.py film.json --still 12.5 --out f.png     # one frame at full size
    python3 scripts/film.py film.json --out film.mp4               # 1920x1080 with sound
    python3 scripts/film.py film.json --out film-tall.mp4 --tall   # 1080x1920
    python3 scripts/film.py --check                                # what this computer has

Options: --from 20 --to 30 renders a part, --fps 30 is a quick draft (default 60), --silent leaves the sound out.
Needs Python 3.9+, Playwright with Chrome, ffmpeg, numpy and scipy. SKILL.md explains film.json.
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

KINDS = {"line", "montage", "pinboard", "footage", "screen", "turn", "app", "halo", "gallery", "end"}
BEAT = .25                                                       # scenes last whole quarters of a second, so cuts fall on the music
MOVIE = {".mp4", ".mov", ".webm", ".mkv"}


class Wrong(Exception):
    pass


def colors(c):
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, _, s = colorsys.rgb_to_hls(r, g, b)
    s = max(s, .35)
    mix = lambda dh, li, sa: "#" + "".join(f"{round(v * 255):02x}" for v in colorsys.hls_to_rgb((h + dh) % 1, li, min(1, sa)))  # noqa: E731
    return {"tint": mix(-.045, .79, s * 1.1), "tint2": mix(.075, .83, s * 1.2), "back": mix(.01, .74, s), "back2": mix(.05, .9, s), "shadow": "rgba(60,30,20,.28)"}


def spoken(s):
    """The lines of a scene in the order the voice says them; recordings are numbered in this order."""
    return [t for t in ([c.get("say", c.get("text")) for c in s.get("cards", [])] if s["kind"] == "halo" else [s.get("say"), s.get("then")]) if t]


def moments(s):
    """When to look at a scene: every picture in it once, or two to three times if there is only one."""
    n, d = len(s.get("shots", [])), s["d"]
    if s["kind"] == "line" and n:
        return [s["t0"] + s["each"] * (k + .5) for k in (0, n // 2)] + [s["t0"] + d * .8]
    if s["kind"] == "montage":
        return [s["t0"] + s["each"] * (k + .6) for k in range(n)]
    if s["kind"] == "footage" and n > 1:
        ends = [*s["cuts"][1:], d]
        return [s["t0"] + a + (b - a) * .6 for a, b in zip(s["cuts"], ends)]
    return [s["t0"] + d * q for q in ((.3, .8) if d < 5 else (.15, .5, .85))]


def spread(text, start, seconds):
    """When each word starts, from how long the words are. The voice gives no times, and this is close enough for one line."""
    words, at, w = text.split(), [], []
    for x in words:
        w.append(len(re.sub(r"\W", "", x)) + 1.6 + (5 if x[-1] in ".!?" else 2.5 if x[-1] in ",:;" else 0))
    w[-1:] = [w[-1] - (5 if words[-1][-1] in ".!?" else 0)] if words else []
    t = start
    for x in w:
        at.append(round(t, 3))
        t += seconds * x / sum(w)
    return at


def chunks(text, at, end):
    """Subtitles: at most 7 words, broken where a reader would breathe."""
    out, words, i = [], text.split(), 0
    while i < len(words):
        j = i + 1
        while j < len(words) and j - i < 7 and words[j - 1][-1] not in ".!?,;:":
            j += 1
        stop = next((k for k in range(j, len(words) + 1) if words[k - 1][-1] in ".!?,;:"), len(words))
        if stop - j <= 2:                                         # do not leave one or two words for the next line
            j = stop
        out.append({"text": " ".join(words[i:j]), "from": at[i], "to": at[j] if j < len(words) else end})
        i = j
    return out


class Film:
    def __init__(self, path, size, speak=True):
        self.file = Path(path).resolve()
        self.dir = self.file.parent
        try:
            self.raw = json.loads(self.file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise Wrong(f"{path} is not valid JSON: {e}") from None
        tall = size[1] > size[0]                                  # "tall": {...} in a scene replaces those fields in the vertical film
        self.raw["scenes"] = [{**{k: v for k, v in s.items() if k != "tall"}, **(s.get("tall", {}) if tall else {})} for s in self.raw["scenes"]]
        self.size, self.problems, self.warnings, self.cues, self.pages = size, [], [], [], {}
        self.movies = {}
        self.build(speak)

    # ---- small helpers
    def bad(self, i, text):
        self.problems.append(f"scene {i + 1} ({self.raw['scenes'][i].get('kind')}): {text}")

    def path(self, name):
        for d in (self.dir, sound.CACHE):
            if (d / name).exists():
                return (d / name).resolve()
        raise Wrong(f"there is no file {name} next to {self.file.name}")

    def page(self, name):
        if name not in self.pages:
            d = json.loads(self.path(f"{name}.json").read_text(encoding="utf-8"))
            self.pages[name] = {**d, "url": self.path(f"{name}.png").as_uri()}
        return self.pages[name]

    def box(self, shot, what, pad=0, tight=False):
        """[x, y, width, height] in pixels of the screenshot, from a text on the page, several texts, or numbers."""
        d = self.page(shot)
        k = d["scale"]
        if what == "page":
            return [0, 0, d["size"][0] * k, d["size"][1] * k]
        if isinstance(what, dict):
            return self.box(shot, what["around"], what.get("pad", 0), tight)
        if isinstance(what, list) and all(isinstance(x, (int, float)) for x in what):
            b = what
        else:
            found = []
            for w in [what] if isinstance(what, str) else what:
                i = find(d["items"], w, tight)
                if not i:
                    raise Wrong(f'"{w}" is not on the page {shot}. Look with: python3 scripts/shoot.py {shot} --find "..."')
                found.append(i["box"])
            x, y = min(b[0] for b in found), min(b[1] for b in found)
            b = [x, y, max(b[0] + b[2] for b in found) - x, max(b[1] + b[3] for b in found) - y]
        px, py = pad if isinstance(pad, list) else (pad, pad)
        return [round(v * k, 1) for v in (b[0] - px, b[1] - py, b[2] + 2 * px, b[3] + 2 * py)]

    def medium(self, m):
        m = {"file": m} if isinstance(m, str) else dict(m)
        f = self.path(m.pop("file"))
        if f.suffix.lower() in MOVIE:
            self.movies[str(f)] = None
            m["movie"] = str(f)
        else:
            m["url"] = f.as_uri()
        return m

    # ---- film.json -> scenes with times
    def build(self, speak):
        p = self.raw["product"]
        for k in ("name", "logo", "color", "ask", "url"):
            if not p.get(k):
                raise Wrong(f'product has no "{k}"')
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", p["color"]):
            raise Wrong('product "color" must look like #d9532c')
        for i, s in enumerate(self.raw["scenes"]):
            if s.get("kind") not in KINDS:
                raise Wrong(f"scene {i + 1}: kind must be one of {', '.join(sorted(KINDS))}")
        lines = [t for s in self.raw["scenes"] for t in spoken(s)]
        self.voice = sound.speak(lines, self.raw.get("voice", {}), self.dir) if speak else {t: (None, len(t) * .062 + .3) for t in lines}
        self.scenes, self.spoken, t = [], [], 0.
        for i, raw in enumerate(self.raw["scenes"]):
            s = {k: v for k, v in raw.items() if k not in ("say", "then", "note")}
            say, lead = raw.get("say"), raw.get("lead", .12 if raw["kind"] == "montage" else .25) + len(raw.get("flash", [])) / 12
            wav, long = self.voice[say] if say else (None, 0)
            at = spread(say, lead, long) if say else []
            tail = raw.get("tail", {"montage": .1, "line": .55, "turn": .4, "end": 1.6}.get(raw["kind"], .4))
            d = max(raw.get("seconds", 0), lead + long + tail if say else 0)
            try:
                d = getattr(self, "_" + raw["kind"])(i, s, raw, d, say, at, lead, long, t) or d
            except Wrong as e:
                self.bad(i, str(e))
            except KeyError as e:
                self.bad(i, f"needs {e}")
            d = max(1., math.ceil(round(d / BEAT, 4)) * BEAT)
            if say:
                self.spoken.append((round(t + lead, 3), wav, long))
                self.spoken += [self.then] if raw.get("then") else []
                if raw.get("subs", raw["kind"] in ("footage", "screen", "gallery")):
                    s["subs"] = chunks(say, at, min(d, lead + long + .35))
            s.update(t0=round(t, 3), t1=round(t + d, 3), d=d)
            s.setdefault("enter", {"app": "burst", "gallery": "rise", "end": "fade"}.get(s["kind"]) if i and self.raw["scenes"][i - 1]["kind"] != s["kind"] else None)
            if s["enter"] == "burst" and self.raw["scenes"][i - 1]["kind"] != "turn":
                s["enter"] = None
            if s["enter"] == "rise":
                self.cue("whoosh", t, .8)
            self.scenes.append(s)
            t += d
        self.seconds = t
        self.judge()

    def cue(self, name, at, loud=1.):
        self.cues.append((name, round(at, 3), loud))

    def _line(self, i, s, raw, d, say, at, lead, long, t):
        s["text"] = raw.get("text", say)
        s["at"] = at if s["text"] == say else spread(s["text"], .2, max(.6, long or .13 * len(s["text"].split())))
        if raw.get("flash"):                                      # a burst of pictures before the first word
            s["shots"], s["each"] = [self.medium(m) for m in raw["flash"]], 1 / 12
            for k in range(len(s["shots"])):
                self.cue("cut", t + k / 12, .5)
        return max(d, s["at"][-1] + 1.1)

    def _montage(self, i, s, raw, d, say, at, lead, long, t):
        s["shots"], s["each"] = [self.medium(m) for m in raw["shots"]], raw.get("each", .5)
        if abs(s["each"] / BEAT - round(s["each"] / BEAT)) > .01:
            raise Wrong(f'"each" must be a multiple of {BEAT} so the cuts fall on the music')
        d = max(d, s["each"] * len(s["shots"]))
        for k in range(len(s["shots"])):
            self.cue("hit" if not k else "cut", t + k * s["each"], 1 if not k else .7)
        return d

    def _pinboard(self, i, s, raw, d, say, at, lead, long, t):
        s["shots"], s["text"] = [self.medium(m) for m in raw["shots"]][:6], raw.get("text", say)
        s["at"] = at if s["text"] == say else spread(s["text"], .2, 1)
        s["arrive"] = [.35 + .33 * k for k in range(len(s["shots"]))]
        for a in s["arrive"]:
            self.cue("paper", t + a, .8)
        return max(d, s["arrive"][-1] + 1.4)

    def _footage(self, i, s, raw, d, say, at, lead, long, t):
        s["shots"], n = [self.medium(m) for m in raw.get("shots", [raw.get("shot")])], len(raw.get("shots", [0]))
        d = max(d, 1.5)
        s["cuts"] = [0] + ([round(self.word(raw, at, w) - .12, 3) for w in raw["cuts"]] if raw.get("cuts") else [round(d * k / n, 3) for k in range(1, n)])
        if len(s["cuts"]) != n or s["cuts"] != sorted(s["cuts"]):
            raise Wrong(f'{n} shots need {n - 1} words in "cuts", in the order they are spoken')
        self.cue("reel", t, .5)
        return d

    def word(self, raw, at, w):
        """When the voice says this word."""
        words, w2 = [re.sub(r"\W", "", x).lower() for x in (raw.get("say") or "").split()], re.sub(r"\W", "", w).lower()
        if w2 not in words:
            raise Wrong(f'the voice does not say "{w}" in this scene')
        return at[words.index(w2)]

    def _path(self, i, s, raw, d, at, t):
        stops, out = raw.get("path") or [{"look": "page"}], []
        for k, p in enumerate(stops):
            when = 0 if not k else p.get("at", d * k / len(stops))
            if k and "on" in p:
                when = max(0, self.word(raw, at, p["on"]) - .25)
            out.append({"at": round(when, 3), "box": self.box(s["shot"], p["look"], tight=s["kind"] == "screen"), "margin": p.get("margin", 1.5), "move": p.get("move", .85),
                        "tilt": p.get("tilt", [6, -9, 2.5] if s["kind"] == "screen" else [0, 0, 0])})
            if k:
                self.cue("whoosh", t + when, .35)
        s["path"] = out
        return out

    def _screen(self, i, s, raw, d, say, at, lead, long, t):
        stops, s["marks"] = self._path(i, s, raw, d, at, t), []
        for k, m in enumerate(raw.get("marks", [])[:8]):
            m = {"text": m} if not isinstance(m, dict) else m
            stop = stops[min(k, len(stops) - 1)]
            when = m.get("at", self.word(raw, at, m["on"]) if m.get("on") else stop["at"] + (stop["move"] if stop["at"] else .3) + .1)
            s["marks"].append({"box": self.box(s["shot"], m["text"], m.get("pad", [3, 1]), True), "at": round(when, 3)})
            self.cue("marker", t + when, .6)
        self.cue("hum", t, d)
        return max(d, 1.5)

    def _app(self, i, s, raw, d, say, at, lead, long, t):
        s["rush"] = 1 if i and self.raw["scenes"][i - 1]["kind"] == "turn" else 0
        self._path(i, s, raw, d, at, t)
        first, every = raw.get("showAt", .9), raw.get("showEvery", .24)
        s["show"] = [{"box": self.box(s["shot"], x), "at": round(first + k * every, 3)} for k, x in enumerate(raw.get("show", []))]
        for x in s["show"]:
            self.cue("pop", t + x["at"], .5)
        if raw.get("click"):
            c = raw["click"] if isinstance(raw["click"], dict) else {"text": raw["click"]}
            when = c.get("at", max(1.5, d - 1.1))
            s["click"] = {"box": self.box(s["shot"], c["text"]), "at": when}
            self.cue("click", t + when, 1)
            d = max(d, when + .9)
        return max(d, 1.5)

    def _turn(self, i, s, raw, d, say, at, lead, long, t):
        s["text"], after = raw.get("text", say or "Until now."), raw.get("build", 0)
        s["at"] = at if s["text"] == say else spread(s["text"], .3, .9)
        s["build"] = after or round(max(s["at"][-1] + 1.1, lead + (long if s["text"] == say else 0) + .55), 3)
        for k in range(6):
            self.cue("metal", t + s["build"] + .35 + k * .17, .5 + .08 * k)
        self.cue("lock", t + s["build"] + 1.76, 1)
        d = max(d, s["build"] + raw.get("hold", 3.2))
        if raw.get("then"):
            wav, n = self.voice[raw["then"]]
            self.then = (round(t + s["build"] + 1.95, 3), wav, n)
            d = max(d, s["build"] + 1.95 + n + .45)
        return d

    def _halo(self, i, s, raw, d, say, at, lead, long, t):
        s["cards"], u = [], .1
        for c in raw["cards"]:
            wav, n = self.voice[c.get("say", c["text"])]
            k = max(1.75, math.ceil((n + .75) / BEAT) * BEAT)
            s["cards"].append({"shot": c["shot"], "box": self.box(c["shot"], c["look"], c.get("pad", 0)), "text": c["text"], "at": round(u, 3) if s["cards"] else 0,
                               "words": spread(c["text"], .3, n)})
            self.spoken.append((round(t + (u if len(s["cards"]) > 1 else 0) + .3, 3), wav, n))
            self.cue("bloom", t + u, .6)
            u += k
        return u + .15

    def _gallery(self, i, s, raw, d, say, at, lead, long, t):
        s["objects"] = []
        for o in raw["objects"]:
            o = {"model": o} if isinstance(o, str) else dict(o)
            m = o.pop("model")
            s["objects"].append({**o, "url": self.path(f"models/{m}/{m}.gltf").as_uri()})
        if len(s["objects"]) < 4:
            raise Wrong("a gallery needs at least 4 objects, or it looks empty")
        return max(d, 8)

    def _end(self, i, s, raw, d, say, at, lead, long, t):
        self.cue("final", t, 1)
        return max(d, 4)

    # ---- what a good film of this kind needs
    def judge(self):
        kinds, w, p = [s["kind"] for s in self.scenes], self.warnings, self.raw["product"]
        said = [t for s in self.raw["scenes"] for t in [s.get("say"), s.get("then"), s.get("text"), s.get("word"), *[c.get("say") or c.get("text") for c in s.get("cards", [])]] if t]
        n = len(" ".join(t for t in self.voice).split())
        if "turn" not in kinds or kinds[-1] != "end":
            self.problems.append('the story needs a "turn" (until now) and must finish with "end"')
        else:
            before = self.scenes[kinds.index("turn")]["t0"] / self.seconds
            if not .3 <= before <= .62:
                w.append(f"the product arrives after {before:.0%} of the film; between 40% and 55% works, so the problem is felt but the product gets its time")
        if not 60 <= n <= 160:
            w.append(f"{n} spoken words; 80 to 130 fit this format")
        if len(self.raw["scenes"][0].get("say", self.raw["scenes"][0].get("text", "")).split()) > 8:
            w.append("the first line is long: 8 words at most")
        facts = " ".join(f"{f['claim']} " for f in self.raw.get("facts", [])).lower()
        for t in said:
            for num in re.findall(r"\d[\d.,]*|\b(?:hundred|thousand|million|billion|half|twice)\b", t.lower()):
                if num.rstrip(".,") not in facts:
                    self.problems.append(f'"{t}" has the number "{num}" but "facts" does not say where it comes from')
        if p["name"].lower() in " ".join(said[: max(1, len(said) // 4)]).lower():
            w.append("the product is named in the first quarter: it should arrive only after the turn")
        known, used = {}, {m for s in self.raw["scenes"] for m in [x if isinstance(x, str) else x["file"] for x in s.get("shots", []) + s.get("flash", [])]}
        for f in self.dir.glob("*/SOURCES.json"):
            for name, row in json.loads(f.read_text(encoding="utf-8")).items():
                known[f"{f.parent.name}/{name}"] = row
                if not re.search(r"public domain|cc0|no restrictions|no known|^pd|own", row.get("licence", ""), re.I):
                    self.problems.append(f"{name}: licence is {row.get('licence')}, which needs a credit or permission")
        for x in sorted(used - set(known)):
            w.append(f"{x} has no line in SOURCES.json: write down where it comes from and why you may use it (\"licence\": \"own\" for your own)")

    def for_page(self, frames):
        """What the page gets: films become numbered pictures."""
        s = json.loads(json.dumps(self.scenes))
        for x in s:
            for m in x.get("shots", []):
                if "movie" in m:
                    m.update(frames=frames[m["movie"]][0], count=frames[m["movie"]][1], fps=24)
        logo = self.path(self.raw["product"]["logo"])
        icon = self.raw["product"].get("icon")
        return {"size": self.size, "product": {k: v for k, v in self.raw["product"].items()}, "colors": colors(self.raw["product"]["color"]), "logo": logo.as_uri(), "scenes": s,
                "icon": (self.path(icon) if icon else logo).as_uri(), "shots": {k: {"url": v["url"]} for k, v in self.pages.items()}, "samples3d": 40}


def cut_movies(film, tmp):
    """Every old film as pictures, 24 a second. Several at once, but never more than 3."""
    out, jobs = {}, []
    for k, f in enumerate(film.movies):
        d = Path(tmp, f"m{k}")
        d.mkdir()
        w, h = film.size
        jobs.append((f, d, ["ffmpeg", "-v", "error", "-i", f, "-an", "-vf", f"fps=24,scale='if(gt(a,{w / h:.4f}),-2,min({w},iw*2))':'if(gt(a,{w / h:.4f}),min({h},ih*2),-2)'", "-q:v", "3", "-threads", "2", f"{d}/%04d.jpg"]))
    for k in range(0, len(jobs), 3):
        for x in [subprocess.Popen(j[2]) for j in jobs[k:k + 3]]:
            if x.wait():
                sys.exit("ffmpeg could not read one of the films")
    for f, d, _ in jobs:
        out[f] = (d.as_uri(), len(list(d.glob("*.jpg"))))
    return out


async def pages(p, film, data, n, cpu):
    b, card, slow = await chrome(p, cpu)
    n = 1 if slow else n
    data = {**data, "samples3d": min(data["samples3d"], 6 if slow else 99)}

    async def one():
        pg = await b.new_page(viewport={"width": 640, "height": 360})
        pg.set_default_timeout(600000)
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.goto((HERE.parent / "assets" / "page.html").as_uri())
        try:
            await pg.wait_for_function("window.loaded === true", timeout=20000)
            await pg.evaluate("f => start(f)", data)
        except Exception as e:
            sys.exit(f"The film could not start: {errors[0] if errors else str(e)[:600]}")
        return pg
    print(f"drawing on {card}" + (" (no graphics card: this is slow, try --fps 30)" if slow else ""), flush=True)
    return b, [await one() for _ in range(n)]


def sheet(files, out, cols):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{Path(files[0]).parent}/%03d.jpg", "-vf", f"tile={cols}x{-(-len(files) // cols)}:padding=6:color=0x444444", "-frames:v", "1", "-q:v", "3", str(out)], check=True)


async def stills(film, times, cpu, small=True):
    from playwright.async_api import async_playwright
    with tempfile.TemporaryDirectory(prefix="film-") as tmp:
        data = film.for_page(await asyncio.to_thread(cut_movies, film, tmp))
        data["samples3d"] = 24 if small else 40
        async with async_playwright() as p:
            b, pgs = await pages(p, film, data, min(3, len(times)) if small else 1, cpu)
            out = [None] * len(times)

            async def work(k):
                for i in range(k, len(times), len(pgs)):
                    out[i] = base64.b64decode(await pgs[k].evaluate("t => frame(t)", times[i]))
            await asyncio.gather(*[work(k) for k in range(len(pgs))])
            await b.close()
    return out


async def render(film, a, silent):
    from playwright.async_api import async_playwright
    first, last = a.start or 0, min(film.seconds, a.end or film.seconds)
    n, t0 = round((last - first) * a.fps), time.time()
    with tempfile.TemporaryDirectory(prefix="film-") as tmp:
        data = film.for_page(await asyncio.to_thread(cut_movies, film, tmp))
        async with async_playwright() as p:
            b, pgs = await pages(p, film, data, a.tabs, a.cpu)
            enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-", "-vf",
                                    "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709", "-c:v", "libx264", "-preset", "medium",
                                    "-crf", "17", "-maxrate", "24M", "-bufsize", "36M", "-g", str(a.fps * 2), "-movflags", "+faststart", str(silent)], stdin=subprocess.PIPE)
            done, written = {}, 0

            async def work(k):
                for i in range(k, n, len(pgs)):
                    while i > written + 40:
                        await asyncio.sleep(.02)
                    done[i] = base64.b64decode(await pgs[k].evaluate("t => frame(t)", first + (i + .5) / a.fps))

            async def write():
                nonlocal written
                while written < n:
                    if written not in done:
                        await asyncio.sleep(.004)
                        continue
                    await asyncio.to_thread(enc.stdin.write, done.pop(written))
                    written += 1
                    if written % max(1, n // 10) == 0 and written < n:
                        print(f"{written} of {n} frames, about {(time.time() - t0) / written * (n - written):.0f} s left", flush=True)
            await asyncio.gather(write(), *[work(k) for k in range(len(pgs))])
            enc.stdin.close()
            await b.close()
            if enc.wait():
                sys.exit("ffmpeg could not write the film")
    print(f"picture: {n} frames in {time.time() - t0:.0f} s")


def inspect(out, want, fps, silent):
    """Look at the finished file, not at what we hoped to write."""
    r = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=codec_type,nb_read_packets,duration", "-of", "json", str(out)], capture_output=True, text=True, check=True).stdout)["streams"]
    frames, bad = int(next(s for s in r if s["codec_type"] == "video")["nb_read_packets"]), []
    if frames != round(want * fps):
        bad.append(f"{frames} frames, expected {round(want * fps)}")
    if not silent:
        log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af", "ebur128=peak=true", "-vn", "-f", "null", "-"], capture_output=True, text=True).stderr
        i, peak = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)[-1])
        print(f"sound: {i:.1f} LUFS, peak {peak:.1f} dB")
        if not -16 < i < -12.5 or peak > -.5:
            bad.append(f"loudness is off: {i} LUFS, peak {peak} dB")
    for b in bad:
        print("WRONG:", b)
    return not bad


def check():
    r = {"ffmpeg": bool(shutil.which("ffmpeg")), "playwright": False, "browser": False, "numpy and scipy": False, **sound.ready()}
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
                return card, slow
        r["draws on"], slow = asyncio.run(go())
        r["browser"], r["fast"] = True, not slow
    except (ImportError, SystemExit):
        pass
    r["ready"] = all(r[k] for k in ("ffmpeg", "playwright", "browser", "numpy and scipy"))
    print(json.dumps(r, indent=1))
    return 0 if r["ready"] else 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("film", nargs="?")
    p.add_argument("--out")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--sheet")
    p.add_argument("--still", type=float)
    p.add_argument("--tall", action="store_true")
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
        talks = sound.ready()["kokoro voice"] or '"files"' in Path(a.film).read_text(encoding="utf-8")
        film = Film(a.film, [1080, 1920] if a.tall else [1920, 1080], talks or bool(a.out and not a.silent and a.still is None))
        if not talks:
            film.warnings.append("no voice on this computer yet, so the times are a guess: python3 scripts/sound.py --get-voice (340 MB), and add --with kokoro-onnx to uv run")
    except (Wrong, OSError) as e:
        sys.exit(f"WRONG: {e}")
    if a.plan or film.problems:
        n = 0
        for i, s in enumerate(film.scenes):
            print(f"{i + 1:3}  {s['t0']:6.2f} - {s['t1']:6.2f}  {s['kind']:9} {'' if spoken(film.raw['scenes'][i]) else '(nobody speaks)'}")
            for line in spoken(film.raw["scenes"][i]):
                n += 1
                print(f"{'':35}{n:02}  {line}")
        print(f"     {film.seconds:.1f} seconds, {len(' '.join(film.voice).split())} spoken words")
    for w in film.warnings:
        print("look at:", w)
    if film.problems:
        sys.exit("\n".join(["", *("WRONG: " + x for x in film.problems)]))
    if a.sheet:
        ts = [t for s in film.scenes for t in moments(s)]
        with tempfile.TemporaryDirectory() as tmp:
            files = []
            for i, x in enumerate(asyncio.run(stills(film, ts, a.cpu))):
                f = Path(tmp, f"{i:03d}.jpg")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "-", "-vf", f"scale={'216:384' if a.tall else '400:225'},drawtext=text='{ts[i]:.1f}':x=6:y=5:fontsize=20:fontcolor=lime:box=1:boxcolor=black@.6", "-q:v", "3", str(f)], input=x, check=True)
                files.append(f)
            sheet(files, a.sheet, 9 if a.tall else 5)
        print("look at:", a.sheet)
    if a.still is not None:
        f = Path(a.out or "still.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "-", str(f)], input=asyncio.run(stills(film, [a.still], a.cpu, False))[0], check=True)
        print("look at:", f)
        return
    if a.out:
        with tempfile.TemporaryDirectory(prefix="film-") as tmp:
            pic, wav = Path(tmp, "p.mp4"), Path(tmp, "s.wav")
            if not a.silent:
                sound.mix(film, wav)
            asyncio.run(render(film, a, pic))
            first, want = a.start or 0, min(film.seconds, a.end or film.seconds) - (a.start or 0)
            if a.silent:
                shutil.copy(pic, a.out)
            else:
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(pic), "-ss", str(first), "-t", str(want), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", str(a.out)], check=True)
        ok = inspect(a.out, want, a.fps, a.silent or want < 20)
        print(f"{'film' if ok else 'NOT GOOD YET'}: {a.out}  ({want:.1f} s, {'x'.join(map(str, film.size))}, {a.fps} fps{', silent' if a.silent else ''})")
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
