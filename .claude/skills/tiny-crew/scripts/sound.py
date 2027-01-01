"""The sound of a tiny-crew film, all made on this computer: a voice, and noises worked out from what happens in the scene.

Voice: Kokoro (Apache 2.0), about 340 MB, once with `python3 scripts/sound.py --get-voice`. Or your own recordings:
"voice": {"files": "voice"} with voice/01.wav, voice/02.wav ... one for each spoken line.
Noises: a warm hum that sinks when the lights go out, a pulse, plugs that plop in and pop out, a pile that patters, small boots, yawns and snores.
"""
import difflib
import hashlib
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "tiny-crew"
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


def seats(world):
    """[(x, height)] of the seats, in the same order as in the picture"""
    if world.get("seats") is False:
        return []
    s = {"across": 5, "rows": 6, "gap": 1.3, "low": .98, **(world.get("seats") or {})}
    return [((i - (s["across"] - 1 - j % 2) / 2) * s["gap"], s["low"] + j * s["gap"] * .84) for j in range(s["rows"]) for i in range(s["across"] - j % 2)][:48]


def plugged(data):
    """Every plug that goes in or comes out: [(second, seat, kind, "in" or "out", light afterwards)]"""
    where, out = seats(data["world"]), []
    for a in sorted((a for a in data["acts"] if a["do"] in ("dock", "undock")), key=lambda a: a["at"]):
        free = {i for i in range(len(where))} - {i for i in range(len(where)) if [e for e in out if e[1] == i and e[0] <= a["at"]][-1:] and [e for e in out if e[1] == i and e[0] <= a["at"]][-1][3] == "in"}
        ids = list(range(len(where))) if a["seats"] == "all" else sorted(free) if a["seats"] == "free" else a["seats"]
        if a["do"] == "dock" and a.get("mix", True) and len(ids) > 6:
            ids = sorted(ids, key=lambda i: (i * 7.31 + 3.7) % 5.3)
        for n, i in enumerate(ids):
            if a["do"] == "dock":
                out.append((a["at"] + n * a.get("every", .12), i, a["kind"], "in", a.get("light", data["plugs"][a["kind"]].get("light", 0))))
            elif [e[3] for e in out if e[1] == i][-1:] == ["in"]:
                out.append((a["at"] + (0 if a.get("cut") else n * a.get("every", .1)), i, a.get("kind") or "", "cut" if a.get("cut") else "out", 1))
    return sorted(out)


def awake(data):
    """The rows [second, 0 to 1] of how many lights are on, for the hum and the pulse"""
    mood = [a for a in data["acts"] if a["do"] == "mood"]
    if mood:
        return mood[0]["rows"]
    n, on, rows = max(1, len(seats(data["world"]))), {}, [[0, 1.]]
    for t, i, _, _, light in plugged(data):
        on[i] = light
        rows.append([max(rows[-1][0] + .01, t + .2), 1 - sum(1 - v for v in on.values()) / n])
    return rows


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
    steps = np.arange(0, film.seconds + .3, .05)
    lights = awake(data)
    wake = np.interp(clock, steps, [value(lights, t) for t in steps])

    def put(x, at, loud=1., side=0., room=.25):
        i = int(at * RATE)
        if i < 0 or i >= n:
            return
        x = np.stack([x * min(1, 1 - side), x * min(1, 1 + side)], 1)[:n - i] * loud
        dry[i:i + len(x)] += x
        wet[i:i + len(x)] += x * room

    def camera(t):                                                 # the shot that runs now: where the camera stands
        rows = [c for c in data["camera"] if c["at"] <= t + 1e-6] or data["camera"][:1]
        return rows[-1]["v"]

    def near(t, x, y, z=0.):
        a, b, c = camera(t)[:3]
        return min(1., 3.2 / max(1.2, ((a - x) ** 2 + (b - y) ** 2 + (c - z) ** 2) ** .5))
    acts = lambda k: [a for a in data["acts"] if a["do"] == k]                                                   # noqa: E731

    # the place: a hum that sinks with the lights, water, a pulse, sparks that run along the nerves
    fall = .52 + .48 * wake
    for f, k in ((54, .050), (81.3, .034), (108.4, .026), (162.8, .012), (217, .006)):
        dry += (sweep(f * fall) * k * (.55 + .45 * wake) * (.8 + .2 * np.sin(clock * (.7 + f * .003))))[:, None] * np.array([1, .92])
    dry += (band(noise(film.seconds + .1)[:n], 120, 520) * (.030 + .012 * np.sin(clock * .9)))[:, None] * np.array([.9, 1])
    t = .1
    while t < film.seconds:
        w = float(wake[min(n - 1, int(t * RATE))])
        for d, k in ((0, 1.), (.17, .6)):
            s = T(.30)
            put(sweep(44 + 42 * np.exp(-s * 26)) * np.exp(-s * 13), t + d, .17 * k * (.55 + .45 * w), 0, .15)
        t += 1.15 - .52 * w
    t = .3
    while t < film.seconds:
        w = float(wake[min(n - 1, int(t * RATE))])
        if rng.random() < .15 + .85 * w:
            d = rng.uniform(.02, .07)
            put(band(noise(d), 2600, 9000) * np.exp(-T(d) * 90), t, .055 * rng.uniform(.3, 1), rng.uniform(-.8, .8), .9)
        t += rng.uniform(.05, .32)

    # plugs: jelly plops, a bean knocks; the light goes down or up with it
    where, hits = seats(data["world"]), plugged(data)
    for at, i, kind, way, light in hits:
        x, y = where[i]
        crowd = sum(abs(h[0] - at) < .35 for h in hits)
        k, side, shape = near(at, x, y) / crowd ** .38, max(-.8, min(.8, (x - camera(at)[0]) / 4)), data["plugs"].get(kind, {}).get("shape", "jelly")
        s, u = T(.26), rng.uniform(.86, 1.16)
        if way == "cut":
            continue
        if way == "out":
            put(sweep(u * (260 + 900 * np.minimum(1, s / .05))) * np.exp(-s * 34), at, .42 * k, side, .5)
            put(band(noise(.05), 900, 5200) * np.exp(-T(.05) * 90), at, .32 * k, side, .4)
            continue
        if shape in ("bean", "pill"):
            put(sweep(u * (210 + 90 * np.exp(-s * 60))) * np.exp(-s * 34) + .6 * sweep(u * 640 + 0 * s) * np.exp(-s * 60) + .3 * band(noise(.26), 1400, 6000) * np.exp(-s * 120), at, .55 * k, side, .45)
        else:
            put(sweep(u * (170 + 330 * np.minimum(1, s / .11))) * np.exp(-s * 19) * np.minimum(1, s / .004), at, .50 * k, side, .5)
            put(band(noise(.16), 500, 2600) * np.exp(-T(.16) * 32) * (.6 + .4 * np.sin(T(.16) * 210)), at - .05, .24 * k, side, .3)
        s = T(.42)
        put((sweep(u * (330 + 520 * s / .42)) if light > .5 else sweep(u * (430 * np.exp(-s * 3.6)))) * np.sin(np.pi * s / .42) ** .8 * (1 + .4 * np.sin(s * 60)), at + .03, .060 * k, side, .8)

    # a pile: each one that lands, and the wave when it moves
    for a in acts("pile"):
        x, z = a["place"]
        for (t0, n0), (t1, n1) in zip(a["rows"], a["rows"][1:]):
            m = int(min(n1 - n0, (t1 - t0) * 16))
            for t in np.linspace(t0, t1, max(1, m), endpoint=False) if m > 0 else []:
                s, u = T(.16), rng.uniform(.7, 1.3)
                put(sweep(u * (190 + 260 * np.minimum(1, s / .07))) * np.exp(-s * 30), t + .75 + rng.uniform(0, .05), .20 * near(t, x, .6, z) * rng.uniform(.4, 1), max(-.7, min(.7, x / 4)) + rng.uniform(-.15, .15), .4)
        if "rush" in a:
            t0, long = a["rush"]["at"], a["rush"]["long"] + .6
            s = T(long)
            swell = np.sin(np.pi * np.minimum(1, s / long)) ** .7
            put((low(noise(long), 150) * 2.2 + band(noise(long), 160, 900) * .32) * swell, t0, .42, 0, .4)
            for t in np.arange(t0, t0 + long, .028):
                q, u = T(.12), rng.uniform(.6, 1.5)
                put(sweep(u * (180 + 330 * np.minimum(1, q / .05))) * np.exp(-q * 34), t + rng.uniform(0, .02), .16 * rng.uniform(.3, 1), rng.uniform(-.7, .7), .4)

    # the crew: boots, yawns, snores, squeaks. Small throats: high voices
    def throat(f, open_, breath=.05):
        """f: pitch at every sample, open_: 0 to 1 how wide the mouth is"""
        ph = np.cumsum(f) / RATE % 1
        buzz = low(np.where(ph < .6, ph / .6, (1 - ph) / .4) * 2 - 1 + breath * rng.standard_normal(len(f)), 5200)
        return band(buzz, 420, 900) * (1 - open_) + band(buzz, 800, 1500) * open_ * 1.2 + band(buzz, 2300, 3400) * .35 * open_

    for c in data["crew"]:
        u, rows = rng.uniform(.9, 1.2), c["path"]
        at_ = lambda t, rows=rows: next((r[1] for r in reversed(rows) if r[0] <= t), rows[0][1])                    # noqa: E731
        for (t0, a, *_), (t1, b, *jump) in zip(rows, rows[1:]):
            far = 0 if jump else ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5
            v = far / (t1 - t0)
            if far < .1:
                continue
            m = max(2, int(far / (.25 + .27 * min(1, max(0, v - 1)))))
            for i in range(m):
                t, s = t0 + (i + .5) / m * (t1 - t0), T(.07)
                k = near(t, *((a[0] + b[0]) / 2, .1, (a[1] + b[1]) / 2))
                put(sweep(u * (130 + 210 * np.exp(-s * 70))) * np.exp(-s * 60) + .30 * band(noise(.07), 1500, 5000) * np.exp(-s * 95), t, .19 * k, max(-.7, min(.7, (a[0] + b[0]) / 7)), .3)
        for i, q in enumerate(c["acts"]):
            t, do, end = q[0], q[1], c["acts"][i + 1][0] if i + 1 < len(c["acts"]) else film.seconds
            x, z = at_(max(t, 0))[:2]
            k, side = near(max(t, 0), x, .7, z), max(-.7, min(.7, (x - camera(max(t, 0))[0]) / 3))
            if do == "yawn":
                long = (q[2] if len(q) > 2 else {}).get("long", 2.3) * .86
                s = T(long)
                w = s / long
                put(throat(u * (250 + 190 * np.sin(np.pi * np.minimum(1, w * 1.25)) - 120 * w + 5 * np.sin(s * 34)), np.sin(np.pi * w) ** .6, .5) * np.sin(np.pi * w) ** .7 * np.minimum(1, s / .15), max(0, t + .08), .30 * k, side, .5)
            elif do == "jolt":
                s = T(.24)
                put(throat(u * (420 + 520 * s / .24), np.ones(len(s)) * .7) * np.sin(np.pi * s / .24) ** .6, t + .03, .34 * k, side, .5)
                s = T(.5)
                put(sweep(150 + 90 * np.sin(s * 46) * np.exp(-s * 5) + 120 * s) * np.exp(-s * 8), t, .16 * k, side, .3)
            elif do == "buzz":
                for g in np.arange(max(t, 0), min(end, film.seconds), .121):
                    s = T(.03)
                    put(band(noise(.03), 1800, 6500) * np.exp(-s * 150), g + rng.uniform(0, .02), .085 * k, side, .2)
            elif do == "worry":
                for d, f in ((.05, 520), (.30, 390)):
                    s = T(.2)
                    put(throat(u * (f - 60 * s / .2), np.ones(len(s)) * .35) * np.sin(np.pi * s / .2) ** .6, t + d, .24 * k, side, .5)
            elif do in ("sleep", "drop"):
                if do == "drop":
                    s = T(.4)
                    put(sweep(62 + 110 * np.exp(-s * 26)) * np.exp(-s * 11) + .4 * band(noise(.4), 150, 1500) * np.exp(-s * 24), t + .60, .55 * k, side, .4)
                g = max(0, t) + (1.0 if do == "drop" else .2) + rng.uniform(0, .5)
                while g < min(end, film.seconds) - .4:             # in with a rattle, out with a small whistle
                    s = T(.75)
                    put(band(noise(.75), 170, 900) * (.5 + .5 * np.sign(np.sin(s * 2 * np.pi * 27 * u)) * .9) * np.sin(np.pi * s / .75) ** .8, g, .30 * k, side, .3)
                    s = T(.6)
                    put((sweep(u * (980 - 330 * s / .6)) * .22 + band(noise(.6), 700, 2600) * .3) * np.sin(np.pi * s / .6), g + .85, .16 * k, side, .5)
                    g += 1.75 * u

    for a in acts("bump"):
        for t in np.arange(a["at"] + .5 * a.get("every", .55), a["until"], a.get("every", .55)):
            s = T(.2)
            put(sweep(150 + 60 * np.exp(-s * 50)) * np.exp(-s * 26) + .5 * sweep(240 + 200 * np.sin(s * 70) * np.exp(-s * 12)) * np.exp(-s * 18), t, .50 * near(t, *where[a["seat"]]), 0, .4)
    for a in acts("shake"):
        s = T(.6)
        put(sweep(38 + 60 * np.exp(-s * 14)) * np.exp(-s * 6), a["at"], .55 * a.get("by", 1), 0, .3)
    for a in acts("label"):
        s = T(.12)
        put(sweep(420 + 520 * np.exp(-s * 30)) * np.exp(-s * 34) * np.minimum(1, s / .002), a["at"], .10)
    for c in data["camera"][1:]:
        if c["cut"]:
            s = T(.34)
            put(band(noise(.34), 260, 2400) * np.sin(np.pi * s / .34) ** 2, c["at"] - .19, .11, 0, .3)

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
