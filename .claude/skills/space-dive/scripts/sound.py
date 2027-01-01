"""The sound of a space-dive film, all made on this computer: a voice, and noises worked out from what happens in the scene.

Voice: Kokoro (Apache 2.0), about 340 MB, once with `python3 scripts/sound.py --get-voice`. Or your own recordings:
"voice": {"files": "voice"} with voice/01.wav, voice/02.wav ... one for each spoken line.
Noises: the roar of the gas, a heart that beats faster, a pull into the line, a deep fall behind it, and one tick for each second the clock counts.
"""
import difflib
import hashlib
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "space-dive"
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

def fall(film, clock):
    """How deep we are at every moment, 0 far away to 1 at the line and after it."""
    import numpy as np
    rows = film.data["fall"]
    r = np.exp(np.interp(clock, [q[0] for q in rows], [np.log(max(q[1], 1e-3)) for q in rows]))
    top = max(q[1] for q in rows)
    return np.clip(1 - np.log(np.maximum(r, min(q[1] for q in rows)) / min(q[1] for q in rows)) / np.log(top / min(q[1] for q in rows)), 0, 1)


def ticks(clock):
    """When a true second is over while the clock of the scene runs, with the number it then shows."""
    a, b, n = clock["from"], clock["until"], clock["seconds"]
    return [(a + (n - k) / n * (b - a), k) for k in range(int(n), -1, -1)]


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

    deep, c = fall(film, now), data.get("clock")
    line, last = (c["from"], c["until"]) if c else (film.seconds * .6, film.seconds - 1.5)
    before, after = np.clip((line - now) / .10, 0, 1), np.clip((now - line) / .25, 0, 1) * np.clip((film.seconds - now) / 2.5, 0, 1)

    # the gas we fly over: a wide roar that grows with the fall and is cut off at the line
    for k, seed in enumerate((1, 2)):
        air, turn = np.random.default_rng(seed).standard_normal(n), 1 + .35 * np.sin(2 * np.pi * .21 * now + k * 1.6)
        dry[:, k] += (low(air, 110) * (.10 + .34 * deep) + band(air, 140, 700) * (.030 + .075 * deep) + band(air, 900, 4200) * (.004 + .020 * deep)) * turn * before
        dry[:, k] += (low(air, 60) * .26 + band(air, 90, 240) * .020) * after                                    # behind it: only the deep, through a wall

    # a slow chord, in two halves: open before the line, close and glassy behind it
    for a, b, notes, tone in ((0, line, (36.7, 73.4, 110, 146.8, 174.6, 220, 329.6), 1.25), (line, film.seconds, (34.6, 69.3, 103.8, 138.6, 155.6, 830.6, 1244.5), 1.9)):
        s = T(b - a + .5)
        shape = np.minimum(1, s / 1.2) * np.clip((s[-1] - s) / .5, 0, 1)
        for f in notes:
            for side, cents in ((-.6, -6), (.6, 7)):
                g = f * 2 ** (cents / 1200)
                y = sum(np.sin(2 * np.pi * g * h * s + h * f) / h ** tone for h in range(1, 10) if g * h < 3200)
                put(y * shape * (.75 + .25 * np.sin(s * (.7 + f % 1) + f)), a, .017 * (2.2 if f < 60 else 1 if f < 500 else .10), side, .9)
    # a heart that beats faster the closer we come
    t = .1
    while t < line - .15:
        k, s = float(np.interp(t, now, deep)), T(.5)
        for off, loud in ((0, 1), (.17, .6)):
            put(sweep(44 + 62 * np.exp(-s * 34)) * np.exp(-s * 11) * np.minimum(1, s / .004), t + off, (.30 + .26 * k) * loud, 0, .2)
        t += 1.15 - .50 * k
    # light picks that walk through the chord before the line
    for i, t in enumerate(np.arange(.05, line - .4, .29)):
        p, s = (293.7, 440, 587.3, 659.3, 440, 698.5, 587.3, 440)[i % 8], T(1.1)
        put((np.sin(2 * np.pi * p * s) + .4 * np.sin(4 * np.pi * p * s) * np.exp(-s * 8)) * np.exp(-s * 5) * np.minimum(1, s / .003), t, .030 if i % 4 else .044, -.6 + 1.2 * ((i * 3) % 5) / 4, 1.0)

    # into the line: everything is pulled up and stops. Then a fall into the deep
    s = T(1.9)
    u = s / s[-1]
    put((band(noise(2.0)[:len(s)], 500, 6000) * .30 + sweep(70 + 520 * u ** 3) * .22 + sweep(105 + 790 * u ** 3) * .12) * u ** 2.6, line - 1.9, .85, 0, .5)
    s = T(3.2)
    put(sweep(26 + 74 * np.exp(-s * 2.4)) * np.exp(-s * 1.15) * np.minimum(1, s / .006), line, .95, 0, .5)
    put(low(noise(1.2), 300) * np.exp(-T(1.2) * 6), line, .7, 0, .8)
    for q in data["lines"]:
        s = T(1.3)
        put((sweep(880 + 0 * s) + .6 * sweep(1318 + 0 * s) + .25 * sweep(2637 + 0 * s)) * np.exp(-s * 4) * np.minimum(1, s / .02), q["at"] + .1, .050, .15, 1.)

    # the clock: one tick for each true second, harder at the end, then nothing
    for t, k in ticks(c) if c else []:
        hard, s = 1 if k <= 3 else .55, T(.16)
        put((sweep(1900 + 900 * np.exp(-s * 300)) * np.exp(-s * 60) + .8 * band(noise(.17)[:len(s)], 2500, 8000) * np.exp(-s * 170) + 1.1 * sweep(180 + 0 * s) * np.exp(-s * 45)), t, .22 * hard, -.15 if k % 2 else .15, .55)
    for q in data["shakes"]:
        s = T(q.get("long", 0) + 1)
        put(low(noise(s[-1] + 2 / RATE)[:len(s)], 85) * np.minimum(1, s / max(.02, q.get("rise", .05))) * np.exp(-np.maximum(0, s - q.get("long", 0)) * 5), q["at"], .85 * q.get("by", 1), 0, .2)
    # the end: a long tone that sinks away with the last ring of light
    s = T(max(1.5, film.seconds - last))
    u = s / s[-1]
    put(low(noise(.9), 180) * np.exp(-T(.9) * 7), last, 1.3, 0, .9)
    for f, v in ((622.3, .05), (311.1, .07), (155.6, .09)):
        put(sweep(f * (1 - .5 * u ** 1.5)) * np.minimum(1, s / .05) * (1 - u) ** 1.2, last, v, .3 if f < 400 else -.3, 1.)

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
