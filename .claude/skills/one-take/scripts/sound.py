"""The sound of a one-take film: light music at 120 beats a minute and a click on every press, computed on this computer.

The end of the music runs into its own beginning, so the film can loop without a gap. Your own file: "music": "song.mp3" in
take.json (it is cut to the length of the film; pick one at 120 bpm if the presses should fall on its beat).
"""
import json
import re
import subprocess
import wave
from pathlib import Path

RATE = 48000


def mix(take, out):
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfilt
    n, rng = round(take.seconds * RATE), np.random.default_rng(5)
    T = lambda s: np.arange(round(s * RATE)) / RATE                                                                  # noqa: E731
    band = lambda x, a, b: sosfilt(butter(2, [a, b], "bandpass", fs=RATE, output="sos"), x)                           # noqa: E731
    low = lambda x, a: sosfilt(butter(2, a, "lowpass", fs=RATE, output="sos"), x)                                     # noqa: E731
    noise = lambda s: rng.standard_normal(round(s * RATE))                                                           # noqa: E731
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)                                                                        # noqa: E731
    music, fx, wet = np.zeros((n, 2)), np.zeros((n, 2)), np.zeros((n, 2))

    def put(to, x, at, loud=1., side=0., room=0.):
        """Whatever reaches past the end comes in again at the start: that is the loop."""
        i = (round(at * RATE) + np.arange(len(x))) % n
        y = np.stack([x * min(1, 1 - side), x * min(1, 1 + side)], 1) * loud
        np.add.at(to, i, y)
        if room:
            np.add.at(wet, i, y * room)

    def bell(m, s=1.5):
        t, f = T(s), hz(m)
        return (np.sin(2 * np.pi * f * t + 1.6 * np.exp(-t * 9) * np.sin(2 * np.pi * f * 2 * t)) * np.exp(-t * 4.2) + .3 * np.sin(2 * np.pi * f * 3 * t) * np.exp(-t * 11)) * np.minimum(1, t / .004)

    def chord(ms, s):
        t = T(s)
        y = sum(np.sin(2 * np.pi * hz(m + d) * k * t + m * k) / k ** 1.4 for m in ms for d in (-.05, .05) for k in (1, 2, 3))
        return low(y, 1500) * np.minimum(1, t / .25) * np.minimum(1, (s - t) / .5) / (len(ms) * 2)

    def thump(s=.34, f=50, drop=75):
        t = T(s)
        return np.sin(2 * np.pi * (f * t + drop * (1 - np.exp(-t * 30)) / 30)) * np.exp(-t * 9)

    def hush(s, a, b):
        t, x = T(s), noise(s)
        k = np.sin(np.pi * t / s) ** 2
        return (band(x, a, b * .4) * k + band(x, b * .4, min(b * 1.6, 20000)) * k ** 3 * .7) * .5

    def tap(f):
        return np.concatenate([band(noise(.018), 1800, 9000) * np.exp(-T(.018) * 260) * 1.6 + np.sin(2 * np.pi * f * T(.018)) * np.exp(-T(.018) * 200), np.zeros(round(.07 * RATE)), band(noise(.014), 2600, 11000) * np.exp(-T(.014) * 300)])

    presses, opened = [], next(s["t1"] for s in take.steps if s["do"] == "name")
    for s in take.steps:
        if s["do"] in ("name", "click", "wall"):
            presses.append(s["t1"])
            put(fx, tap(240), s["t1"] - .015, .75, 0, .1)
        if s["do"] in ("open", "page"):
            put(fx, hush(.8, 260, 4600), s["t0"] + .02, .34, 0, .25)
        if s["do"] == "name":
            put(fx, hush(.5, 500, 6000), s["t0"] + s["hold"], .16, .1, .2)
            put(fx, bell(79, .5), s["t0"] + s["hold"] + .55, .16, 0, .5)
        if s["do"] == "wall":
            for k in range(len(s["clips"]) - 1):
                put(fx, bell(72 + (0, 4, 7, 11, 12, 16, 19, 23)[k % 8], .22), s["t0"] + .4 + k * .06, .09, (-.5, .5)[k % 2], .4)
        if s["do"] == "close":
            put(fx, hush(.7, 300, 3800), s["t0"], .28, 0, .3)
            put(fx, bell(84, .8), s["t0"] + 1.45, .2, 0, .7)
            put(fx, thump(.25, 90, 40), s["t0"] + 1.45, .35)
    own = json.loads(take.file.read_text(encoding="utf-8")).get("music")
    if own:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(take.path(own)), "-t", str(take.seconds), "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.float32).reshape(-1, 2)[:n].astype(float)
        music[: len(x)] += x * .6
    else:
        chords, end = [(48, 64, 67, 71), (45, 60, 64, 67), (41, 60, 64, 69), (43, 59, 62, 67)], take.steps[-1]["t0"]
        for bar in range(round(take.seconds / 2)):
            t, c = bar * 2., chords[bar % 4]
            full = opened <= t + .01 < end
            put(music, chord((c[0] + 12, *c[1:]), 2.5), t, .3, 0, .3)
            for j, m in enumerate((c[1], c[3], c[2] + 12, c[3], c[1] + 12, c[3], c[2], c[3])):
                if full or j % 4 == 0:
                    put(music, bell(m + 12, 1.1), t + j * .25, .10 if j % 2 else .14, (-.45, .4, -.15, .25)[j % 4], .5)
            for j in range(4):
                at = t + j * .5
                if opened - .01 <= at < end:
                    put(music, thump(), at, .5)
                    put(music, band(noise(.05), 6000, 14000) * np.exp(-T(.05) * 95), at + .25, .14, .25)
                    if j % 2:
                        put(music, band(noise(.12), 1100, 5200) * np.exp(-T(.12) * 34), at, .22, 0, .3)
            if opened <= t + 1.99 and t < end:
                x = T(1.9)
                put(music, low(np.sin(2 * np.pi * hz(c[0] - 12) * x) + .35 * np.sin(4 * np.pi * hz(c[0] - 12) * x), 340) * np.minimum(1, np.minimum(x, 1.9 - x) / .03), t, .3 if full else .15)
    t = T(1.4)
    hall = band(np.concatenate([rng.standard_normal(len(t))]) * np.exp(-t * 4.6), 220, 7000)
    hall /= np.sqrt((hall ** 2).sum())
    for c in (0, 1):
        x = fftconvolve(wet[:, c], np.roll(hall, 37 * c))
        x[: len(x) - n] += x[n:]                                                                                     # the echo loops too
        wet[:, c] = x[:n]
    dip = np.ones(n)
    for p in presses:                                                                                                # the music steps back for every press
        i = np.arange(round((p - .06) * RATE), round((p + .22) * RATE)) % n
        dip[i] *= 1 - .45 * np.sin(np.pi * np.linspace(0, 1, len(i)))
    all_ = music * dip[:, None] + fx + wet * .5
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
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"{want}:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}",
                    "-ar", str(RATE), "-c:a", "pcm_s16le", str(out)], check=True)
    raw.unlink()
