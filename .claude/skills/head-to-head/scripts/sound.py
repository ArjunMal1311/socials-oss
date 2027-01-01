"""The sound of a head-to-head film: a hard beat at 120 beats a minute, hits, glass and liquid, all computed on this computer.

The rule that makes it work: the beat runs while numbers are counting, and stops dead when a result lands. Your own file:
"music": "song.mp3" in film.json (it is cut to the length of the film and still ducks under every result; choose one at 120 bpm).
"""
import re
import subprocess
import wave
from pathlib import Path

RATE = 48000


def mix(film, out):
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfilt
    n, rng = round(film.seconds * RATE), np.random.default_rng(8)
    T = lambda s: np.arange(round(s * RATE)) / RATE                                                                  # noqa: E731
    band = lambda x, a, b: sosfilt(butter(2, [a, b], "bandpass", fs=RATE, output="sos"), x)                           # noqa: E731
    low = lambda x, a: sosfilt(butter(2, a, "lowpass", fs=RATE, output="sos"), x)                                     # noqa: E731
    noise = lambda s: rng.standard_normal(round(s * RATE))                                                           # noqa: E731
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)                                                                        # noqa: E731
    music, fx, wet = np.zeros((n, 2)), np.zeros((n, 2)), np.zeros((n, 2))

    def put(to, x, at, loud=1., side=0., room=0.):
        i = round(at * RATE)
        if i < 0:
            x, i = x[-i:], 0
        x = x[: max(0, n - i)]
        y = np.stack([x * min(1, 1 - side), x * min(1, 1 + side)], 1) * loud
        to[i:i + len(x)] += y
        if room:
            wet[i:i + len(x)] += y * room

    def kick(s=.32, f=46, drop=150):
        t = T(s)
        return np.tanh(2.2 * np.sin(2 * np.pi * (f * t + drop * (1 - np.exp(-t * 38)) / 38)) * np.exp(-t * 9)) + band(noise(s), 1500, 7000) * np.exp(-t * 260) * .5

    def boom(s=1.5, f=38):
        t = T(s)
        return np.tanh(2.6 * np.sin(2 * np.pi * (f * t + 90 * (1 - np.exp(-t * 16)) / 16)) * np.exp(-t * 3.2)) + low(noise(s), 420) * np.exp(-t * 9) * 1.6

    def slap(s=.2):
        t = T(s)
        return band(noise(s), 700, 5200) * (np.exp(-t * 34) + .7 * np.exp(-np.abs(t - .012) * 300)) * 1.2

    def hat(s=.05, k=90):
        return band(noise(s), 7000, 15000) * np.exp(-T(s) * k)

    def growl(m, s):
        t, f = T(s), hz(m)
        y = sum(np.sin(2 * np.pi * f * k * t * d + k) / k for k in range(1, 9) for d in (.997, 1.003))
        return np.tanh(low(y, 520) * .9) * np.minimum(1, t / .006) * np.minimum(1, (s - t) / .03) * np.exp(-t * 3)

    def swell(s, a, b, up=True):
        t, x = T(s), noise(s)
        p = t / s if up else 1 - t / s
        return (band(x, a, a * 3) * (1 - p) + band(x, b * .4, min(b, 20000)) * p) * p ** 2.2

    def blip(m, s=.09):
        t = T(s)
        return np.sin(2 * np.pi * hz(m) * t) * np.exp(-t * 42) + .4 * np.sign(np.sin(2 * np.pi * hz(m) * t)) * np.exp(-t * 70)

    def key():
        return band(noise(.03), 1600, 8000) * np.exp(-T(.03) * 190)

    def glass():
        t, y = T(1.5), np.zeros(round(1.5 * RATE))
        for _ in range(46):
            f, a = rng.uniform(1900, 9500), rng.exponential(.11)
            i = round(a * RATE)
            y[i:] += (np.sin(2 * np.pi * f * t) * np.exp(-t * rng.uniform(9, 34)) * rng.uniform(.1, .5))[: len(y) - i]
        return y * .45 + band(noise(1.5), 2500, 14000) * np.exp(-t * 13) * 1.1

    def pour(s, up=True):
        t = T(s)
        wob = np.interp(t, np.linspace(0, s, 40), rng.uniform(.5, 1.5, 40))
        p = t / s if up else 1 - t / s
        return band(noise(s), 160, 900) * wob * np.sin(np.pi * np.clip(t / s, 0, 1)) ** .6 * (.4 + p) + .25 * np.sin(2 * np.pi * np.cumsum(120 + 260 * p + 60 * wob) / RATE) * np.sin(np.pi * t / s) ** 2

    beat, quiet = [], []                                          # where the drums play, and where everything stops
    for s in film.scenes:
        t, a, kind = s["t0"], s["at"], s["do"]
        if kind == "smash":
            put(fx, growl(28, 1.0) * np.linspace(.3, 1, RATE), t, .5)
            put(fx, swell(1.0, 200, 7000), t, .8, 0, .2)
            for x in (glass(), boom(1.3)):
                put(fx, x, t + a["hit"], .85, 0, .35)
            put(fx, pour(.55), t + a["hit"] + .05, 1.1)
        if kind == "gone":
            for k, w in enumerate(a["start"] + a["words"]):
                put(fx, kick(.4) + np.pad(slap(), (0, round(.4 * RATE) - round(.2 * RATE))), t + w, .8 if k < len(a["start"]) else 1., 0, .15)
                put(fx, growl(28 if k % 2 else 31, .22), t + w, .5)
            put(fx, band(noise(.2), 3000, 15000) * np.exp(-((T(.2) - .05) / .03) ** 2) * 1.6, t + a["slash"] - .05, .7, .2, .4)
            put(fx, pour(.7, False), t + a["drain"], 1.)
            quiet.append((t + a["drain"], s["t1"]))
        if kind == "scale":
            put(fx, kick(.5) + np.pad(slap(), (0, round(.3 * RATE))), t, .8, 0, .2)
            put(fx, swell(.8, 300, 5000, False), t + a["pull"], .5, 0, .2)
            for k in range(20):
                put(fx, blip(76 + k % 5, .04), t + a["pull"] + k / 20 * (a["full"] - a["pull"]), .10, (-.5, .5)[k % 2])
            beat.append((t + .5, t + a["stamp"]))
        if kind == "race":
            beat.append((t, t + a["rise"]))
            real = lambda k: .1 + k * s["fast"]["value"] / s["slow"]["value"] * (a["end"] - .1)                      # noqa: E731
            many = s["wins"]
            for k in range(1, many + 1, max(1, many // 24)):
                put(fx, blip(64 + min(24, round(24 * k / many)), .08), t + real(k), .26, .3, .2)
            put(fx, pour(.55) + swell(.55, 200, 6000), t + a["rise"] - .1, .9)
        if kind == "number":
            put(fx, boom(1.8, 36), t, 1., 0, .3)
            put(fx, slap(), t + a["text"], .45, 0, .3)
            quiet.append((t, s["t1"]))
        if kind == "tanks":
            put(fx, pour(1.6), t, .9)
            beat.append((t + .5, t + a["stamp"]))
        if kind == "work":
            beat.append((t, t + a["stamp"]))
            for k, w in enumerate(a["steps"]):
                put(fx, blip(67 + 3 * (k % 4), .1), t + w, .3, .35, .3)
            put_keys = sum(len(q) for q in s["left"]["type"])
            for k in range(min(60, put_keys)):
                put(fx, key(), t + .3 + k / min(60, put_keys) * (a["typed"] - .3) + rng.uniform(0, .02), .2 * rng.uniform(.5, 1), -.35)
        if kind == "grid":
            m = min(40, len(s["type"]))
            for k in range(m):
                put(fx, key(), t + k / m * (a["fill"] - .1), .3 * rng.uniform(.5, 1), -.2)
            beat.append((t + a["fill"], t + a["stamp"]))
            most, c = max(x["value"] for x in s["lanes"]), len(s["moments"])
            for k in range(c):
                put(fx, blip(72 + (k % 6) * 2, .07), t + a["fill"] + (k + 1) / c * s["lanes"][0]["value"] / most * (a["end"] - a["fill"]), .24, (-.4, .4)[k % 2], .2)
        if kind == "words":
            for k, w in enumerate(a["words"]):
                put(fx, kick(.35) + np.pad(slap(), (0, round(.35 * RATE) - round(.2 * RATE))), t + w, .9, 0, .15)
                put(fx, growl((28, 31, 33, 35)[k % 4], .2), t + w, .5)
            put(fx, boom(1.4, 41), t + a["total"], .9, 0, .3)
            put(fx, slap(), t + a["total"], .8, 0, .3)
        if kind == "end":
            x = T(.4)
            put(fx, np.sin(2 * np.pi * np.cumsum(1500 - 2100 * x) / RATE) * np.sin(np.pi * x / .4) ** 2, t + a["land"] - .36, .16, 0, .5)
            put(fx, pour(.35) + np.pad(kick(.3), (0, round(.05 * RATE))), t + a["land"], .8, 0, .4)
            put(fx, boom(2.2, 41) + np.pad(slap(), (0, round(2. * RATE))), t + a["name"], .9, 0, .4)
            for k in range(4):
                put(music, growl((28, 28, 31, 26)[k], .9), t + 1.5 + k, .22 * (1 - k * .18), 0, .3)
                put(fx, kick(.3), t + 1.5 + k, .32 * (1 - k * .2), 0, .2)
        if s.get("stamp") and "stamp" in a:
            put(fx, boom(1.4, 40), t + a["stamp"], 1., 0, .25)
            put(fx, slap(.2), t + a["stamp"], 1.1, 0, .35)
            quiet.append((t + a["stamp"], s["t1"]))
    own = film.music
    if own:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(film.path(own)), "-t", str(film.seconds), "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.float32).reshape(-1, 2)[:n].astype(float)
        music[:len(x)] += x * .7
    else:
        line = (0, None, 0, 3, None, 0, None, 5, 0, None, 0, 7, None, 3, None, -2)
        for a, b in beat:
            for k in range(round((b - a) / .125)):
                at, k16 = a + k * .125, round((a + k * .125) / .125) % 16
                if k16 % 4 == 0:
                    put(music, kick(), at, .85)
                if k16 % 8 == 4:
                    put(music, slap(), at, .34, 0, .25)
                put(music, hat(.05, 60 if k16 % 4 == 2 else 130), at, .22 if k16 % 4 == 2 else .09, (-.3, .3)[k16 % 2])
                if line[k16] is not None:
                    put(music, growl(28 + line[k16], .12), at, .34 if k16 % 4 else .2)
    for a, b in quiet:                                            # under a result: a low hum and a heartbeat, so the pause is not a hole
        x = T(b - a)
        put(fx, low(np.sin(2 * np.pi * 41.2 * x) + .5 * np.sin(2 * np.pi * 61.7 * x) + .25 * rng.standard_normal(len(x)), 180) * np.minimum(1, x / .3) * np.minimum(1, (b - a - x) / .05), a, .10)
        for k in range(1, round((b - a) / .5)):
            put(fx, low(kick(.4, 44, 60), 260), a + k * .5, .30, 0, .3)
    t = T(1.1)
    hall = band(rng.standard_normal(len(t)) * np.exp(-t * 5.5), 200, 6500)
    hall /= np.sqrt((hall ** 2).sum())
    for c in (0, 1):
        wet[:, c] = fftconvolve(wet[:, c], np.roll(hall, 41 * c))[:n]
    if own:                                                       # a song of your own steps back while a result stands
        gate = np.ones(n)
        for a, b in quiet:
            gate[round(a * RATE):round(b * RATE)] = .22
        music *= np.convolve(gate, np.ones(1200) / 1200, "same")[:, None]
    all_ = music * 1.25 + fx * .8 + wet * .45
    k = round(.35 * RATE)
    all_[-k:] *= np.linspace(1, 0, k)[:, None]
    all_ = np.tanh(all_ / max(1e-6, np.percentile(np.abs(all_), 99.7)) * 1.05)
    all_ /= max(1e-6, np.abs(all_).max()) * 1.05
    raw = Path(out).with_suffix(".raw.wav")
    with wave.open(str(raw), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((all_ * 32767).astype("<i2").tobytes())
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    loud = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"volume={-14 - loud:.2f}dB,lowpass=f=17000,alimiter=limit=0.66:level=disabled:attack=3:release=70", "-ar", str(RATE), "-c:a", "pcm_s16le", str(out)], check=True)
    raw.unlink()
