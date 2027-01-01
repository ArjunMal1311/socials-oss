"""The recap's own sound, made from nothing but maths: no song file, no licence, no credit.

A pop for every tile, a soft click for every change inside a tile, a warm chord bed that opens up towards the end,
a rush of air as the tiles fly off, and the first chord again for the loop.
"""
import numpy as np

RATE = 48000
CHORDS = [(38, 45, 54, 57, 61, 64), (35, 42, 50, 57, 61, 64), (43, 50, 55, 59, 62, 66), (33, 45, 52, 59, 61, 66)]  # D, B minor, G, A
SCALE = (0, 2, 4, 7, 9)  # the five notes that fit all four chords


def pitch(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def add(out, at, mono, pan=0., gain=1.):
    """Mix a short sound in at a time; pan from -1 (left) to 1 (right)."""
    i = max(0, round(at * RATE))
    mono = mono[:max(0, len(out) - i)]
    out[i:i + len(mono), 0] += mono * gain * np.cos((pan + 1) * np.pi / 4)
    out[i:i + len(mono), 1] += mono * gain * np.sin((pan + 1) * np.pi / 4)


def bed(out, chord, start, end, opened, rng):
    """One chord as slightly out-of-tune voices. `opened` 0 to 1 at both ends: how bright it is."""
    n = round((end - start + .9) * RATE)
    t = np.arange(n) / RATE
    shape = smooth(t / .45) * (1 - smooth((t - (end - start)) / .9))
    bright = np.interp(t, [0, end - start], opened)
    for k, midi in enumerate(chord):
        level = (.95, .62, .62, .60, .58, .55)[k]
        for cents, pan in ((-6, -.8), (5, .8)) if k else ((0, 0),):  # one steady voice for the bass, or it wobbles
            f, voice = pitch(midi + cents / 100), 0
            for h in range(1, 25):  # phone speakers play nothing below 250 Hz, so the bed needs its upper half
                if f * h < 6500:
                    voice = voice + np.sin(2 * np.pi * f * h * t + rng.uniform(0, 6.28)) * h ** -((1.40 if k else 2.2) - .60 * bright)
            add(out, start, voice * shape * (.92 + .08 * np.sin(2 * np.pi * .7 * t + k)), pan if k else 0, .05 * level)


def pop(f, rng):
    t = np.arange(round(.16 * RATE)) / RATE
    slide = f * (1 + .7 * np.exp(-t / .008))
    body = np.sin(2 * np.pi * np.cumsum(slide) / RATE) * np.exp(-t / .032)
    return (body + .35 * np.convolve(rng.standard_normal(len(t)), np.hanning(9) / 2, "same") * np.exp(-t / .0018)) * np.minimum(t / .0008, 1)


def click(rng):
    t = np.arange(round(.07 * RATE)) / RATE
    noise = np.convolve(np.diff(rng.standard_normal(len(t) + 1)), np.hanning(13) / 3, "same")
    return noise * (np.exp(-t / .003) + .6 * np.where(t > .038, np.exp(-(t - .038) / .004), 0))


def key(f):
    t = np.arange(round(1.3 * RATE)) / RATE
    return (np.sin(2 * np.pi * f * t) * np.exp(-t / .38) + .28 * np.sin(4 * np.pi * f * t) * np.exp(-t / .16)) * np.minimum(t / .004, 1)


def thump(f, length):
    t = np.arange(round(length * 4 * RATE)) / RATE
    return np.sin(2 * np.pi * np.cumsum(f * (1 + 1.2 * np.exp(-t / .03))) / RATE) * np.exp(-t / length) * np.minimum(t / .002, 1)


def rush(length, peak, rng):
    """Air going past: noise whose colour rises and falls."""
    n, hop = round(length * RATE), 512
    x, out, win = rng.standard_normal(n + 2048), np.zeros(n + 2048), np.hanning(2048)
    f = np.maximum(np.fft.rfftfreq(2048, 1 / RATE), 1)
    for i in range(0, n, hop):
        u = i / RATE
        near = np.exp(-((u - peak) / (.24 if u < peak else .30)) ** 2)
        out[i:i + 2048] += np.fft.irfft(np.fft.rfft(x[i:i + 2048] * win) * np.exp(-.5 * (np.log2(f / (260 + 2600 * near)) / .85) ** 2)) * win * near
    return out[:n] / (np.abs(out).max() + 1e-9)


def room(x, rng):
    """A soft room around everything."""
    n = round(1.7 * RATE)
    tail = rng.standard_normal((n, 2)) * np.exp(-np.arange(n) / RATE / .42)[:, None]
    tail = np.stack([np.convolve(tail[:, c], np.hanning(24) / 12, "same") for c in (0, 1)], 1)
    size = 2 ** int(np.ceil(np.log2(len(x) + n)))
    wet = np.fft.irfft(np.fft.rfft(x, size, axis=0) * np.fft.rfft(tail, size, axis=0), size, axis=0)[:len(x)]
    return wet * np.sqrt((x ** 2).mean() / ((wet ** 2).mean() + 1e-12))


def effects(score, rng):
    """The sounds of what happens on screen: tiles, changes, the rush into the drop, the landing."""
    out = np.zeros((round(score["seconds"] * RATE), 2))
    for n, (at, side) in enumerate(score["pops"]):
        early = n < 14
        note = n if early else rng.integers(5, 13)
        add(out, at, pop(pitch(62 + 12 * (note // 5) + SCALE[note % 5]), rng), 1.4 * (side - .5), .24 if early else .10)
    for at, side in score["clicks"]:
        add(out, at, click(rng), 1.4 * (side - .5), .05)
    add(out, score["drop"] - .55, rush(1.6, .75, rng), 0, .24)
    add(out, score["drop"], thump(46, .26), 0, .30)
    return out + .16 * room(out, rng)


def bed_of_chords(score, rng):
    """Warm chords that open up until the drop, stay open until the end part, and come home there."""
    secs, drop, end, beat = score["seconds"], score["drop"], score["end"], 60 / score["bpm"]
    out = np.zeros((round(secs * RATE), 2))
    light = lambda t: float(np.interp(t, [0, drop, end, secs], [0, 1, 1 if end > drop else .7, .1]))
    bar = beat * 4
    edges = [k * bar for k in range(max(1, round(drop / bar)))] + [drop]
    if end > drop + .1:
        edges += list(np.arange(drop + bar, end - bar * .4, bar)) + [end]
    for k, (a, b) in enumerate(zip(edges, edges[1:])):
        bed(out, CHORDS[k % 4], a, b, (light(a), light(b)), rng)
    bed(out, CHORDS[0], end, secs, (.7, .1), rng)
    begin = score["pops"][min(13, len(score["pops"]) - 1)][0] + .1  # after the first burst of pops
    for n in range(int(begin / (beat / 2)) + 1, int((end - .01) / (beat / 2)) + 1):
        at = n * beat / 2
        chord = CHORDS[max(0, sum(e <= at for e in edges) - 1) % 4]
        add(out, at, key(pitch(chord[2 + (0, 2, 1, 3)[n % 4]] + 12)), .35 * (-1) ** n, .08 + .09 * light(at))
        if n % 2 == 0 and at >= bar - .01:
            add(out, at, thump(49, .11), 0, .11 + .12 * light(at))
    out *= (.85 + .15 * smooth(np.arange(len(out)) / RATE / drop))[:, None]
    return out + .30 * room(out, rng)


def soundtrack(score, music=True):
    """Stereo samples. `score`: seconds, drop, end, bpm, pops [(time, side 0 to 1)], clicks [(time, side)]."""
    out = effects(score, np.random.default_rng(26))
    if music:
        out = out + bed_of_chords(score, np.random.default_rng(27))
    t = np.arange(len(out)) / RATE
    out *= (np.minimum(t / .004, 1) * smooth((score["seconds"] - t) / .55))[:, None]
    return (out / np.abs(out).max() * .8).astype(np.float32)
