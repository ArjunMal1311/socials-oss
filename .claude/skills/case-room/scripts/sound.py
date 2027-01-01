"""The sound of a case film, all made on this computer: a voice, a dark bed of low strings and a clock, and the noises listed in the scene.

Voice: Kokoro (Apache 2.0), about 340 MB, once with `python3 scripts/sound.py --get-voice`. Or your own recordings:
"voice": {"files": "voice"} with voice/01.wav, voice/02.wav ... one for each spoken line.
Noises: "sounds": [{"at": "3:moved", "is": "clunk", "by": 1, "long": 1.2}]. Steps come by themselves from people who walk.
"""
import difflib
import hashlib
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "case-room"
RATE = 48000
FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
FROM = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"


# ---- voice

def model():
    kit = Path(__file__).resolve().parents[3] / "kit" / "models"
    for d in (Path(os.environ.get("KOKORO_DIR", "/none")), CACHE / "kokoro", CACHE.parent / "tiny-crew" / "kokoro", CACHE.parent / "launch-film" / "kokoro", kit):
        if all((d / f).exists() for f in FILES):
            return [str(d / f) for f in FILES]
    hf = CACHE.parent / "hyperframes" / "tts"                     # the same files, if HyperFrames already brought them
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


def length(f):
    with wave.open(str(f)) as w:
        return w.getnframes() / w.getframerate()


def tidy(src, out):
    """Cut the silence at both ends, so a line starts when its words start."""
    trim = "silenceremove=start_periods=1:start_threshold=-46dB:start_silence="
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", f"{trim}0.02,areverse,{trim}0.05,areverse,highpass=f=75,acompressor=threshold=-20dB:ratio=2.2:attack=8:release=120,loudnorm=I=-17:TP=-2:LRA=7",
                    "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le", str(out)], check=True)


def speak(lines, voice, folder):
    """[(file, seconds)] in the order of the lines"""
    store = CACHE / "voice"
    store.mkdir(parents=True, exist_ok=True)
    if voice.get("files"):
        have = sorted(p for p in (folder / voice["files"]).iterdir() if p.suffix.lower() in (".wav", ".mp3", ".m4a", ".flac", ".ogg"))
        if len(have) != len(lines):
            sys.exit(f"WRONG: {voice['files']} has {len(have)} recordings, the film has {len(lines)} spoken lines")
        jobs = [(None, f, store / (hashlib.sha1(f.read_bytes()).hexdigest()[:16] + ".wav")) for f in have]
    else:
        name, speed = voice.get("name", "af_heart"), voice.get("speed", 1.0)
        jobs = [(t, None, store / (hashlib.sha1(f"{name}|{speed}|{t}".encode()).hexdigest()[:16] + ".wav")) for t in lines]
    k = None
    for text, src, to in jobs:
        if to.exists():
            continue
        if src:
            tidy(src, to)
            continue
        if not has("kokoro_onnx") or not model():
            sys.exit("There is no voice yet. Add --with kokoro-onnx to uv run and get the model once (340 MB) with: python3 scripts/sound.py --get-voice. Or use your own recordings, or --no-voice for a first look.")
        import kokoro_onnx
        import numpy as np
        k = k or kokoro_onnx.Kokoro(*model())
        x, rate = k.create(text, voice=name, speed=speed, lang="en-gb" if name[0] == "b" else "en-us")
        raw = to.with_suffix(".raw.wav")
        with wave.open(str(raw), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
        tidy(raw, to)
        raw.unlink()
    return [(str(f), length(f)) for _, _, f in jobs]


_ear = None


def heard(wav):
    """What a speech recogniser hears, with times. None when there is none on this computer (nothing is downloaded for it)."""
    global _ear
    if not wav or _ear is False or not has("faster_whisper"):
        return None
    from faster_whisper import WhisperModel
    if _ear is None:
        for name in (os.environ.get("WHISPER_MODEL"), "small.en", "small", "base.en", "base"):
            try:
                _ear = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=4, local_files_only=True) if name else None
            except Exception:
                _ear = None
            if _ear:
                break
        else:
            _ear = False
            return None
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return [(w.word.strip(), w.start, w.end) for s in _ear.transcribe(np.frombuffer(raw, "<f4"), language="en", word_timestamps=True)[0] for w in s.words]


def words(text, wav, long):
    """[(word, start, end)] inside one line: heard when possible, otherwise shared out by the length of the words."""
    say = text.split()
    weight = [len(re.sub(r"\W", "", w)) + 1.6 + (2.2 if w[-1] in ",;:" else 0) for w in say]
    total, at, out = sum(weight), 0., []
    for w, k in zip(say, weight):
        out.append([w, at / total * long, (at + k) / total * long])
        at += k
    store = Path(wav).with_suffix(".words") if wav else None
    if store and store.exists():
        ear = [(a, float(b), float(c)) for a, b, c in (x.split("\t") for x in store.read_text(encoding="utf-8").splitlines())]
    else:
        ear = heard(wav)
        if ear:
            store.write_text("\n".join(f"{a}\t{b:.3f}\t{c:.3f}" for a, b, c in ear), encoding="utf-8")
    if ear:
        norm = lambda w: re.sub(r"[^a-z0-9]", "", w.lower())                                                      # noqa: E731
        for tag, a, b, c, _ in difflib.SequenceMatcher(None, [norm(w) for w in say], [norm(e[0]) for e in ear], autojunk=False).get_opcodes():
            if tag == "equal":
                for i in range(b - a):
                    out[a + i][1:] = [ear[c + i][1], ear[c + i][2]]
        for i in range(1, len(out)):
            out[i][1] = max(out[i][1], out[i - 1][1] + .05)
    return [(w, max(0, min(a, long - .05)), min(max(b, a + .08), long)) for w, a, b in out]


# ---- noises: each one is a function of (tools, seconds) -> samples

class Tools:
    """The few things every noise is made of."""

    def __init__(self, seed=4):
        import numpy as np
        from scipy.signal import butter, sosfilt
        self.np, self.rng, self._butter, self._run = np, np.random.default_rng(seed), butter, sosfilt

    def t(self, s):
        return self.np.arange(int(s * RATE)) / RATE

    def band(self, x, a, b):
        return self._run(self._butter(2, [a, b], "bandpass", fs=RATE, output="sos"), x)

    def low(self, x, a):
        return self._run(self._butter(2, a, "lowpass", fs=RATE, output="sos"), x)

    def noise(self, s):
        return self.rng.standard_normal(int(s * RATE))

    def ring(self, s, tones, fall):
        t = self.t(s)
        return sum(k * self.np.sin(2 * self.np.pi * f * t + i) * self.np.exp(-t * fall * (1 + .35 * i)) for i, (f, k) in enumerate(tones))

    def many(self, long, every, one):
        """The same small noise again and again, never twice alike."""
        out, at = self.np.zeros(int((long + .5) * RATE)), 0.
        while at < long:
            x, i = one() * self.rng.uniform(.35, 1), int(at * RATE)
            out[i:i + len(x)] += x[:len(out) - i]
            at += every * self.rng.uniform(.4, 1.6)
        return out


def click(q, s):
    return q.ring(.12, [(2100, .5), (3400, .4), (5200, .3)], 55) + .4 * q.band(q.noise(.12), 1800, 8000) * q.np.exp(-q.t(.12) * 120)


def clunk(q, s):
    return q.ring(.9, [(74, 1), (148, .5), (311, .30), (623, .22), (1187, .12)], 7) + .5 * q.band(q.noise(.9), 90, 1800) * q.np.exp(-q.t(.9) * 32)


def door(q, s):
    t = q.t(s)
    slow = q.np.sin(q.np.pi * t / s) ** .6
    groan = sum(k * q.np.sin(2 * q.np.pi * q.np.cumsum(f * (1 + .05 * q.np.sin(t * 5 + f))) / RATE) for f, k in ((58, .8), (87, .5), (131, .22), (233, .10)))
    return (groan * (.7 + .3 * q.np.sin(t * 23)) + .5 * q.band(q.noise(s)[:len(t)], 60, 420)) * slow


def tape(q, s):
    t = q.t(.42)
    return q.band(q.noise(.42), 1500, 9000) * (.4 + .6 * q.np.sign(q.np.sin(t * 2 * q.np.pi * (90 + 160 * t))) * .5 + .3) * q.np.minimum(1, t / .03) * q.np.exp(-((t - .2) / .16) ** 4)


def spray(q, s):
    t = q.t(s)
    return q.band(q.noise(s)[:len(t)], 3200, 14000) * q.np.minimum(1, t / .02) * q.np.minimum(1, (s - t) / .06) * (.85 + .15 * q.np.sin(t * 60))


def boxes(q, s):
    return q.many(s, .055, lambda: q.ring(.16, [(q.rng.uniform(700, 1500), .6), (q.rng.uniform(2100, 3600), .4), (190, .5)], 34) + .4 * q.band(q.noise(.16), 700, 6000) * q.np.exp(-q.t(.16) * 60))


def stones(q, s):
    return q.many(s, .022, lambda: q.ring(.10, [(q.rng.uniform(3800, 7600), .5), (q.rng.uniform(8000, 12500), .4)], 60))


def rustle(q, s):
    return q.many(s, .05, lambda: q.band(q.noise(.13), 1400, 8500) * q.np.sin(q.np.pi * q.t(.13) / .13) ** 2)


def thud(q, s):
    t = q.t(.5)
    return q.np.sin(2 * q.np.pi * q.np.cumsum(46 + 60 * q.np.exp(-t * 30)) / RATE) * q.np.exp(-t * 11) + .5 * q.band(q.noise(.5), 300, 3500) * q.np.exp(-t * 18)


def car(q, s):
    t = q.t(s)
    beat = sum(k * q.np.sin(2 * q.np.pi * f * t + f) for f, k in ((27, .9), (54, .8), (81, .4), (108, .3), (189, .1)))
    return (beat * (.8 + .2 * q.np.sin(t * 2 * q.np.pi * 13.5)) + .4 * q.low(q.noise(s)[:len(t)], 260)) * q.np.minimum(1, t / .05) * q.np.minimum(1, (s - t) / .15)


def field(q, s):
    t = q.t(s)
    return (q.np.sin(2 * q.np.pi * 100 * t) + .6 * q.np.sin(2 * q.np.pi * 200 * t) + .25 * q.np.sin(2 * q.np.pi * 1200 * t) * (.5 + .5 * q.np.sin(t * 37))) * q.np.minimum(1, t / .2) * q.np.minimum(1, (s - t) / .25)


def boom(q, s):
    t = q.t(1.6)
    return q.np.sin(2 * q.np.pi * q.np.cumsum(33 + 52 * q.np.exp(-t * 9)) / RATE) * q.np.exp(-t * 2.8) * q.np.minimum(1, t / .004)


def whoosh(q, s):
    t = q.t(s)
    return q.band(q.noise(s)[:len(t)], 180, 1700) * q.np.sin(q.np.pi * t / s) ** 2.4


NOISES = {"click": (click, .5), "clunk": (clunk, .6), "door": (door, .55), "tape": (tape, .42), "spray": (spray, .22), "boxes": (boxes, .30), "stones": (stones, .34), "rustle": (rustle, .38), "thud": (thud, .7), "car": (car, .30), "field": (field, .10), "boom": (boom, .62), "whoosh": (whoosh, .30)}


def steps(data):
    """[(second, side)] for every foot that comes down in the place the camera looks at"""
    cam, out = data["camera"], []
    for name, place in data["places"].items():
        for m in place.get("people", []):
            for (t0, a, *_), (t1, b, *jump) in zip(m["path"], m["path"][1:]):
                far = 0 if jump else ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5
                n = int(far / .62 + .5) if far > .25 else 0
                for i in range(n):
                    t = t0 + (i + .5) / n * (t1 - t0)
                    now = [c for c in cam if c["at"] <= t]
                    if now and now[-1]["in"] == name and m.get("from", -9) <= t < m.get("until", 1e9):
                        out.append((t, .3 * (-1) ** i))
    return sorted(out)


def mix(film, out):
    import numpy as np
    from scipy.signal import fftconvolve
    data, n, q = film.data, int((film.seconds + .1) * RATE), Tools()
    dry, wet, clock = np.zeros((n, 2)), np.zeros((n, 2)), np.arange(n) / RATE

    def put(x, at, loud=1., side=0., room=.3):
        i = int(at * RATE)
        if i < 0:
            x, i = x[-i:], 0
        if i >= n:
            return
        x = np.stack([x * min(1, 1 - side), x * min(1, 1 + side)], 1)[:n - i] * loud
        dry[i:i + len(x)] += x
        wet[i:i + len(x)] += x * room

    # the bed: a low chord that moves by half a tone at each cut to a new place, air, and a clock
    places = [c for c in data["camera"] if c["cut"]]
    roots = (55., 55., 51.91, 55., 58.27, 51.91, 49., 55.)
    for i, c in enumerate(places):
        end = places[i + 1]["at"] if i + 1 < len(places) else film.seconds
        long = end - c["at"] + .7
        s, f = q.t(long), roots[i % len(roots)]
        swell = np.minimum(1, s / .5) * np.minimum(1, np.maximum(0, long - s) / .6)
        for k, (ratio, loud) in enumerate(((1, .085), (1.5, .040), (2.003, .034), (2.378, .020), (3.01, .012))):
            put(np.sin(2 * np.pi * f * ratio * s + k + .4 * np.sin(s * (.7 + .2 * k))) * swell * loud * (.8 + .2 * np.sin(s * 2.1 + k)), c["at"], 1, (-1) ** k * .25, .5)
    dry += (q.band(q.noise(film.seconds + .1)[:n], 90, 480) * (.016 + .006 * np.sin(clock * .8)))[:, None] * np.array([.9, 1])
    for i, t in enumerate(np.arange(.12, film.seconds - .6, .5)):
        put(q.ring(.06, [(2600 if i % 2 else 2050, .5), (4700, .25)], 110), t, .055, .35 * (-1) ** i, .6)
    for c in places[1:]:
        put(whoosh(q, .42), c["at"] - .26, .16, 0, .4)
    for t, side in steps(data):
        x = q.t(.14)
        put(np.sin(2 * np.pi * np.cumsum(70 + 80 * np.exp(-x * 60)) / RATE) * np.exp(-x * 36) + .5 * q.band(q.noise(.14), 900, 5200) * np.exp(-x * 60), t, .22, side, .5)
    for a in data["sounds"]:
        make, loud = NOISES[a["is"]]
        put(make(q, a.get("long", 1.)), a["at"], loud * a.get("by", 1), a.get("side", 0), a.get("room", .4))

    voice = np.zeros(n)
    for x in film.lines:
        if x["wav"]:
            with wave.open(x["wav"]) as w:
                v = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
            i = int(x["at"] * RATE)
            voice[i:i + len(v)] += v[:n - i]
    s = q.t(1.5)
    echo = np.stack([q.band(np.random.default_rng(k).standard_normal(len(s)) * np.exp(-s * 4.6), 160, 4200) for k in (1, 2)], 1)
    echo /= np.sqrt((echo ** 2).sum(0))
    dry += np.stack([fftconvolve(wet[:, k], echo[:, k])[:n] for k in (0, 1)], 1) * .7
    talk = np.convolve(np.abs(voice), np.ones(4800) / 4800, "same") > .012
    duck = 1 - .45 * np.clip(np.convolve(talk.astype(float), np.ones(9600) / 9600, "same"), 0, 1)
    x = dry * duck[:, None] + voice[:, None] * 1.25
    x = np.tanh(x * 1.1) * np.minimum(1, np.arange(n) / (.01 * RATE))[:, None] * np.minimum(1, (n - np.arange(n)) / (.35 * RATE))[:, None]
    x *= .9 / np.abs(x).max()
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def loudness(f):
    said = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-vn", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", said)[-1])


if __name__ == "__main__":
    if "--get-voice" in sys.argv:
        get_voice()
    else:
        print(__doc__)
