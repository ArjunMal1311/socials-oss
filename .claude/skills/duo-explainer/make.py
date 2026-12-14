"""Two cartoon characters explain something as question and answer over Minecraft parkour footage.

usage: python make.py script.json out.mp4 [--stills 1,5]

script.json (paths are relative to the script file):
  {"keyword": "DUO", "background": "minecraft-parkour.mp4", "a": "a.png", "b": "b.png",
   "lines": [{"who": "A", "text": "...", "card": "TEXT CARD"},
             {"who": "B", "text": "...", "card": {"image": "cards/tool.png"}}]}
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SR = 1080, 1920, 60, 48000
HERE = Path(__file__).resolve().parent
VOICES = {"A": "am_puck", "B": "af_heart"}  # Kokoro voice ids; others are listed under Options in SKILL.md
SPEED = 1.28


def font(size):
    return ImageFont.truetype(str(HERE / "fonts" / "Anton.ttf"), size)


def pcm(path, extra=()):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), *extra, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16)


def speak(lines, tmp):
    """One Kokoro take per line, silence trimmed. Returns (samples, [(start, end)])."""
    env = dict(os.environ, HYPERFRAMES_PYTHON=os.environ.get("HYPERFRAMES_PYTHON", sys.executable))
    trim = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,"
            "areverse,silenceremove=stop_periods=-1:stop_duration=0.18:stop_threshold=-45dB:stop_silence=0.18")
    parts, spans, at = [], [], 0
    gap = np.zeros(int(SR * 0.12), np.int16)
    for i, line in enumerate(lines):
        (tmp / f"{i}.txt").write_text(line["text"])
        subprocess.run(["npx", "--yes", "hyperframes@latest", "tts", f"{i}.txt", "-v", VOICES[line["who"]], "-s", str(SPEED),
                        "-o", f"{i}.wav", "--json"], cwd=tmp, env=env, capture_output=True, check=True, timeout=600)
        a = pcm(tmp / f"{i}.wav", ("-af", trim))
        spans.append((at / SR, (at + len(a)) / SR))
        parts += [a, gap]
        at += len(a) + len(gap)
    return np.concatenate(parts + [np.zeros(int(SR * 0.5), np.int16)]), spans


def word_times(text, start, end):
    """Each word's share of the line, by length, so captions use the script's exact words."""
    ws = text.split()
    weight = [len(w) + 2 + (3 if w[-1] in ".,?!" else 0) for w in ws]
    out, t = [], start
    for w, k in zip(ws, weight):
        out.append((t, w.strip(".,!?")))
        t += (end - start) * k / sum(weight)
    return out


def video_frames(path):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", str(path), "-vf",
                          f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    while True:
        yield Image.frombytes("RGB", (W, H), p.stdout.read(W * H * 3))


def ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def rounded(img, r):
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), r, fill=255)
    img = img.convert("RGBA")
    img.putalpha(mask)
    return img


def make_card(card, base):
    """A screenshot card ({"image": path}) or a black text card (string), ready to paste."""
    if isinstance(card, dict):
        img = Image.open(base / card["image"]).convert("RGB")
        k = min(940 / img.width, 640 / img.height)  # fill the card area, enlarging small crops
        img = img.resize((int(img.width * k), int(img.height * k)), Image.LANCZOS)
        return rounded(img, 28)
    c = Image.new("RGB", (760, 420), (12, 12, 14))
    d = ImageDraw.Draw(c)
    size = 140
    while max(d.multiline_textbbox((0, 0), card, font=font(size), spacing=18)[2:]) > 660 and size > 40:
        size -= 6
    d.multiline_text((380, 210), card, font=font(size), fill="white", anchor="mm", align="center", spacing=18)
    return rounded(c, 28)


def render(spec, base, out, speech=None, stills=None):
    """Render spec to out. speech=(audio, spans) from speak() skips the voice step."""
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = spec["lines"]
    tmp = Path(tempfile.mkdtemp(prefix="duo-"))
    audio, spans = speech or speak(lines, tmp)
    (tmp / "voice.s16").write_bytes(audio.tobytes())
    dur = len(audio) / SR
    words = [(*w, k) for k, (line, (a, b)) in enumerate(zip(lines, spans)) for w in word_times(line["text"], a, b)]
    hop = SR // FPS
    level = np.array([np.sqrt(np.mean(audio[i * hop:(i + 1) * hop].astype(float) ** 2)) for i in range(int(dur * FPS))])
    level = np.clip(level / (np.percentile(level, 92) or 1), 0, 1)
    art = {}
    for who in "AB":
        m = Image.open(base / spec[who.lower()]).convert("RGBA")
        m.thumbnail((560, 720), Image.LANCZOS)
        art[who] = m
    cards = [make_card(line["card"], base) for line in lines]
    bg = video_frames(base / spec["background"])

    def draw(n, frame):
        t = n / FPS
        i = max(k for k, s in enumerate(spans) if s[0] <= t + 0.12 or k == 0)
        who, since = lines[i]["who"], max(t - spans[i][0], 0)
        talk = float(level[min(n, len(level) - 1)])
        m = art[who]
        k = 1 + 0.025 * talk  # small bounce on the voice
        m = m.resize((int(m.width * k), int(m.height * k)), Image.BICUBIC)
        slide = int((1 - ease(since / 0.18)) * 420)
        x = 30 - slide if who == "A" else W - m.width - 30 + slide
        frame.paste(m, (x, 1720 - m.height), m)
        c = cards[i]
        if i == 0 or lines[i]["card"] != lines[i - 1]["card"]:
            s = 0.86 + 0.14 * ease(since / 0.16)
            c = c.resize((int(c.width * s), int(c.height * s)), Image.BICUBIC)
        frame.paste(c, ((W - c.width) // 2, 150 + (640 - c.height) // 2), c)
        said = [w for w in words if w[0] <= t + 0.03 and w[2] == i]  # only the line on screen
        if said and t < spans[-1][1] + 0.4:
            at, word, _ = said[-1]
            size = int(104 + 16 * (1 - ease((t - at) / 0.08)))
            ImageDraw.Draw(frame).text((W / 2, 900), word, font=font(size), fill="white", anchor="mm",
                                       stroke_width=9, stroke_fill="black")
        return frame

    if stills:
        for k, s in enumerate(stills.split(",")):
            n = int(float(s) * FPS)
            frame = next(video_frames(base / spec["background"]))
            draw(n, frame).resize((360, 640)).save(out.parent / f"still{k:02d}.png")
        return
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", str(tmp / "voice.s16"),
                            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,volume=3.4dB,alimiter=limit=0.82:level=false,aresample=48000",
                            "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac",
                            "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for n in range(int(dur * FPS)):
        enc.stdin.write(draw(n, next(bg)).tobytes())
    enc.stdin.close()
    if enc.wait():
        raise SystemExit("encode failed")
    print(out, round(dur, 1), "s")
    return dur


def main():
    argv = sys.argv[1:]
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None
    script = Path(argv[0]).resolve()
    spec, base = json.loads(script.read_text()), script.parent
    globals()["SPEED"] = spec.get("speed", SPEED)  # per-script pace override
    render(spec, base, Path(argv[1]).resolve(), stills=opt("--stills"))


if __name__ == "__main__":
    main()
