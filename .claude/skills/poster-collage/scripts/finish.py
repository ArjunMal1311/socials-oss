"""Film look: 16 fps cadence, grain and a soft vignette; add the cut audio at -14 LUFS.

    python3 finish.py <workdir> <raw.mp4> <out.mp4>
"""
import subprocess
import sys
from pathlib import Path


def main():
    wd, raw, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    vf = "fps=16,fps=30,noise=alls=9:allf=t+u,vignette=angle=PI/5,format=yuv420p"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-i", str(wd / "assets" / "cut.wav"), "-filter_complex",
                    f"[0:v]{vf}[v];[1:a]loudnorm=I=-14:TP=-1:LRA=11,aresample=48000[a]",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", out], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
