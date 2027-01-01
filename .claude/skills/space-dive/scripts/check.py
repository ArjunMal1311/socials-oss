#!/usr/bin/env python3
"""Look at a finished film the way a viewer would: check.py film.mp4 [--sheet look.jpg]

Says what is wrong with the picture and the sound, in seconds. It can't tell whether the story is good: look at the sheet yourself.
Needs ffmpeg, numpy and pillow.
"""
import argparse
import json
import re
import subprocess
import sys

import numpy as np

W, H = 108, 192


def probe(f):
    got = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,avg_frame_rate:format=duration", "-of", "json", f], capture_output=True, text=True, check=True).stdout)
    v = next(s for s in got["streams"] if s["codec_type"] == "video")
    a, b = map(int, v["avg_frame_rate"].split("/"))
    return v["width"], v["height"], a / b, float(got["format"]["duration"]), any(s["codec_type"] == "audio" for s in got["streams"])


def frames(f, fps=10):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-vf", f"fps={fps},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).astype(np.float32)


def look(pics, fps=10):
    """-> list of faults. pics: frames x height x width x 3, fps of them a second."""
    bad, grey = [], pics.mean(3)
    light, spread = grey.mean((1, 2)), grey.std((1, 2))
    live = max(1, int(len(grey) * .9))                              # a dive may end in the dark: the last tenth doesn't count
    for i in np.flatnonzero((light[:live] < 14) | (light[:live] > 238) | (spread[:live] < 12))[:1]:
        bad.append(f"{i / fps:.1f} s: the picture is empty (black, white or one colour)")
    tone = pics.reshape(len(pics), -1, 3)
    rich = np.abs(tone[..., 0] - tone[..., 2]).mean(1)
    if np.median(rich) < 9:
        bad.append(f"the picture is almost grey ({np.median(rich):.0f}, should be above 9): warm gas against a cool sky does the most")
    detail = np.abs(np.diff(grey, axis=2)).mean((1, 2))
    if np.median(detail) < 2.0:
        bad.append(f"the surfaces are too smooth ({np.median(detail):.1f}, should be above 2.0): come closer to the gas, lower \"light\"")
    first = grey[0, int(H * .1):int(H * .9)]
    if first.std() < 20:
        bad.append(f"0.0 s: nothing stands out in the first picture ({first.std():.0f}, should be above 20): start with the hole across the whole width")
    step = np.abs(np.diff(grey, axis=0)).mean((1, 2))
    if len(step) >= 3 and step[:3].max() < .15:
        bad.append("0.0 s: the film starts with a still picture")
    n = fps * 2
    for i in range(0, len(grey) - n, fps):
        if np.abs(grey[i + n] - grey[i]).mean() < 2.5:
            bad.append(f"{i / fps:.0f} to {i / fps + 2:.0f} s: hardly anything changes")
    return bad


def listen(f):
    """-> list of faults, loudness"""
    said = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-vn", "-af", "ebur128=peak=true,silencedetect=noise=-42dB:d=0.5", "-f", "null", "-"], capture_output=True, text=True).stderr
    loud, peak = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", said)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", said)[-1])
    bad = [f"{float(s):.1f} s: silence longer than half a second" for s in re.findall(r"silence_start: (-?[\d.]+)", said)]
    if not -15.5 <= loud <= -12.5:
        bad.append(f"loudness is {loud:.1f} LUFS, should be about -14")
    if peak > -.3:
        bad.append(f"the loudest point is {peak:.1f} dB: it will crackle")
    return bad, loud


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("film")
    p.add_argument("--sheet", help="also save one picture for every second")
    a = p.parse_args()
    w, h, fps, long, has_sound = probe(a.film)
    bad = look(frames(a.film))
    if (w, h) != (1080, 1920):
        bad.append(f"the picture is {w}x{h}, a phone wants 1080x1920")
    if fps < 29.9:
        bad.append(f"{fps:.0f} pictures a second: 30 or more")
    if not 15 <= long <= 40:
        bad.append(f"{long:.1f} seconds: 20 to 30 work best")
    if has_sound:
        faults, loud = listen(a.film)
        bad += faults
    else:
        loud = 0
        bad.append("there is no sound")
    if a.sheet:
        n = int(long) + 1
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.film, "-vf", f"fps=1,scale=142:-2,tile=7x{-(-n // 7)}", "-frames:v", "1", "-q:v", "3", a.sheet], check=True)
    print(f"{w}x{h}, {fps:.0f} fps, {long:.1f} s, {loud:.1f} LUFS")
    print("\n".join(f"WRONG: {b}" for b in bad) or "Ready. Now look at the sheet yourself.")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
