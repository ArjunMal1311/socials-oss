"""The sound of a headline-map film, all made on this computer: a voice, and noises worked out from what happens in the scene.

Voice: Kokoro (Apache 2.0), about 340 MB, once with `python3 scripts/sound.py --get-voice`. Or your own recordings:
"voice": {"files": "voice"} with voice/01.wav, voice/02.wav ... one for each spoken line.
Noises: fireworks where the picture has them, air when the globe turns, a clock that ticks while time runs, a bell for each place that gets its midnight.
"""
import difflib
import hashlib
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "headline-map"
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


# ---- noises

def speed(film, now):
    """How fast the camera moves at every moment: turning and zooming together, about 0 to 1."""
    import numpy as np
    rows = film.data["camera"]
    at = [r["at"] for r in rows]
    lat, lon, far = (np.interp(now, at, [f(r["v"]) for r in rows]) for f in (lambda v: v[0], lambda v: v[1], lambda v: np.log(v[2])))
    move = np.abs(np.gradient(lon, now)) / 110 + np.abs(np.gradient(lat, now)) / 90 + np.abs(np.gradient(far, now)) / 2.6
    smooth = np.hanning(int(RATE * .5))
    return np.clip(np.convolve(move, smooth / smooth.sum(), "same"), 0, 1.2)


def mix(film, out):
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfilt
    data, n, rng = film.data, int((film.seconds + .1) * RATE), np.random.default_rng(4)
    now = np.arange(n) / RATE
    T = lambda s: np.arange(int(s * RATE)) / RATE                                                                # noqa: E731
    band = lambda x, a, b: sosfilt(butter(2, [a, b], "bandpass", fs=RATE, output="sos"), x)                       # noqa: E731
    low = lambda x, a: sosfilt(butter(2, a, "lowpass", fs=RATE, output="sos"), x)                                 # noqa: E731
    noise = lambda s: rng.standard_normal(int(s * RATE))                                                         # noqa: E731
    sweep = lambda f: np.sin(2 * np.pi * np.cumsum(f) / RATE)                                                    # noqa: E731
    dry, wet = np.zeros((n, 2)), np.zeros((n, 2))

    def put(x, at, loud=1., side=0., room=.25):
        i = int(at * RATE)
        if i < 0:
            x, i = x[-i:], 0
        if i >= n or not len(x):
            return
        x = np.stack([x * min(1, 1 - side), x * min(1, 1 + side)], 1)[:n - i] * loud
        dry[i:i + len(x)] += x
        wet[i:i + len(x)] += x * room

    # air: the globe turns or the camera falls
    fast = speed(film, now)
    for k, seed in enumerate((1, 2)):
        air = np.random.default_rng(seed).standard_normal(n)
        dry[:, k] += low(air, 120) * .10 + (band(air, 220, 900) * .20 + band(air, 900, 3600) * .055) * fast ** 1.5
    # a warm chord that opens step by step with every place that gets its midnight
    hits = sorted({p["from"] for p in data["parties"]} | {a["at"] for a in data["arcs"]} | {q["at"] for q in data["counters"] if "to" in q})
    hits = [t for i, t in enumerate(hits) if not i or t - hits[i - 1] > .25]
    chords = ((41.2, 82.4, 164.8, 207.7, 246.9, 370.0), (55.0, 110, 164.8, 220, 277.2, 415.3), (49.0, 98, 196.0, 246.9, 293.7, 440.0), (61.7, 123.5, 185, 246.9, 311.1, 466.2))
    cuts = [0.] + [t for t in hits if t > 1] + [film.seconds]
    cuts = [c for i, c in enumerate(cuts) if not i or c - cuts[i - 1] > 1.2 or c == film.seconds]
    for j, (a, b) in enumerate(zip(cuts, cuts[1:])):
        s = T(b - a + .6)
        shape = np.minimum(1, s / .35) * np.clip((s[-1] - s) / .6, 0, 1)
        for f in chords[j % 4]:
            for side, cents in ((-.6, -5), (.6, 6)):
                g = f * 2 ** (cents / 1200)
                y = sum(np.sin(2 * np.pi * g * h * s + h * f) / h ** 1.7 for h in range(1, 9) if g * h < 3000)
                put(y * shape * (.8 + .2 * np.sin(s * 1.3 + f)), a, .016 * (1.8 if f < 65 else 1), side, .8)
    # a soft pulse, and light picks above it
    for i, t in enumerate(np.arange(.0, film.seconds - .8, .5)):
        s = T(.4)
        put(sweep(46 + 60 * np.exp(-s * 36)) * np.exp(-s * 12) * np.minimum(1, s / .004), t, .34 if i % 2 == 0 else .16, 0, .15)
        notes = chords[max(0, sum(c <= t for c in cuts) - 1) % 4]
        for k in (0, .25):
            p, s = notes[(i * 2 + int(k * 4)) % 4 + 2] * 2, T(.9)
            put((np.sin(2 * np.pi * p * s) + .35 * np.sin(4 * np.pi * p * s) * np.exp(-s * 9)) * np.exp(-s * 6) * np.minimum(1, s / .003), t + k, .030, -.5 if i % 2 else .5, .9)
    # while hours fly by, a clock ticks: one tick for every half hour of the real world
    hour = np.array([film.at_hour(data["clock"], t) for t in np.arange(0, film.seconds, .005)])
    last = -1.
    for i in np.flatnonzero(np.diff(np.floor(hour * 2)) > 0):
        t = i * .005
        if t - last < .045:
            continue
        last, s = t, T(.06)
        put((sweep(2300 + 700 * np.exp(-s * 300)) * np.exp(-s * 95) + .7 * band(noise(.07)[:len(s)], 3000, 9000) * np.exp(-s * 190)), t, .075, -.2 if i % 2 else .2, .4)
    # a bell for each midnight, a little higher each time
    for i, t in enumerate(hits):
        for f, v in ((659.3, 1), (987.8, .5), (1318.5, .35), (1976, .12)):
            s, g = T(2.2), f * 2 ** ((0, 5, 7, 9, 12, 7, 12)[i % 7] / 12) * (.5 if i % 7 > 3 else 1)
            put(np.sin(2 * np.pi * g * s) * np.exp(-s * (2.2 + f / 900)) * np.minimum(1, s / .002), max(0, t), .050 * v, .1, 1.)
    # fireworks, each with its own rocket: a hiss up, a thump, a crackle. Close by they are loud, seen from space they are far away
    for p in data["parties"]:
        close, k = min(1., (p["size"] / 260)) ** 1.2, 0
        while (t := p["from"] - p.get("early", 0) + k * p.get("gap", .2)) <= p["until"]:
            k, side, v = k + 1, rng.uniform(-.7, .7), rng.uniform(.6, 1) * close
            s = T(.9)
            bang = low(noise(.9), 420)[:len(s)] * np.exp(-s * 9) * 1.5 + sweep(52 + 90 * np.exp(-s * 26)) * np.exp(-s * 8) * .9 + band(noise(.9), 900, 6000)[:len(s)] * np.exp(-s * 32) * .5
            put(bang, t + .42, .42 * v, side, .9)
            s = T(1.1)
            put(band(noise(1.1), 2500, 9000)[:len(s)] * (np.random.default_rng(k).random(len(s) // 240 + 1) > .86).repeat(240)[:len(s)] * np.exp(-s * 3) * np.minimum(1, s / .3), t + .55, .13 * v, side, .5)
    # the last picture rings out
    s = T(2.6)
    put(sweep(41 + 40 * np.exp(-s * 9)) * np.exp(-s * 1.6), max(0, film.seconds - 2.7), .22, 0, .4)

    voice = np.zeros(n)
    for x in film.lines:
        if x["wav"]:
            with wave.open(x["wav"]) as w:
                v = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
            i = int(x["at"] * RATE)
            voice[i:i + len(v)] += v[:n - i]
    s = T(1.8)
    echo = np.stack([np.random.default_rng(k).standard_normal(len(s)) * np.exp(-s * 3.6) for k in (1, 2)], 1)
    echo = np.stack([band(echo[:, k], 200, 4800) for k in (0, 1)], 1)
    echo /= np.sqrt((echo ** 2).sum(0))
    dry += np.stack([fftconvolve(wet[:, k], echo[:, k])[:n] for k in (0, 1)], 1) * .7
    talk = np.convolve(np.abs(voice), np.ones(4800) / 4800, "same") > .012
    duck = 1 - .50 * np.clip(np.convolve(talk.astype(float), np.ones(9600) / 9600, "same"), 0, 1)
    x = dry * .78 * duck[:, None] + voice[:, None] * 1.25
    x = np.tanh(x * 1.1) * np.minimum(1, np.arange(n) / (.01 * RATE))[:, None] * np.minimum(1, (n - np.arange(n)) / (.7 * RATE))[:, None]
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
