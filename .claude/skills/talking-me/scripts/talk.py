#!/usr/bin/env python3
"""A clip of you, and new words: you say them.

    talk.py me.mp4 --text "I never said this. I typed it."              a voice made on this computer (Kokoro)
    talk.py me.mp4 --voice my-recording.wav                             or any recording, best your own
    talk.py me.mp4 --text words.txt --from 56 --look pair               next to the real clip, as proof
    talk.py me.mp4 --text words.txt --plan                              seconds, captions and problems, without making it
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import setup  # noqa: E402

FPS = 25
KOKORO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
SIZES = {"full": (1080, 1920), "wide": (1920, 1080), "pair": (1920, 1080)}


def sh(*a, **k):
    return subprocess.run([str(x) for x in a], check=True, **k)


def probe(f):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation:format=duration", "-of", "json",
                          str(f)], capture_output=True, text=True)
    if out.returncode:
        sys.exit(f"can't read {f}")
    d = json.loads(out.stdout)
    s = (d.get("streams") or [{}])[0]
    w, h = s.get("width", 0), s.get("height", 0)
    if any(abs(int(x.get("rotation", 0))) % 180 == 90 for x in s.get("side_data_list", [])):
        w, h = h, w
    return w, h, float(d["format"].get("duration", 0))


def words_of(text):
    """The script: a file or the words themselves."""
    try:
        if len(text) < 250 and Path(text).is_file():
            text = Path(text).read_text()
    except OSError:
        pass
    return " ".join(text.split())


def match(spoken, heard):
    """Your exact words on the times that were heard, also when the listener writes 'hey gen' for HeyGen."""
    def flat(w):
        return re.sub(r"[^a-z0-9]", "", w.lower())
    letters, times = "", []
    for w, a, b in heard:
        f = flat(w)
        for i in range(len(f)):
            times.append((a + (b - a) * i / len(f), a + (b - a) * (i + 1) / len(f)))
        letters += f
    want = [w for w in spoken.split() if flat(w)]
    total = sum(len(flat(w)) for w in want)
    if not times or not total:
        return []
    from difflib import SequenceMatcher
    mine = "".join(flat(w) for w in want)
    to = {}
    for a, b, n in SequenceMatcher(None, mine, letters, autojunk=False).get_matching_blocks():
        for i in range(n):
            to[a + i] = b + i
    rows, at, last = [], 0, 0.0
    for w in want:
        hits = [to[i] for i in range(at, at + len(flat(w))) if i in to]
        at += len(flat(w))
        if hits:
            a, b = times[hits[0]][0], times[hits[-1]][1]
        else:
            a, b = last, last + 0.2
        a = max(a, last)
        rows.append((w, round(a, 2), round(max(b, a + 0.05), 2)))
        last = rows[-1][2]
    return rows


def lines(rows, most=38):
    """Captions: a few words each, a new one after every sentence."""
    out, cur = [], []
    for w in rows:
        if cur and len(" ".join(x[0] for x in cur) + " " + w[0]) > most:
            out.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.!?:]$", w[0]):
            out.append(cur)
            cur = []
    return out + ([cur] if cur else [])


def frame(w, h, look):
    """Which part of the clip is used: the crop keeps the full height, or the full width when the clip is taller."""
    W, H = SIZES[look]
    want = (W / 2 if look == "pair" else W) / H
    cw, ch = (h * want, h) if w / h > want else (w, w / want)
    return int(cw) // 2 * 2, int(ch) // 2 * 2


def speak(text, voice, speed, out):
    from kokoro_onnx import Kokoro
    import soundfile
    folder = next((d for d in (Path(os.environ.get("KOKORO_DIR", "/none")), setup.HOME / "kokoro", setup.HOME.parent / "tiny-crew/kokoro")
                   if (d / "kokoro-v1.0.onnx").is_file()), None)
    if not folder:
        sys.exit("No voice on this computer yet: run talk.py --get-voice (340 MB), or give a recording with --voice.")
    wav, rate = Kokoro(str(folder / "kokoro-v1.0.onnx"), str(folder / "voices-v1.0.bin")).create(text, voice=voice, speed=speed, lang="en-us")
    soundfile.write(str(out), wav, rate)


def hear(wav):
    import numpy as np
    from faster_whisper import WhisperModel
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    found, _ = WhisperModel("small", device="cpu", compute_type="int8").transcribe(np.frombuffer(raw, np.float32), word_timestamps=True)
    return [(w.word.strip(), w.start, w.end) for s in found for w in s.words]


def font(size, bold):
    from PIL import ImageFont
    f = ImageFont.truetype(str(Path(__file__).parent.parent / "fonts/Inter.ttf"), size)
    try:
        f.set_variation_by_axes([14 if ax["name"] in (b"Optical Size", b"opsz") else (750 if bold else 500) for ax in f.get_variation_axes()])
    except OSError:
        pass
    return f


def overlay(W, H, tmp, caps, labels):
    from PIL import Image, ImageDraw
    pics = []
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    big = font(round(min(W, H) * 0.068), True)
    pad = round(min(W, H) * 0.03)
    for x, text in labels:
        box = d.textbbox((0, 0), text, font=big)
        d.rounded_rectangle((x, pad * 1.3, x + box[2] + 2 * pad, pad * 1.3 + min(W, H) * 0.107), pad * 0.6, fill=(20, 22, 58, 255))
        d.text((x + pad, pad * 1.3 + min(W, H) * 0.0535), text, font=big, fill="white", anchor="lm")
    if len(labels) == 2:
        d.rectangle((W // 2 - 3, 0, W // 2 + 2, H), fill=(10, 10, 14, 255))
    im.save(tmp / "labels.png")
    pics.append(tmp / "labels.png")
    small = font(round(min(W, H) * 0.044), False)
    y = H * (0.908 if W > H else 0.77)
    for i, c in enumerate(caps):
        text = " ".join(x[0] for x in c)
        im = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(im)
        half, up = d.textlength(text, font=small) / 2 + 16, min(W, H) * 0.031
        d.rectangle((W / 2 - half, y - up, W / 2 + half, y + up), fill=(0, 0, 0, 215))
        d.text((W / 2, y), text, font=small, fill="white", anchor="mm")
        im.save(tmp / f"c{i}.png")
        pics.append(tmp / f"c{i}.png")
    return pics


def finish(made, real, voice, caps, a, seconds, tmp):
    W, H = SIZES[a.look]
    pair = a.look == "pair"
    labels = [(round(H * 0.04), a.label)] if a.label else []
    if pair:
        labels = [(round(H * 0.04), a.label or "Typed"), (W // 2 + round(H * 0.04), a.real_label)]
    pics = overlay(W, H, tmp, caps, labels)
    size = (W // 2, H) if pair else (W, H)
    g = f"[0:v]scale={size[0]}:{size[1]}:flags=lanczos,setsar=1[a];" + (f"[1:v]scale={size[0]}:{size[1]}:flags=lanczos,setsar=1[b];[a][b]hstack,fps=30[v0];" if pair else "[a]fps=30[v0];")
    g += "[v0][3:v]overlay[v1]"
    for i, c in enumerate(caps):
        start = 0 if i == 0 else c[0][1]
        end = caps[i + 1][0][1] if i + 1 < len(caps) else seconds + 1
        g += f";[v{i + 1}][{i + 4}:v]overlay=enable='gte(t,{start})*lt(t,{end})'[v{i + 2}]"
    g += ";[2:a]loudnorm=I=-14:TP=-1.5:LRA=7,aresample=48000[s]"
    ins = [x for p in [made, real, voice, *pics] for x in ("-i", p)]
    sh("ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", g, "-map", f"[v{len(caps) + 1}]", "-map", "[s]", "-t", f"{seconds:.2f}", "-c:v", "libx264", "-crf", "18", "-pix_fmt",
       "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", a.out)


def get_voice():
    to = setup.HOME / "kokoro"
    to.mkdir(parents=True, exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        if not (to / f).exists():
            import urllib.request
            urllib.request.urlretrieve(KOKORO + f, to / (f + ".part"))
            (to / (f + ".part")).replace(to / f)
    print("voice in", to)


def why(text: str) -> str:
    """The model's error in plain words."""
    if "too many indices" in text or "len(r)" in text:
        return "In some frames no face was found (turned too far, or covered). Take another part of the clip with --from."
    if "out of memory" in text.lower():
        return "The graphics card is out of memory. Close other programs that use it and try again."
    return "The lips were not made."


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("clip", nargs="?", type=Path)
    p.add_argument("--text", help="the words, or a text file")
    p.add_argument("--voice", type=Path, help="a recording of the words; without it a voice is made")
    p.add_argument("--speaker", default="am_michael", help="Kokoro voice")
    p.add_argument("--speed", type=float, default=1.1)
    p.add_argument("--from", dest="start", type=float, default=0, help="second in the clip where the used part starts")
    p.add_argument("--shift", type=float, default=0.5, help="0 left to 1 right: which part of a wide clip is kept")
    p.add_argument("--look", choices=SIZES, default="full", help="full 9:16, wide 16:9, or pair: new words next to the real clip")
    p.add_argument("--label", default="AI lips and voice", help='small sign on the picture, "" for none')
    p.add_argument("--real-label", default="Real me")
    p.add_argument("--out", type=Path, default=Path("talking.mp4"))
    p.add_argument("--plan", action="store_true")
    p.add_argument("--get-voice", action="store_true")
    a = p.parse_args()
    if a.get_voice:
        return get_voice()
    if not a.clip or not (a.text or a.voice):
        p.error("a clip, and --text or --voice")
    w, h, long = probe(a.clip)
    if not w:
        sys.exit("The clip has no picture.")
    with tempfile.TemporaryDirectory(dir=a.out.resolve().parent) as t:
        tmp = Path(t)
        voice = a.voice
        if not voice:
            voice = tmp / "voice.wav"
            speak(words_of(a.text), a.speaker, a.speed, voice)
        heard = hear(voice)
        rows = match(words_of(a.text), heard) if a.text else [(x, round(s, 2), round(e, 2)) for x, s, e in heard]
        caps = lines(rows)
        seconds = probe_sound(voice)
        cw, ch = frame(w, h, a.look)
        notes = []
        if long - a.start < seconds:
            notes.append(f"the clip has {long - a.start:.1f} s left, the words take {seconds:.1f} s: it will play backwards at the end. Use --from or fewer words")
        if min(cw, ch) < 500:
            notes.append(f"only {cw}x{ch} of the clip is used, the face will be soft")
        print(json.dumps({"seconds": round(seconds, 1), "used": f"{cw}x{ch}", "captions": [" ".join(x[0] for x in c) for c in caps], "problems": notes}, indent=1))
        if a.plan:
            return None
        if not setup.state()["ready"]:
            sys.exit("Not set up yet: python scripts/setup.py --ready says what is missing.")
        part = tmp / "clip.mp4"
        sh("ffmpeg", "-v", "error", "-y", "-ss", a.start, "-t", f"{seconds + 0.5:.2f}", "-i", a.clip, "-an", "-vf",
           f"crop={cw}:{ch}:(iw-{cw})*{min(1, max(0, a.shift))}:(ih-{ch})/2,scale='min(1920,iw)':-2,fps={FPS}", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", part)
        made = tmp / "made.mp4"
        log = a.out.with_suffix(".log")
        with open(log, "w") as f:
            done = subprocess.run([str(setup.python()), str(Path(__file__).with_name("lips.py")), str(part), str(voice), str(made)], stdout=f, stderr=f,
                                  env={**os.environ, "TALKING_ME_HOME": str(setup.HOME)})
        if done.returncode or not made.exists():
            sys.exit(why(log.read_text(errors="replace")) + f" See {log}")
        finish(made, part, voice, caps, a, seconds, tmp)
        log.unlink()
    print("made", a.out)
    return None


def probe_sound(f):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


if __name__ == "__main__":
    if not shutil.which("ffmpeg"):
        sys.exit("This needs ffmpeg.")
    main()
