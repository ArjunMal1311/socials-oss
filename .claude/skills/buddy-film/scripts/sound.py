"""The sound of a buddy film: light, bouncy music at 120 beats a minute and a small sound for everything that lands, computed on this computer.

The page says what happens when (assets/film.js), so picture and sound cannot drift apart. The beat starts when the buddy lands for the first
time, goes under water at night, and stops on the last scene. Your own file: "music": "song.mp3" in film.json (120 bpm fits the cuts).
"""
import json
import re
import subprocess
import wave
from pathlib import Path

RATE = 48000


def mix(film, sounds, out):
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfilt
    n, rng = round(film.seconds * RATE), np.random.default_rng(7)
    T = lambda s: np.arange(round(s * RATE)) / RATE                                                                  # noqa: E731
    band = lambda x, a, b: sosfilt(butter(2, [a, b], "bandpass", fs=RATE, output="sos"), x)                           # noqa: E731
    low = lambda x, a: sosfilt(butter(2, a, "lowpass", fs=RATE, output="sos"), x)                                     # noqa: E731
    noise = lambda s: rng.standard_normal(round(s * RATE))                                                           # noqa: E731
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)                                                                        # noqa: E731
    beat, tune, fx, wet = (np.zeros((n, 2)) for _ in range(4))

    def put(to, x, at, loud=1., side=0., room=0.):
        i = round(at * RATE)
        if i < 0:
            x, i = x[-i:], 0
        x = x[:max(0, n - i)]
        if len(x):
            y = np.stack([x * min(1, 1 - side), x * min(1, 1 + side)], 1) * loud
            to[i:i + len(x)] += y
            if room:
                wet[i:i + len(x)] += y * room

    def pluck(m, s=.5):                                                # a soft marimba
        t, f = T(s), hz(m)
        return (np.sin(2 * np.pi * f * t) * np.exp(-t * 7) + .32 * np.sin(2 * np.pi * f * 3.93 * t) * np.exp(-t * 26) + .1 * np.sin(2 * np.pi * f * 9.2 * t) * np.exp(-t * 60)) * np.minimum(1, t / .002)

    def pad(ms, s):
        t = T(s)
        y = sum(np.sin(2 * np.pi * hz(m + d) * k * t + m * k) / k ** 1.6 for m in ms for d in (-.06, .06) for k in (1, 2, 3))
        return low(y, 1300) * np.minimum(1, t / .2) * np.minimum(1, (s - t) / .35) / (len(ms) * 2)

    def bass(m, s=.22):
        t, f = T(s), hz(m)
        return low(np.sin(2 * np.pi * f * t) + .5 * np.sign(np.sin(2 * np.pi * f * t)) * np.exp(-t * 14), 700) * np.minimum(1, np.minimum(t / .004, (s - t) / .05))

    def drum(f=48, drop=95, s=.3, fall=10):
        t = T(s)
        return np.sin(2 * np.pi * (f * t + drop * (1 - np.exp(-t * 34)) / 34)) * np.exp(-t * fall)

    def air(s, a, b, peak=.5):
        t, x = T(s), noise(s)
        k = np.where(t < s * peak, (t / (s * peak)) ** 2, ((s - t) / (s * (1 - peak))) ** 1.5)
        return (band(x, a, b * .4) + band(x, b * .4, min(b * 1.6, 20000)) * k * .8) * k * .5

    def slide(a, b, s):                                                # a tone that moves from a to b
        t = T(s)
        return np.sin(2 * np.pi * np.cumsum(a * (b / a) ** (t / s)) / RATE) * np.sin(np.pi * np.clip(t / s, 0, 1)) ** .6

    tick = lambda f, d=300: band(noise(.03), f, min(f * 3.2, 20000)) * np.exp(-T(.03) * d)                            # noqa: E731
    clap = sum(np.pad(band(noise(.13), 900, 5200) * np.exp(-T(.13) * 38), (round(k * RATE), round(.03 * RATE) - round(k * RATE))) for k in (0, .011, .024))
    up, last = [72, 74, 76, 79, 81, 84], {}
    for e in sounds:
        k, at, v, side = e["k"], e["t"], e["v"], e["pan"]
        i = last[k] = last.get(k, -1) + 1
        if k == "land":
            put(fx, drum(70, 60, .22, 14), at, .5 * v)
            put(fx, slide(520, 250, .11), at, .16 * v, 0, .3)
            put(fx, pluck(up[i % 6] - 12), at, .18 * v, 0, .5)
        elif k == "sweep":
            put(fx, air(.45, 2400, 9000, .35), at - .02, .13 * v, 0, .3)
        elif k == "whoosh":
            put(fx, air(.55, 300, 4200), at - .1, .42 * v, side * .5, .3)
        elif k == "drop":
            put(fx, air(.5, 200, 3000, .2), at, .3 * v, 0, .2)
            put(fx, drum(44, 60, .4, 8), at, .55 * v)
        elif k in ("pop", "tick"):
            put(fx, slide(420, 900 if k == "pop" else 640, .06), at, .26 * v, side * .6, .35)
        elif k == "burst":
            for j in range(6):
                put(fx, pluck(up[j], .3), at + j * .035, .11 * v, (-.6, .6)[j % 2], .5)
        elif k == "suck":
            put(fx, air(.36, 400, 7000, .92), at, .5 * v, 0, .1)
        elif k == "key":
            put(fx, tick(1900 + 500 * rng.random()), at, .5 * v, (rng.random() - .5) * .5)
        elif k == "paper":
            put(fx, band(noise(.09), 700, 7000) * np.exp(-T(.09) * 46), at, .5 * v, side * .7, .15)
        elif k == "click":
            put(fx, tick(2600, 420), at, .8 * v)
            put(fx, tick(1700, 420), at + .07, .5 * v)
        elif k == "chime":
            put(fx, pluck(84, .7), at, .16 * v, side, .7)
            put(fx, pluck(91, .9), at + .08, .15 * v, side, .7)
        elif k == "boom":
            put(fx, drum(38, 120, .7, 5), at, .95 * v)
            put(fx, air(.6, 200, 6000, .03), at, .5 * v, 0, .5)
        elif k == "shut":
            put(fx, drum(90, 40, .12, 30), at, .7 * v)
            put(fx, tick(900, 200), at, .8 * v, 0, .4)
    S = film.scenes
    start, end = S[0]["t0"] + 1, S[-1]["t0"]
    if film.music:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(film.path(film.music)), "-t", str(film.seconds), "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.float32).reshape(-1, 2)[:n].astype(float)
        tune[: len(x)] += x * .6
    else:
        chords = [(41, 57, 60, 64), (43, 59, 62, 64), (40, 55, 59, 62), (45, 57, 60, 67)]                           # F maj7, G6, E m7, A m7
        riff = [(0, 1), (.375, 3), (.75, 2), (1, 3), (1.25, 1), (1.625, 2), (1.75, 3)]
        for bar in range(int(film.seconds / 2) + 1):
            t, c = bar * 2., chords[bar % 4]
            if t < end:
                put(tune, pad((c[1], c[2], c[3]), 2.25), t, .24, 0, .3)
            for at, k in riff:
                if start - .01 <= t + at < end:
                    put(tune, pluck(c[k] + 12), t + at, .19, (-.35, .3, 0)[k - 1], .35)
                    if bar % 4 == 3 and at > 1:
                        put(tune, pluck(c[k] + 24, .4), t + at, .07, .4, .6)
            for at in (0, .375, .75, 1, 1.5, 1.75):
                if start - .01 <= t + at < end:
                    put(tune, bass(c[0] + (12 if at in (.375, 1.75) else 0)), t + at, .3)
            for j in range(4):
                at = t + j * .5
                if start - .01 <= at < end:
                    put(beat, drum(), at, .55)
                    put(beat, tick(7000, 90), at + .25, .3, .2)
                    put(beat, tick(8000, 160), at + .125, .1, -.3)
                    if j % 2:
                        put(beat, clap, at, .26, 0, .2)
        for j, m in enumerate((57, 60, 64, 69, 72, 76)):                                                              # the last chord rings out
            put(tune, pluck(m + 12, 1.6), end + .62 + j * .03, .15, (-.4, .4)[j % 2], .8)
        put(tune, pad((53, 57, 60, 64), min(4., film.seconds - end)), end + .6, .3, 0, .5)
        for s in S:
            if s["do"] in ("night", "pile"):                          # night: under water, no drums. pile: the drums stop just before the hit
                a = s["t0"] + (1.2 if s["do"] == "night" else 1.5)
                i, j = round(a * RATE), round((s["t1"] - .05 if s["do"] == "night" else s["t0"] + 2) * RATE)
                beat[i:j] *= .12 if s["do"] == "pile" else 0
                if s["do"] == "night":
                    for ch in (0, 1):
                        tune[i:j, ch] = low(tune[i:j, ch], 520) * 1.35
    t = T(1.2)
    hall = band(rng.standard_normal(len(t)) * np.exp(-t * 5), 240, 7500)
    hall /= np.sqrt((hall ** 2).sum())
    for ch in (0, 1):
        wet[:, ch] = fftconvolve(wet[:, ch], np.roll(hall, 41 * ch))[:n]
    dip = np.ones(n)
    for e in sounds:                                                                                                  # the music steps back for what matters
        if e["k"] in ("land", "boom", "click"):
            i, j = max(0, round((e["t"] - .03) * RATE)), min(n, round((e["t"] + .2) * RATE))
            dip[i:j] *= 1 - .38 * min(1, e["v"]) * np.sin(np.pi * np.linspace(0, 1, j - i))
    all_ = (beat + tune) * dip[:, None] + fx + wet * .45
    all_ = np.tanh(all_ / max(1e-6, np.percentile(np.abs(all_), 99.9)) * .9)
    fade = round(.25 * RATE)
    all_[-fade:] *= np.linspace(1, 0, fade)[:, None]
    raw = Path(out).with_suffix(".raw.wav")
    with wave.open(str(raw), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((all_ * 30000).astype("<i2").tobytes())
    want = "loudnorm=I=-14:TP=-1.5:LRA=11"
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af", want + ":print_format=json", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    m = json.loads(re.search(r'\{[^{}]*"input_i"[^{}]*\}', log)[0])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"{want}:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}",
                    "-ar", str(RATE), "-c:a", "pcm_s16le", str(out)], check=True)
    raw.unlink()
