"""The sound of a size-lineup film, all made on this computer: a voice, and noises worked out from what happens in the scene.

Voice: Kokoro (Apache 2.0), about 340 MB, once with `python3 scripts/sound.py --get-voice`. Or your own recordings:
"voice": {"files": "voice"} with voice/01.wav, voice/02.wav ... one for each spoken line.
Noises: wind over the plain, the voice of each thing (buzz, wings, jet, props) as loud as it is near, air pushed aside when a bigger one
comes, a tape for every measuring line, and a chord that grows wider and deeper with the list.
"""
import difflib
import hashlib
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "size-lineup"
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

# what fills the air when a new thing comes: each chord wider and deeper than the one before it
CHORDS = ((293.7, 440), (146.8, 220, 293.7, 370), (123.5, 185, 246.9, 293.7), (98, 146.8, 196, 246.9, 293.7), (110, 164.8, 220, 277.2, 329.6), (36.7, 73.4, 110, 146.8, 185, 220, 293.7, 370, 440))


def came(x):
    """When a thing starts to come in, and when it has arrived."""
    a = x.get("from", x["path"][0][0])
    return a, next((r[0] for r in x["path"] if r[0] > a), a + .8)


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
    sweep = lambda f: np.sin(2 * np.pi * np.cumsum(f) / RATE)                                                    # noqa: E731
    slow = lambda s, k: np.interp(clock, np.arange(0, film.seconds + 2, s), rng.uniform(-1, 1, len(np.arange(0, film.seconds + 2, s)))) * k                      # noqa: E731

    def put(x, at, loud=1., side=0., room=.25):
        i = int(at * RATE)
        if i < 0:
            x, i = x[-i:], 0
        if i >= n or not len(x):
            return
        x = np.stack([x * min(1, 1 - side), x * min(1, 1 + side)], 1)[:n - i] * loud
        dry[i:i + len(x)] += x
        wet[i:i + len(x)] += x * room

    # the place: wind over an empty plain, in gusts
    gust = 1 + slow(1.7, .45) + slow(.6, .15)
    for k, seed in enumerate((1, 2)):
        air = np.random.default_rng(seed).standard_normal(n)
        dry[:, k] += (band(air, 70, 420) * .050 + band(air, 420, 1500) * .010 + band(air, 2500, 7000) * .0022) * gust

    # every thing with its own voice, as loud as it is near. Distance counts in lengths of the thing: a bee at your nose and a jumbo over a field are both near
    near = film.near
    for i, x in enumerate(data["things"]):
        kind, long = near["kinds"][i], x["metres"]
        if not kind:
            continue
        when = np.arange(len(near["rows"])) * near["step"]
        far, side = np.interp(clock, when, [r[i][0] for r in near["rows"]]), np.interp(clock, when, [r[i][1] for r in near["rows"]])
        a, b = x.get("from", 0), x.get("until", film.seconds + 1)
        k = np.minimum(1, 2.3 / np.maximum(far, .01)) ** 1.7 * np.clip((clock - a) / .3, 0, 1) * np.clip((b - clock) / .3, 0, 1) * (.35 if x.get("again") else 1)
        if k.max() < .01:
            continue
        if kind == "buzz":
            f = 172 * (1 + slow(.13, .035) + slow(.5, .05))
            ph = np.cumsum(f) / RATE
            y = sum(np.sin(2 * np.pi * h * ph + h) * v for h, v in ((1, 1), (2, .8), (3, .62), (4, .35), (5, .30), (6, .16), (8, .1), (11, .05))) * (.8 + .2 * np.sin(clock * 47)) * .085
        elif kind == "wings":
            beat = {True: .42, False: .62}[long < 6]
            stroke = np.maximum(0, np.sin(2 * np.pi * beat * clock)) ** 1.6 + .45 * np.maximum(0, -np.sin(2 * np.pi * beat * clock)) ** 2
            top = 1500 / long ** .45
            y = band(rng.standard_normal(n), top * .16, top) * stroke * .30 + band(rng.standard_normal(n), 1500, 5200) * stroke ** 2 * .035
        elif kind == "jet":
            y = low(rng.standard_normal(n), 130) * .62 + band(rng.standard_normal(n), 180, 1300) * .13 + band(rng.standard_normal(n), 1800, 5200) * .022
            y += (sweep(1880 + slow(1.1, 14)) + .6 * sweep(2470 + slow(1.3, 18))) * .0045
        elif kind == "props":
            y = sum(sweep(f + slow(.9, .5)) * v for f, v in ((41, .30), (41.8, .24), (82.5, .20), (83.4, .16), (124, .11), (165.5, .07), (207, .04), (290, .02))) * .34 * (.8 + .2 * np.sin(2 * np.pi * 13.8 * clock)) + low(rng.standard_normal(n), 260) * .16
        else:
            y = low(rng.standard_normal(n), 300) * .12
        y = y * k * .8
        dry[:] += np.stack([y * np.minimum(1, 1 - side * .7), y * np.minimum(1, 1 + side * .7)], 1)
        wet[:] += np.stack([y, y], 1) * .10

    # each arrival: air pushed aside, lower the bigger it is, and a soft blow you feel more than hear
    new = [x for x in data["things"] if not x.get("again")]
    for i, x in enumerate(new):
        a, b = came(x)
        size, s = i / max(1, len(new) - 1), T(max(.5, b - a + .5))
        u = s / s[-1]
        if i:
            y = noise(s[-1] + 2 / RATE)[:len(s)]
            put((band(y, 700 - 520 * size, 3000 - 2100 * size) * .30 + low(y, 160) * .8 * size) * np.sin(np.pi * u ** 1.25) ** 1.7, a, .34 + .28 * size, .25 * (1 - size), .5)
            s = T(1.6)
            put(sweep(34 + 16 * (1 - size) + 50 * np.exp(-s * 13)) * np.exp(-s * (4.6 - 2.4 * size)) * np.minimum(1, s / .006), a + (b - a) * .72, .22 + .40 * size, 0, .35)
    for x in data["things"]:
        if x.get("again"):
            s = T(.9)
            put(low(noise(.9), 420) * np.sin(np.pi * s / .9) ** 2, came(x)[1] - .75, .30, .3, .4)
    for q in data["shakes"]:
        s = T(q.get("long", 0) + 1.2)
        put(low(noise(s[-1] + 2 / RATE)[:len(s)], 70) * np.minimum(1, s / max(.02, q.get("rise", .05))) * np.exp(-np.maximum(0, s - q.get("long", 0)) * 4), q["at"], .9 * q.get("by", 1), 0, .2)

    # the line that measures: a tape running out, then a small bell
    for x in data["things"]:
        for q in x["labels"]:
            for j in range(9):
                put(band(noise(.018), 1900, 6500) * np.exp(-T(.018) * 260), q["at"] + .34 * (j / 9) ** .8, .10, .2, .3)
            s = T(.9)
            put((sweep(880 + 0 * s) + .5 * sweep(1320 + 0 * s) + .2 * sweep(2640 + 0 * s)) * np.exp(-s * 7) * np.minimum(1, s / .003), q["at"] + .36, .030, .1, .9)

    # a chord that grows with the list, and light plucks that keep it walking
    starts = [0., *(came(x)[0] + .55 * (came(x)[1] - came(x)[0]) for x in new[1:])]
    for i, a in enumerate(starts):
        b = starts[i + 1] if i + 1 < len(starts) else film.seconds
        notes, s, size = CHORDS[round(i * (len(CHORDS) - 1) / max(1, len(starts) - 1))], T(b - a + .9), i / max(1, len(starts) - 1)
        shape = np.minimum(1, s / (.35 + .5 * size)) * np.clip((s[-1] - s) / .9, 0, 1)
        for f in notes:
            for side, cents in ((-.6, -5), (.0, 0), (.6, 6)):
                g = f * 2 ** (cents / 1200)
                y = sum(np.sin(2 * np.pi * g * h * s + h * f) / h ** (1.9 - .45 * size) for h in range(1, 9) if g * h < 5000)
                put(y * shape * (.85 + .15 * np.sin(s * 1.3 + f)), a, (.013 + .009 * size) * (1.5 if f < 80 else 1), side, .8)
        up = [f * (2 if f < 200 else 1) for f in notes if f > 60]
        for j, t in enumerate(np.arange(a, b, .30)):
            p, s = up[(j * 2) % len(up)] * (2 if j % 4 == 3 else 1), T(.8)
            put((np.sin(2 * np.pi * p * s) + .35 * np.sin(4 * np.pi * p * s) * np.exp(-s * 9)) * np.exp(-s * 6.5) * np.minimum(1, s / .003), t, (.022 + .012 * size) * (1 if j % 4 == 0 else .6), -.4 + .8 * (j % 3) / 2, .9)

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
