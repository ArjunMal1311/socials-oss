"""The sound of an engraved film: a tight house groove at 120 beats a minute, and a dry mechanical sound for every cut, computed on this computer.

The page says what happens when (assets/film.js), so picture and sound cannot drift apart. The groove starts with the second scene, thins out while
something is typed, and stops on the last scene. Your own file: "music": "song.mp3" in film.json (120 beats a minute fits the cuts).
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

    def saw(f, s, n=14):
        t = T(s)
        return sum(np.sin(2 * np.pi * f * k * t + k * k) / k for k in range(1, min(n, int(9000 / f)) + 1))

    def stab(ms, s=.3, bright=2600):                                   # a short chord, as from a sampler
        t = T(s)
        y = sum(saw(hz(m + d), s) for m in ms for d in (-.07, .07))
        return (low(y, bright) * np.exp(-t * 13) + low(y, 700) * np.exp(-t * 7) * .6) * np.minimum(1, t / .003) * np.minimum(1, (s - t) / .02) / len(ms)

    def pluck(m, s=.5):                                                # a small bell
        t, f = T(s), hz(m)
        return (np.sin(2 * np.pi * f * t) * np.exp(-t * 8) + .4 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 20)) * np.minimum(1, t / .002)

    def pad(ms, s):
        t = T(s)
        return low(sum(saw(hz(m + d), s, 6) for m in ms for d in (-.06, .06)), 900) * np.minimum(1, t / .2) * np.minimum(1, (s - t) / .4) / (len(ms) * 2)

    def bass(m, s=.2):
        t, f = T(s), hz(m)
        return low(saw(f, s, 10), 260 + 500 * (s < .15)) * np.minimum(1, np.minimum(t / .004, (s - t) / .03)) + .8 * np.sin(2 * np.pi * f * t) * np.minimum(1, np.minimum(t / .004, (s - t) / .04))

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
    snare = lambda: band(noise(.16), 1100, 7000) * np.exp(-T(.16) * 26) + drum(180, 60, .16, 26) * .7                 # noqa: E731
    last = {}
    for e in sounds:
        k, at, v, side = e["k"], e["t"], e["v"], e["pan"]
        i = last[k] = last.get(k, -1) + 1
        if k == "flick":                                               # a slide drops into the projector
            put(fx, tick(1500, 90), at, .9 * v, (-.3, .3)[i % 2])
            put(fx, drum(110, 70, .12, 30), at, .75 * v)
        elif k == "etch":                                              # the needle over the plate
            put(fx, band(noise(.07), 3000, 11000) * np.exp(-T(.07) * 40), at, .8 * v, (.4, -.4)[i % 2])
            put(fx, stab((52, 59), .1, 1500), at, .3 * v)
        elif k == "drum":
            put(fx, snare() if i % 2 else drum(60, 90, .2, 15), at, .7 * v)
        elif k == "land":
            put(fx, drum(62, 70, .24, 13), at, .62 * v)
            put(fx, tick(1200, 200), at, .3 * v)
        elif k == "bits":                                              # squares falling into place
            for j in range(16):
                put(fx, tick(900 + 2600 * rng.random(), 260), at + .5 * (j / 16) ** .9, .34 * v, rng.random() * 1.4 - .7)
            put(fx, air(.55, 500, 6000), at, .3 * v, 0, .2)
        elif k == "zip":
            put(fx, slide(300, 1500, .2), at, .13 * v, -.2, .3)
            put(fx, air(.24, 1800, 9000), at, .3 * v)
        elif k == "whoosh":
            put(fx, air(.55, 300, 4200), at - .12, .5 * v, side * .5, .3)
        elif k in ("pop", "tick"):
            put(fx, slide(420, 900, .06) if k == "pop" else tick(2400, 260), at, (.26 if k == "pop" else .5) * v, side * .6, .3)
        elif k == "burst":
            for j in range(8):
                put(fx, tick(1200 + 500 * j, 160), at + j * .02, .4 * v, (-.6, .6)[j % 2], .3)
        elif k == "suck":
            put(fx, air(.62, 400, 7000, .93), at, .55 * v, 0, .1)
        elif k == "key":
            put(fx, tick(1900 + 700 * rng.random()), at, .6 * v, (rng.random() - .5) * .5)
        elif k == "paper":
            put(fx, band(noise(.12), 700, 7000) * np.exp(-T(.12) * 34), at, .5 * v, side * .7, .15)
        elif k == "click":
            put(fx, tick(2600, 420), at, .9 * v)
            put(fx, tick(1700, 420), at + .07, .55 * v)
        elif k == "pencil":                                            # one round stroke
            for j in range(5):
                put(fx, band(noise(.16), 1600, 6000) * np.sin(np.pi * T(.16) / .16) ** .7, at + j * .115, .2 * v, np.sin(j * 1.6) * .7)
        elif k == "chime":
            for j, m in enumerate((76, 83, 88)):
                put(fx, pluck(m, .9), at + j * .06, .12 * v, side, .7)
        elif k == "boom":
            put(fx, drum(40, 120, .7, 5), at, .95 * v)
            put(fx, air(.5, 200, 6000, .03), at, .4 * v, 0, .5)
    S = film.scenes
    start, end = S[1]["t0"] if len(S) > 2 else 0, S[-1]["t0"]
    if film.music:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(film.path(film.music)), "-t", str(film.seconds), "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.float32).reshape(-1, 2)[:n].astype(float)
        tune[: len(x)] += x * .6
    else:
        chords = [(40, 59, 62, 66, 67), (36, 60, 64, 67, 71), (43, 59, 62, 66, 69), (38, 57, 62, 66, 69)]                 # E m9, C maj7, G maj9, D add
        put(tune, pad((40, 52, 59, 62), start + .3), 0, .34, 0, .3)                                                      # before the groove: one long note and a climb
        put(tune, air(1.4, 300, 6000, .95), start - 1.4, .32)
        for j in range(8):
            put(beat, snare(), start - 1 + j * .125, .07 + .035 * j)
        for bar in range(int((end - start) / 2) + 1):
            t, c = start + bar * 2., chords[bar % 4]
            for at, w in ((0, 1), (.375, .7), (.75, .85), (1.25, 1), (1.625, .6)):
                if t + at < end:
                    put(tune, stab(c[1:], .3, 2000 + 700 * (bar % 3)), t + at, .26 * w, (-.25, .25)[int(at * 8) % 2], .3)
            for at, o in ((.0, 0), (.25, 0), (.375, 12), (.625, 0), (.875, 12), (1., 0), (1.25, 0), (1.375, 12), (1.625, 7), (1.875, 12)):
                if t + at < end:
                    put(tune, bass(c[0] + o - 12 * (c[0] > 42), .2 if o == 0 else .12), t + at, .34)
            for j, m in enumerate((c[4] + 12, c[3] + 12, c[2] + 12)):
                if bar % 2 and t + 1 + j * .25 < end:
                    put(tune, pluck(m), t + 1 + j * .25, .13, .4 - j * .4, .6)
            for j in range(4):
                at = t + j * .5
                if at < end:
                    put(beat, drum(47, 105, .3, 10), at, .72)
                    put(beat, tick(7000, 60), at + .25, .5, .15)
                    for g in (.125, .375):
                        put(beat, tick(8500, 170), at + g, .17, -.3)
                    if j % 2:
                        put(beat, clap, at, .36, 0, .2)
        thin = [s for s in S if s["do"] in ("ask", "type", "tunnel", "burst")]
        for s in thin:                                                 # typing: only bass and hats, a little darker. tunnel: everything holds its breath before the press
            a, z = round(s["t0"] * RATE), round(s["t1"] * RATE)
            if s["do"] == "burst":
                tune[a:z] *= .55
            elif s["do"] == "tunnel":
                z = round((s["t1"] - .45) * RATE)
                beat[a:z] *= np.linspace(.8, .1, z - a)[:, None]
                beat[z:round(s["t1"] * RATE)] = 0
            else:
                beat[a:z] *= .62
                for ch in (0, 1):
                    tune[a:z, ch] = low(tune[a:z, ch], 1100) * 1.05
        for j, m in enumerate((52, 59, 64, 66, 67, 71)):                                                                 # the last chord rings out
            put(tune, pluck(m + 12, 2.2), end + j * .03, .17, (-.4, .4)[j % 2], .8)
        put(tune, stab((52, 59, 62, 66, 67), .5), end, .4, 0, .6)
        put(tune, pad((40, 52, 59, 62, 66), min(4.5, film.seconds - end)), end, .42, 0, .5)
        put(beat, drum(44, 110, .6, 6), end, .9)
        for t in np.arange(start, end, .5):                            # the music ducks under every kick
            i = round(t * RATE)
            m = min(n - i, round(.24 * RATE))
            tune[i:i + m] *= (1 - .55 * np.exp(-np.arange(m) / RATE / .07))[:, None]
    t = T(1.2)
    hall = band(rng.standard_normal(len(t)) * np.exp(-t * 5), 240, 7500)
    hall /= np.sqrt((hall ** 2).sum())
    for ch in (0, 1):
        wet[:, ch] = fftconvolve(wet[:, ch], np.roll(hall, 41 * ch))[:n]
    dip = np.ones(n)
    for e in sounds:                                                                                                  # the music steps back for what matters
        if e["k"] in ("boom", "click"):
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
