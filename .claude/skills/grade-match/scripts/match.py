"""Make a colour LUT that gives your clip the look of a reference image, and apply it.

    python -I match.py <clip> <reference.jpg|png|mp4> <workdir> [--strength 0.85]

Writes <workdir>/look.cube (a 33-point 3D LUT you can load in any editor), <workdir>/graded.mp4 (your clip through the LUT)
and <workdir>/ref.jpg (the reference frame).

How: both are moved to Lab colour space; the clip's lightness gets the reference's tonal curve (quantile matching), and the
colour channels a and b get the reference's average and spread (Reinhard transfer). The same mapping is baked into the LUT,
so the grade is smooth and has no banding from frame to frame.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def srgb_to_lab(rgb):
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], 1)


def lab_to_srgb(lab):
    fy = (lab[:, 0] + 16) / 116
    fx, fz = fy + lab[:, 1] / 500, fy - lab[:, 2] / 200
    f = np.stack([fx, fy, fz], 1)
    xyz = np.where(f > 0.2069, f ** 3, (f - 16 / 116) / 7.787) * np.array([0.95047, 1.0, 1.08883])
    m = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
    c = xyz @ m.T
    return np.clip(np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055), 0, 1)


def frames(path, n=12):
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                               capture_output=True, text=True).stdout.strip() or 0)
    if dur <= 0.1:
        return [np.asarray(Image.open(path).convert("RGB").resize((320, 568)), np.float64) / 255]
    out = []
    for k in range(n):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{dur * (k + 0.5) / n:.2f}", "-i", str(path), "-frames:v", "1", "-vf", "scale=320:568",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        if len(raw) == 320 * 568 * 3:
            out.append(np.frombuffer(raw, np.uint8).reshape(568, 320, 3).astype(np.float64) / 255)
    return out


def main():
    clip, ref, wd = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    k = float(sys.argv[sys.argv.index("--strength") + 1]) if "--strength" in sys.argv else 0.85
    wd.mkdir(parents=True, exist_ok=True)
    src = srgb_to_lab(np.concatenate([f.reshape(-1, 3) for f in frames(clip)]))
    rf = frames(ref, 6)
    Image.fromarray((rf[len(rf) // 2] * 255).astype(np.uint8)).save(wd / "ref.jpg")
    dst = srgb_to_lab(np.concatenate([f.reshape(-1, 3) for f in rf]))
    q = np.linspace(0, 100, 33)
    sq, dq = np.percentile(src[:, 0], q), np.percentile(dst[:, 0], q)
    sq = np.maximum.accumulate(sq + np.arange(33) * 1e-6)
    ms, ss, md, sd = src[:, 1:].mean(0), src[:, 1:].std(0) + 1e-6, dst[:, 1:].mean(0), dst[:, 1:].std(0)

    def apply(rgb):
        lab = srgb_to_lab(rgb)
        out = lab.copy()
        out[:, 0] = np.interp(lab[:, 0], sq, dq)
        out[:, 1:] = (lab[:, 1:] - ms) / ss * sd + md
        return lab_to_srgb(lab + (out - lab) * k)

    n = 33
    g = np.linspace(0, 1, n)
    b_, g_, r_ = np.meshgrid(g, g, g, indexing="ij")                 # .cube order: red changes fastest
    grid = np.stack([r_.ravel(), g_.ravel(), b_.ravel()], 1)
    lut = apply(grid)
    with open(wd / "look.cube", "w") as fh:
        fh.write(f'TITLE "matched look"\nLUT_3D_SIZE {n}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n')
        fh.writelines(f"{r:.6f} {gg:.6f} {bb:.6f}\n" for r, gg, bb in lut)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-vf", f"lut3d={wd / 'look.cube'}:interp=tetrahedral", "-c:v", "libx264",
                    "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "copy", str(wd / "graded.mp4")], check=True)
    print("wrote", wd / "look.cube", wd / "graded.mp4")


if __name__ == "__main__":
    main()
