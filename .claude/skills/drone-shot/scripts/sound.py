"""The sound of a flight, made from its own numbers: motors that work harder in turns, wind that grows with speed, water when it is near."""
import wave

import numpy as np
from scipy.signal import butter, sosfilt

RATE = 48000


def band(x, low, high):
    return sosfilt(butter(2, [low, high], "bandpass", fs=RATE, output="sos"), x, axis=0)


def wander(rng, n, every, low, high):
    """A value that drifts by itself, for each sample."""
    k = int(n / RATE / every) + 3
    return np.interp(np.arange(n) / RATE, np.arange(k) * every, rng.uniform(low, high, k))


def motors(rng, speed, effort, lean):
    """Four of them, a little out of tune, one in each corner."""
    n, out = len(speed), np.zeros((len(speed), 2))
    for i, (tune, side) in enumerate(((1., -1), (1.013, 1), (.989, -1), (1.024, 1))):
        turns = 112 * tune * (1 + .4 * np.clip(effort - 1, -.55, 1.7) + .16 * speed / 60 + side * .05 * lean + .006 * wander(rng, n, .07, -1.7, 1.7))
        angle = 2 * np.pi * np.cumsum(turns) / RATE
        x = sum(a * np.sin(k * angle + k * i) for k, a in ((1, .1), (2, .22), (3, 1.), (6, .62), (9, .42), (12, .28), (15, .17), (21, .1)))
        x += band(rng.standard_normal(n), 1900, 7000) * (.5 + .5 * np.sin(3 * angle)) * .55
        out += np.stack([x * (1 - side * .45), x * (1 + side * .45)], 1) * .5
    return band(out, 170, 6200) * (.62 + .38 * np.clip(effort - .5, 0, 2))[:, None] * .06


def wind(rng, speed):
    n, s = len(speed), np.clip(speed / 85, 0, 1.25)
    air, gust = rng.standard_normal((n, 2)), wander(rng, n, .11, .6, 1.25)
    return (band(air, 90, 520) * (s * .62)[:, None] + band(air, 520, 2400) * (s ** 1.6 * .42)[:, None] + band(air, 2400, 9000) * (s ** 2.4 * .16)[:, None]) * gust[:, None] * .5


def water(rng, height, loud):
    n = len(height)
    return band(rng.standard_normal((n, 2)), 420, 7200) * (np.minimum(1, 1.15 / (1 + (np.maximum(height, 0) / 9) ** 1.6)) * wander(rng, n, .35, .7, 1.2) * loud)[:, None]


def steps(rng, seconds, first):
    """Shoes on gravel, at the moments moves.js lets the camera sink."""
    out = np.zeros((len(seconds), 2))
    for k in range(int(first * 1.85), int(seconds[-1] * 1.85) + 1):
        at, n = int((k / 1.85 - first) * RATE), int(.13 * RATE)
        if 0 <= at < len(out) - n:
            t = np.arange(n) / RATE
            x = band(rng.standard_normal(n), 120, 900) * np.exp(-t * 40) + band(rng.standard_normal(n), 1800, 7000) * np.exp(-t * 34) * rng.uniform(.3, .6)
            out[at:at + n] += np.stack([x * (.9 if k % 2 else .6), x * (.6 if k % 2 else .9)], 1) * .5
    return out


def creaks(seconds, first):
    """The wood of a boat, each time it leans over."""
    out = np.zeros((len(seconds), 2))
    for k in range(int(first * .43), int(seconds[-1] * .43) + 1):
        at, t = int((k / .43 + .3 - first) * RATE), np.arange(int(.5 * RATE)) / RATE
        if 0 <= at < len(out) - len(t):
            x = np.sin(2 * np.pi * np.cumsum(190 + 40 * np.sin(t * 9 + k)) / RATE) * np.sin(np.pi * t / .5) ** 2 * (1 + np.sign(np.sin(2 * np.pi * 34 * t))) * .03
            out[at:at + len(t)] += np.stack([x, x * .7], 1)
    return out


def write(rows, holder, start, seconds, path, has_water=True):
    """rows: 60 a second, each [seconds, speed, height, metres to the nearest thing, effort, lean]"""
    rows, rng = np.array(rows), np.random.default_rng(4)
    t = start + np.arange(int(seconds * RATE)) / RATE
    smooth = np.ones(7) / 7
    speed, height, effort, lean = (np.interp(t, rows[:, 0], np.convolve(np.pad(rows[:, i], 3, "edge"), smooth, "valid")) for i in (1, 2, 4, 5))
    out = wind(rng, np.maximum(speed, {"drone": 0, "rail": 8}.get(holder, 24)))
    if has_water:
        out += water(rng, height, .3 if holder == "boat" else .26)
    if holder == "drone":
        out += motors(rng, speed, effort, lean)
    elif holder == "hand":
        out += steps(rng, t, start)
    elif holder == "boat":
        out += creaks(t, start)
    power, half = np.concatenate([[0], np.cumsum((out ** 2).mean(1))]), min(RATE // 2, len(out) - 1)
    loud = np.sqrt((power[half:] - power[:-half]).max() / half)      # the loudest half second
    out = np.tanh(out / max(loud, 1e-6) * .19)
    fade = np.minimum(1, np.minimum(np.arange(len(out)), np.arange(len(out))[::-1]) / (.12 * RATE))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((out * fade[:, None] * 32000).astype("<i2").tobytes())
    return path
