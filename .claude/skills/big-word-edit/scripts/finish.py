"""Whip-blur into the groups marked whip_after, add the cut audio, loudness -14 LUFS.

    python3 finish.py <workdir> <raw.mp4> <out.mp4>
"""
import json
import subprocess
import sys
from pathlib import Path


def main():
    wd, raw, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    t = json.loads((wd / "assets" / "timing.json").read_text())
    f = 1 / t["fps"]
    chain = []
    for g in t["groups"]:
        if g.get("whip_after"):
            T = g["t1"]
            # 4 frames ramping into the cut, 2 frames easing out of it (horizontal box blur)
            for a, b, size in ((T - 4 * f, T - 2 * f, 24), (T - 2 * f, T, 70), (T, T + 2 * f, 40)):
                chain.append(f"avgblur=sizeX={size}:sizeY=1:enable='between(t,{a:.4f},{b - 0.0001:.4f})'")
    vf = ",".join(chain) or "null"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-i", str(wd / "assets" / "cut.wav"), "-filter_complex",
                    f"[0:v]{vf},format=yuv420p[v];[1:a]loudnorm=I=-14:TP=-1:LRA=11,aresample=48000[a]",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", out], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
