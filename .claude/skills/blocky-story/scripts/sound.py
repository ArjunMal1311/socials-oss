"""The sound of a blocky-story film, all made on this computer: the voice, and noises and music worked out from what happens in the shots.

Voice: Kokoro (Apache 2.0, 340 MB once: `python3 scripts/sound.py --get-voice`), or any recording of the whole story ("voice": {"file": "me.wav"}).
Long pauses are cut short and the pace is brought to "pace" words a minute. No samples, no licences.
"""
import difflib
import hashlib
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "blocky-story"
R = 48000
FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
FROM = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"


# ---- the voice

def model():
    kit = Path(__file__).resolve().parents[3] / "kit" / "models"
    for d in (Path(os.environ.get("KOKORO_DIR", "/none")), CACHE / "kokoro", CACHE.parent / "tiny-crew" / "kokoro", CACHE.parent / "launch-film" / "kokoro", kit):
        if all((d / f).exists() for f in FILES):
            return [str(d / f) for f in FILES]
    hf = CACHE.parent / "hyperframes" / "tts"
    pair = [hf / "models" / FILES[0], hf / "voices" / FILES[1]]
    return [str(p) for p in pair] if all(p.exists() for p in pair) else None


def has(package):
    try:
        __import__(package)
        return True
    except ImportError:
        return False


def ready():
    return {"voice": bool(has("kokoro_onnx") and model()), "exact word times": has("faster_whisper")}


def get_voice():
    import urllib.request
    (CACHE / "kokoro").mkdir(parents=True, exist_ok=True)
    for f in FILES:
        to = CACHE / "kokoro" / f
        if not to.exists():
            print(f"downloading {f}", flush=True)
            urllib.request.urlretrieve(FROM + f, to.with_suffix(".part"))
            to.with_suffix(".part").rename(to)
    print("voice is ready")


def load(f, rate=R):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<f4").astype(np.float64)


def save(f, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(f), "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else 2)
        w.setsampwidth(2)
        w.setframerate(R)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def tight(x, keep=.2):
    """Pauses longer than keep are cut to keep; silence at both ends goes."""
    n = R // 100
    e = np.sqrt(np.convolve((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1), np.ones(3) / 3, "same"))
    loud = e > np.percentile(e, 95) * .045
    if not loud.any():
        return x
    first, last = np.flatnonzero(loud)[[0, -1]]
    parts, i, most = [], int(first), int(keep * R)
    while i <= last:
        j = i
        while j <= last and loud[j] == loud[i]:
            j += 1
        piece = x[i * n:j * n].copy()
        if not loud[i] and len(piece) > most:                                         # keep the tail of one word and the breath before the next
            h, f = most // 2, R // 200
            a, b = piece[:h].copy(), piece[-h:].copy()
            a[-f:] *= np.linspace(1, 0, f)
            b[:f] *= np.linspace(0, 1, f)
            piece = np.concatenate([a, b])
        parts.append(piece)
        i = j
    return np.concatenate([x[max(0, first - 3) * n:first * n], *parts, x[(last + 1) * n:(last + 9) * n]])


def told(says, v, folder):
    """-> the finished voice (a wav), its words [{word, line, at, end}], seconds"""
    store = CACHE / "voice"
    store.mkdir(parents=True, exist_ok=True)
    keep, pace, start = v.get("pause", .2), v.get("pace", 205), v.get("start", .1)
    if v.get("file"):
        f = Path(v["file"]) if Path(v["file"]).is_absolute() else folder / v["file"]
        mark = hashlib.sha1(f.read_bytes()).hexdigest()
    else:
        mark = f"{v.get('name', 'am_puck')}|{v.get('speed', 1.12)}"
    to = store / (hashlib.sha1(f"3|{mark}|{keep}|{pace}|{says}".encode()).hexdigest()[:16] + ".wav")
    if not to.exists():
        if v.get("file"):
            x = tight(load(f), keep)
        else:
            if not has("kokoro_onnx") or not model():
                sys.exit("There is no voice yet. Add --with kokoro-onnx to uv run and get the model once (340 MB) with: python3 scripts/sound.py --get-voice. Or use --voice <a recording>, or --no-voice for a first look.")
            import kokoro_onnx
            k, name, out = kokoro_onnx.Kokoro(*model()), v.get("name", "am_puck"), []
            for s in says:
                y, rate = k.create(s, voice=name, speed=v.get("speed", 1.12), lang="en-gb" if name[0] == "b" else "en-us")
                y = np.interp(np.arange(0, len(y), rate / R), np.arange(len(y)), y)
                out += [tight(y, keep), np.zeros(int(keep * R))]
            x = np.concatenate(out)
        n = sum(len(s.split()) for s in says)
        tempo = float(np.clip(pace / (n / (len(x) / R) * 60), 1, 1.3)) if pace else 1.0
        raw = to.with_suffix(".raw.wav")
        save(raw, np.concatenate([np.zeros(int(start * R)), x / (np.abs(x).max() + 1e-9) * .8, np.zeros(R // 5)]))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"atempo={tempo:.4f},highpass=f=80,equalizer=f=3200:t=q:w=1:g=2,loudnorm=I=-17:TP=-2:LRA=8", "-ar", str(R), "-ac", "1", str(to)], check=True)
        raw.unlink()
    x = load(to)
    return str(to), align(says, to, len(x) / R, start), len(x) / R


def guessed(says, v):
    """Times without a voice: about 205 words a minute, longer words take longer."""
    out, t = [], v.get("start", .1)
    for i, s in enumerate(says):
        for w in s.split():
            d = .13 + .036 * len(re.sub(r"\W", "", w))
            out.append({"word": w, "line": i + 1, "at": round(t, 3), "end": round(t + d, 3)})
            t += d + (.2 if w[-1] in ".?!" else .1 if w[-1] in ",:;" else 0)
    return out, t


def hear(wav):
    """What a speech recogniser hears, with times. None when there is none on this computer (nothing is downloaded for it)."""
    store = Path(wav).with_suffix(".words")
    if store.exists():
        return [(a, float(b), float(c)) for a, b, c in (x.split("\t") for x in store.read_text(encoding="utf-8").splitlines())]
    if not has("faster_whisper"):
        return None
    from faster_whisper import WhisperModel
    for name in (os.environ.get("WHISPER_MODEL"), "small.en", "small", "base.en", "base"):
        try:
            ear = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True) if name else None
        except Exception:
            ear = None
        if ear:
            got = [(w.word.strip(), w.start, w.end) for s in ear.transcribe(load(wav, 16000).astype(np.float32), language="en", word_timestamps=True)[0] for w in s.words]
            store.write_text("\n".join(f"{a}\t{b:.3f}\t{c:.3f}" for a, b, c in got), encoding="utf-8")
            return got
    return None


def align(says, wav, long, start):
    say = [(w, i + 1) for i, s in enumerate(says) for w in s.split()]
    weight = [len(re.sub(r"\W", "", w)) + 1.6 + (3 if w[-1] in ".?!" else 0) for w, _ in say]
    total, at, out = sum(weight), 0., []
    for (w, i), k in zip(say, weight):
        out.append([w, i, start + at / total * (long - start), start + (at + k) / total * (long - start)])
        at += k
    ear, norm, sure = hear(wav), lambda w: re.sub(r"[^a-z0-9]", "", w.lower()), set()                              # noqa: E731
    if ear:
        for tag, a, b, c, _ in difflib.SequenceMatcher(None, [norm(w) for w, _ in say], [norm(e[0]) for e in ear], autojunk=False).get_opcodes():
            if tag == "equal":
                for k in range(b - a):
                    out[a + k][2:] = [ear[c + k][1], ear[c + k][2]]
                    sure.add(a + k)
        k = 0
        while k < len(out):                                                            # words it did not catch share the room between their neighbours
            if k in sure:
                k += 1
                continue
            j = k
            while j < len(out) and j not in sure:
                j += 1
            a, b = out[k - 1][3] if k else start, out[j][2] if j < len(out) else long
            for q in range(k, j):
                out[q][2:] = [a + (b - a) * (q - k) / (j - k), a + (b - a) * (q - k + 1) / (j - k)]
            k = j
    for a, b in zip(out, out[1:]):
        b[2] = max(b[2], a[2] + .05)
        a[3] = min(max(a[3], a[2] + .06), b[2] + .02)
    return [{"word": w, "line": i, "at": round(a, 3), "end": round(b, 3)} for w, i, a, b in out]


# ---- noises, from maths

rg = np.random.default_rng(5)


def T(d):
    return np.arange(int(d * R)) / R


def env(d, a, k):
    t = T(d)
    return np.minimum(1, t / a) * np.exp(-np.maximum(0, t - a) * k)


def band(x, lo, hi):
    X, f = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / R)
    return np.fft.irfft(X / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4), len(x))


def hiss(d, lo, hi):
    return band(rg.standard_normal(int(d * R)), lo, hi)


def tone(f, d):
    return np.sin(2 * np.pi * np.cumsum(np.broadcast_to(f, int(d * R))) / R)


def bump(d, p=.5):
    return np.sin(np.pi * np.linspace(0, 1, int(d * R)) ** p) ** 2


def bell(f, d=1.4, bright=2):
    t = T(d)
    return np.sin(2 * np.pi * f * t + bright * np.exp(-t * 7) * np.sin(2 * np.pi * f * 3.5 * t)) * np.exp(-t * 3.2) * np.minimum(1, t / .002)


def pluck(f, d=.5):
    t = T(d)
    return sum(np.sin(2 * np.pi * f * k * t) / k ** 1.5 * np.exp(-t * (6 + 2.4 * k)) for k in range(1, 7)) * np.minimum(1, t / .003)


def noise(name):
    if name == "whoosh":
        return hiss(.42, 380, 3200) * bump(.42, .7) * 1.6
    if name == "slash":
        return hiss(.38, 1200, 9000) * bump(.38, .45) * 1.8 + tone(np.linspace(2400, 500, int(.38 * R)), .38) * bump(.38, .4) * .12
    if name == "boom":
        return tone(42 + 120 * np.exp(-T(1.5) * 14), 1.5) * env(1.5, .003, 3.4) + hiss(1.5, 120, 2600) * env(1.5, .002, 5) * 1.1
    if name == "steel":                                                                # a blade that breaks: a bright knock, then pieces
        o = np.zeros(int(1.5 * R))
        for f, g in ((1870, .5), (2963, .4), (4410, .3), (6120, .22)):
            o += tone(f, 1.5) * env(1.5, .001, 7 + f / 900) * g
        o[:int(.12 * R)] += hiss(.12, 900, 9000) * env(.12, .001, 40) * 1.6
        for _ in range(16):
            k = int(rg.uniform(.12, 1.0) * R)
            b = bell(rg.uniform(2600, 6400), .35, 1) * rg.uniform(.08, .28)
            o[k:k + len(b)] += b[:len(o) - k]
        return o
    if name == "sparkle":
        o = np.zeros(int(1.6 * R))
        for _ in range(22):
            k = int(rg.uniform(0, 1.1) * R)
            b = bell(rg.choice([1318.5, 1568, 1975.5, 2349.3, 2637]) * rg.choice([1, 2]), .45, 1) * rg.uniform(.06, .22)
            o[k:k + len(b)] += b[:len(o) - k]
        return o
    if name == "zap":
        t = T(.5)
        return hiss(.5, 1500, 9000) * (np.abs(band(rg.standard_normal(len(t)), 20, 90)) * 6).clip(0, 1) * np.exp(-t * 4) * 1.2 + np.sign(np.sin(2 * np.pi * 118 * t)) * np.exp(-t * 6) * .10
    if name == "swish":
        return hiss(.24, 1800, 8000) * bump(.24, .6) * 1.3
    if name == "roar":
        t = T(1.5)
        f = 74 + 26 * np.sin(np.pi * t / 1.5) + 7 * np.sin(2 * np.pi * 23 * t)
        x = sum(np.sin(2 * np.pi * np.cumsum(f * k) / R + k) / k ** .7 for k in range(1, 16))
        return band(np.tanh(x * 1.3), 130, 2200) * bump(1.5, .55) * .8 + hiss(1.5, 300, 1800) * bump(1.5, .6) * .7
    if name == "step":
        return tone(60 + 70 * np.exp(-T(.5) * 30), .5) * env(.5, .002, 9) + hiss(.5, 200, 1500) * env(.5, .001, 16) * .9
    raise SystemExit(f"no sound called {name}")


def put(o, t, x, g=1., pan=0.):
    i = int(t * R)
    if i < 0:
        x, i = x[-i:], 0
    if i < len(o):
        x = x[:len(o) - i]
        o[i:i + len(x), 0] += g * x * np.sqrt((1 - pan) / 2) * 1.414
        o[i:i + len(x), 1] += g * x * np.sqrt((1 + pan) / 2) * 1.414


def fire(d):
    x = hiss(d, 250, 1600) * .35
    for _ in range(int(d * 26)):
        k = int(rg.uniform(0, max(.01, d - .03)) * R)
        room = len(x[k:k + 900])
        x[k:k + 900] += hiss(.02, 1500, 9000)[:room] * np.exp(-np.arange(room) / 160) * rg.uniform(.3, 1.4)
    return x


AIR = {   # what one hears in a place when nothing happens
    "hall": lambda d: hiss(d, 120, 700) * .5 + tone(110, d) * .05 + tone(164.8, d) * .04,
    "ranks": lambda d: hiss(d, 150, 900) * .35 + tone(146.8, d) * .05,
    "rule": lambda d: hiss(d, 120, 600) * .5 + tone(98, d) * .08,
    "street": lambda d: hiss(d, 500, 3000) * .22,
    "school": lambda d: hiss(d, 300, 2400) * .32,
    "room": lambda d: hiss(d, 200, 900) * .18,
    "gate": lambda d: hiss(d, 140, 900) * (1 + .5 * np.sin(2 * np.pi * .7 * T(d))) * .8}
CHORDS = [(220., 261.63, 329.63), (174.61, 220., 261.63), (196., 246.94, 293.66), (164.81, 207.65, 246.94)]                # A minor, F, G, E
FORCE = {"hall": .8, "ranks": .8, "rule": .55, "street": 1., "school": 1., "room": .45, "gate": 1.35}


def music(d, shots):
    """A quick pulse: plucks, a soft bass and a light beat. It thins out where the picture is quiet and is strongest at the gate."""
    o, beat = np.zeros((int(d * R) + R, 2)), .5
    kick = tone(48 + 150 * np.exp(-T(.24) * 40), .24) * env(.24, .002, 15)
    hat, clap = hiss(.05, 6000, 15000) * env(.05, .001, 90), hiss(.16, 900, 5000) * env(.16, .001, 26)
    for i in range(int(d / (beat / 2))):
        t, c = i * beat / 2, CHORDS[int(i / 16) % 4]
        k = FORCE[next((s["place"] for s in reversed(shots) if t >= s["at"]), shots[0]["place"])]
        put(o, t, pluck(c[[0, 2, 1, 2, 0, 1, 2, 1][i % 8]] * 2, .4), .13 * k, .3 * (-1) ** i)
        if i % 8 == 0:
            put(o, t, band(sum(tone(f, beat * 4.2) for f in c) * bump(beat * 4.2, .4), 180, 1500), .05 * k)
        if k >= .8:
            if i % 4 == 0:
                put(o, t, kick, .26 * k)
                put(o, t, pluck(c[0], .5), .16 * k)
            if i % 8 == 4:
                put(o, t, clap, .10 * k)
            put(o, t, hat, (.035 if i % 2 else .02) * k, .4)
    return o[:int(d * R)]


def cues(data):
    """[(second, sound, loudness, left or right)] from the shots"""
    out, shots = [], data["shots"]
    made = {"steel": [("steel", .42)], "slash": [("slash", .5), ("zap", .3)], "light": [("boom", .55), ("sparkle", .5)], "flash": [("sparkle", .28)], "ring": [("boom", .22)]}
    for i, s in enumerate(shots):
        if i:
            far = s["place"] != shots[i - 1]["place"]
            out.append((s["at"] - .16, "whoosh" if far else "swish", .15 if far else .09, .3 * (-1) ** i))
        for f in s["fx"]:
            out += [(f["at"], name, g, 0) for name, g in made.get(f["do"], [])]
            if f["do"] == "grass":
                out += [(float(t), "slash", .16, .3 * (-1) ** k) for k, t in enumerate(np.arange(f["at"], s["end"], .604))]
        b = s.get("beast")
        if b:
            loud = [a for a, k in b["roar"] if k >= .9] if isinstance(b.get("roar"), list) else []
            out += [(loud[0] - .35, "roar", .42, 0)] if loud else []
            if "burst" not in b:
                out += [(float(t), "step", .34, 0) for t in np.arange(s["at"] + .1, s["end"], np.pi / b.get("walk", 4))]
        if any(data["swords"][n].get("lit") for c in s["cast"] for n in (c.get("hold") or {}).values()):
            out.append((s["at"] + .05, "zap", .13, 0))
    return out


def mix(film, to):
    d = film.seconds
    n = int(d * R)
    o, voice = np.zeros((n, 2)), np.zeros(n)
    if film.track:
        x = load(film.track)[:n]
        voice[:len(x)] = x
    for s in film.data["shots"]:
        long = s["end"] - s["at"] + .1
        x = AIR[s["place"]](long)
        if any(film.data["swords"][w].get("fire") for c in s["cast"] for w in (c.get("hold") or {}).values()):
            x = x + fire(long)[:len(x)] * .8
        f = min(R // 20, len(x) // 3)
        x[:f] *= np.linspace(0, 1, f)
        x[-f:] *= np.linspace(1, 0, f)
        put(o, s["at"], x, .06)
    for t, name, g, pan in cues(film.data):
        put(o, t, noise(name), g, pan)
    e = np.sqrt(np.convolve(voice ** 2, np.ones(R // 12) / (R // 12), "same"))
    duck = 1 - .5 * np.clip(e / (np.percentile(e, 90) + 1e-9), 0, 1)
    o = o * (.36 + .64 * duck)[:, None] + music(d, film.data["shots"]) * duck[:, None] * film.voice.get("music", .8)
    o = np.stack([band(o[:, k], 60, 15000) for k in (0, 1)], 1) + voice[:, None] * 1.25
    f = int(.25 * R)
    o[-f:] *= np.linspace(1, 0, f)[:, None] ** .7
    raw = Path(to).with_suffix(".raw.wav")
    save(raw, o / max(1., np.abs(o).max() / .97))
    gain = -14 - loudness(raw)                                                         # the limiter runs at four times the rate, so no peak hides between the samples
    for _ in range(3):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.8:level=disabled,aresample={R}", "-c:a", "pcm_s16le", str(to)], check=True)
        off = -14 - loudness(to)
        if abs(off) < .25:
            break
        gain += off
    raw.unlink()


def loudness(f):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-map", "0:a", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", err)[-1])


if __name__ == "__main__":
    get_voice() if "--get-voice" in sys.argv else print(__doc__)
