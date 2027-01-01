"""The sound of a cutaway film, all made on this computer: a voice, and noises worked out from what happens in the scene.

Voice: Kokoro (Apache 2.0), about 340 MB, once with `python3 scripts/sound.py --get-voice`. Or your own recordings:
"voice": {"files": "voice"} with voice/01.wav, voice/02.wav ... one for each spoken line.
Noises: birds and air above, drip and trickle where it leaks, crumbs and a low rumble while a hollow grows, and the fall itself.
"""
import difflib
import hashlib
import math
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "cutaway"
RATE = 48000
FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
FROM = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"


# ---- voice

def model():
    kit = Path(__file__).resolve().parents[3] / "kit" / "models"
    for d in (Path(os.environ.get("KOKORO_DIR", "/none")), CACHE / "kokoro", CACHE.parent / "launch-film" / "kokoro", kit):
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
        name, speed = voice.get("name", "am_michael"), voice.get("speed", 1.0)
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


# ---- noises

def value(rows, t, one=1.):
    """The same rows as in the picture: [seconds, value], smooth in between."""
    if rows is None:
        return one
    if not isinstance(rows, list):
        return rows
    first = lambda v: v[0] if isinstance(v, list) else v                                                         # noqa: E731
    if t <= rows[0][0]:
        return first(rows[0][1])
    for (a, x), (b, y) in zip(rows, rows[1:]):
        if t < b:
            k = (t - a) / (b - a)
            return first(x) + (first(y) - first(x)) * k * k * (3 - 2 * k)
    return first(rows[-1][1])


def mix(film, out):
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfilt
    data, n, rng = film.data, int((film.seconds + .1) * RATE), np.random.default_rng(4)
    clock = np.arange(n) / RATE
    T = lambda s: np.arange(int(s * RATE)) / RATE                                                                # noqa: E731
    band = lambda x, a, b: sosfilt(butter(2, [a, b], "bandpass", fs=RATE, output="sos"), x)                       # noqa: E731
    low = lambda x, a: sosfilt(butter(2, a, "lowpass", fs=RATE, output="sos"), x)                                 # noqa: E731
    noise = lambda s: rng.standard_normal(int(s * RATE))                                                         # noqa: E731
    dry, wet = np.zeros((n, 2)), np.zeros((n, 2))
    curve = lambda f: np.interp(clock, np.arange(0, film.seconds + .3, .05), [f(t) for t in np.arange(0, film.seconds + .3, .05)])  # noqa: E731

    def put(x, at, loud=1., side=0., room=.25):
        i = int(at * RATE)
        if i < 0 or i >= n:
            return
        x = np.stack([x * min(1, 1 - side), x * min(1, 1 + side)], 1)[:n - i] * loud
        dry[i:i + len(x)] += x
        wet[i:i + len(x)] += x * room

    def camera(t):
        rows = data["camera"]
        return [value([[r[0], r[1][k]] for r in rows], t) for k in (0, 1, 2)]

    def near(t, x, y):                                             # how close the camera is: 1 beside it, small from far away
        a, b, c = camera(t)
        return min(1., 5.5 / max(2., ((a - x) ** 2 + (b - y) ** 2 + c ** 2) ** .5))
    acts = lambda k: [a for a in data["acts"] if a["do"] == k]                                                   # noqa: E731
    fall = min([a["at"] for a in acts("collapse")], default=1e9)
    above = curve(lambda t: 0. if t > fall - .25 else .45 + .55 * min(1, max(0, (camera(t)[1] + 1) / 6)))         # birds go quiet just before

    # air and birds
    air = band(noise(film.seconds + .1)[:n], 180, 900)
    dry += (air * (.026 + .012 * np.sin(clock * .7)))[:, None] * np.array([1, .9])
    t = .25
    while t < film.seconds:
        if t < fall - .3 or t > fall + 3.2:
            f, side, loud = rng.uniform(2700, 4600), rng.uniform(-.8, .8), rng.uniform(.035, .085)
            for i in range(rng.integers(2, 6)):
                d = rng.uniform(.05, .12)
                s = T(d)
                put(np.sin(2 * np.pi * np.cumsum(f * (1 + rng.uniform(-.16, .20) * s / d + .02 * np.sin(s * 190))) / RATE) * np.sin(np.pi * s / d) ** 2, t + i * rng.uniform(.10, .16), loud * float(above[min(n - 1, int(t * RATE))] or .4), side, .9)
        t += rng.uniform(.5, 1.5)

    # a leak: a hiss of water, bubbles and single drops
    for a in acts("leak"):
        x, y = a["from"]
        by = curve(lambda t, a=a, x=x, y=y: value(a.get("by"), t) * near(t, x, y - .4) * (a["at"] <= t < a.get("until", 1e9)))
        w = noise(film.seconds + .1)[:n]
        flow = band(w, 900, 5200) * (.55 + .45 * np.abs(low(rng.standard_normal(n), 9)) / .03 * .5) + band(w, 300, 900) * .5
        dry += (flow * by * .115)[:, None] * np.array([.95, 1])
        t = a["at"] + .05
        while t < min(film.seconds, a.get("until", 1e9)):
            k, f, d = float(by[min(n - 1, int(t * RATE))]), rng.uniform(420, 1500), rng.uniform(.03, .09)
            s = T(d)
            put(np.sin(2 * np.pi * np.cumsum(f * (1 + 1.5 * s / d)) / RATE) * np.exp(-s * 55) * np.minimum(1, s / .002), t, .34 * k * rng.uniform(.3, 1), rng.uniform(-.4, .4), .5)
            t += rng.uniform(.03, .16) / max(.25, k)

    # a hollow: earth that crumbles while it grows, and a low rumble that says how big it is
    for a in acts("hollow"):
        size = curve(lambda t, a=a: value(a["grow"], t) * (t < fall + .5))
        speed = np.maximum(0, np.gradient(size, 1 / RATE))
        dry += ((low(low(noise(film.seconds + .1)[:n], 95), 60) * .5 + band(noise(film.seconds + .1)[:n], 110, 260) * .10) * np.clip(size - .5, 0, 2) ** 1.2 * (1 + .5 * np.sin(clock * 5)))[:, None]
        t = .3
        while t < min(fall, film.seconds):
            v = float(speed[min(n - 1, int(t * RATE))])
            if rng.random() < .25 + v * 1.4:
                d = rng.uniform(.05, .22)
                put(band(noise(d), rng.uniform(300, 700), rng.uniform(1600, 4200)) * np.exp(-T(d) * rng.uniform(18, 45)) * (rng.random(int(d * RATE)) > .55), t, .30 * rng.uniform(.3, 1) * min(1, .35 + v), rng.uniform(-.5, .5), .4)
            t += rng.uniform(.05, .22)

    for a in acts("collapse"):
        at = a["at"]
        for i in range(9):                                         # roots tear and the turf cracks
            s = T(.10)
            put(band(noise(.10), 500, 5200) * np.exp(-s * rng.uniform(50, 110)), at - .30 + .05 * i + rng.uniform(0, .03), .30 * (.4 + i / 9), rng.uniform(-.5, .5), .3)
        s = T(2.6)
        put(np.sin(2 * np.pi * np.cumsum(30 + 46 * np.exp(-s * 5)) / RATE) * np.minimum(1, s / .01) * np.exp(-s * 1.9), at + .06, .72)
        put(band(noise(2.6), 45, 420) * np.minimum(1, s / .05) * np.exp(-s * 2.1), at + .04, .55, 0, .5)
        put(band(noise(2.6), 700, 5200) * np.minimum(1, s / .12) * np.exp(-s * 1.7) * (.5 + .5 * np.abs(low(rng.standard_normal(len(s)), 14)) / .035 * .5), at + .08, .13, 0, .5)
        for i in range(15):                                        # each lump lands
            d = rng.uniform(.22, .45)
            s, u = T(d), .55 + 1.0 * (i / 15) ** 1.4 + rng.uniform(0, .06)
            put(np.sin(2 * np.pi * np.cumsum(rng.uniform(44, 60) + 80 * np.exp(-s * 30)) / RATE) * np.exp(-s * 13) + band(noise(d), 90, 900) * np.exp(-s * 26) * .8, at + u, .62 * rng.uniform(.5, 1), rng.uniform(-.6, .6), .4)
        t = at + .5
        while t < min(at + 4, film.seconds):                       # and what still trickles down
            d = rng.uniform(.03, .10)
            put(band(noise(d), 700, 4800) * np.exp(-T(d) * 50), t, .16 * np.exp(-(t - at - .5) * .7) * rng.uniform(.3, 1), rng.uniform(-.6, .6), .5)
            t += rng.uniform(.01, .05) * (1 + (t - at) * .8)
        for th in data["things"]:                                  # a thing that rolls in later: along the grass, then a hollow thud
            if "falls" in th:
                ox, wide, back = a["open"]
                x, y, z = th["at"] if not isinstance(th["at"][0], list) else th["at"][-1][1]
                far, deep = math.hypot(ox - x, back * .4 + z), 2.6
                edge = max(.1, far - min(wide / 2, back * .6))
                t1 = th["falls"] + edge / th.get("push", 1.1)
                s = T(t1 - th["falls"])
                put(band(noise(t1 - th["falls"]), 500, 3000) * np.sin(np.pi * s / s[-1]) * (.6 + .4 * np.sin(s * 40)), th["falls"], .05)
                for i, k in enumerate((1, .5, .25)):
                    s = T(.35)
                    put(np.sin(2 * np.pi * np.cumsum(95 + 120 * np.exp(-s * 24)) / RATE) * np.exp(-s * 15), t1 + (2 * deep / 9.81) ** .5 + (0, .42, .70)[i], .5 * k, .2, .6)
    for a in acts("dig"):
        for (t0, _), (t1, _) in zip(a["deep"], a["deep"][1:]):
            for t in np.arange(t0, t1, .34):
                s = T(.30)
                put(band(noise(.30), 600, 4200) * np.sin(np.pi * s / .30) ** 1.5 * (.6 + .4 * np.sin(s * 160)), t, .20, rng.uniform(-.3, .3), .3)
    for a in acts("rain"):
        dry += (band(noise(film.seconds + .1)[:n], 1200, 8000) * curve(lambda t, a=a: min(1, max(0, (t - a["at"]) * 2)) * (t < a.get("until", 1e9))) * .035)[:, None]
    for a in acts("water"):
        lift = np.abs(np.gradient(curve(lambda t, a=a: value(a["level"], t) * (a["at"] <= t < a.get("until", 1e9))), 1 / RATE))
        dry += (band(noise(film.seconds + .1)[:n], 250, 2200) * np.clip(lift, 0, 1.5) * .10)[:, None]
    for a in acts("label") + acts("arrow"):
        s = T(.12)
        put(np.sin(2 * np.pi * np.cumsum(420 + 520 * np.exp(-s * 30)) / RATE) * np.exp(-s * 34) * np.minimum(1, s / .002), a["at"], .10)
    move = curve(lambda t: sum((p - q) ** 2 for p, q in zip(camera(t + .05), camera(t - .05))) ** .5 / .1)         # the camera swishes when it is quick
    dry += (band(noise(film.seconds + .1)[:n], 200, 1400) * np.clip(move / 9 - .35, 0, 1) * .075)[:, None]

    voice = np.zeros(n)
    for x in film.lines:
        if x["wav"]:
            with wave.open(x["wav"]) as w:
                v = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
            i = int(x["at"] * RATE)
            voice[i:i + len(v)] += v[:n - i]
    s = T(1.0)
    echo = np.stack([np.random.default_rng(k).standard_normal(len(s)) * np.exp(-s * 6.5) for k in (1, 2)], 1)
    echo = np.stack([band(echo[:, k], 200, 4800) for k in (0, 1)], 1)
    echo /= np.sqrt((echo ** 2).sum(0))
    dry += np.stack([fftconvolve(wet[:, k], echo[:, k])[:n] for k in (0, 1)], 1) * .7
    talk = np.convolve(np.abs(voice), np.ones(4800) / 4800, "same") > .012
    duck = 1 - .50 * np.clip(np.convolve(talk.astype(float), np.ones(9600) / 9600, "same"), 0, 1)
    x = dry * duck[:, None] + voice[:, None] * 1.25
    x = np.tanh(x * 1.1) * np.minimum(1, np.arange(n) / (.01 * RATE))[:, None] * np.minimum(1, (n - np.arange(n)) / (.25 * RATE))[:, None]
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
