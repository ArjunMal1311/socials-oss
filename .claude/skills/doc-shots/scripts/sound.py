#!/usr/bin/env python3
"""Music and sound of the wall, made from maths: low strings, a felt piano, a clock, paper, a typewriter, a telegraph, deep hits. No samples."""
import re
import subprocess
import wave

import numpy as np

R = 48000
rg = np.random.default_rng(11)
MORSE = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", ".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --.. ----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----.".split()))


def clock(d):
    return np.arange(int(d * R)) / R


def noise(d):
    return rg.standard_normal(int(d * R))


def band(x, lo, hi):
    f = np.fft.rfftfreq(len(x), 1 / R)
    return np.fft.irfft(np.fft.rfft(x) / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4), len(x))


def put(o, t, x, g=1.):
    i = int(t * R)
    if i < 0:
        x, i = x[-i:], 0
    x = x[:max(0, len(o) - i)]
    o[i:i + len(x)] += g * x


def strings(freqs, d, a=1.1, z=1.2):
    """A small group of low strings: many slightly wrong saws, darkened, with a slow bow."""
    t, o = clock(d), np.zeros(int(d * R))
    for f in freqs:
        for k in range(5):
            w = f * (1 + (k - 2) * .0019) * (1 + .0016 * np.sin(2 * np.pi * (4.6 + .3 * k) * t + k))
            p = np.cumsum(w) / R + k * .37
            o += 2 * (p % 1) - 1
    o = band(o / len(freqs) / 5, 150, 1500)
    return o * np.minimum(1, t / a) ** 1.4 * np.minimum(1, (d - t) / z) ** 1.2 * (1 + .10 * np.sin(2 * np.pi * .31 * t))


def piano(f, d=3.2, soft=1.):
    t = clock(d)
    o = sum(np.sin(2 * np.pi * f * k * (1 + .0004 * k * k) * t) / k ** 1.5 * np.exp(-t * (1.0 + .75 * k)) for k in range(1, 8))
    return o * np.minimum(1, t / .006) + band(noise(d), 300, 2200) * np.exp(-t * 60) * .10 * soft


def hit(d=2.6):
    """Deep, but with enough skin that a phone plays it too."""
    t = clock(d)
    f = 41 + 64 * np.exp(-t * 11)
    low = np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-t * 2.3)
    skin = band(noise(d), 160, 900) * np.exp(-t * 9) * 1.5 + band(noise(d), 900, 4200) * np.exp(-t * 26) * .55
    tail = band(noise(d), 140, 700) * np.exp(-t * 1.7) * .16
    return (low * .52 + skin + tail) * np.minimum(1, t / .003)


def whoosh(d=.75):
    t = np.linspace(0, 1, int(d * R))
    return band(noise(d), 260, 2600) * np.sin(np.pi * t ** 1.7) ** 2 * 1.5


def riser(d=1.5):
    t = np.linspace(0, 1, int(d * R))
    return band(noise(d), 500, 5200) * t ** 3 * .7


def paper(d=.55):
    m = np.abs(band(noise(d), 6, 40))
    return band(noise(d), 1300, 8000) * m / m.max() * np.sin(np.pi * np.linspace(0, 1, int(d * R)) ** .7) * 1.2


def tick():
    t = clock(.09)
    return (band(noise(.09), 1700, 6500) * np.exp(-t * 95) + .35 * np.sin(2 * np.pi * 1850 * t) * np.exp(-t * 75)) * np.minimum(1, t / .0006)


def key():
    t = clock(.11)
    return band(noise(.11), 700, 5200) * np.exp(-t * 62) * rg.uniform(.8, 1.15) + .5 * np.sin(2 * np.pi * rg.uniform(210, 270) * t) * np.exp(-t * 70)


def pencil(d=.5):
    t = clock(d)
    return band(noise(d), 1900, 7000) * (.55 + .45 * np.sin(2 * np.pi * 9 * t + 2 * np.sin(5 * t))) * np.sin(np.pi * t / d) * .5


def bell(f=523.25, d=4.):
    t = clock(d)
    return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * z) for r, a, z in ((.5, .5, .7), (1, 1, 1.1), (1.19, .55, 1.5), (1.5, .3, 1.9), (2, .5, 2.2), (2.74, .25, 3.2), (3.76, .14, 5))) * np.minimum(1, t / .002)


def room(x, wet=.24, d=2.2):
    n, out = int(d * R), []
    size = 2 ** int(np.ceil(np.log2(len(x) + n)))
    for s in (1, 2):
        ir = band(np.random.default_rng(s).standard_normal(n) * np.exp(-np.arange(n) / R * 3.1), 220, 4600)
        ir /= np.sqrt((ir ** 2).sum())
        out.append(x + wet * np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:len(x)])
    return np.stack(out, 1)


def music(d, hits=()):
    """D minor, slow: strings below, a few piano notes, a clock that drives. Every hit lets it breathe in first."""
    o, bar = np.zeros(int(d * R)), 3.2
    chords = [(146.83, 220.0, 293.66, 349.23), (116.54, 233.08, 293.66, 349.23), (98.0, 196.0, 293.66, 392.0), (110.0, 220.0, 277.18, 329.63)]
    for k in range(int(d / bar) + 1):
        c = chords[k % 4]
        put(o, k * bar - .25 * (k > 0), strings(c[:3], bar + 1.2, .35 if k == 0 else 1.0), .62)
        for i, (n, b) in enumerate(((3, 0), (2, .75), (1, 1.5), (3, 2.25))):
            put(o, k * bar + b * bar / 3, piano(c[n] * (2 if i % 2 == 0 else 1)), .24)
        put(o, k * bar, piano(c[0] / 2, 4, 2), .10)
    for i in range(int(d / .4)):
        put(o, i * .4, tick(), .085 if i % 4 else .15)
    for t in hits:
        a, b = int(max(0, t - .5) * R), int(max(0, t) * R)
        o[a:b] *= np.linspace(1, .25, b - a)
        e = min(len(o), b + int(.5 * R))
        o[b:e] *= np.linspace(.35, 1, e - b)
    return o


def heard(shot, t0, t1, start):
    """(when, what, how loud) for one shot that is seen from t0 to t1; start: which second of the shot is t0"""
    k, L, out = shot["kind"], shot["seconds"], []
    if k == "distance" and shot.get("date"):
        n = len(shot["date"])
        out += [(L * .60 + i * L * .24 / (n + .99), key, .5) for i in range(1, n + 1) if shot["date"][i - 1] != " "]
    if k == "wire":
        u, t = .072, -.25
        for c in shot["message"].upper():
            for x in MORSE.get(c, ""):
                out.append((t, key, .55))
                t += (4 if x == "-" else 2) * u
            t += (2 if c != " " else 4) * u
    if k == "newspaper":
        out += [(.08, paper, .9), (.42, key, .8)]
    if k == "photos":
        out += [(i * L * .72 / len(shot["photos"]) - .1, paper, .6) for i in range(len(shot["photos"]))]
    if k == "notebook":
        out += [(.5, paper, .5), (1.0, paper, .6), (1.3, paper, .6), (2.0, pencil, .7), (2.5, pencil, .6)]
    if k == "graph":
        out += [(.7 + i * .45, pencil, .4) for i in range(5)]
    if k == "chapter":
        out.append((.6, bell, .22))
    return [(t0 + (t - start) % L, f, g) for t, f, g in out if t0 + (t - start) % L < t1]


def wall(L, w, out):
    n = int(w.seconds * R)
    lands = [d["at"] + w.go for d in w.dives]
    m, e = music(w.seconds, lands), np.zeros(n)
    by = {s["name"]: s for s in L.shots}
    for i, q in enumerate(w.order):  # the wall murmurs: every tile very softly
        for lap in range(int(w.seconds / w.long[i]) + 1):
            for t, f, g in heard(by[q["shot"]], lap * w.long[i], min(w.seconds, (lap + 1) * w.long[i]), w.start[i]):
                put(e, t, f(), g * .10)
    for d in w.dives:
        t = d["at"] + w.go
        put(e, d["at"] - .05, whoosh(w.go + .2), .50)
        put(e, t - .03, hit(), .85)
        for q, f, g in heard(by[d["shot"]], t, t + d["hold"], w.moment(d["tile"], t)):
            put(e, q, f(), g * .75)
    if lands:
        put(e, w.dives[0]["at"] - 1.5, riser(), .22)
        put(e, w.dives[-1]["at"] + w.go + w.dives[-1]["hold"], whoosh(w.go + .2), .42)
        put(e, w.dives[-1]["at"] + 2 * w.go + w.dives[-1]["hold"] - .05, hit(), .6)
    put(e, 0, hit(), .55)
    fade = np.minimum(1, np.arange(n) / (.01 * R)) * np.minimum(1, (n - np.arange(n)) / (.9 * R))
    x = np.tanh(room((m * .95 + e) * fade) * 1.1)
    x *= .89 / max(1e-6, np.abs(x).max())
    with wave.open(str(out), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(R)
        f.writeframes((x * 32767).astype("<i2").tobytes())


def loudness(f):
    said = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-vn", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", said)[-1])


def join(video, wav, out, seconds):
    """Picture and sound together at -14 LUFS. The limiter runs at four times the rate, so nothing crackles between the samples."""
    gain = -14 - loudness(wav)
    for _ in range(3):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.80:level=disabled,aresample=48000", "-c:a", "aac", "-b:a", "192k", "-t", f"{seconds:.3f}", "-movflags", "+faststart", str(out)], check=True)
        off = -14 - loudness(out)
        if abs(off) < .4:
            break
        gain += off
