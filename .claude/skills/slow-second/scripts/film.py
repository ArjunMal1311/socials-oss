#!/usr/bin/env python3
"""Turn something that is over in a blink into a film: stretched to 20 seconds, with a clock that counts its real milliseconds, and once at real speed.

    film.py scene.json --plan                              # the words with their seconds, and what is wrong; draws nothing
    film.py scene.json --stills 0,cracks,kicks+.4 --out look.jpg    # single moments on one picture; a moment is a second or a spoken word
    film.py scene.json --sheet look.jpg                    # one picture every 2 seconds (--every .5 for a closer look)
    film.py scene.json --out film.mp4                      # the film with voice and sound. Stopped half-way? Run it again, it goes on
    film.py --ready                                        # is everything here that it needs?

Times in a scene file are seconds, or words of the voice: "crack", "crack+0.3", "5:lets" (in the 5th line), "5:" (its start), "5:end", "end".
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


class Wrong(Exception):
    """Something in the scene file the user has to change."""


def plain(word):
    return re.sub(r"[^a-z0-9']", "", word.lower())


def glide(rows, t):
    """The same smooth line through [second, value] as in assets/lens.js, so the clock can be checked before anything is drawn."""
    if len(rows) < 2:
        return rows[0][1]
    i = 0
    while i < len(rows) - 2 and t >= rows[i + 1][0]:
        i += 1
    (a, p), (b, q) = rows[i], rows[i + 1]
    d, u = b - a, min(1, max(0, (t - a) / (b - a)))

    def slope(j):
        if not 0 < j < len(rows) - 1:
            return 0
        s, e = (rows[j][1] - rows[j - 1][1]) / (rows[j][0] - rows[j - 1][0]), (rows[j + 1][1] - rows[j][1]) / (rows[j + 1][0] - rows[j][0])
        return 0 if s * e <= 0 else 2 * s * e / (s + e)
    h = u * u * (3 - 2 * u)
    return p * (1 - h) + q * h + d * (u * (1 - u) ** 2 * slope(i) - u * u * (1 - u) * slope(i + 1))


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
        self.spoken = sound.speak([s["say"] for s in says], voice, self.path.parent) if speak else [(None, .30 * len(s["say"].split()) + .25) for s in says]
        self.lines, self.words, t = [], [], voice.get("start", .12)
        for i, (s, (wav, long)) in enumerate(zip(says, self.spoken)):
            t += s.get("before", 0)
            self.lines.append({"text": s["say"], "at": round(t, 3), "end": round(t + long, 3), "wav": wav})
            for w, a, b in sound.words(s["say"], wav, long):
                self.words.append({"word": w, "line": i + 1, "at": round(t + a, 3), "end": round(t + b, 3)})
            t += long + s.get("after", voice.get("pause", .25))
        self.seconds = round(float(self.raw.get("seconds") or t + voice.get("tail", 1.6)), 3)
        self.data = self.numbers()

    # ---- when
    def when(self, v, where=""):
        if isinstance(v, (int, float)) or re.fullmatch(r"\s*\d*\.?\d+\s*", str(v)):
            return float(v)
        m = re.fullmatch(r"\s*(?:(\d+):)?\s*([A-Za-z0-9']*)\s*([+-]\s*[\d.]+)?\s*", str(v))
        if not m:
            raise Wrong(f'{where}: "{v}" is not a moment. Use seconds, or a spoken word like "crack+0.3" or "5:lets"')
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
        if not (isinstance(v, list) and v and isinstance(v[0], list)):
            return v
        out = [[round(self.when(q[0], where), 3), *q[1:]] for q in v]
        for (a, *_), (b, *_), (say, *_) in zip(out, out[1:], v[1:]):
            if b <= a:
                raise Wrong(f'{where}: the row at "{say}" ({b:.2f} s) comes before the row above it ({a:.2f} s)')
        return out

    # ---- what
    def numbers(self):
        raw = copy.deepcopy(self.raw)
        if "is" not in raw.get("subject", {}):
            raise Wrong('"subject" needs "is": the name of the model that goes through the blink')
        subject = raw["subject"]
        if "see" in subject:
            subject["see"] = self.rows(subject["see"], "see")
        clock = self.rows(raw.get("clock", []), "clock")
        if len(clock) < 2:
            raise Wrong('"clock" is empty: rows of [when in the film, milliseconds of the blink]')
        real = []
        for q in raw.get("real", []):
            a = round(self.when(q["at"], "real"), 3)
            real.append({"at": a, "from": q.get("from", 0), "to": q["to"], "until": round(self.when(q.get("until", "end+1"), "real"), 3)})
        out = {"subject": subject, "place": raw.get("place", {}), "clock": clock, "real": real, "marks": self.marks(raw), "captions": self.captions(), "seconds": self.seconds, "dial": raw.get("dial", {})}
        if isinstance(out["dial"].get("on"), list):
            out["dial"]["on"] = self.rows(out["dial"]["on"], "dial")
        cam = []
        for i, c in enumerate(raw.get("camera", [])):
            cam.append({"at": round(self.when(c["at"], f"camera[{i}]"), 3), "cut": bool(c.get("cut")) or i == 0, "round": c["round"], "up": c["up"], "far": c["far"], "look": c.get("look", [0, 0, 0]), "fov": c.get("fov", 34),
                        "lens": c.get("lens", round(c["far"] * .020, 4)), "follow": c.get("follow", 1), "roll": c.get("roll", 0)})
        if not cam:
            raise Wrong('"camera" is empty')
        if any(b["at"] <= a["at"] for a, b in zip(cam, cam[1:])):
            raise Wrong("camera: the rows are not in order of time")
        out["camera"] = cam
        if raw.get("models"):
            f = (self.path.parent / raw["models"]).resolve()
            if not f.exists():
                raise Wrong(f'"models": there is no file {f}')
            out["models"] = f.as_uri()
            self.model_code = f.read_bytes()
        for k in ("shakes", "notes", "sounds"):
            out[k] = raw.get(k, [])
            for q in out[k]:
                for m in ("at", "until"):
                    if m in q:
                        q[m] = round(self.when(q[m], k), 3)
        out["light"], out["captionAt"] = self.rows(raw.get("light", 1), "light"), self.rows(raw.get("captionAt", .80), "captionAt")
        self.judge(out)
        return out

    def marks(self, raw):
        """The moments on the clock. Each one needs two sources, or it does not get on the clock."""
        facts = {f.get("id"): f for f in raw.get("facts", [])}
        out = []
        for m in raw.get("marks", []):
            f = facts.get(m.get("fact"))
            if not f or len(set(f.get("sources", []))) < 2:
                raise Wrong(f'marks: {m["ms"]} ms has no fact with two sources. The clock shows only times somebody measured')
            if f.get("ms") != m["ms"]:
                raise Wrong(f'marks: the clock says {m["ms"]} ms, the fact "{m["fact"]}" says {f.get("ms")} ms')
            out.append({"ms": m["ms"], "says": m.get("says", ""), **({"until": m["until"]} if "until" in m else {}), **({"word": m["word"], "at": round(self.when(m["word"], "marks"), 3)} if "word" in m else {})})
        if not out:
            raise Wrong('"marks" is empty: which measured moments does the clock pass?')
        return out

    def blink(self, t, data=None):
        """The clock at second t of the film, in milliseconds."""
        d = data or self.data
        for r in d["real"]:
            if r["at"] <= t < r["until"]:
                return min(r["to"], r["from"] + (t - r["at"]) * 1000)
        return glide([r for r in d["clock"] if not any(q["at"] < r[0] < q["until"] for q in d["real"])], t)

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
        if not 40 <= n <= 85:
            self.warnings.append(f"{n} spoken words: 50 to 70 carry 20 to 30 seconds best")
        if len(self.lines[0]["text"].split()) > 10:
            self.warnings.append("the first line is longer than 10 words: say the surprising thing at once")
        if re.search(r"\b(follow|subscribe|like and|comment)\b", " ".join(x["text"] for x in self.lines), re.I):
            self.warnings.append("the voice asks for something: this format just ends the thought")
        for m in out["marks"]:
            if "at" in m:
                shown = self.blink(m["at"], out)
                # a word may come a breath before or after its picture, not more
                early, late = self.blink(m["at"] - .30, out), self.blink(m["at"] + .45, out)
                if not min(early, late) - .05 <= m["ms"] <= max(early, late) + .05:
                    self.warnings.append(f'the voice says "{m["word"]}" when the clock shows {shown:.1f} ms, but that happens at {m["ms"]} ms')
        if not out["real"]:
            self.warnings.append('no "real": the film never shows it once at real speed, and that is the joke')
        changes = sorted({0., self.seconds, *(c["at"] for c in out["camera"]), *(m["at"] for m in out["marks"] if "at" in m), *(q["at"] for q in out["notes"]), *(r["at"] for r in out["real"])})
        for a, b in zip(changes, changes[1:]):
            if b - a > 4:
                self.warnings.append(f"nothing new between {a:.1f} and {b:.1f} s: move the camera or pass a mark")
        for f in self.raw.get("facts", []):
            if len(set(f.get("sources", []))) < 2:
                self.warnings.append(f'the fact "{f.get("id") or f.get("claim")}" has fewer than two sources: find one more or leave it out')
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
    return "Something could not be drawn, so it is missing from the picture: " + " | ".join(list(dict.fromkeys(lines))[:6] or [said[0][:600]])


async def stills(film, times, a, columns=8):
    from PIL import Image
    from playwright.async_api import async_playwright
    t0 = time.time()
    async with async_playwright() as p:
        b, pg, said = await page(p, film.for_page(a.w, a.h, a.samples), a.cpu)
        shots = []
        for t in times:
            shots.append(Image.open(io.BytesIO(base64.b64decode(await pg.evaluate("t => frame(t)", t)))))
            if undrawn(said):
                sys.exit(undrawn(said))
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
    print(a.out, " ".join(f"{t:.1f}" for t in times), f"in {time.time() - t0:.0f} s")


async def render(film, a, parts, limit):
    """Pieces of 2 seconds, each its own file, so a stopped film goes on where it was."""
    from playwright.async_api import async_playwright
    n, long = round(film.seconds * a.fps), 2 * a.fps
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
            each, left = (time.time() - t0) / done, sum(min(long, n - q) for q in todo if q > i)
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
    p.add_argument("--every", type=float, default=2, help="with --sheet: seconds between two pictures")
    p.add_argument("--ready", action="store_true")
    p.add_argument("--out", default="film.mp4")
    p.add_argument("--sound", metavar="WAV", help="only the sound")
    p.add_argument("--size", default="1080x1920")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--samples", type=int, default=24, help="light samples in each picture: 8 is a sketch, 24 is clean")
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
        print("the clock: " + ", ".join(f"{t:.1f} s = {film.blink(t):.1f} ms" for t in (i * film.seconds / 12 for i in range(13))))
        print(f"{film.seconds:.1f} seconds, {len(film.words)} words. Captions: " + " | ".join(c[2] for c in film.data["captions"]))
        print("\n".join(f"look at: {w}" for w in film.warnings) or "Ready.")
        return None
    if a.sound:
        sound.mix(film, a.sound)
        return print(a.sound)
    if a.sheet or moments:
        a.out = a.sheet or (a.out if a.out != "film.mp4" else "stills.jpg")
        return asyncio.run(stills(film, moments or [min(.02 + a.every * i, film.seconds - .05) for i in range(math.ceil(film.seconds / a.every))], a))
    code = b"".join(f.read_bytes() for f in sorted((HERE.parent / "assets").rglob("*.js"))) + getattr(film, "model_code", b"")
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
