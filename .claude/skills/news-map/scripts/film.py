#!/usr/bin/env python3
"""Turn a scene file into a news map film: a satellite map from above, countries in their flag, a camera that never stops.

    film.py scene.json --plan                              # the words with their seconds, and what is wrong; draws nothing
    film.py scene.json --stills 0,cuba,end-1 --out look.jpg          # single moments on one picture; a moment is a second or a spoken word
    film.py scene.json --sheet look.jpg                    # one picture every 2 seconds
    film.py scene.json --out film.mp4                      # the film with voice and sound. Stopped half-way? Run it again, it goes on
    film.py scene.json --voice my.wav --out film.mp4       # your own recording: one file for everything, or a folder with one file for each line
    film.py --ready                                        # is everything here that it needs?

Times in a scene file are seconds, or words of the voice: "cuba", "cuba+0.3", "5:next" (in the 5th line), "5:" (its start), "5:end", "end".
Places are [latitude, longitude], or a name from "places".
"""
import argparse
import asyncio
import base64
import copy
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

VIEW = {"lat": 0, "lon": 0, "wide": 60, "tilt": 12, "turn": 0}      # the camera: where it looks, how many degrees of the map fill the width, how far it leans and turns


SMALL = set("a an the of to in on at by for from with and or but is are was were has have had will be it its this that he she they we you i as if no not one".split())
KINDS = {"strips": ("spot", "says", "size"), "flyers": ("spot", "from", "to", "until", "size"), "calendars": ("spot", "leaves", "size"), "words": ("spot", "says", "size"), "arrows": ("from", "to"),
         "movers": ("is", "from", "to", "until", "size"), "smokes": ("spot", "size"), "lines": ("path",), "chips": ("spot", "says"), "titles": ("says", "until")}


class Wrong(Exception):
    """Something in the scene file the user has to change."""


def plain(word):
    return re.sub(r"[^a-z0-9']", "", word.lower())


class Film:
    """The scene file with every moment turned into seconds."""

    def __init__(self, path, speak=True, own=None):
        self.path = Path(path)
        if not self.path.exists():
            self.path = HERE.parent / "examples" / f"{path}.json"
        if not self.path.exists():
            raise Wrong(f"there is no scene file {path}. Ready-made ones: {', '.join(sorted(p.stem for p in (HERE.parent / 'examples').glob('*.json')))}")
        self.raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.warnings, says = [], [s if isinstance(s, dict) else {"say": s} for s in self.raw.get("say", [])]
        if not says:
            raise Wrong('"say" is empty: write the spoken lines first, the picture hangs on their words')
        self.breaks = []
        for x in says:                                               # "has struck | Cuba" -> the caption breaks after the second word
            parts = [p.split() for p in x["say"].split("|")]
            self.breaks.append([sum(map(len, parts[:i])) for i in range(1, len(parts))])
            x["say"] = " ".join(w for p in parts for w in p)
        voice = self.raw.get("voice", {})
        if own:
            voice = {**voice, "files": str(Path(own).resolve())}
        self.sounds = voice.get("sounds", {})                       # how the voice should read a name: {"Kiritimati": "Kirissmas"}
        self.spoken = sound.speak([self.aloud(s["say"]) for s in says], voice, self.path.parent) if speak else [(None, .30 * len(s["say"].split()) + .25) for s in says]
        self.lines, self.words, t = [], [], voice.get("start", .12)
        for i, (s, (wav, long)) in enumerate(zip(says, self.spoken)):
            t += s.get("before", 0)
            self.lines.append({"text": s["say"], "at": round(t, 3), "end": round(t + long, 3), "wav": wav})
            for w, (_, a, b) in zip(s["say"].split(), sound.words(self.aloud(s["say"]), wav, long)):
                self.words.append({"word": w, "line": i + 1, "at": round(t + a, 3), "end": round(t + b, 3)})
            t += long + s.get("after", voice.get("pause", .3))
        self.seconds = round(float(self.raw.get("seconds") or t + voice.get("tail", .8)), 3)
        self.data = self.numbers()

    def aloud(self, text):
        return " ".join(re.sub(r"[A-Za-z0-9']+", lambda m: self.sounds.get(m[0], m[0]), w) for w in text.split())

    # ---- when
    def when(self, v, where=""):
        if isinstance(v, (int, float)) or re.fullmatch(r"\s*\d*\.?\d+\s*", str(v)):
            return float(v)
        m = re.fullmatch(r"\s*(?:(\d+):)?\s*([A-Za-z0-9']*)\s*([+-]\s*[\d.]+)?\s*", str(v))
        if not m:
            raise Wrong(f'{where}: "{v}" is not a moment. Use seconds, or a spoken word like "line+0.3" or "5:light"')
        line, word, off = m.group(1), plain(m.group(2) or ""), float((m.group(3) or "0").replace(" ", ""))
        if line and not 0 < int(line) <= len(self.lines):
            raise Wrong(f'{where}: "{v}" asks for line {line}, the voice has {len(self.lines)}')
        if line and word in ("", "end"):
            return self.lines[int(line) - 1]["end" if word else "at"] + off
        if word == "end":
            return self.seconds + off
        if word == "" and not line:
            return off
        hits = [w for w in self.words if plain(w["word"]) == word and (not line or w["line"] == int(line))]
        if not hits:
            raise Wrong(f'{where}: the voice never says "{word}"' + (f" in line {line}" if line else ""))
        if len({w["line"] for w in hits}) > 1:
            raise Wrong(f'{where}: "{word}" is said in lines {", ".join(str(n) for n in sorted({w["line"] for w in hits}))}; write "{hits[0]["line"]}:{word}"')
        return hits[0]["at"] + off

    def rows(self, v, where):
        if not (isinstance(v, list) and v and isinstance(v[0], list) and len(v[0]) in (2, 3)):
            return v
        out = [[round(self.when(q[0], where), 3), *q[1:]] for q in v]
        for (a, *_), (b, *_), (say, *_) in zip(out, out[1:], v[1:]):
            if b <= a:
                raise Wrong(f'{where}: the row at "{say}" ({b:.2f} s) comes before the row above it ({a:.2f} s)')
        return out

    # ---- what
    def moments(self, x, where, keys=("at", "until", "from")):
        for k in keys:
            if k in x:
                x[k] = round(self.when(x[k], where), 3)
        return x

    def place(self, name, where):
        """A name from "places", or [lat, lon]"""
        if isinstance(name, list):
            return name[:2]
        known = self.raw.get("places", {})
        if name not in known:
            raise Wrong(f'{where}: the place "{name}" is unknown. Write it into "places": {{"{name}": [latitude, longitude]}}')
        return known[name][:2]

    def numbers(self):
        raw = copy.deepcopy(self.raw)
        out = {"seconds": self.seconds, "captions": self.captions()}
        cam, now = [], dict(VIEW)
        for i, c in enumerate(raw.get("camera", [])):
            c = dict(c)
            if "look" in c:
                c["lat"], c["lon"] = self.place(c.pop("look"), f"camera[{i}]")
            if set(c) - {"at", *VIEW}:
                raise Wrong(f'camera[{i}]: there is no "{sorted(set(c) - {"at", *VIEW})[0]}". There are look, {", ".join(VIEW)}')
            if cam and "lon" in c:                                   # the short way round
                c["lon"] += 360 * round((now["lon"] - c["lon"]) / 360)
            now.update({k: v for k, v in c.items() if k != "at"})
            cam.append({"at": round(self.when(c["at"], f"camera[{i}]"), 3), **now})
        if not cam:
            raise Wrong('"camera" is empty')
        for a, b in zip(cam, cam[1:]):
            if b["at"] <= a["at"]:
                raise Wrong(f"camera: the rows at {a['at']:.2f} and {b['at']:.2f} s are not in order of time")
        out["camera"] = cam
        countries = json.loads((HERE.parent / "assets" / "countries.json").read_text(encoding="utf-8"))
        out["flags"] = []
        for q in raw.get("flags", []):
            self.moments(q, "flags", ("at", "until"))
            parts = q.pop("parts", None) or (countries.get(q["is"], {}).get("parts") if isinstance(q.get("is"), str) else None)
            if not parts:
                raise Wrong(f'flags: "{q.get("is")}" needs "parts": [{{"of": [[lat, lon] inside each piece of land], "border": [[lat, lon], ...]}}]. Ready are {", ".join(k for k in countries if k != "about")}')
            out["flags"] += [{**q, **x} for x in parts]
        for kind, need in KINDS.items():
            out[kind] = [self.moments(q, kind, ("at", "until", "jumps", "settled")) for q in raw.get(kind, [])]
            for q in out[kind]:
                if not {"at", *need} <= set(q):
                    raise Wrong(f'{kind}: each one needs "at", {", ".join(need)}')
                for k in ("spot", *(("from", "to") if kind in ("arrows", "movers") else ())):
                    if k in q:
                        q[k] = self.place(q[k], kind)
                for leaf in q.get("leaves", []):
                    self.moments(leaf, "calendars", ("cross", "goes"))
        if raw.get("islands"):
            out["islands"] = raw["islands"]
            for f in out["islands"].get("flags", []):
                self.moments(f, "islands", ("at",))
        slams = [q["at"] + .13 for q in [*out["flags"], *out.get("islands", {}).get("flags", [])] if q["at"] > 0]
        out["hits"] = sorted([[round(t, 3), 1] for t in set(slams)] + [[round(self.when(h[0] if isinstance(h, list) else h, "hits"), 3), h[1] if isinstance(h, list) else .7] for h in raw.get("hits", [])])
        for k in ("glow", "exposure", "captionAt", "sway", "shutter"):
            if k in raw:
                out[k] = self.rows(raw[k], k)
        self.judge(out)
        return out

    def captions(self):
        """Two to four words that belong together. A | in a spoken line sets the breaks by hand."""
        out = []
        for i in range(len(self.lines)):
            row = [w for w in self.words if w["line"] == i + 1]
            for part in self.by_hand(row, self.breaks[i]) if self.breaks[i] else self.groups(row):
                out.append([part[0]["at"], part[-1]["end"], re.sub(r"[.,!?;:]+$", "", " ".join(w["word"] for w in part))])
        return [[a if i else 0, round(min(b + .35, n[0] if n else 1e9), 3), text] for i, ((a, b, text), n) in enumerate(zip(out, [*out[1:], None]))]

    @staticmethod
    def by_hand(row, breaks):
        edge = [0, *breaks, len(row)]
        return [row[a:b] for a, b in zip(edge, edge[1:]) if b > a]

    @staticmethod
    def groups(row):
        """The cheapest way to cut a line: not across a comma, no lonely word, no group that ends on a small word."""
        best = [(0, [])]
        for j in range(1, len(row) + 1):
            ways = []
            for i in range(max(0, j - 4), j):
                words = [w["word"] for w in row[i:j]]
                cost = 1 + abs(len(" ".join(words)) - 15) / 6 + 4 * any(w[-1] in ".,!?;:" for w in words[:-1]) + 3 * (j - i == 1) + 3 * (plain(words[-1]) in SMALL and j < len(row)) + 9 * (len(" ".join(words)) > 24 and j - i > 1)
                ways.append((best[i][0] + cost, [*best[i][1], row[i:j]]))
            best.append(min(ways, key=lambda x: x[0]))
        return best[-1][1]

    def judge(self, out):
        """What a viewer would mind, said before anything is drawn."""
        n = len(self.words)
        if not 45 <= n <= 105:
            self.warnings.append(f"{n} spoken words: 60 to 100 carry 20 to 30 seconds best")
        if len(self.lines[0]["text"].split()) > 12:
            self.warnings.append("the first line is longer than 12 words: say the surprising thing at once")
        if re.search(r"\b(follow|subscribe|like and|comment)\b", " ".join(x["text"] for x in self.lines), re.I):
            self.warnings.append("the voice asks for something: this format just ends the thought")
        changes = {0., *(c["at"] for c in out["camera"]), *(q["at"] for k in ("flags", *KINDS) for q in out[k])}
        changes = sorted(c for c in changes if 0 <= c < self.seconds)
        for a, b in zip(changes, [*changes[1:], self.seconds]):
            if b - a > 2.2:
                self.warnings.append(f"nothing new between {a:.1f} and {b:.1f} s: this kind of film shows a new thing every 1 to 2 seconds")
        for q in out["strips"]:
            if len(q["says"].split()) > 14:
                self.warnings.append(f'the strip "{q["says"][:30]}..." is too long to read: 12 words at most')
        if not out["flags"] and not out.get("islands", {}).get("flags"):
            self.warnings.append("no country wears its flag: that is what this kind of film is known for")
        claims = self.raw.get("facts") or []
        if not claims:
            self.warnings.append('no "facts": write down where each claim comes from before you publish it')
        for f in claims:
            if len(f.get("from", [])) < 2:
                self.warnings.append(f'only one source for "{f.get("claim", "")[:50]}"')

    def for_page(self, w, h, samples):
        return {**self.data, "w": w, "h": h, "samples": samples}


# ---- drawing

async def page(p, data, cpu):
    from browser import chrome
    b, card, slow = await chrome(p, cpu)
    pg = await b.new_page(viewport={"width": 600, "height": 600})
    pg.set_default_timeout(900000)
    said = []
    pg.on("pageerror", lambda e: said.append(str(e)))
    pg.on("console", lambda m: said.append(m.text) if m.type == "error" else None)
    await pg.goto((HERE.parent / "assets" / "page.html").as_uri())
    try:
        await pg.wait_for_function("window.loaded === true", timeout=30000)
        await pg.evaluate("f => start(f)", data)
    except Exception as e:
        sys.exit(f"The film could not start: {said[0][:1500] if said else str(e)[:1500]}")
    print(f"drawing on {card}" + (" (slow: try --size 540x960 --samples 6)" if slow else ""), flush=True)
    return b, pg, said


def undrawn(said):
    """What the page complained about, short. None when everything was drawn. A part whose drawing code is broken is simply missing from the picture."""
    if not said:
        return None
    lines = [x.strip() for x in "\n".join(said).splitlines() if "ERROR:" in x]
    return "Something could not be drawn, so it is missing from the picture: " + " | ".join(lines[:3] or [said[0][:600]])


async def stills(film, times, a, columns=6):
    from PIL import Image
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b, pg, said = await page(p, film.for_page(a.w, a.h, a.samples), a.cpu)
        shots = [Image.open(io.BytesIO(base64.b64decode(await pg.evaluate("t => frame(t)", t)))) for t in times]
        await b.close()
    if len(shots) == 1:
        shots[0].save(a.out, quality=93)
    else:
        w = min(a.w, a.wide // min(columns, len(shots)))
        h, n = round(w * a.h / a.w), min(columns, len(shots))
        sheet = Image.new("RGB", (w * n, h * -(-len(shots) // n)))
        for i, s in enumerate(shots):
            sheet.paste(s.resize((w, h), Image.LANCZOS), (i % n * w, i // n * h))
        sheet.save(a.out, quality=90)
    print(a.out, " ".join(f"{t:.1f}" for t in times))
    if undrawn(said):
        sys.exit(undrawn(said))


async def render(film, a, parts, limit):
    """Pieces of 3 seconds, each its own file, so a stopped film goes on where it was."""
    from playwright.async_api import async_playwright
    n, long = round(film.seconds * a.fps), 3 * a.fps
    todo = [i for i in range(0, n, long) if not (parts / f"{i:06d}.mp4").exists()]
    if not todo:
        return True
    t0, done = time.time(), 0
    async with async_playwright() as p:
        b, pg, said = await page(p, film.for_page(a.w, a.h, a.samples), a.cpu)
        for i in todo:
            count, tmp = min(long, n - i), parts / "part.mp4"
            enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-", "-vf", "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709",
                                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-maxrate", "16M", "-bufsize", "24M", "-g", str(a.fps), "-bf", "2", str(tmp)], stdin=subprocess.PIPE)
            for k in range(i, i + count):
                enc.stdin.write(base64.b64decode(await pg.evaluate("t => frame(t)", k / a.fps)))
            enc.stdin.close()
            if enc.wait():
                sys.exit("ffmpeg could not write the film")
            if undrawn(said):
                sys.exit(undrawn(said))
            tmp.rename(parts / f"{i:06d}.mp4")
            done += count
            each, left = (time.time() - t0) / done, n - i - count
            print(f"{(i + count) / a.fps:.0f} of {film.seconds:.0f} s, {each:.2f} s a picture, about {each * left / 60:.1f} min left", flush=True)
            if limit and left and time.time() - t0 + each * long > limit * 60:
                await b.close()
                return False
        await b.close()
    return True


def join(film, a, parts):
    (parts / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in sorted(parts.glob("0*.mp4"))))
    sound.mix(film, parts / "sound.wav")
    gain = -14 - sound.loudness(parts / "sound.wav")
    # the limiter runs at four times the rate: a sharp pop has peaks between the samples, and those crackle
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(parts / "list.txt"), "-i", str(parts / "sound.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.75:level=disabled,aresample=48000",
                    "-c:a", "aac", "-b:a", "192k", "-t", f"{film.seconds:.3f}", "-movflags", "+faststart", str(a.out)], check=True)
    print(f"{a.out}  {film.seconds:.1f} s, {sound.loudness(a.out):.1f} LUFS")


def ready():
    have = {**sound.ready(), "ffmpeg": bool(shutil.which("ffmpeg"))}
    for k in ("playwright", "numpy", "scipy", "PIL"):
        try:
            __import__(k)
            have[k] = True
        except ImportError:
            have[k] = False
    print(json.dumps({"ready": all(v for k, v in have.items() if k != "exact word times"), **have}, indent=1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("scene", nargs="?")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--stills")
    p.add_argument("--sheet")
    p.add_argument("--ready", action="store_true")
    p.add_argument("--out", default="film.mp4")
    p.add_argument("--sound", metavar="WAV", help="only the sound")
    p.add_argument("--size", default="1080x1920")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--samples", type=int, default=16, help="light samples in each picture: 6 is a sketch, 16 is clean")
    p.add_argument("--wide", type=int, default=1000, help="width of a sheet")
    p.add_argument("--minutes", type=float, default=0, help="stop drawing after about this long; run it again to go on")
    p.add_argument("--no-voice", action="store_true", help="guess the times, for a first look without a voice")
    p.add_argument("--voice", metavar="FILE", help="your own recording: one file for all lines, or a folder with one file for each line")
    p.add_argument("--cpu", action="store_true")
    a = p.parse_args()
    if a.ready:
        return ready()
    if not a.scene:
        p.error("which scene file?")
    a.w, a.h = map(int, a.size.split("x"))
    try:
        film = Film(a.scene, speak=not a.no_voice, own=a.voice)
        moments = [film.when(x, "--stills") for x in a.stills.split(",")] if a.stills else []
    except Wrong as e:
        sys.exit(f"WRONG: {e}")
    if a.plan:
        for x in film.lines:
            print(f"{x['at']:5.2f} to {x['end']:5.2f}  {x['text']}")
        print(f"{film.seconds:.1f} seconds, {len(film.words)} words. Captions: " + " | ".join(c[2] for c in film.data["captions"]))
        print("\n".join(f"look at: {w}" for w in film.warnings) or "Ready.")
        return None
    if a.sound:
        sound.mix(film, a.sound)
        return print(a.sound)
    if a.sheet or moments:
        a.out = a.sheet or (a.out if a.out != "film.mp4" else "stills.jpg")
        return asyncio.run(stills(film, moments or [min(.02 + 2 * i, film.seconds - .05) for i in range(int(film.seconds / 2) + 1)], a))
    code = b"".join(f.read_bytes() for f in sorted((HERE.parent / "assets").glob("*.js"))) 
    key = hashlib.sha1(json.dumps([film.data, a.size, a.fps, a.samples]).encode() + code).hexdigest()[:12]
    parts = Path(a.out).resolve().parent / f".{Path(a.out).stem}-{key}"
    parts.mkdir(parents=True, exist_ok=True)
    if not asyncio.run(render(film, a, parts, a.minutes)):
        return print("not finished: run the same command again to go on")
    join(film, a, parts)
    shutil.rmtree(parts)
    return None


if __name__ == "__main__":
    main()
