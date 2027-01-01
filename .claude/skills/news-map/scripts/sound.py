"""The sound of a news-map film, all made on this computer: a voice, music with tension, and noises worked out from what happens in the scene.

Voice: Kokoro (Apache 2.0), about 340 MB, once with `python3 scripts/sound.py --get-voice`. Or your own recordings:
"voice": {"files": "voice"} is a folder with 01.wav, 02.wav ... one for each spoken line, {"files": "take.wav"} one recording of all lines.
Noises: air when the camera dives, a low hit when a flag lands, paper for every strip, a tick for every letter. No explosions: this is news.
"""
import difflib
import hashlib
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "news-map"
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


def tidy(src, out, speed=1., cut=None):
    """Cut the silence at both ends, so a line starts when its words start, and shorten long pauses inside it."""
    trim = "silenceremove=start_periods=1:start_threshold=-46dB:start_silence="
    piece = ["-ss", f"{cut[0]:.3f}", "-t", f"{cut[1] - cut[0]:.3f}"] if cut else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", *piece, "-i", str(src), "-af", f"{trim}0.02,areverse,{trim}0.05,areverse,silenceremove=stop_periods=-1:stop_duration=0.18:stop_threshold=-42dB:stop_silence=0.14,atempo={speed},highpass=f=65,"
                    "acompressor=threshold=-20dB:ratio=2.2:attack=8:release=120,loudnorm=I=-17:TP=-2:LRA=7", "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le", str(out)], check=True)


def cuts(src, lines):
    """One recording of everything -> [(start, end)] of each line, cut in the middle of the pause between two lines."""
    ear = heard(src)
    if not ear:
        sys.exit("WRONG: one recording for all lines needs faster-whisper to find where each line starts. Or give a folder with one file for each line")
    norm = lambda w: re.sub(r"[^a-z0-9]", "", w.lower())                                                          # noqa: E731
    said, owner = [norm(w) for x in lines for w in x.split()], [i for i, x in enumerate(lines) for _ in x.split()]
    first, last = {}, {}
    for tag, a, b, c, _ in difflib.SequenceMatcher(None, said, [norm(e[0]) for e in ear], autojunk=False).get_opcodes():
        for k in range(b - a) if tag == "equal" else ():
            first.setdefault(owner[a + k], ear[c + k][1])
            last[owner[a + k]] = ear[c + k][2]
    if len(first) < len(lines):
        sys.exit(f"WRONG: line {min(set(range(len(lines))) - set(first)) + 1} can't be heard in {src}")
    edge = [max(0, first[0] - .3), *[(last[i] + first[i + 1]) / 2 for i in range(len(lines) - 1)], last[len(lines) - 1] + .6]
    return list(zip(edge, edge[1:]))


def speak(lines, voice, folder):
    """[(file, seconds)] in the order of the lines"""
    store = CACHE / "voice"
    store.mkdir(parents=True, exist_ok=True)
    if voice.get("files"):
        src, speed = Path(voice["files"]) if Path(voice["files"]).is_absolute() else folder / voice["files"], voice.get("speed", 1.0)
        if not src.exists():
            sys.exit(f"WRONG: there is no recording {src}")
        if src.is_file():
            key = hashlib.sha1(src.read_bytes() + repr((speed, lines, 3)).encode()).hexdigest()[:14]
            out = [store / f"{key}-{i:02d}.wav" for i in range(len(lines))]
            if not all(f.exists() for f in out):
                for f, piece in zip(out, cuts(src, lines)):
                    tidy(src, f, speed, piece)
            return [(str(f), length(f)) for f in out]
        have = sorted(p for p in src.iterdir() if p.suffix.lower() in (".wav", ".mp3", ".m4a", ".flac", ".ogg"))
        if len(have) != len(lines):
            sys.exit(f"WRONG: {src} has {len(have)} recordings, the film has {len(lines)} spoken lines")
        jobs = [(None, f, store / (hashlib.sha1(f.read_bytes() + repr((speed, 3)).encode()).hexdigest()[:16] + ".wav")) for f in have]
    else:
        name, speed = voice.get("name", "am_michael"), voice.get("speed", 1.1)
        jobs = [(t, None, store / (hashlib.sha1(f"{name}|{speed}|{t}".encode()).hexdigest()[:16] + ".wav")) for t in lines]
    k = None
    for text, src, to in jobs:
        if to.exists():
            continue
        if src:
            tidy(src, to, speed)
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

def around(x, shape):
    """np.convolve(x, shape, "same") by way of frequencies: the same numbers, in a moment instead of many seconds."""
    from scipy.signal import fftconvolve
    skip = (len(shape) - 1) // 2
    return fftconvolve(x, shape)[skip:skip + len(x)]


def speed(film, now):
    """How fast the camera moves at every moment, in widths of the picture: about 0 to 1."""
    import numpy as np
    rows = film.data["camera"]
    at = [r["at"] for r in rows]
    lat, lon, far = (np.interp(now, at, [f(r) for r in rows]) for f in (lambda r: r["lat"], lambda r: r["lon"], lambda r: np.log(r["wide"])))
    move = (np.abs(np.gradient(lon, now)) + np.abs(np.gradient(lat, now))) / np.exp(far) / 3 + np.abs(np.gradient(far, now)) / 2.4
    smooth = np.hanning(int(RATE * .36))
    return np.clip(around(move, smooth / smooth.sum()) - .10, 0, 1.2)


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

    # music: a dark held chord, a short string figure that never rests, a deep drum. It stops for a title card and comes back behind it
    beat, still = 60 / 112, [(q["at"] - .1, q["until"] - .05) for q in data["titles"]]
    open_ = lambda t: not any(a <= t < b for a, b in still)                                                      # noqa: E731
    chords = ((73.42, 110., 146.83, 174.61), (58.27, 116.54, 146.83, 174.61), (65.41, 98., 130.81, 155.56), (55., 110., 138.59, 164.81))
    long = beat * 8
    for j in range(int(film.seconds / long) + 1):
        s = T(long + .5)
        shape = np.minimum(1, s / .4) * np.clip((s[-1] - s) / .5, 0, 1)
        for f in chords[j % 4]:
            for side, cents in ((-.6, -6), (.6, 7)):
                g = f / 2 * 2 ** (cents / 1200)
                put(sum(np.sin(2 * np.pi * g * h * s + h * f) / h ** 1.35 for h in range(1, 13) if g * h < 1500) * shape * (.75 + .25 * np.sin(s * 5.8 + f)), j * long, .017, side, .8)
    for i, t in enumerate(np.arange(0, film.seconds - .5, beat / 4)):
        if not open_(t):
            continue
        notes, s = chords[int(t / long) % 4], T(.16)
        f = notes[(0, 2, 1, 3, 0, 2, 3, 1)[i % 8]] * 2
        put(sum(np.sin(2 * np.pi * f * h * s) / h for h in range(1, 9)) * np.exp(-s * 22) * np.minimum(1, s / .004), t, .042 * (1.35 if i % 4 == 0 else .85), -.35 if i % 2 else .35, .5)
        if i % 2 == 1:
            s = T(.05)
            put(band(noise(.06)[:len(s)], 6000, 12000) * np.exp(-s * 110), t, .035, .3, .2)
    for i, t in enumerate(np.arange(0, film.seconds - .6, beat * 2)):
        if open_(t):
            s = T(.7)
            put(sweep(44 + 62 * np.exp(-s * 30)) * np.exp(-s * 6.5) * np.minimum(1, s / .003), t, .34, 0, .25)
    # air when the camera dives or whips
    fast = speed(film, now)
    for k, seed in enumerate((1, 2)):
        air = np.random.default_rng(seed).standard_normal(n)
        dry[:, k] += (band(air, 260, 1100) * .30 + band(air, 1100, 5200) * .10) * np.clip(fast, 0, 1) ** 1.6
    # a flag lands: a low hit
    for t, much in data["hits"]:
        s = T(1.3)
        put(sweep(38 + 84 * np.exp(-s * 24)) * np.exp(-s * 4.2) * np.minimum(1, s / .002) + band(noise(1.3), 90, 700)[:len(s)] * np.exp(-s * 26) * .55, t, .52 * much, 0, .6)
    # paper, letters, arrows, small labels
    for q in [*data["strips"], *data["flyers"]]:
        s = T(.30)
        put(band(noise(.3), 1200, 7500)[:len(s)] * np.sin(np.pi * np.clip(s / .26, 0, 1)) ** 2 * (.6 + .4 * np.sin(s * 150)), max(0, q["at"] - .03), .15, .3 * q.get("side", 1), .3)
        put(sweep(150 + 90 * np.exp(-T(.12) * 60)) * np.exp(-T(.12) * 45), q["at"] + .22, .16, 0, .2)
    for q in data["calendars"]:
        for leaf in q["leaves"]:
            if "goes" in leaf:
                s = T(.42)
                put(band(noise(.42), 900, 8000)[:len(s)] * np.minimum(1, s / .05) * np.exp(-s * 6) * (.5 + .5 * np.random.default_rng(3).random(len(s) // 300 + 1).repeat(300)[:len(s)]), leaf["goes"] - .05, .30, .1, .3)
    for q in data["words"]:
        for i in range(len(q["says"].replace(" ", ""))):
            s = T(.09)
            put(sweep(420 + 500 * np.exp(-s * 90)) * np.exp(-s * 55), q["at"] + i * q.get("by", .045) + .16, .06, -.2 + .4 * i / len(q["says"]), .3)
    for q in data["arrows"]:
        s = T(q.get("long", .5) + .2)
        u = s / s[-1]
        put(band(noise(s[-1] + .1)[:len(s)], 500, 3500) * np.sin(np.pi * u) ** 2 * .8 + sweep(260 + 520 * u) * np.sin(np.pi * u) ** 2 * .12, q["at"], .13, 0, .4)
    for q in data["chips"]:
        s = T(.08)
        put(sweep(1250 - 300 * s / .08) * np.exp(-s * 60), q["at"], .06, 0, .3)
    # a title card: the air is sucked in, then one deep tone
    for q in data["titles"]:
        s = T(.5)
        put(band(noise(.5), 300, 4000)[:len(s)] * (s / .5) ** 3, q["at"] - .5, .22, 0, .4)
        s = T(2.)
        put(sweep(36.7 + 50 * np.exp(-s * 16)) * np.exp(-s * 1.9), q["at"], .55, 0, .7)
    s = T(2.6)
    put(sweep(36.7 + 40 * np.exp(-s * 9)) * np.exp(-s * 1.5), max(0, film.seconds - 1.9), .40, 0, .5)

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
    dry += np.stack([fftconvolve(wet[:, k], echo[:, k])[:n] for k in (0, 1)], 1) * .6
    talk = around(np.abs(voice), np.ones(4800) / 4800) > .012
    duck = 1 - .45 * np.clip(around(talk.astype(float), np.ones(9600) / 9600), 0, 1)
    x = dry * .70 * duck[:, None] + voice[:, None] * 1.3
    x = np.tanh(x * 1.1) * np.minimum(1, np.arange(n) / (.01 * RATE))[:, None] * np.minimum(1, (n - np.arange(n)) / (.5 * RATE))[:, None]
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
