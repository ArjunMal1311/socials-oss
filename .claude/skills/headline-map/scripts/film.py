#!/usr/bin/env python3
"""Turn a scene file into a map film: one globe that turns to where the news is.

    film.py scene.json --plan                              # the words with their seconds, and what is wrong; draws nothing
    film.py scene.json --stills 0,japan,end-1 --out look.jpg         # single moments on one picture; a moment is a second or a spoken word
    film.py scene.json --sheet look.jpg                    # one picture every 2 seconds
    film.py scene.json --out film.mp4                      # the film with voice and sound. Stopped half-way? Run it again, it goes on
    film.py --ready                                        # is everything here that it needs?

Times in a scene file are seconds, or words of the voice: "japan", "japan+0.3", "5:next" (in the 5th line), "5:" (its start), "5:end", "end".
Moments of the real world are written "2026-12-31T10:00Z", or "midnight Japan" for the moment the new day of "front" begins there.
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
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import sound  # noqa: E402

VIEW = {"lat": 0, "lon": 0, "km": 24000, "tilt": 0, "turn": 0, "lift": .08, "wide": 40}      # the camera, and what it does when a scene says nothing


class Wrong(Exception):
    """Something in the scene file the user has to change."""


def plain(word):
    return re.sub(r"[^a-z0-9']", "", word.lower())


class Film:
    """The scene file with every moment turned into seconds."""

    def __init__(self, path, speak=True):
        self.path = Path(path)
        if not self.path.exists():
            self.path = HERE.parent / "examples" / f"{path}.json"
        if not self.path.exists():
            raise Wrong(f"there is no scene file {path}. Ready-made ones: {', '.join(sorted(p.stem for p in (HERE.parent / 'examples').glob('*.json')))}")
        self.raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.warnings, says = [], [s if isinstance(s, dict) else {"say": s} for s in self.raw.get("say", [])]
        if not says:
            raise Wrong('"say" is empty: write the spoken lines first, the picture hangs on their words')
        voice = self.raw.get("voice", {})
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
        return " ".join(re.sub(r"[A-Za-z']+", lambda m: self.sounds.get(m[0], m[0]), w) for w in text.split())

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

    @staticmethod
    def cities():
        """name -> (latitude, longitude, time zone), from the city list of the skill"""
        out = {}
        for zone, text in json.loads((HERE.parent / "assets" / "cities.json").read_text(encoding="utf-8")).items():
            for c in text.split(";") if "/" in zone else []:
                *name, lat, lon, _ = c.split()
                out[" ".join(name)] = (float(lat), float(lon), zone)
        return out

    def place(self, name, where):
        """A name from "places" or the city list, or [lat, lon] -> (lat, lon, time zone or None)"""
        if isinstance(name, list):
            return (*name, None) if len(name) == 2 else tuple(name)
        if name not in self.known:
            raise Wrong(f'{where}: the place "{name}" is unknown. Write it into "places": {{"{name}": [latitude, longitude, "Area/City"]}}')
        return self.known[name]

    def begins(self, zone):
        """Hours after self.zero at which the new day of "front" begins in a time zone."""
        local = datetime.combine(self.day, datetime.min.time(), ZoneInfo(zone))
        return (local.astimezone(timezone.utc) - self.zero).total_seconds() / 3600

    def hour(self, v, where):
        """A moment of the real world -> hours after self.zero"""
        m = re.fullmatch(r"midnight (.+?)(?:\s*([+-]\s*[\d.]+)\s*min)?", str(v))
        if m:
            if not self.day:
                raise Wrong(f'{where}: "{v}" needs "front": {{"midnight": "2027-01-01"}}')
            zone = self.place(m[1], where)[2]
            if not zone:
                raise Wrong(f'{where}: "{m[1]}" has no time zone')
            return self.begins(zone) + float((m[2] or "0").replace(" ", "")) / 60
        try:
            return (datetime.fromisoformat(str(v).replace("Z", "+00:00")) - self.zero).total_seconds() / 3600
        except (ValueError, TypeError):
            raise Wrong(f'{where}: "{v}" is no moment. Write "2026-12-31T10:00Z", or "midnight Japan"') from None

    def offset(self, zone, hour):
        """How far the clocks of a zone are ahead of UTC at that hour"""
        return (self.zero + timedelta(hours=hour)).astimezone(ZoneInfo(zone)).utcoffset().total_seconds() / 3600

    def numbers(self):
        raw, self.code = copy.deepcopy(self.raw), b""
        self.known = {**self.cities(), **{k: (*v, None) if len(v) == 2 else tuple(v) for k, v in raw.get("places", {}).items()}}
        front = raw.get("front") or {}
        self.day = date.fromisoformat(front["midnight"]) if front.get("midnight") else None
        rows = raw.get("clock") or []
        if not rows:
            raise Wrong('"clock" is empty: [[0, "2026-12-31T10:00Z"]] is the real moment the film starts at. Day, night and every clock come from it')
        first = next((r[1] for r in rows if str(r[1])[:2] == "20"), None)
        self.zero = datetime.combine(self.day - timedelta(days=1) if self.day else datetime.fromisoformat(first.replace("Z", "+00:00")).date(), datetime.min.time(), timezone.utc)
        out = {"seconds": self.seconds, "captions": self.captions(), "base": self.zero.timestamp() * 1000}
        out["clock"] = [[t, round(self.hour(h, "clock"), 5)] for t, h in self.rows(rows, "clock")]
        if any(b[1] < a[1] for a, b in zip(out["clock"], out["clock"][1:])):
            raise Wrong("clock: time runs backwards between two rows")
        if self.day:
            top = (datetime.combine(self.day, datetime.min.time(), timezone.utc) - self.zero).total_seconds() / 3600
            out["front"] = {"cities": [[a, o, round(top - self.begins(z), 4)] for a, o, z in self.cities().values()],
                            "exact": [[a, o, round(top - self.begins(z), 4)] for a, o, z in (v for k, v in self.known.items() if k in raw.get("places", {})) if z]}
        elif front:
            if not {"from", "at", "kmh"} <= set(front):
                raise Wrong('front: {"midnight": "2027-01-01"}, or "from" (a place), "at" (a real moment) and "kmh"')
            out["front"] = {"from": list(self.place(front["from"], "front")[:2]), "at": self.hour(front["at"], "front"), "kmh": front["kmh"]}
        cam, now = [], dict(VIEW)
        for i, c in enumerate(raw.get("camera", [])):
            c = dict(c)
            if "look" in c:
                c["lat"], c["lon"] = self.place(c.pop("look"), f"camera[{i}]")[:2]
            if set(c) - {"at", *VIEW}:
                raise Wrong(f'camera[{i}]: there is no "{sorted(set(c) - {"at", *VIEW})[0]}". There are look, {", ".join(VIEW)}')
            if cam and "lon" in c:                                   # the short way round
                c["lon"] += 360 * round((now["lon"] - c["lon"]) / 360)
            now.update({k: v for k, v in c.items() if k != "at"})
            cam.append({"at": round(self.when(c["at"], f"camera[{i}]"), 3), "v": [now[k] for k in VIEW]})
        if not cam:
            raise Wrong('"camera" is empty')
        if any(b["at"] <= a["at"] for a, b in zip(cam, cam[1:])):
            raise Wrong("camera: the rows are not in order of time")
        out["camera"] = cam
        out["pins"] = [self.moments(q, "pins", ("at", "until")) for q in raw.get("pins", [])]
        for q in out["pins"]:
            if not {"place", "at", "until", "card"} <= set(q):
                raise Wrong('pins: each one needs "place", "at", "until" and "card": [across, down] from 0 to 1')
            *q["spot"], zone = self.place(q["place"], "pins")
            q.setdefault("name", q["place"] if isinstance(q["place"], str) else "")
            if q.get("clock"):
                if not zone:
                    raise Wrong(f'pins: "{q["place"]}" has a clock but no time zone')
                a, b = (self.offset(zone, self.at_hour(out["clock"], q[k])) for k in ("at", "until"))
                if a != b:
                    raise Wrong(f'pins: in "{q["place"]}" the clocks change during the film')
                q["off"], q["zone"], q["midnight"] = a, zone, self.begins(zone) if self.day else 0
        out["parties"] = raw.get("parties", [])
        for i, q in enumerate(out["parties"]):
            *q["spot"], zone = self.place(q["place"], "parties")
            q.update(seed=i, size=q.get("size", 130), until=round(self.when(q["until"], "parties"), 3))
            if self.day and zone:                                    # nobody lets off fireworks before midnight: the first one opens in that very moment
                q.setdefault("early", 0 if "from" in q else .42)
                q["from"] = round(self.when(q["from"], "parties"), 3) if "from" in q else self.film_second(out["clock"], self.begins(zone))
                if self.at_hour(out["clock"], q["from"]) < self.begins(zone) - 1e-3:
                    raise Wrong(f'parties: at that moment it is not yet midnight in "{q["place"]}"')
            else:
                q["from"] = round(self.when(q["from"], "parties"), 3)
        out["counters"] = [self.moments(q, "counters", ("at", "until")) for q in raw.get("counters", [])]
        for q in out["counters"]:
            if not {"at", "until", "says"} <= set(q) or not {"since", "to"} & set(q):
                raise Wrong('counters: each one needs "at", "until", "says", and "since" (a moment) or "to" (a number)')
            if "since" in q:
                q["since"] = self.hour(q["since"], "counters")
        for kind, need in (("arcs", ("from", "to")), ("lines", ("path",)), ("areas", ("shapes",)), ("notes", ("spot", "says"))):
            out[kind] = [self.moments(q, kind, ("at", "until")) for q in raw.get(kind, [])]
            for q in out[kind]:
                if not {"at", "until", *need} <= set(q):
                    raise Wrong(f'{kind}: each one needs "at", "until", {", ".join(need)}')
                for k in ("from", "to", "spot"):
                    if k in q:
                        q[k] = list(self.place(q[k], kind)[:2])
        if len(out["areas"]) > 3 or len(raw.get("islands", [])) > 2:
            raise Wrong("at most 3 areas and 2 islands in one film")
        for q in raw.get("islands", []):
            if not {"at", "km", "is", "parts"} <= set(q) or q["is"] not in ("atoll", "volcano"):
                raise Wrong('islands: each one needs "at", "km", "parts" and "is": "atoll" or "volcano"')
        for k in ("islands", "clouds"):
            if k in raw:
                out[k] = raw[k]
        for k in ("light", "glow", "lamps", "edge", "exposure", "captionAt", "moon", "moonNear"):
            if k in raw:
                out[k] = self.rows(raw[k], k)
        self.judge(out)
        return out

    @staticmethod
    def at_hour(rows, t):
        """The real moment (hours) the picture shows at second t. The same curve as `glide` in lens.js."""
        if len(rows) < 2 or t <= rows[0][0]:
            return rows[0][1]
        if t >= rows[-1][0]:
            return rows[-1][1]
        i = max(j for j in range(len(rows) - 1) if t >= rows[j][0])

        def slope(j):
            if not 0 < j < len(rows) - 1:
                return 0
            s, e = ((rows[k + 1][1] - rows[k][1]) / (rows[k + 1][0] - rows[k][0]) for k in (j - 1, j))
            return 0 if s * e <= 0 else 2 * s * e / (s + e)
        (a, p), (b, q) = rows[i], rows[i + 1]
        u, d = (t - a) / (b - a), b - a
        h = u * u * (3 - 2 * u)
        return p * (1 - h) + q * h + d * (u * (1 - u) ** 2 * slope(i) - u * u * (1 - u) * slope(i + 1))

    def film_second(self, rows, hour):
        """The first second of the film that shows this moment"""
        t = 0.
        while t < self.seconds and self.at_hour(rows, t) < hour - 1e-4:
            t += 1 / 60
        return round(t, 3)

    def shown(self):
        """Every clock in the picture when its plate appears and when it goes: (from second, to second, place, zone, first reading, last reading)"""
        out = []
        for q in self.data["pins"]:
            if q.get("clock"):
                read = [(self.zero + timedelta(hours=self.at_hour(self.data["clock"], t))) for t in (q["at"], q["until"])]
                out.append((q["at"], q["until"], q["name"], q["zone"], *((m + timedelta(seconds=.5)).astimezone(ZoneInfo(q["zone"])).strftime("%H:%M %d %b %Y") for m in read)))
        return out

    def captions(self):
        """One or two words at a time, never across a comma or a full stop."""
        out, last = [], None
        for w in self.words:
            text = re.sub(r"[.,!?;:]+$", "", w["word"])
            if last and not last["shut"] and last["n"] < 2 and w["line"] == last["line"] and len(last["text"]) + len(text) < 13:
                last.update(text=f'{last["text"]} {text}', end=w["end"], n=last["n"] + 1, shut=text != w["word"])
            else:
                last = {"text": text, "at": w["at"], "end": w["end"], "n": 1, "line": w["line"], "shut": text != w["word"]}
                out.append(last)
        return [[c["at"] if i else 0, round(min(c["end"] + .35, n["at"] if n else 1e9), 3), c["text"]] for i, (c, n) in enumerate(zip(out, [*out[1:], None]))]

    def judge(self, out):
        """What a viewer would mind, said before anything is drawn."""
        n = len(self.words)
        if not 45 <= n <= 78:
            self.warnings.append(f"{n} spoken words: 50 to 70 carry 20 to 28 seconds best")
        if len(self.lines[0]["text"].split()) > 12:
            self.warnings.append("the first line is longer than 12 words: say the surprising thing at once")
        if re.search(r"\b(follow|subscribe|like and|comment)\b", " ".join(x["text"] for x in self.lines), re.I):
            self.warnings.append("the voice asks for something: this format just ends the thought")
        changes = {0., *(c["at"] for c in out["camera"]), *(q["at"] for k in ("pins", "counters", "arcs", "lines", "areas") for q in out[k]), *(q["from"] for q in out["parties"])}
        changes = sorted(c for c in changes if 0 <= c < self.seconds)
        for a, b in zip(changes, [*changes[1:], self.seconds]):
            if b - a > 3.2:
                self.warnings.append(f"nothing new between {a:.1f} and {b:.1f} s: turn the globe or show the next thing")
        low = out.get("captionAt", .735)
        for q in out["pins"]:
            if not isinstance(low, list) and abs(q["card"][1] - low) < .10:
                self.warnings.append(f'the plate "{q["name"]}" lies on the captions')
            if not .13 < q["card"][1] < .76:
                self.warnings.append(f'the plate "{q["name"]}" lies where the phone puts its own buttons')
        if out["camera"][0]["v"][2] > 30000:
            self.warnings.append("the first picture is far away: start close to the place")
        if not self.raw.get("facts"):
            self.warnings.append('no "facts": write down where each claim comes from before you publish it')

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
    p.add_argument("--cpu", action="store_true")
    a = p.parse_args()
    if a.ready:
        return ready()
    if not a.scene:
        p.error("which scene file?")
    a.w, a.h = map(int, a.size.split("x"))
    try:
        film = Film(a.scene, speak=not a.no_voice)
        moments = [film.when(x, "--stills") for x in a.stills.split(",")] if a.stills else []
    except Wrong as e:
        sys.exit(f"WRONG: {e}")
    if a.plan:
        for x in film.lines:
            print(f"{x['at']:5.2f} to {x['end']:5.2f}  {x['text']}")
        print(f"{film.seconds:.1f} seconds, {len(film.words)} words. Captions: " + " | ".join(c[2] for c in film.data["captions"]))
        for a, b, name, zone, x, y in film.shown():
            print(f"clock {a:5.2f} to {b:5.2f}  {name:18s} {zone:20s} {x}" + (f"  ->  {y}" if y != x else ""))
        print("\n".join(f"look at: {w}" for w in film.warnings) or "Ready.")
        return None
    if a.sound:
        sound.mix(film, a.sound)
        return print(a.sound)
    if a.sheet or moments:
        a.out = a.sheet or (a.out if a.out != "film.mp4" else "stills.jpg")
        return asyncio.run(stills(film, moments or [min(.02 + 2 * i, film.seconds - .05) for i in range(int(film.seconds / 2) + 1)], a))
    code = b"".join(f.read_bytes() for f in sorted((HERE.parent / "assets").glob("*.js*"))) + film.code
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
