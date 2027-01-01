"""The sound of a slow-second film, all made on this computer: a voice, and noises worked out from what happens in the scene.

Voice: Kokoro (Apache 2.0), about 340 MB, once with `python3 scripts/sound.py --get-voice`. Or your own recordings:
"voice": {"files": "voice"} with voice/01.wav, voice/02.wav ... one for each spoken line.
Noises: the place at the speed the blink runs (a deep rumble in slow motion, a sizzle at real speed), a pulse that gets closer together,
and one noise for each row in "sounds": crack, thud, leap, burst, rewind, pop, land.
"""
import difflib
import hashlib
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "slow-second"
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

def mix(film, out):
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfilt
    data, n, rng = film.data, int((film.seconds + .1) * RATE), np.random.default_rng(4)
    clock = np.arange(n) / RATE
    T = lambda s: np.arange(int(s * RATE)) / RATE                                                                # noqa: E731
    band = lambda x, a, b: sosfilt(butter(2, [a, b], "bandpass", fs=RATE, output="sos"), x)                       # noqa: E731
    low = lambda x, a: sosfilt(butter(2, a, "lowpass", fs=RATE, output="sos"), x)                                 # noqa: E731
    noise = lambda s: rng.standard_normal(len(s))                                                                # noqa: E731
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

    # slowed down, frying is a deep rumble with single heavy bubbles; at real speed it is the sizzle everybody knows
    alive = np.clip(1 - clock / .5, 0, 1) * .6                                                                    # the first half second falls out of real time
    for r in data["real"]:
        alive = np.maximum(alive, np.clip((clock - r["at"] + .55) / .4, 0, 1))
    for k, seed in enumerate((1, 2)):
        air = np.random.default_rng(seed).standard_normal(n)
        dry[:, k] += (low(air, 95) * .16 + band(air, 110, 340) * .035) * (1 - .7 * alive) + (band(air, 2300, 9000) * .055 + band(air, 700, 2300) * .02) * alive
    dry += ((sweep(43.6 + 0 * clock) * .055 + sweep(65.4 + 0 * clock) * .03) * (1 - alive))[:, None]
    t = .2
    while t < film.seconds:
        if alive[min(n - 1, int(t * RATE))] < .5:
            s = T(.34)
            put(sweep(rng.uniform(55, 120) * (1 + 1.6 * s / .34)) * np.sin(np.pi * s / .34) ** 2, t, .06 * rng.uniform(.5, 1), rng.uniform(-.6, .6), .5)
            t += rng.uniform(.12, .42)
        else:
            s = T(.012)
            put(band(noise(s), 1500, 8000) * np.exp(-s * 420), t, rng.uniform(.08, .3), rng.uniform(-.7, .7), .1)
            t += rng.uniform(.01, .06)

    # a pulse that gets closer together towards the peak, and a chord that grows with it
    peak = next((q["at"] for q in data["sounds"] if q["is"] == "burst"), film.seconds * .7)
    t = .05
    while t < peak - .2:
        s = T(.5)
        put(sweep(48 + 62 * np.exp(-s * 26)) * np.exp(-s * 8.5) * np.minimum(1, s / .004), t, .30, 0, .15)
        t += 1.16 * (1 - .50 * min(1, t / peak))
    s = T(peak)
    for f, side in ((110, -.4), (164.8, .4), (220.5, 0), (329.6, .5)):
        put(sum(np.sin(2 * np.pi * f * h * s + h) / h ** 1.8 for h in range(1, 6)) * (s / peak) ** 1.7 * np.clip((peak - s) / .05, 0, 1), 0, .020, side, .8)

    for q in data["sounds"]:
        kind, at, k = q["is"], q["at"], q.get("by", 1)
        if kind == "crack":                              # a dry tear, stretched
            for j in range(16):
                s = T(.05)
                put(band(noise(s), 260 + 90 * j, 1500 + 260 * j) * np.exp(-s * 90), at + .55 * (j / 16) ** 1.6 + rng.uniform(0, .012), .42 * k * (1 - .045 * j), rng.uniform(-.5, .5), .5)
            s = T(.9)
            put(sweep(70 + 90 * np.exp(-s * 18)) * np.exp(-s * 6), at, .42 * k, 0, .3)
        elif kind == "thud":
            s = T(.8)
            put(sweep(46 + 75 * np.exp(-s * 20)) * np.exp(-s * 6.5) * np.minimum(1, s / .003) + low(noise(s), 300) * np.exp(-s * 22) * .5, at, .62 * k, 0, .3)
        elif kind == "leap":
            s = T(1.1)
            put(band(noise(s), 260, 1700) * np.sin(np.pi * (s / 1.1) ** .55) ** 2 * .55 + sweep(80 + 190 * s) * np.exp(-s * 5) * .35, at - .04, .52 * k, .15, .5)
        elif kind == "burst":                            # the loud moment, stretched: a deep blow and steam in bursts, one after the other
            long = q.get("long", 2)
            s = T(long)
            put(sweep(34 + 80 * np.exp(-s * 9)) * np.exp(-s * 2.1) * np.minimum(1, s / .004), at, 1.0 * k, 0, .35)
            for j, (d, v) in enumerate(((0, 1), (.22, .7), (.50, .75), (.85, .6))):
                s = T(max(.2, long - d))
                put((band(noise(s), 300, 2600) * .5 + band(noise(s), 2600, 7600) * .14) * np.exp(-s * 2.4) * np.minimum(1, s / .02), at + d, .62 * v * k, (-.35, .35, -.2, .2)[j], .5)
        elif kind == "rewind":
            long = q.get("long", .8)
            s = T(long)
            u = s / long
            put(band(noise(s), 500, 4200) * np.sin(np.pi * u) ** 1.5 * .30 + sweep(220 + 900 * u ** 2) * np.sin(np.pi * u) * .10 * (.6 + .4 * np.sin(2 * np.pi * 17 * s)), at, .62 * k, 0, .35)
        elif kind == "pop":                              # as short as in the kitchen: 50 thousandths of a second
            s = T(.16)
            put((band(noise(s), 350, 6500) * 1.1 + sweep(620 * np.exp(-s * 24) + 130) * .9) * np.exp(-s * 62) * np.minimum(1, s / .0006), at, 1.5 * k, 0, .16)
            for d in (.004, .009, .015):
                s = T(.03)
                put(band(noise(s), 900, 7000) * np.exp(-s * 190), at + d, .8 * k, rng.uniform(-.3, .3), .12)
        elif kind == "land":
            for d, v in ((0, 1), (.075, .4)):
                s = T(.07)
                put((band(noise(s), 240, 1800) * .7 + sweep(190 + 0 * s) * .5) * np.exp(-s * 75), at + d, .42 * v * k, .1, .15)

    voice = np.zeros(n)
    for x in film.lines:
        if x["wav"]:
            with wave.open(x["wav"]) as w:
                v = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
            i = int(x["at"] * RATE)
            voice[i:i + len(v)] += v[:n - i]
    s = T(1.0)
    echo = np.stack([np.random.default_rng(k).standard_normal(len(s)) * np.exp(-s * 7.5) for k in (1, 2)], 1)
    echo = np.stack([band(echo[:, k], 160, 4200) for k in (0, 1)], 1)
    echo /= np.sqrt((echo ** 2).sum(0))
    dry += np.stack([fftconvolve(wet[:, k], echo[:, k])[:n] for k in (0, 1)], 1) * .7
    talk = np.convolve(np.abs(voice), np.ones(4800) / 4800, "same") > .012
    duck = 1 - .52 * np.clip(np.convolve(talk.astype(float), np.ones(9600) / 9600, "same"), 0, 1)
    x = dry * .80 * duck[:, None] + voice[:, None] * 1.25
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
