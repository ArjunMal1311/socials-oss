"""Add the cut audio to the render, loudness -14 LUFS.

    python3 finish.py <workdir> <raw.mp4> <out.mp4>
"""
import subprocess
import sys
from pathlib import Path


def main():
    wd, raw, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-i", str(wd / "assets" / "cut.wav"), "-filter_complex",
                    "[0:v]format=yuv420p[v];[1:a]loudnorm=I=-14:TP=-1:LRA=11,aresample=48000[a]",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", out], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
