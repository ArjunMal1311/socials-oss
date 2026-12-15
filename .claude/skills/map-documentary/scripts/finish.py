"""Voice + synthesised documentary sound (no samples, no licences), -14 LUFS.

    python -I finish.py <workdir> <raw.mp4> <out.mp4> [music.mp3]

A low drone under everything, a soft whoosh into every new scene, a deep hit when a giant number lands, a ping on every
pin and a rising sweep when a ring opens. Optional music (use a CC0 / licensed file) sits 20 dB under the voice.
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000
rng = np.random.default_rng(11)


def lowpass(x: np.ndarray, fc: float) -> np.ndarray:
    """Zero-phase brick-wall low-pass by FFT (fast; the sounds are short)."""
    spec = np.fft.rfft(x)
    spec[np.fft.rfftfreq(len(x), 1 / SR) > fc] = 0
    return np.fft.irfft(spec, len(x)).astype(np.float32)


def whoosh(length=0.7, gain=0.5):
    n = int(length * SR)
    t = np.linspace(0, 1, n)
    x = rng.standard_normal(n).astype(np.float32)
    x = lowpass(x, 2600) - lowpass(x, 250)                      # band-limited air
    return x * (np.sin(np.pi * t) ** 2) * (0.35 + 0.65 * t) * gain


def hit(gain=0.8, f0=70):
    n = int(1.1 * SR)
    t = np.arange(n) / SR
    f = f0 * np.exp(-t * 4) + 32
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2)
    click = lowpass(rng.standard_normal(n).astype(np.float32), 1800) * np.exp(-t * 40) * 0.25
    return ((body + click) * gain).astype(np.float32)


def ping(gain=0.3, f=1568):
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * f * t) * np.exp(-t * 7) * gain + np.sin(2 * np.pi * f * 2.01 * t) * np.exp(-t * 11) * gain * 0.3).astype(np.float32)


def sweep(length=0.8, gain=0.25):
    n = int(length * SR)
    t = np.linspace(0, 1, n)
    f = 180 + 900 * t ** 2
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t) ** 2 * gain).astype(np.float32)


def drone(seconds: float, gain=0.07):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    lfo = 0.65 + 0.35 * np.sin(2 * np.pi * t / 9.0)
    x = (np.sin(2 * np.pi * 55 * t) + 0.7 * np.sin(2 * np.pi * 55.4 * t) + 0.35 * np.sin(2 * np.pi * 82.4 * t)) * lfo
    air = lowpass(rng.standard_normal(n).astype(np.float32), 500) * 0.5
    fade = np.minimum(1, np.minimum(t / 1.5, (seconds - t) / 1.5))
    return ((x + air) * fade * gain).astype(np.float32)


def main():
    wd, raw, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    music = sys.argv[4] if len(sys.argv) > 4 else None
    t = json.loads((wd / "assets" / "timing.json").read_text())
    buf = np.zeros(int((t["duration"] + 0.5) * SR), np.float32)

    def place(s, at):
        i = max(0, int(at * SR))
        s = s[: max(0, len(buf) - i)]
        buf[i:i + len(s)] += s

    buf += drone(len(buf) / SR)[: len(buf)]
    for k, sc in enumerate(t["scenes"]):
        if k:
            place(whoosh(), sc["t0"] - 0.2)
        if sc.get("big"):
            place(hit(), max(sc["t0"] + 0.1, sc["at_t"] - 0.3))
        if sc.get("ring"):
            at = sc["ring"].get("at")
            place(sweep(), (t["words"][at]["s"] if at is not None else sc["t0"] + 0.5) - 0.1)
        for j, p in enumerate(sc.get("pins", [])):
            at = p.get("at")
            place(ping(), t["words"][at]["s"] if at is not None else sc["t0"] + 0.4 + 0.3 * j)
    buf /= max(1e-6, float(np.abs(buf).max())) / 0.7
    sfx = wd / "assets" / "sfx.wav"
    with wave.open(str(sfx), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(buf, -1, 1) * 32767).astype(np.int16).tobytes())
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", raw, "-i", str(wd / "assets" / "cut.wav"), "-i", str(sfx)]
    mix = "[1:a]apad[v];[2:a]volume=0.55[s];"
    ins = "[v][s]"
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]
        mix += "[3:a]volume=0.1[m];"
        ins = "[v][s][m]"
    n = 3 if music else 2
    cmd += ["-filter_complex", f"{mix}{ins}amix=inputs={n}:duration=longest:normalize=0,loudnorm=I=-14:TP=-1:LRA=11,aresample=48000[a];[0:v]format=yuv420p[vo]",
            "-map", "[vo]", "-map", "[a]", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
