"""The sound of a talking-character film, all made on this computer: voices that say how long each sound lasts, and noises worked out from the scene.

Voices: Kokoro (Apache 2.0), about 340 MB, once with `python3 scripts/sound.py --get-voice`. None of them is a real person you know, and there is no way
to copy a real voice here, on purpose.
Noises: the room of each place (a clock, creaking wood and water, rain), clay that is pressed when somebody changes, and what the hands pick up.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mouth  # noqa: E402

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "talking-character"
RATE, FRAME = 48000, 600 / 24000                                          # the model counts in steps of 25 thousandths of a second
FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
FROM = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
LONG = b"/encoder/Round_output_0"                                         # the place in the model that knows how long each sound lasts


# ---- voice

def model():
    kit = Path(__file__).resolve().parents[3] / "kit" / "models"
    for d in (Path(os.environ.get("KOKORO_DIR", "/none")), CACHE / "kokoro", CACHE.parent / "tiny-crew" / "kokoro", CACHE.parent / "launch-film" / "kokoro", kit):
        if all((d / f).exists() for f in FILES):
            return [str(d / f) for f in FILES]
    hf = CACHE.parent / "hyperframes" / "tts"                             # the same files, if HyperFrames already brought them
    pair = [hf / "models" / FILES[0], hf / "voices" / FILES[1]]
    return [str(p) for p in pair] if all(p.exists() for p in pair) else None


def has(package):
    try:
        __import__(package)
        return True
    except ImportError:
        return False


def ready():
    return {"voice": bool(has("kokoro_onnx") and model())}


def get_voice():
    import urllib.request
    (CACHE / "kokoro").mkdir(parents=True, exist_ok=True)
    for f in FILES:
        to = CACHE / "kokoro" / f
        if not to.exists():
            print(f"downloading {f}", flush=True)
            urllib.request.urlretrieve(FROM + f, to.with_suffix(".part"))
            to.with_suffix(".part").rename(to)
    print(CACHE / "kokoro")


def field(number, body):
    """One field of a protobuf message"""
    n, size = len(body), b""
    while True:
        size += bytes([n & 127 | (128 if n > 127 else 0)])
        n >>= 7
        if not n:
            return bytes([number << 3 | 2]) + size + body


_talker = None


def talker():
    """The model, with one more thing coming out of it: how long each sound lasts. The file on the disk stays as it is, the extra output is added in memory."""
    global _talker
    if _talker is None:
        import onnxruntime
        from kokoro_onnx import Kokoro
        if not model():
            sys.exit("There is no voice yet. Get it once (340 MB) with: python3 scripts/sound.py --get-voice")
        a, b = model()
        extra = field(7, field(12, field(1, LONG) + field(2, field(1, bytes([8, 1])))))
        onnxruntime.set_default_logger_severity(3)
        s = onnxruntime.InferenceSession(Path(a).read_bytes() + extra, providers=["CPUExecutionProvider"])
        s._model_path = a
        _talker = Kokoro.from_session(s, b)
    return _talker


def say(text, name, speed):
    """-> the sound (24000 a second), [(letter of the sound alphabet, start, end)] in seconds"""
    import numpy as np
    k = talker()
    if name not in k.voices:
        sys.exit(f'WRONG: there is no voice "{name}". English ones: {", ".join(v for v in sorted(k.voices) if v[0] in "ab")}')
    letters = k.tokenizer.known(" ".join(k.tokenizer.phonemize(text, "en-gb" if name[0] == "b" else "en-us").split()))
    tokens = k.tokenizer.tokenize(letters)
    if len(tokens) > 480:
        sys.exit("WRONG: one spoken line is too long, split it: " + text[:60])
    x, long = k.sess.run(None, {k._tokens_input: [[0, *tokens, 0]], "style": k.voices[name][len(tokens) - 1], "speed": np.array([speed], np.float32)})
    at = np.concatenate([[0], np.cumsum(long.ravel())]) * FRAME
    return x.ravel(), [(c, float(at[i + 1]), float(at[i + 2])) for i, c in enumerate(letters)]


def speak(lines):
    """lines: [(text, voice, speed)] -> [(file, seconds, sounds)]. The silence at both ends is cut, and the sounds move with it."""
    import numpy as np
    store, out = CACHE / "voice", []
    store.mkdir(parents=True, exist_ok=True)
    for text, name, speed in lines:
        wav = store / (hashlib.sha1(f"3|{name}|{speed}|{text}".encode()).hexdigest()[:16] + ".wav")
        if not wav.with_suffix(".json").exists():
            x, letters = say(text, name, speed)
            loud = np.sqrt(np.convolve(x ** 2, np.ones(240) / 240, "same"))
            on = np.flatnonzero(loud > .006)
            a, b = max(0, on[0] - 480), min(len(x), on[-1] + 1400)
            raw = wav.with_suffix(".raw.wav")
            with wave.open(str(raw), "wb") as w:
                w.setparams((1, 2, 24000, 0, "NONE", ""))
                w.writeframes((np.clip(x[a:b], -1, 1) * 32767).astype("<i2").tobytes())
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", "highpass=f=70,acompressor=threshold=-20dB:ratio=2:attack=8:release=120", "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le", str(wav)], check=True)
            raw.unlink()
            moved, _ = aligned([(c, p - a / 24000, q - a / 24000) for c, p, q in letters], str(wav))
            wav.with_suffix(".json").write_text(json.dumps(moved), encoding="utf-8")
        with wave.open(str(wav)) as w:
            out.append((str(wav), w.getnframes() / w.getframerate(), json.loads(wav.with_suffix(".json").read_text(encoding="utf-8"))))
    return out


def aligned(letters, wav):
    """The model names its sounds about 60 thousandths of a second later than you hear them, more in some voices. So: how loud should each sound be, how loud is the
    finished file, and which shift fits best? All times move by that."""
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    y = sosfiltfilt(butter(4, [300, 3500], "bandpass", fs=RATE, output="sos"), samples(wav))
    e = np.sqrt(np.convolve(y ** 2, np.ones(480) / 480, "same"))[::240]
    e, p, best = np.pad(np.minimum(e / np.percentile(e, 90), 1), 40), np.zeros(len(e) + 80), (-9., 0)
    for c, a, b, _ in mouth.sounds(letters):
        p[40 + max(0, int(a * 200)):40 + int(b * 200)] = 1. if c in mouth.VOWELS else .55 if c in "lɹrwj" else .3 if c in "mnŋ" else .12 if c in "vðzʒ" else 0. if c == "_" else .02
    for k in range(-24, 5):                                               # 120 early to 20 late
        best = max(best, (float(np.corrcoef(np.roll(p, k), e)[0, 1]) - abs(k + 12) * .004, k))
    return [(c, round(a + best[1] / 200, 4), round(b + best[1] / 200, 4)) for c, a, b in letters], best


def guess(text):
    """Without a voice: letters stand for sounds, each with the same time. Good enough for a first look."""
    out, t = [], .05
    for c in re.sub(r"[^a-z ,.!?]", "", text.lower()):
        d = .05 if c in " ,.!?" else .065
        out.append((c if c not in "cqxy" else "k", t, t + d))
        t += d
    return None, t + .1, out


def samples(wav):
    import numpy as np
    with wave.open(wav) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768


def ears(wav):
    """dip(a, b): the moment between a and b when the bright part of the voice is quietest, that is where the lips are shut. loud(t): 0 to 1."""
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    if not wav:
        return None, None
    x, step = samples(wav), RATE // 200
    bright = sosfiltfilt(butter(4, [900, 5000], "bandpass", fs=RATE, output="sos"), x)
    level = lambda y, n: np.sqrt(np.convolve(y ** 2, np.ones(n) / n, "same"))[::step] + 1e-6                     # noqa: E731
    high, all_ = level(bright, 720), level(x, 2400)
    top = np.percentile(all_, 95)

    def dip(a, b):
        i, j = max(0, int(a * 200)), min(len(high), int(b * 200) + 1)
        if j - i < 2:
            return (a + b) / 2
        q = high[i:j]
        low = np.flatnonzero(q <= q.min() * 1.25)                         # the middle of the quiet, not its last moment
        return (i + float(low.mean())) / 200
    return dip, lambda t: float(min(1., all_[min(len(all_) - 1, max(0, int(t * 200)))] / top))


def words(text, letters, long):
    """[(word, start, end)] inside one line, from the sounds between the spaces"""
    say_, groups, now = text.split(), [], None
    for c, a, b in letters:
        if c == " ":
            now = None
        elif c not in ",.!?;:—…-":
            if now is None:
                now = [a, b]
                groups.append(now)
            now[1] = b
    if len(groups) == len(say_):
        return [(w, max(0, a), min(long, b)) for w, (a, b) in zip(say_, groups)]
    a, b = (groups[0][0], groups[-1][1]) if groups else (0, long)         # two words spoken as one: share the time by length
    size = [len(w) + 1.5 for w in say_]
    at = [sum(size[:i]) / sum(size) for i in range(len(size) + 1)]
    return [(w, a + p * (b - a), a + q * (b - a)) for w, p, q in zip(say_, at, at[1:])]


# ---- noises

def mix(film, out):
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfilt
    data, n, rng = film.data, int((film.seconds + .1) * RATE), np.random.default_rng(4)
    clock = np.arange(n) / RATE
    T = lambda s: np.arange(int(s * RATE)) / RATE                                                                # noqa: E731
    band = lambda x, a, b: sosfilt(butter(2, [a, b], "bandpass", fs=RATE, output="sos"), x)                       # noqa: E731
    noise = lambda s: rng.standard_normal(int(round(s * RATE)))                                                  # noqa: E731
    sweep = lambda f: np.sin(2 * np.pi * np.cumsum(f) / RATE)                                                    # noqa: E731
    dry, wet = np.zeros((n, 2)), np.zeros((n, 2))

    def put(x, at, loud=1., side=0., room=.25):
        i = int(at * RATE)
        if i < 0 or i >= n:
            return
        x = np.stack([x * min(1, 1 - side), x * min(1, 1 + side)], 1)[:n - i] * loud
        dry[i:i + len(x)] += x
        wet[i:i + len(x)] += x * room

    def fit(x):
        return np.pad(x, (0, max(0, n - len(x))))[:n]

    # each place has its own room, and they cross over while the clay is pressed
    turns = data["turns"]
    for i, (a, b, who) in enumerate(turns):
        place = data["who"][who]["place"]
        lo = turns[i - 1][1] if i else -1
        hi = turns[i + 1][0] if i + 1 < len(turns) else film.seconds + 1
        k = np.interp(clock, [lo, a if i else 0, b, hi] if lo < a else [a - .01, a, b, hi], [0 if i else 1, 1, 1, 0 if i + 1 < len(turns) else 1])
        side = np.stack([k * .9, k], 1)
        if place == "workshop":
            dry += fit(np.sin(2 * np.pi * 50 * clock) * .006 + np.sin(2 * np.pi * 100.3 * clock) * .004 + band(noise(film.seconds + .2)[:n], 90, 420) * .012)[:, None] * side
            for t in np.arange(.4, film.seconds, .5):
                if k[min(n - 1, int(t * RATE))] > .5:
                    s = T(.05)
                    put(band(noise(.05), 2200, 5200) * np.exp(-s * 160) + .4 * sweep(1900 + 0 * s) * np.exp(-s * 190), t, .055, .5, .5)
        elif place == "cabin":
            swell = .5 + .5 * np.sin(clock * 1.9)
            dry += fit(band(noise(film.seconds + .2)[:n], 140, 900) * (.012 + .030 * swell ** 2))[:, None] * side
            for t in np.arange(max(0, lo) + .3, min(hi, film.seconds), .95):
                s, u = T(.42), rng.uniform(.8, 1.3)
                put(np.sign(sweep(u * (62 + 34 * s / .42))) * .16 * band(noise(.42), 300, 1500) * np.sin(np.pi * s / .42) ** 2, t, .42, rng.uniform(-.7, .7), .6)
        else:
            rain = band(noise(film.seconds + .2)[:n], 900, 9000) * .020 + band(noise(film.seconds + .2)[:n], 200, 900) * .016
            dry += fit(rain)[:, None] * side
            for t in np.arange(max(0, lo), min(hi, film.seconds), .045):
                s, u = T(.05), rng.uniform(.6, 1.7)
                put(sweep(u * (700 + 600 * np.exp(-s * 90))) * np.exp(-s * 110), t + rng.uniform(0, .04), .035 * rng.uniform(.2, 1), rng.uniform(-.8, .8), .5)

    # somebody is pressed into somebody else: wet clay, thumbs, a pop at the end
    for a, b in ((x[1], y[0]) for x, y in zip(turns, turns[1:])):
        for i, t in enumerate(np.arange(a - .10, b + .08, .085)):
            s, u = T(.13), rng.uniform(.7, 1.3)
            put(band(noise(.13), 260 * u, 1500 * u) * np.sin(np.pi * s / .13) ** 1.5 * (.6 + .4 * np.sin(s * 330 * u)), t, .50, (-1) ** i * .4, .25)
            put(sweep(u * (120 + 190 * s / .13)) * np.sin(np.pi * s / .13) ** 2, t, .22, (-1) ** i * .3, .2)
        s = T(.16)
        put(sweep(210 + 620 * np.minimum(1, s / .06)) * np.exp(-s * 30), b - .03, .30, 0, .5)
        s = T(.5)
        put(sweep(46 + 60 * np.exp(-s * 20)) * np.exp(-s * 9), a + .02, .40, 0, .2)

    for x in data["acts"]:
        if x["do"] == "pull":                                             # clay that stretches, slips away and wobbles
            s = T(x["until"] - x["at"])
            put(sweep(170 + 330 * (s / s[-1]) ** 1.6 + 16 * np.sin(s * 70)) * np.minimum(1, s / .05) * .5 + band(noise(x["until"] - x["at"])[:len(s)], 500, 2400) * .22 * (.5 + .5 * np.sin(s * 120)), x["at"], .15, 0, .2)
            s = T(.45)
            put(sweep(330 + 210 * np.cos(s * 24 * 2) * np.exp(-s * 6)) * np.exp(-s * 10) + .5 * band(noise(.45), 900, 5000) * np.exp(-s * 90), x["until"], .42, 0, .35)
        if x["do"] != "hand":
            continue
        side = .35 if x.get("side") == "left" else -.35
        for t, k in ((x["at"], 1.), (x["until"], .6)):
            s = T(.22)
            put(band(noise(.22), 500, 3000) * np.sin(np.pi * s / .22) ** 2, t, .035 * k, side, .2)                    # the sleeve
            if x.get("hold") == "paper":
                for d in rng.uniform(.05, .5, 7):
                    s = T(.05)
                    put(band(noise(.05), 1800, 9000) * np.exp(-s * 80), t + d, .075 * k * rng.uniform(.4, 1), side, .3)
            elif x.get("hold"):
                s = T(.12)
                put((sweep(520 + 0 * s) + .5 * sweep(1370 + 0 * s)) * np.exp(-s * 60), t + .24, .06 * k, side, .4)

    voice = np.zeros(n)
    for x in film.lines:
        if x["wav"]:
            v, i = samples(x["wav"]), int(x["at"] * RATE)
            v = v * (.115 / max(1e-3, np.sqrt((v[np.abs(v) > .02] ** 2).mean())))                                    # all three as loud as each other
            voice[i:i + len(v)] += v[:n - i]
    s = T(.6)
    echo = np.stack([band(np.random.default_rng(k).standard_normal(len(s)) * np.exp(-s * 11), 200, 4800) for k in (1, 2)], 1)
    echo /= np.sqrt((echo ** 2).sum(0))
    wet += voice[:, None] * .055
    dry += np.stack([fftconvolve(wet[:, k], echo[:, k])[:n] for k in (0, 1)], 1) * .7
    talk = np.convolve(np.abs(voice), np.ones(4800) / 4800, "same") > .01
    duck = 1 - .35 * np.clip(np.convolve(talk.astype(float), np.ones(9600) / 9600, "same"), 0, 1)
    x = dry * duck[:, None] + voice[:, None] * 2.6
    x = np.tanh(x * 1.05) * np.minimum(1, np.arange(n) / (.01 * RATE))[:, None] * np.minimum(1, (n - np.arange(n)) / (.25 * RATE))[:, None]
    x *= .9 / np.abs(x).max()
    with wave.open(str(out), "wb") as w:
        w.setparams((2, 2, RATE, 0, "NONE", ""))
        w.writeframes((x * 32767).astype("<i2").tobytes())


def loudness(f):
    said = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-vn", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", said)[-1])


if __name__ == "__main__":
    if "--get-voice" in sys.argv:
        get_voice()
    else:
        print(__doc__)
