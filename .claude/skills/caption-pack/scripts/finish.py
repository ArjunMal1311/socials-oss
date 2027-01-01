"""Voice + synthesised sound (no samples, no licences), -14 LUFS.

    python -I finish.py <workdir> <raw.mp4> <out.mp4>

A soft whoosh into every beat change and a light tick on every key word (beats[].key, chunk keys).
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000
rng = np.random.default_rng(11)


def whoosh(length=0.26, gain=0.45):
    n = int(length * SR)
    x = rng.standard_normal(n).astype(np.float32)
    fc = np.geomspace(500, 7000, n)
    a = 1 - np.exp(-2 * np.pi * fc / SR)
    y, acc = np.empty(n, np.float32), 0.0
    for i in range(n):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    t = np.linspace(0, 1, n)
    return y * np.where(t < 0.7, (t / 0.7) ** 2, np.exp(-(t - 0.7) * 14)) * gain


def tick(gain=0.35):
    n = int(0.06 * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * (700 * np.exp(-t * 25) + 300) * t) * np.exp(-t * 60) * gain).astype(np.float32)


def main():
    wd, raw, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    t = json.loads((wd / "assets" / "timing.json").read_text())
    buf = np.zeros(int((t["duration"] + 0.5) * SR), np.float32)

    def place(s, at):
        i = max(0, int(at * SR))
        s = s[: max(0, len(buf) - i)]
        buf[i:i + len(s)] += s

    for b in t["beats"][1:]:
        place(whoosh(), b["t0"] - 0.2)
    keys = [b["key"] for b in t["beats"] if isinstance(b.get("key"), int)]
    keys += [c["key"] for c in t.get("chunks", []) if isinstance(c.get("key"), int)]
    for k in keys:
        place(tick(), t["words"][k]["s"])
    buf /= max(1e-6, float(np.abs(buf).max())) / 0.7
    sfx = wd / "assets" / "sfx.wav"
    with wave.open(str(sfx), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(buf, -1, 1) * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-i", str(wd / "assets" / "cut.wav"), "-i", str(sfx), "-filter_complex",
                    f"[1:a]volume=1.0[v];[2:a]volume={t.get('sfx_gain', 0.22)}[s];[v][s]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1:LRA=11,aresample=48000[a];[0:v]format=yuv420p[vo]",
                    "-map", "[vo]", "-map", "[a]", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", out], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
