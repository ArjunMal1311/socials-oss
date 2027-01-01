#!/usr/bin/env python3
"""Turn a script into a film of a clay character who says it.

    film.py --say "your words" --who maker --out film.mp4   # the short way: one character, no scene file
    film.py scene.json --plan                              # the words with their seconds, the check of the lips, and what a viewer would mind; draws nothing
    film.py scene.json --stills 0,exist,3:words+.4 --out look.jpg    # single moments on one picture; a moment is a second or a spoken word
    film.py scene.json --mouths look.jpg                   # the face at rest, m, f, o, a and ee
    film.py scene.json --out film.mp4                      # the film with voice and sound. Stopped half-way? Run it again, it goes on
    film.py --ready                                        # is everything here that it needs?

Times in a scene file are seconds, or words of the voice: "words", "words+0.3", "3:words" (in the 3rd line), "3:" (its start), "3:end", "end".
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
import mouth  # noqa: E402
import sound  # noqa: E402

ACTS = {"look": {"at", "to"}, "turn": {"at"}, "face": {"at"}, "shake": {"at"}, "hand": {"at", "until", "side"}, "pull": {"at", "until"}, "wink": {"at"}}
HOLDS = {None, "paper", "pencil", "spyglass", "cup"}
MOODS = {                                                                  # how a whole line is said
    "calm": {}, "dry": {"open": -.16, "brow": .15}, "warm": {"smile": .8, "squint": .4, "brow": .25}, "sly": {"smile": .6, "squint": .7, "frown": .25}, "proud": {"smile": .4, "brow": .5, "open": -.1},
    "wide": {"brow": .9, "open": .18}, "stern": {"frown": .9, "squint": .5}, "sad": {"worry": 1, "smile": -.5, "open": -.1},
}
CHANGE = .80                                                               # seconds in which one is pressed into the next


class Wrong(Exception):
    """Something in the scene file the user has to change."""


def plain(word):
    return re.sub(r"[^a-z0-9']", "", word.lower())


def known(kind):
    """The names of the ready-made characters or places, read from the drawing code."""
    text = (HERE.parent / "assets" / ("people.js" if kind == "PEOPLE" else "places.js")).read_text(encoding="utf-8")
    return re.findall(r"^  (\w+)(?:: \{|\()", text[text.index(f"const {kind} = {{"):].split("\n};")[0], re.M)


def voice_of(name):
    m = re.search(rf"^  {name}: \{{.*?voice: '(\w+)'(?:, speed: ([\d.]+))?", (HERE.parent / "assets" / "people.js").read_text(encoding="utf-8"), re.M)
    return (m.group(1), float(m.group(2) or 1)) if m else ("af_heart", 1.)


def home_of(name):
    m = re.search(rf"^  {name}: \{{.*?place: '(\w+)'", (HERE.parent / "assets" / "people.js").read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else "workshop"


class Film:
    """The scene file with every moment turned into seconds and every sound into a mouth."""

    def __init__(self, path, speak=True, raw=None):
        self.path = Path(path or "scene.json")
        if raw is None and not self.path.exists():
            self.path = HERE.parent / "examples" / f"{path}.json"
            if not self.path.exists():
                raise Wrong(f"there is no scene file {path}. Ready-made ones: {', '.join(sorted(p.stem for p in (HERE.parent / 'examples').glob('*.json')))}")
        self.raw = raw or json.loads(self.path.read_text(encoding="utf-8"))
        self.warnings, says = [], [s if isinstance(s, dict) else {"say": s} for s in self.raw.get("say", [])]
        if not says:
            raise Wrong('"say" is empty: write the words first')
        who = self.raw.get("who") or {"maker": {}}
        self.who, people, places = {}, known("PEOPLE"), known("PLACES")
        for k, w in who.items():
            w = {"is": k if k in people else "maker", **w}
            if w["is"] not in people:
                raise Wrong(f'who.{k}: there is no "{w["is"]}". There are {", ".join(people)}; everything about them can be changed here')
            w.setdefault("place", home_of(w["is"]))
            if w["place"] not in places:
                raise Wrong(f'who.{k}: there is no place "{w["place"]}". There are {", ".join(places)}')
            v, speed = voice_of(w["is"])
            self.who[k] = {"voice": v, "speed": speed, **w}
        first = next(iter(self.who))
        for i, s in enumerate(says):
            s.setdefault("who", says[i - 1]["who"] if i else first)
            if s["who"] not in self.who:
                raise Wrong(f'line {i + 1}: "who" has nobody called "{s["who"]}"')
            if s.get("mood", "calm") not in MOODS:
                raise Wrong(f'line {i + 1}: there is no mood "{s["mood"]}". There are {", ".join(MOODS)}')
        voice = self.raw.get("voice", {})
        jobs = [(s["say"], self.who[s["who"]]["voice"], self.who[s["who"]]["speed"] * s.get("speed", 1)) for s in says]
        spoken = sound.speak(jobs) if speak else [sound.guess(t) for t, *_ in jobs]
        self.lines, self.words, self.said, t = [], [], [], voice.get("start", .18)
        for i, (s, (wav, long, letters)) in enumerate(zip(says, spoken)):
            if i and s["who"] != says[i - 1]["who"]:
                t += max(0, CHANGE - says[i - 1].get("after", voice.get("pause", .26)))
            t += s.get("before", 0)
            self.lines.append({"text": s["say"], "at": round(t, 3), "end": round(t + long, 3), "wav": wav, "who": s["who"], "mood": s.get("mood", "calm"), "sounds": [[c, max(-.05, p), min(q, long), k] for c, p, q, k in mouth.sounds(letters) if p < long - .02]})
            for w, a, b in sound.words(s["say"], letters, long):
                self.words.append({"word": w, "line": i + 1, "at": round(t + a, 3), "end": round(t + b, 3)})
            t += long + s.get("after", voice.get("pause", .26))
        self.seconds = round(float(self.raw.get("seconds") or t - says[-1].get("after", voice.get("pause", .26)) + voice.get("tail", 1.0)), 3)
        self.data = self.numbers()

    # ---- when
    def when(self, v, where=""):
        if isinstance(v, (int, float)) or re.fullmatch(r"\s*\d*\.?\d+\s*", str(v)):
            return float(v)
        m = re.fullmatch(r"\s*(?:(\d+):)?\s*([A-Za-z0-9']*)\s*([+-]\s*[\d.]+)?\s*", str(v))
        if not m:
            raise Wrong(f'{where}: "{v}" is not a moment. Use seconds, or a spoken word like "coffee+0.3" or "5:lets"')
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

    # ---- the mouth
    def talk(self):
        """The mouth of the whole film, a hundredth of a second at a time, and how late the lips are at each m, b and p."""
        rest = [round(q, 3) for q in mouth.REST]
        rows, self.lips = [rest] * (int(self.seconds * mouth.RATE) + 3), []
        for x in self.lines:
            dip, loud = sound.ears(x["wav"])
            part = mouth.curve(x["sounds"], x["end"] - x["at"], loud, dip)
            a = round(x["at"] * mouth.RATE)
            rows[a:a + len(part)] = part[:len(rows) - a]
            self.lips += mouth.late(x["sounds"], part, dip, x["at"])
            for k in range(1, 13):                                         # into the line and out of it without a jump
                for i, end in ((a - k, part[0]), (a + len(part) - 1 + k, part[-1])):
                    if 0 <= i < len(rows):
                        f = mouth.ramp(1 - k / 13)
                        rows[i] = [round(p + (q - p) * f, 3) for p, q in zip(rest, end)]
        return rows

    # ---- what
    def numbers(self):
        raw, acts = copy.deepcopy(self.raw), copy.deepcopy(self.raw.get("acts", []))
        for i, a in enumerate(acts):
            kind, where = a.get("do"), f"acts[{i}] ({a.get('do')})"
            if kind not in ACTS:
                raise Wrong(f'{where}: there is no such act. There are {", ".join(sorted(ACTS))}')
            if ACTS[kind] - set(a):
                raise Wrong(f'{where}: "{sorted(ACTS[kind] - set(a))[0]}" is missing')
            if "who" in a and a["who"] not in self.who:
                raise Wrong(f'{where}: "who" has nobody called "{a["who"]}"')
            if a.get("hold") not in HOLDS:
                raise Wrong(f'{where}: nobody can hold "{a["hold"]}". There are {", ".join(sorted(x for x in HOLDS if x))}')
            for k in ("at", "until"):
                if k in a:
                    a[k] = round(self.when(a[k], where), 3)
            if "words" in a:                                             # a page that is typed on while the words are said
                a["words"] = [[round(self.when(w[0], where), 3), w[1]] for w in a["words"]]
            if a.get("until", 1e9) <= a["at"]:
                raise Wrong(f'{where}: it ends before it starts')
        smile = [[0, 0]]
        for x in self.lines:                                               # the mood of a line is a face for as long as it is said
            m = MOODS[x["mood"]]
            if any(k != "smile" for k in m):
                acts.append({"do": "face", "who": x["who"], "at": max(0, round(x["at"] - .12, 3)), "until": round(x["end"] + .15, 3), **{k: v for k, v in m.items() if k != "smile"}})
            a, b = max(smile[-1][0] + .02, x["at"] - .1), x["end"] + .1
            smile += [[round(a + .15, 3), m.get("smile", 0)], [round(max(a + .2, b), 3), m.get("smile", 0)]]
        turns = []
        for x in self.lines:
            if turns and turns[-1][2] == x["who"]:
                turns[-1][1] = x["end"]
            else:
                turns.append([x["at"], x["end"], x["who"]])
        for p, q in zip(turns, turns[1:]):
            p[1], q[0] = round(p[1] + .02, 3), round(q[0] - .04, 3)
        turns[0][0], turns[-1][1] = 0, self.seconds
        cam = []
        for i, c in enumerate(raw.get("camera") or [{"at": 0, "from": [.14, -.05, 10.6], "to": [0, -.40, 0]}, {"at": "end", "from": [-.12, -.05, 9.6], "to": [0, -.34, 0]}]):
            far = math.dist(c["from"], c["to"])
            cam.append({"at": round(self.when(c["at"], f"camera[{i}]"), 3), "v": [*c["from"], *c["to"], c.get("fov", 27), c.get("focus", far - .75), c.get("lens", .085)]})
        if [c["at"] for c in cam] != sorted(c["at"] for c in cam):
            raise Wrong("camera: the rows are not in order of time")
        beats = [[round(x["at"] + s[1] + .04, 3), round(.5 + .5 * (n % 2), 2)] for x in self.lines for n, s in enumerate(q for q in x["sounds"] if q[3])]
        blinks, t = [], .9
        ends = [x["end"] + .05 for x in self.lines[:-1]]
        while t < self.seconds - .3:                                       # between two lines, and at least every 3.4 seconds
            near = [e for e in ends if t - 1.2 < e < t + 1.4]
            t = near[0] if near else t
            blinks.append(round(t, 3))
            t += 2.3 + 1.1 * ((len(blinks) * .618) % 1)
        out = {"who": self.who, "acts": acts, "camera": cam, "captions": self.captions(), "seconds": self.seconds, "turns": turns, "mouth": self.talk(), "rate": mouth.RATE, "smile": smile, "beats": beats, "blinks": blinks, "paper": raw.get("paper") or [x["text"] for x in self.lines]}
        for k in ("places", "quiet"):
            if k in raw:
                out[k] = raw[k]
        if "captionAt" in raw:
            out["captionAt"] = self.rows(raw["captionAt"], "captionAt")
        self.judge(out)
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
        for c, t, off in self.lips:
            if off > .06:
                self.warnings.append(f'the lips are open at the "{c}" at {t:.2f} s, {off * 1000:.0f} thousandths off')
        if self.seconds > 62:
            self.warnings.append(f"{self.seconds:.0f} seconds: one face holds for a minute at most")
        if len(self.lines[0]["text"].split()) > 12:
            self.warnings.append("the first line is longer than 12 words: say the surprising thing at once")
        changes = {0., *(c["at"] for c in out["camera"]), *(a["at"] for a in out["acts"]), *(a.get("until", 0) for a in out["acts"]), *(q for t in out["turns"] for q in t[:2])}
        changes = sorted(c for c in changes if 0 <= c < self.seconds)
        for a, b in zip(changes, [*changes[1:], self.seconds]):
            if b - a > 4:
                self.warnings.append(f"nothing new between {a:.1f} and {b:.1f} s: a hand, a look, another mood")

    def for_page(self, w, h, samples):
        return {**self.data, "w": w, "h": h, "samples": samples}


# ---- drawing

MOUTHS = {"rest": {}, "m": {"press": 1, "jaw": .04}, "f": {"tuck": 1, "gap": .24, "jaw": .10, "teeth": .7}, "o": {"round": .92, "wide": -.70, "gap": .50, "jaw": .42}, "a": {"jaw": .95, "gap": 1.0, "wide": .06, "teeth": .2}, "ee": {"wide": .95, "gap": .32, "jaw": .13, "teeth": .7, "tongue": .3}}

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


async def stills(film, times, a, columns=6, mouths=None):
    from PIL import Image
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b, pg, said = await page(p, film.for_page(a.w, a.h, a.samples), a.cpu)
        shots = []
        for i, t in enumerate(times):
            if mouths:
                await pg.evaluate("m => force(m)", MOUTHS[mouths[i]])
            shots.append(Image.open(io.BytesIO(base64.b64decode(await pg.evaluate("t => frame(t)", t)))))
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
    print(json.dumps({"ready": all(v for k, v in have.items()), **have}, indent=1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("scene", nargs="?")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--say", help="the words, instead of a scene file")
    p.add_argument("--who", default="maker", help="who says them: " + ", ".join(known("PEOPLE")))
    p.add_argument("--place", help="where: " + ", ".join(known("PLACES")))
    p.add_argument("--stills")
    p.add_argument("--mouths", metavar="JPG", help="the face at rest, m, f, o, a and ee")
    p.add_argument("--sheet")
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
    if not a.scene and not a.say:
        p.error("which scene file? Or --say \"your words\"")
    a.w, a.h = map(int, a.size.split("x"))
    try:
        raw = {"who": {a.who: {"place": a.place} if a.place else {}}, "say": [x for x in re.split(r"(?<=[.!?])\s+", a.say.strip()) if x]} if a.say else None
        film = Film(a.scene, speak=not a.no_voice, raw=raw)
        moments = [film.when(x, "--stills") for x in a.stills.split(",")] if a.stills else []
    except Wrong as e:
        sys.exit(f"WRONG: {e}")
    if a.plan:
        for x in film.lines:
            print(f"{x['at']:5.2f} to {x['end']:5.2f}  {x['text']}")
        print(f"{film.seconds:.1f} seconds, {len(film.words)} words. Captions: " + " | ".join(c[2] for c in film.data["captions"]))
        print(f"{len(film.lips)} times m, b or p: the lips are shut at most {max([x[2] for x in film.lips], default=0) * 1000:.0f} thousandths of a second away from it")
        print("\n".join(f"look at: {w}" for w in film.warnings) or "Ready.")
        return None
    if a.sound:
        sound.mix(film, a.sound)
        return print(a.sound)
    if a.mouths:
        a.out = a.mouths
        film.data["quiet"] = True
        at = moments[0] if moments else .1
        return asyncio.run(stills(film, [at] * len(MOUTHS), a, mouths=list(MOUTHS)))
    if a.sheet or moments:
        a.out = a.sheet or (a.out if a.out != "film.mp4" else "stills.jpg")
        return asyncio.run(stills(film, moments or [min(.02 + i, film.seconds - .05) for i in range(int(film.seconds) + 1)], a))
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
