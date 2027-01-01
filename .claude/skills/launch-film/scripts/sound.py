"""The sound of a launch film: a voice, music and effects, all made on this computer.

Voice: Kokoro (Apache 2.0), about 340 MB, downloaded once with `python3 scripts/sound.py --get-voice`. Or your own recordings:
"voice": {"files": "voice"} with voice/01.wav, voice/02.wav ... in the order of the spoken lines (`film.py film.json --plan` shows them).
Music and effects are written with numpy, so nobody else owns a part of them. Your own music: "music": "song.mp3".
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "launch-film"
RATE = 48000
FILES = {"kokoro-v1.0.onnx": 300e6, "voices-v1.0.bin": 20e6}
FROM = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"


# ---- voice

def model():
    for d in (Path(os.environ.get("KOKORO_DIR", "/none")), CACHE / "kokoro"):
        if all((d / f).exists() for f in FILES):
            return [str(d / f) for f in FILES]
    hf = CACHE.parent / "hyperframes" / "tts"                     # the same files, if HyperFrames already brought them
    pair = [hf / "models" / "kokoro-v1.0.onnx", hf / "voices" / "voices-v1.0.bin"]
    return [str(p) for p in pair] if all(p.exists() for p in pair) else None


def ready():
    try:
        import kokoro_onnx  # noqa: F401
        has = True
    except ImportError:
        has = False
    return {"kokoro voice": bool(has and model())}


def get_voice():
    import urllib.request
    (CACHE / "kokoro").mkdir(parents=True, exist_ok=True)
    for f, size in FILES.items():
        to = CACHE / "kokoro" / f
        if not to.exists():
            print(f"downloading {f}, about {size / 1e6:.0f} MB", flush=True)
            urllib.request.urlretrieve(FROM + f, to.with_suffix(".part"))
            to.with_suffix(".part").rename(to)
    print("voice is ready")


def length(f):
    with wave.open(str(f)) as w:
        return w.getnframes() / w.getframerate()


def tidy(src, out):
    """Cut the silence at both ends, so scenes start when the words start."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", "silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.02,areverse,silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.05,areverse,"
                    "highpass=f=75,acompressor=threshold=-20dB:ratio=2.2:attack=8:release=120,loudnorm=I=-17:TP=-2:LRA=7", "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le", str(out)], check=True)


def speak(lines, voice, folder):
    """{line: (file, seconds)}"""
    store = CACHE / "voice"
    store.mkdir(parents=True, exist_ok=True)
    out, todo = {}, []
    if voice.get("files"):
        have = sorted(p for p in (folder / voice["files"]).iterdir() if p.suffix.lower() in (".wav", ".mp3", ".m4a", ".flac", ".ogg"))
        if len(have) != len(lines):
            sys.exit(f"WRONG: {voice['files']} has {len(have)} recordings, the film has {len(lines)} spoken lines")
        for t, f in zip(lines, have):
            to = store / (hashlib.sha1(f.read_bytes()).hexdigest()[:16] + ".wav")
            if not to.exists():
                tidy(f, to)
            out[t] = (str(to), length(to))
        return out
    name, speed = voice.get("name", "am_michael"), voice.get("speed", 1.0)
    for t in lines:
        f = store / (hashlib.sha1(f"{name}|{speed}|{t}".encode()).hexdigest()[:16] + ".wav")
        out[t] = f
        if not f.exists():
            todo.append((t, f))
    if todo:
        try:
            import kokoro_onnx
            import numpy as np
        except ImportError:
            sys.exit("The voice needs the package kokoro-onnx (add --with kokoro-onnx to uv run), or use your own recordings.")
        if not model():
            sys.exit("The voice is not on this computer yet (340 MB). Get it with: python3 scripts/sound.py --get-voice")
        k = kokoro_onnx.Kokoro(*model())
        for t, f in todo:
            x, rate = k.create(t, voice=name, speed=speed, lang="en-gb" if name[0] == "b" else "en-us")
            raw = f.with_suffix(".raw.wav")
            with wave.open(str(raw), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
            tidy(raw, f)
            raw.unlink()
    return {t: (str(f), length(f)) for t, f in out.items()}


# ---- music and effects

def mix(film, out):
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfilt
    n, rng = int((film.seconds + .1) * RATE), np.random.default_rng(4)
    T = lambda s: np.arange(int(s * RATE)) / RATE                                                                    # noqa: E731
    band = lambda x, a, b: sosfilt(butter(2, [a, b], "bandpass", fs=RATE, output="sos"), x, axis=0)                   # noqa: E731
    low = lambda x, a, k=2: sosfilt(butter(k, a, "lowpass", fs=RATE, output="sos"), x, axis=0)                         # noqa: E731
    noise = lambda s: rng.standard_normal(int(s * RATE))                                                             # noqa: E731
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)                                                                        # noqa: E731
    music, fx, wet = np.zeros((n, 2)), np.zeros((n, 2)), np.zeros((n, 2))

    def put(to, x, at, loud=1., side=0., room=0.):
        i = int(at * RATE)
        if i < 0 or i >= n:
            return
        x = np.stack([x * min(1, 1 - side), x * min(1, 1 + side)], 1) if x.ndim == 1 else x
        x = x[: n - i] * loud
        to[i:i + len(x)] += x
        if room:
            wet[i:i + len(x)] += x * room

    # instruments
    def piano(m, s=2.6, soft=.5):
        t, f = T(s), hz(m)
        x = sum(np.sin(2 * np.pi * f * k * (1 + .0004 * k * k) * t + k) * np.exp(-t * (1.1 + .75 * k + f / 900)) * a for k, a in ((1, 1), (2, .5), (3, .24), (4, .13), (5, .07), (6, .04)))
        return low(x * np.minimum(1, t / .006), 900 + 2600 * soft) + .02 * low(noise(s), 700) * np.exp(-t * 60)

    def pad(ms, s, bright=900):
        t = T(s)
        x = np.zeros((len(t), 2))
        for m in ms:
            for d, p in ((-.07, .5), (.0, 0), (.08, -.5)):
                f = hz(m + d)
                y = sum(np.sin(2 * np.pi * f * k * t + rng.uniform(0, 6)) / k for k in range(1, 8))
                x += np.stack([y * (1 - p), y * (1 + p)], 1)
        fade = np.minimum(1, t / min(1.2, s / 3)) * np.minimum(1, (s - t) / min(1.2, s / 3))
        return low(x, bright) * fade[:, None] / (len(ms) * 4)

    def pluck(m, s=.55):
        t, f = T(s), hz(m)
        return low((2 * ((f * t) % 1) - 1) * np.exp(-t * 9) + np.sin(2 * np.pi * f * t) * np.exp(-t * 6), 3200) * np.minimum(1, t / .003) * .5

    def thump(s=.4, f=52, drop=70):
        t = T(s)
        return np.sin(2 * np.pi * (f * t + drop * (1 - np.exp(-t * 28)) / 28)) * np.exp(-t * 8.5)

    def tick(s=.05):
        return band(noise(s), 5200, 12000) * np.exp(-T(s) * 90)

    # effects
    def whoosh(s=.7, a=300, b=5200):
        t, x = T(s), noise(s)
        k = np.sin(np.pi * np.clip(t / s, 0, 1)) ** 2
        return (band(x, a, b * .4) * k + band(x, b * .4, b * 1.6) * k ** 3 * .7) * .5

    def metal(m):
        t, f = T(1.1), hz(m)
        return sum(np.sin(2 * np.pi * f * k * t) * np.exp(-t * (5 + 2.2 * k)) * a for k, a in ((1, .7), (2.76, .5), (5.4, .32), (8.9, .16))) * np.minimum(1, t / .001)
    make = {
        "hit": lambda: (thump(.6, 46, 95) * 1.1 + np.pad(band(noise(.12), 900, 6000) * np.exp(-T(.12) * 45) * .55, (0, int(.6 * RATE) - int(.12 * RATE))), .34, .25),
        "cut": lambda: (band(noise(.09), 1400, 8000) * np.exp(-T(.09) * 70) * .8 + thump(.09, 90, 50) * .5, .3, .1),
        "paper": lambda: (band(noise(.34), 700, 6500) * np.sin(np.pi * T(.34) / .34) ** .6 * (.4 + .6 * np.exp(-T(.34) * 9)) * .55, .3, .2),
        "whoosh": lambda: (whoosh(), .3, .2),
        "marker": lambda: (band(noise(.36), 1800, 7000) * (.55 + .45 * np.sin(2 * np.pi * 21 * T(.36))) * np.sin(np.pi * T(.36) / .36) * .4, .3, .05),
        "pop": lambda: (np.sin(2 * np.pi * (420 * T(.12) + 1500 * T(.12) ** 2)) * np.exp(-T(.12) * 38), .3, .25),
        "click": lambda: (np.concatenate([tick(.05) * 1.4 + thump(.05, 210, 60) * .6, np.zeros(int(.05 * RATE)), tick(.05) * .8]), .62, .15),
        "bloom": lambda: (sum(np.sin(2 * np.pi * hz(m) * T(1.4) + m) * np.exp(-T(1.4) * 3.4) for m in (76, 83, 88)) * np.minimum(1, T(1.4) / .03) * .3, .3, .9),
        "lock": lambda: (np.pad(metal(57) * .8 + metal(69) * .45, (0, int(.3 * RATE))) + np.pad(thump(1.1, 40, 60), (0, int(1.4 * RATE) - int(1.1 * RATE))), .5, .8),
        "final": lambda: (sum(piano(m, 4, .6) for m in (48, 60, 64, 67, 72)) * .32, .8, .8),
    }
    k = 0
    for name, at, loud in film.cues:
        if name == "hum":                                                                                            # an old monitor: loud holds its length
            t = T(loud)
            put(fx, (np.sin(2 * np.pi * 60 * t) * .5 + np.sin(2 * np.pi * 120 * t) * .4 + low(noise(loud), 500) * .25) * np.minimum(1, np.minimum(t, loud - t) / .15), at, .022)
        elif name == "reel":
            s = next(s["d"] for s in film.scenes if abs(s["t0"] - at) < .01)
            t = T(s)
            put(fx, band(noise(s), 900, 5200) * (.25 + .75 * np.maximum(0, np.sin(2 * np.pi * 18 * t)) ** 6) * np.minimum(1, np.minimum(t, s - t) / .1), at, .05 * loud)
        elif name == "metal":
            put(fx, metal((69, 72, 76, 79, 81, 84)[k % 6]), at, .13 * loud, (-.5, .5, -.25, .3, 0, 0)[k % 6], .9)
            k += 1
        else:
            x, level, room = make[name]()
            put(fx, x, at, level * loud, 0, room)

    # the score: A minor and little, then one breath of silence, then C major and light
    turn = next(s for s in film.scenes if s["kind"] == "turn")
    a1, b0 = turn["t0"], turn["t1"]
    build = a1 + turn["build"]
    hall = next((s["t0"] for s in film.scenes if s["kind"] == "gallery"), film.scenes[-1]["t0"])
    last = film.scenes[-1]["t0"]
    own = film.raw.get("music")
    if own:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(film.path(own)), "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.float32).reshape(-1, 2)[:n].astype(float)
        music[: len(x)] += x * .5
    else:
        dark, light = [(45, 60, 64, 69), (41, 60, 65, 69), (38, 62, 65, 69), (40, 59, 64, 68)], [(48, 64, 67, 72), (43, 62, 67, 71), (45, 60, 64, 72), (41, 60, 65, 69)]
        first = next((s["t0"] for s in film.scenes if s["kind"] == "montage"), 0)
        calm = next((s["t1"] for s in reversed(film.scenes) if s["kind"] == "montage" and s["t1"] <= a1), first)
        for i in range(int(a1 / 2) + 1):
            t, ch = i * 2., dark[i % 4]
            s = min(2.6, a1 - t)
            if s < .4:
                break
            put(music, pad((ch[0], ch[0] + 7, ch[1]), s, 420), t, .2, 0, .25)
            for j, m in enumerate((ch[1], ch[2], ch[3], ch[2])):
                if t + j * .5 < a1 - .1 and (t >= calm or not j):
                    put(music, piano(m + (12 if j == 2 and i % 2 else 0), 2.2, .35), t + j * .5, .16, (-.3, .1, .3, 0)[j], .5)
        t = first
        while t < a1 - .2:
            soft = 1 if t < calm else .45
            put(music, tick(), t + .25, .10 * soft, .25)
            if soft == 1:
                put(music, tick(), t, .06, -.2)
            else:
                put(music, thump(.3, 48, 30), t, .10)
            t += .5
        s = b0 - build                                                                                               # the climb while the logo is put together
        t = T(s)
        put(music, (band(noise(s), 400, 7000) * (t / s) ** 2.6 * .32 + low(sum(np.sin(2 * np.pi * np.cumsum(hz(m) * (1 + .5 * (t / s) ** 3)) / RATE) for m in (45, 52, 57)), 1600) * (t / s) ** 1.6 * .16) * np.minimum(1, (s - t) / .03), build, .55, 0, .3)
        put(fx, thump(1.4, 38, 110) * 1.2, b0, .7, 0, .5)
        put(fx, whoosh(1.1, 500, 7000), b0 - .05, .4, 0, .5)
        for i in range(int((film.seconds - b0) / 2) + 1):
            t, ch = b0 + i * 2., light[i % 4]
            s = min(2.7, film.seconds - t)
            if s < .5 or t >= last - .3:
                break
            quiet = t >= hall - .3
            put(music, pad((ch[0], ch[1], ch[2], ch[3]), s, 1500 if not quiet else 1000), t, .24, 0, .35)
            for j in range(4 if quiet else 8):
                at = t + j * (.5 if quiet else .25)
                if at < last - .1:
                    m = (ch[1], ch[2], ch[3], ch[2] + 12, ch[3], ch[2], ch[1] + 12, ch[2])[j]
                    put(music, piano(m, 2, .6) if quiet else pluck(m), at, .17 if quiet else .12, (-.4, .4)[j % 2], .5)
            if not quiet:
                for j in range(4):
                    if t + j * .5 < hall - .2:
                        put(music, thump(.32, 50, 60), t + j * .5, .34)
                        put(music, tick(), t + j * .5 + .25, .11, .2)
                put(music, low(np.sin(2 * np.pi * hz(ch[0] - 12) * T(s)) + .3 * np.sin(4 * np.pi * hz(ch[0] - 12) * T(s)), 300) * np.minimum(1, np.minimum(T(s), s - T(s)) / .04), t, .15)
    t = T(1.9)
    hallway = np.stack([rng.standard_normal(len(t)), rng.standard_normal(len(t))], 1) * np.exp(-t * 3.6)[:, None]
    hallway = band(hallway, 180, 6500) / np.sqrt((hallway ** 2).sum(0))
    wet = np.stack([fftconvolve(wet[:, c], hallway[:, c])[:n] for c in (0, 1)], 1)

    # the voice on top, everything else steps back while it speaks
    talk = np.zeros(n)
    for at, f, _ in film.spoken:
        if f:
            with wave.open(f) as w:
                x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
            i = int(at * RATE)
            talk[i:i + len(x)] += x[: n - i]
    level = np.sqrt(np.maximum(0, sosfilt(butter(1, 5, "lowpass", fs=RATE, output="sos"), talk ** 2)))
    room = 1 / (1 + 7 * np.clip(level / .12, 0, 1) * .22)
    hush = np.ones(n)                                                                                                # nothing plays under "until now"
    i, j = int(a1 * RATE), int(build * RATE)
    hush[max(0, i - 1200):i] = np.linspace(1, 0, min(i, 1200))
    hush[i:j] = 0
    said = fftconvolve(talk, hallway[:, 0])[:n] * .05
    all_ = (music * hush[:, None] * .95 + fx + wet * .55) * room[:, None] + (talk * 1.05 + said)[:, None]
    calm = next((s["t1"] for s in reversed(film.scenes) if s["kind"] in ("montage", "pinboard") and s["t1"] <= a1), a1)
    shape = [(0, 1), (max(0, calm - .3), 1), (calm + .4, .62), (max(calm + .5, a1 - .2), .62), (a1 + .1, .72), (build, .72), (b0 - .1, 1), (b0, 1.06), (hall - .3, 1.06), (hall + .5, .86), (film.seconds, .95)]
    all_ *= np.interp(np.arange(n) / RATE, *zip(*shape))[:, None]                                                    # loud, then close and quiet, then wide open
    fade = int(.8 * RATE)
    all_[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.5
    all_ /= max(1e-6, np.abs(all_).max()) * 1.05
    raw = Path(out).with_suffix(".raw.wav")
    with wave.open(str(raw), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((all_ * 32767).astype("<i2").tobytes())
    want = "loudnorm=I=-14:TP=-1.5:LRA=11"
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af", want + ":print_format=json", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    m = json.loads(re.search(r'\{[^{}]*"input_i"[^{}]*\}', log)[0])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"{want}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}",
                    "-ar", str(RATE), "-c:a", "pcm_s16le", str(out)], check=True)
    raw.unlink()


if __name__ == "__main__":
    if "--get-voice" in sys.argv:
        get_voice()
    else:
        print(__doc__)
