"""Voice + synthesised paper sounds (no samples, no licences), -14 LUFS.

    python -I finish.py <workdir> <raw.mp4> <out.mp4>

A paper slide on every new scene, a soft thump when the big word lands, a stamp hit on "paper" scenes.
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000
rng = np.random.default_rng(5)


def lowpass(x, fc):
    a = 1 - np.exp(-2 * np.pi * fc / SR)
    y, acc = np.empty_like(x), 0.0
    for i, v in enumerate(x):
        acc += a * (v - acc)
        y[i] = acc
    return y


def rustle(length=0.32, gain=0.5):
    n = int(length * SR)
    x = rng.standard_normal(n).astype(np.float32)
    x = x - lowpass(x, 900)                                     # keep the crisp part of the noise
    t = np.linspace(0, 1, n)
    grain = 0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 37 * t * length))   # paper crackle
    return x * grain * np.sin(np.pi * t) ** 1.5 * gain


def thump(gain=0.5, f0=110):
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    f = f0 * np.exp(-t * 8) + 45
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 18) * gain).astype(np.float32)


def main():
    wd, raw, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    t = json.loads((wd / "assets" / "timing.json").read_text())
    buf = np.zeros(int((t["duration"] + 0.5) * SR), np.float32)

    def place(s, at):
        i = max(0, int(at * SR))
        s = s[: max(0, len(buf) - i)]
        buf[i:i + len(s)] += s

    for k, sc in enumerate(t["scenes"]):
        if k:
            place(rustle(), sc["t0"] - 0.05)
        place(thump(0.35), max(sc["t0"], sc["at_t"] - 0.2))
        if sc.get("kind") == "paper":
            place(rustle(0.25, 0.35), sc["t0"] + 0.15)
            if sc.get("stamp"):
                place(thump(0.8, 160), min(sc["at_t"] + 0.35, sc["t1"] - 0.45) + 0.13)
    buf /= max(1e-6, float(np.abs(buf).max())) / 0.7
    sfx = wd / "assets" / "sfx.wav"
    with wave.open(str(sfx), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(buf, -1, 1) * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-i", str(wd / "assets" / "cut.wav"), "-i", str(sfx), "-filter_complex",
                    "[1:a]apad[v];[2:a]volume=0.3[s];[v][s]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-1:LRA=11,aresample=48000[a];[0:v]format=yuv420p[vo]",
                    "-map", "[vo]", "-map", "[a]", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", out], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
