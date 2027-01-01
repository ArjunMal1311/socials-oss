# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "onnxruntime", "faster-whisper", "cairosvg"]
# ///
"""overlay-fx: six edits drawn over a talking clip (search-hook, logo-drop, mind-map, show-proof, lyric-captions,
video-wall). The person is cut out with Robust Video Matting, so graphics can sit behind or in front of them.

  uv run fx.py prep <clip> --start S --seconds D --name NAME [--work DIR]   cut + cut-out + word times
  uv run fx.py words <workdir>                                              print the words with times
  uv run fx.py render <workdir> <effect.json> [--stills 0.5,1.2] [--out F]  render the edit (or stills)

Layout: a landscape clip puts the person, cut out and full size, across the bottom of a dark 1080x1920 frame, with the
graphics in the space above and beside the head. A portrait clip keeps its own picture and the graphics go round the head.
"""
import argparse
import io
import json
import math
import os
import re
import subprocess
import urllib.request

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
W, H, FPS = 1080, 1920, 60
YELLOW = (255, 212, 59)
RVM_URL = "https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx"
CACHE = os.path.expanduser(os.environ.get("OVERLAY_FX_CACHE", "~/.cache/overlay-fx"))


# ---------------------------------------------------------------- small helpers
def run(cmd):
    subprocess.run(cmd, check=True)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:stream_side_data=rotation:format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    st = d["streams"][0]
    w, h = st["width"], st["height"]
    rot = 0
    for sd in st.get("side_data_list", []) or []:
        rot = int(sd.get("rotation", 0) or 0)
    if abs(rot) in (90, 270):
        w, h = h, w
    return w, h, float(d["format"]["duration"])


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_io(x):
    x = clamp(x)
    return 3 * x * x - 2 * x * x * x


_fonts = {}


def inter(size, weight="Bold"):
    k = ("inter", int(size), weight)
    if k not in _fonts:
        f = ImageFont.truetype(os.path.join(FONTS, "Inter.ttf"), int(size))
        f.set_variation_by_name(weight)
        _fonts[k] = f
    return _fonts[k]


def serif(size):
    k = ("serif", int(size))
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(os.path.join(FONTS, "InstrumentSerif-Italic.ttf"), int(size))
    return _fonts[k]


def rich(text):
    """'Asks *first*' -> [('Asks', False), ('first', True)]"""
    out = []
    for i, part in enumerate(re.split(r"\*", text)):
        for w in part.split():
            out.append((w, i % 2 == 1))
    return out


def text_w(font, s):
    return font.getlength(s)


def layer():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


class Pen:
    """ImageDraw that layers. Plain ImageDraw on an RGBA image REPLACES pixels, so half-transparent shapes and the soft
    edges of text cut holes in whatever was drawn under them; this draws those on their own layer and composites it."""

    def __init__(self, im):
        self.im, self.d = im, ImageDraw.Draw(im)

    def __getattr__(self, name):
        fn = getattr(self.d, name)

        def draw(*a, **k):
            cols = [c for c in (k.get("fill"), k.get("outline")) if c is not None]
            if name != "text" and all(len(c) < 4 or c[3] >= 255 for c in cols):
                return fn(*a, **k)
            top = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
            getattr(ImageDraw.Draw(top), name)(*a, **k)
            bb = top.getchannel("A").getbbox()
            if bb:
                self.im.alpha_composite(top.crop(bb), bb[:2])
        return draw


def blend(out, im):
    """alpha-composite a PIL RGBA layer onto the uint8 frame, only inside its bounding box"""
    if im is None:
        return out
    bb = im.getchannel("A").getbbox()
    if not bb:
        return out
    x0, y0, x1, y1 = bb
    a = np.asarray(im.crop(bb), dtype=np.float32)
    al = a[..., 3:4] / 255.0
    reg = out[y0:y1, x0:x1].astype(np.float32)
    out[y0:y1, x0:x1] = (reg * (1 - al) + a[..., :3] * al).astype(np.uint8)
    return out


def rounded(size, r):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], r, fill=255)
    return m


# ---------------------------------------------------------------- prep
def rvm_model():
    p = os.environ.get("RVM_MODEL")
    if p and os.path.exists(p):
        return p
    for c in ["/usr/share/obs/obs-plugins/obs-backgroundremoval/models/rvm_mobilenetv3_fp32.onnx",
              os.path.join(CACHE, "rvm_mobilenetv3_fp32.onnx")]:
        if os.path.exists(c):
            return c
    os.makedirs(CACHE, exist_ok=True)
    dst = os.path.join(CACHE, "rvm_mobilenetv3_fp32.onnx")
    print("downloading the cut-out model (15 MB) to", dst)
    urllib.request.urlretrieve(RVM_URL, dst)
    return dst


def measure_head(alphas):
    """alphas: list of (h, w) uint8 cut-outs. Returns top, left, right, cx in source pixels."""
    tops, ls, rs = [], [], []
    for a in alphas:
        m = a > 128
        rows = np.nonzero(m.sum(axis=1) > max(6, a.shape[1] // 300))[0]
        if not len(rows):
            continue
        top = rows[0]
        r0, r1 = top + int(a.shape[0] * 0.03), min(a.shape[0], top + int(a.shape[0] * 0.14))
        L, R = [], []
        for y in range(r0, r1):
            xs = np.nonzero(m[y])[0]
            if len(xs):
                L.append(xs[0])
                R.append(xs[-1])
        if L:
            tops.append(top)
            ls.append(np.median(L))
            rs.append(np.median(R))
    if not tops:
        raise SystemExit("no person found in the cut-out")
    t, l, r = (float(np.median(v)) for v in (tops, ls, rs))
    return {"top": t, "left": l, "right": r, "cx": (l + r) / 2}


def prep(args):
    import onnxruntime as ort
    work = os.path.abspath(os.path.join(args.work, args.name))
    os.makedirs(work, exist_ok=True)
    src = os.path.join(work, "src.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{args.start}", "-t", f"{args.seconds}", "-i", args.clip,
         "-vf", f"fps={FPS}", "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-ac", "2", src])
    w, h, dur = probe(src)
    print(f"cut {dur:.2f} s at {w}x{h}; cutting out the person...")
    sess = ort.InferenceSession(rvm_model(), providers=["CPUExecutionProvider"])
    state = [np.zeros((1, 1, 1, 1), np.float32)] * 4
    ratio = np.array([clamp(512 / max(w, h), 0.125, 1.0)], np.float32)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}",
                            "-r", str(FPS), "-i", "-", "-c:v", "ffv1", os.path.join(work, "pha.mkv")],
                           stdin=subprocess.PIPE)
    n, sample = 0, []
    size = w * h * 3
    while True:
        b = dec.stdout.read(size)
        if len(b) < size:
            break
        fr = np.frombuffer(b, np.uint8).reshape(h, w, 3)
        x = (fr.astype(np.float32) / 255).transpose(2, 0, 1)[None]
        fgr, pha, *state = sess.run(None, {"src": x, "downsample_ratio": ratio,
                                           **{f"r{i + 1}i": state[i] for i in range(4)}})
        a = (np.clip(pha[0, 0], 0, 1) * 255).astype(np.uint8)
        enc.stdin.write(a.tobytes())
        if n % 8 == 4:
            sample.append(a)
        n += 1
    enc.stdin.close()
    enc.wait()
    dec.wait()
    head = measure_head(sample)
    print("words...")
    from faster_whisper import WhisperModel
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    model = WhisperModel(os.environ.get("OVERLAY_FX_WHISPER", "small.en"), device="cpu", compute_type="int8")
    segs, _ = model.transcribe(audio, word_timestamps=True)
    words = [[round(x.start, 3), round(x.end, 3), x.word.strip()] for s in segs for x in (s.words or [])]
    json.dump(words, open(os.path.join(work, "words.json"), "w"))
    json.dump({"w": w, "h": h, "frames": n, "dur": n / FPS, "head": head, "clip": os.path.abspath(args.clip),
               "start": args.start}, open(os.path.join(work, "meta.json"), "w"), indent=1)
    print(f"ok: {work} ({n} frames, head top {head['top']:.0f}, centre {head['cx']:.0f})")
    show_words(work)


def show_words(work):
    words = json.load(open(os.path.join(work, "words.json")))
    print("words:", " ".join(f"{w}@{s:.2f}" for s, e, w in words))


# ---------------------------------------------------------------- frame source + layout
class Clip:
    """Reads the prepped clip and its cut-out, already scaled and placed on the 1080x1920 frame."""

    def __init__(self, work, zoom=None, headroom=0.2):
        self.work = work
        self.meta = json.load(open(os.path.join(work, "meta.json")))
        self.words = json.load(open(os.path.join(work, "words.json")))
        w, h = self.meta["w"], self.meta["h"]
        hd = self.meta["head"]
        self.portrait = h > w
        self.shift = 0
        if self.portrait:
            k = W / w
            self.x0 = 0
            # a tight portrait shot leaves the graphics no room above the head: push the person down so the head
            # starts at `headroom` of the frame, and fill the gap with a dark blur of their own frame
            self.shift = max(0, int(H * (headroom or 0) - hd["top"] * k)) // 2 * 2
        else:
            k = 1080 / h * (zoom or 1.25)
            self.x0 = int(clamp(hd["cx"] * k - W / 2, 0, w * k - W))
        self.s = k
        self.bh = round(h * k) // 2 * 2
        if self.shift:
            self.bh = min(self.bh, H - self.shift)
        self.y0 = H - self.bh
        self.head = {"top": self.y0 + hd["top"] * k, "left": hd["left"] * k - self.x0,
                     "right": hd["right"] * k - self.x0, "cx": hd["cx"] * k - self.x0}
        self.head["width"] = self.head["right"] - self.head["left"]
        self.dur = self.meta["dur"]
        self.frames = self.meta["frames"]
        vf = f"scale={round(w * k)}:{round(h * k) // 2 * 2}:flags=lanczos,crop={W}:{self.bh}:{self.x0}:0"
        self.pv = subprocess.Popen(["ffmpeg", "-v", "error", "-i", os.path.join(work, "src.mp4"), "-an", "-vf", vf,
                                    "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.pa = subprocess.Popen(["ffmpeg", "-v", "error", "-i", os.path.join(work, "pha.mkv"), "-vf", vf,
                                    "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
        self.bg = self.backdrop()

    def backdrop(self):
        y = np.linspace(0, 1, H)[:, None, None]
        x = np.linspace(-1, 1, W)[None, :, None]
        top = np.array([22, 22, 27], np.float32)
        bot = np.array([8, 8, 10], np.float32)
        img = top * (1 - y) + bot * y + np.zeros((H, W, 3), np.float32)
        cy = self.head["top"] / H
        glow = np.exp(-(((y - cy + 0.08) / 0.32) ** 2) - (x / 0.9) ** 2)
        img += glow * np.array([26, 22, 16], np.float32)
        img += np.random.default_rng(7).normal(0, 2.2, (H, W, 1)).astype(np.float32)
        return np.clip(img, 0, 255).astype(np.uint8)

    def read(self):
        n = W * self.bh
        b = self.pv.stdout.read(n * 3)
        a = self.pa.stdout.read(n)
        if len(b) < n * 3 or len(a) < n:
            return None
        return (np.frombuffer(b, np.uint8).reshape(self.bh, W, 3),
                np.frombuffer(a, np.uint8).reshape(self.bh, W, 1).astype(np.float32) / 255)

    def compose(self, px, behind=None, front=None):
        rgb, al = px
        if self.portrait and self.shift:
            im = Image.fromarray(rgb).resize((W // 10, H // 10), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3))
            out = (np.asarray(im.resize((W, H), Image.BILINEAR), np.float32) * 0.38).astype(np.uint8)
            blend(out, behind)
            reg = out[self.y0:].astype(np.float32)
            out[self.y0:] = (reg * (1 - al) + rgb.astype(np.float32) * al).astype(np.uint8)
        elif self.portrait:
            out = np.zeros((H, W, 3), np.uint8)
            out[self.y0:] = rgb
            if behind is not None:
                blend(out, behind)
                reg = out[self.y0:].astype(np.float32)
                out[self.y0:] = (reg * (1 - al) + rgb.astype(np.float32) * al).astype(np.uint8)
        else:
            out = self.bg.copy()
            blend(out, behind)
            reg = out[self.y0:].astype(np.float32)
            out[self.y0:] = (reg * (1 - al) + rgb.astype(np.float32) * al).astype(np.uint8)
        blend(out, front)
        return out

    def close(self):
        for p in (self.pv, self.pa):
            p.stdout.close()
            p.kill()
            p.wait()


# ---------------------------------------------------------------- effects
class Effect:
    def __init__(self, cfg, clip):
        self.cfg, self.clip, self.head = cfg, clip, clip.head

    def draw(self, t):
        """(layer behind the person, layer in front)"""
        return None, None

    def step(self):
        """runs on every frame of the clip, even the ones that are not drawn"""

    def post(self, t, fr, px):
        """last change to the finished frame; px is the clip's own (picture, cut-out)"""
        return fr

    def close(self):
        pass

    def seconds(self):
        return self.cfg.get("seconds") or self.clip.dur


def draw_rich_line(d, cx, y, items, size, fill_a=255, accent=YELLOW):
    """items: [(word, accent)], centred on cx with its top at y; accent words in the serif italic"""
    f, fs = inter(size), serif(size * 1.22)
    parts = [(w, acc, fs if acc else f) for w, acc in items]
    space = text_w(f, " ")
    total = sum(text_w(fn, w) for w, _, fn in parts) + space * (len(parts) - 1)
    x = cx - total / 2
    base = y + size
    for w, acc, fn in parts:
        col = accent if acc else (255, 255, 255)
        d.text((x, base), w, font=fn, fill=(*col, int(fill_a)), anchor="ls")
        x += text_w(fn, w) + space
    return total


def magnifier(d, x, y, r, col, wd=4):
    d.ellipse([x - r, y - r, x + r, y + r], outline=col, width=wd)
    d.line([x + r * 0.7, y + r * 0.7, x + r * 1.6, y + r * 1.6], fill=col, width=wd)


ORANGE = (232, 96, 60)
THEMES = {
    "light": dict(card=(255, 255, 255), line=(228, 228, 232), q=(40, 40, 46), mute=(120, 120, 130), pick=(238, 238, 242),
                  ans=(17, 17, 20), acc=ORANGE, div=(232, 232, 236), bar=(225, 225, 230)),
    "dark": dict(card=(24, 24, 29), line=(64, 64, 74), q=(255, 255, 255), mute=(168, 168, 178), pick=(48, 48, 58),
                 ans=(255, 255, 255), acc=YELLOW, div=(60, 60, 70), bar=(60, 60, 70)),
}


def chest_y(head, k=2.1):
    """a point on the chest: below the chin by about one head height"""
    return head["top"] + head["width"] * k


class SearchHook(Effect):
    """A white search card on the chest types the viewer's question, three searches drop down, the first is picked,
    and the answer lands big with a bar under it. cfg: question, suggestions[3], answer (with *stars*), answer_at,
    theme (light|dark), top"""

    def __init__(self, cfg, clip):
        super().__init__(cfg, clip)
        self.th = THEMES[cfg.get("theme", "light")]
        self.q = cfg["question"]
        self.sug = cfg.get("suggestions", [])[:3]
        self.ans = rich(cfg["answer"])
        self.cps = cfg.get("cps", 26)
        self.cw, self.cx0 = 920, 80
        qs = 46
        while text_w(inter(qs, "Medium"), self.q) > self.cw - 150 and qs > 30:
            qs -= 2
        self.qs = qs
        self.t_type = 0.35
        self.t_typed = self.t_type + len(self.q) / self.cps
        self.t_sug = self.t_typed + 0.1
        self.at = max(cfg.get("answer_at", 1.8), self.t_sug + 0.5)
        self.t_pick = self.at - 0.32
        a = 100
        while text_w(inter(a), " ".join(w for w, _ in self.ans)) > self.cw - 90 and a > 56:
            a -= 4
        self.ans_size = a
        self.h_bar, self.h_sug, self.h_ans = 118, 118 + 74 * len(self.sug) + 18, 118 + a + 100
        top = cfg.get("top")
        if top is None:
            top = chest_y(self.head)
        self.top = int(clamp(top, 230, 1560 - max(self.h_sug, self.h_ans)))

    def draw(self, t):
        if t < 0.1:
            return None, None
        im = layer()
        d = Pen(im)
        a = ease((t - 0.1) / 0.3)
        y = self.top + (1 - a) * 40
        pa = ease((t - self.at) / 0.3)
        ps = ease((t - self.t_sug) / 0.22)
        h = self.h_bar + (self.h_sug - self.h_bar) * ps * (1 - pa) + (self.h_ans - self.h_bar) * pa
        x0, x1 = self.cx0, self.cx0 + self.cw
        th = self.th
        d.rounded_rectangle([x0 + 6, y + 14, x1 + 6, y + h + 14], 36, fill=(0, 0, 0, int(90 * a)))
        d.rounded_rectangle([x0, y, x1, y + h], 36, fill=(*th["card"], int(250 * a)),
                            outline=(*th["line"], int(255 * a)), width=2)
        magnifier(d, x0 + 54, y + 55, 14, (*th["mute"], int(255 * a)))
        n = int(clamp((t - self.t_type) * self.cps, 0, len(self.q)))
        qf = inter(self.qs, "Medium")
        d.text((x0 + 96, y + 59), self.q[:n], font=qf, fill=(*th["q"], int(255 * a)), anchor="lm")
        if t < self.at and (t < self.t_typed or int(t * 2.2) % 2 == 0):
            cxp = x0 + 100 + text_w(qf, self.q[:n])
            d.rectangle([cxp, y + 36, cxp + 4, y + 82], fill=(*th["acc"], int(255 * a)))
        pg = ease((t - self.at) / 0.14)
        if ps > 0 and pg < 1:
            sa = ps * (1 - pg)
            d.line([x0 + 30, y + 118, x1 - 30, y + 118], fill=(*th["div"], int(255 * sa)), width=2)
            for i, s in enumerate(self.sug):
                ri = ease((t - self.t_sug - i * 0.07) / 0.2) * sa
                ry = y + 132 + i * 74
                picked = i == 0 and t >= self.t_pick
                if picked:
                    d.rounded_rectangle([x0 + 18, ry, x1 - 18, ry + 62], 18, fill=(*th["pick"], int(255 * ri)))
                col = th["q"] if picked else th["mute"]
                magnifier(d, x0 + 56, ry + 29, 10, (*col, int(255 * ri)), 3)
                d.text((x0 + 96, ry + 31), s, font=inter(38, "Regular"), fill=(*col, int(255 * ri)), anchor="lm")
        pa = ease((t - self.at - 0.1) / 0.28)
        if pa > 0:
            d.line([x0 + 30, y + 118, x1 - 30, y + 118], fill=(*th["div"], int(255 * pa)), width=2)
            f = inter(self.ans_size, "ExtraBold")
            x = x0 + 46
            for w, acc in self.ans:
                d.text((x, y + 140 + (1 - pa) * 24), w, font=f, fill=(*(th["acc"] if acc else th["ans"]), int(255 * pa)))
                x += text_w(f, w + " ")
            by = y + 140 + self.ans_size + 34
            d.rounded_rectangle([x0 + 46, by, x1 - 46, by + 12], 6, fill=(*th["bar"], int(255 * pa)))
            bw = (x1 - x0 - 92) * 0.45 * ease((t - self.at - 0.25) / 0.6)
            if bw > 12:
                d.rounded_rectangle([x0 + 46, by, x0 + 46 + bw, by + 12], 6, fill=(*th["acc"], int(255 * pa)))
        return None, im


class LogoDrop(Effect):
    """Each brand named lands as a big logo tile on the word, two by two either side of the head, in front of it:
    top pair level with the forehead, bottom pair on the chest. cfg: logos [{name, at, slug?, bg?, fg?, file?}], size,
    slots [[x, y], ...] to place them by hand"""
    SI = "https://cdn.jsdelivr.net/npm/simple-icons@latest/"

    def __init__(self, cfg, clip):
        super().__init__(cfg, clip)
        self.size = cfg.get("size", 300)
        self.tiles = [self.tile(l) for l in cfg["logos"][:4]]
        hd, s = self.head, self.size
        ty, hw = hd["top"], hd["width"]
        # columns hug the sides of the head, overlapping the hair edge by a quarter tile at most
        lx = clamp(min(W * 0.22, hd["left"] + s * 0.25 - s / 2), 30 + s / 2, W / 2 - s / 2)
        rx = clamp(max(W * 0.78, hd["right"] - s * 0.25 + s / 2), W / 2 + s / 2, W - 30 - s / 2)
        r1 = ty + s * 0.45
        r2 = max(r1 + s * 1.15, chest_y(hd, 2.0))  # always below the chin, even on a close-up
        slots = [(lx, r1, -1, False), (rx, r1, 1, False), (lx, r2, -1, False), (rx, r2, 1, False)]
        for k, v in enumerate(cfg.get("slots", [])):
            slots[k] = (v[0], v[1], slots[k][2], slots[k][3])
        self.slots = [(clamp(x, 60 + s / 2, 1020 - s / 2), clamp(y, 230 + s / 2, 1500 - s / 2), side, b)
                      for x, y, side, b in slots]

    def brand_hex(self, slug):
        p = os.path.join(CACHE, "simple-icons.json")
        if not os.path.exists(p):
            os.makedirs(CACHE, exist_ok=True)
            for path in ("data/simple-icons.json", "_data/simple-icons.json"):
                try:
                    urllib.request.urlretrieve(self.SI + path, p)
                    break
                except Exception:
                    continue
        try:
            data = json.load(open(p))
            data = data.get("icons", data) if isinstance(data, dict) else data
            for ic in data:
                sl = ic.get("slug") or re.sub(r"[^a-z0-9]", "", ic["title"].lower())
                if sl == slug:
                    return "#" + ic["hex"]
        except Exception:
            pass
        return "#111111"

    def tile(self, l):
        import cairosvg
        slug = l.get("slug") or re.sub(r"[^a-z0-9]", "", l["name"].lower())
        bg = l.get("bg") or self.brand_hex(slug)
        r, g, b = (int(bg[i:i + 2], 16) for i in (1, 3, 5))
        fg = l.get("fg") or ("#ffffff" if (0.299 * r + 0.587 * g + 0.114 * b) < 150 else "#111111")
        if l.get("file"):
            mark = Image.open(l["file"]).convert("RGBA")
            mark.thumbnail((int(self.size * 0.6), int(self.size * 0.6)))
        else:
            svg_p = os.path.join(CACHE, "icons", slug + ".svg")
            if not os.path.exists(svg_p):
                os.makedirs(os.path.dirname(svg_p), exist_ok=True)
                urllib.request.urlretrieve(self.SI + f"icons/{slug}.svg", svg_p)
            svg = open(svg_p).read().replace("<svg ", f'<svg fill="{fg}" ', 1)
            png = cairosvg.svg2png(bytestring=svg.encode(), output_width=int(self.size * 0.56))
            mark = Image.open(io.BytesIO(png)).convert("RGBA")
        s, depth, pad = self.size, 16, 40
        im = Image.new("RGBA", (s + pad * 2, s + pad * 2 + depth), (0, 0, 0, 0))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([pad + 6, pad + depth + 14, pad + s + 6, pad + s + depth + 14], s * 0.23,
                                             fill=(0, 0, 0, 150))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(16)))
        d = ImageDraw.Draw(im)
        dark = tuple(int(c * 0.55) for c in (r, g, b))
        d.rounded_rectangle([pad, pad + depth, pad + s, pad + s + depth], s * 0.23, fill=(*dark, 255))
        d.rounded_rectangle([pad, pad, pad + s, pad + s], s * 0.23, fill=(r, g, b, 255))
        d.rounded_rectangle([pad, pad, pad + s, pad + s], s * 0.23, outline=(255, 255, 255, 40), width=3)
        if l.get("grad"):  # two or more hex colours, bottom left to top right (Instagram)
            cols = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in l["grad"]], np.float32)
            yy, xx = np.mgrid[0:s, 0:s] / max(1, s - 1)
            u = np.clip((xx + 1 - yy) / 2, 0, 1) * (len(cols) - 1)
            k = np.minimum(u.astype(int), len(cols) - 2)
            g = cols[k] + (cols[k + 1] - cols[k]) * (u - k)[..., None]
            im.paste(Image.fromarray(g.astype(np.uint8)), (pad, pad), rounded((s, s), s * 0.23))
        im.alpha_composite(mark, (pad + (s - mark.width) // 2, pad + (s - mark.height) // 2))
        return im

    def draw(self, t):
        beh, fr = layer(), layer()
        used = [False, False]
        for i, (tl, l) in enumerate(zip(self.tiles, self.cfg["logos"])):
            at = l["at"]
            if t < at - 0.06:
                continue
            x, y, side, behind = self.slots[i]
            p = ease((t - at + 0.06) / 0.34)
            sc = 1 + 0.1 * (1 - ease((t - at) / 0.55))
            im = tl.resize((round(tl.width * sc), round(tl.height * sc)), Image.BILINEAR)
            a = clamp((t - at + 0.06) / 0.1)
            if a < 1:
                im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
            px = int(x + side * (1 - p) * 460 - im.width / 2)
            py = int(y - im.height / 2 + 8)
            target = beh if behind else fr
            target.alpha_composite(im, (max(px, -im.width + 1), py)) if px > -im.width and px < W else None
            used[0 if behind else 1] = True
        return (beh if used[0] else None), (fr if used[1] else None)


def icon(d, name, cx, cy, s, col, wd):
    """simple line icons on an s x s box"""
    h = s / 2
    if name == "send":
        tip, tail = (cx + h, cy - h * 0.75), (cx - h, cy - h * 0.05)
        low, mid = (cx + h * 0.2, cy + h * 0.85), (cx - h * 0.1, cy + h * 0.15)
        d.line([tail, tip, low, mid, tail], fill=col, width=wd, joint="curve")
        d.line([mid, tip], fill=col, width=wd)
    elif name == "hook":
        d.ellipse([cx - h * 0.02, cy - h, cx + h * 0.42, cy - h * 0.56], outline=col, width=wd)
        d.line([(cx + h * 0.2, cy - h * 0.56), (cx + h * 0.2, cy + h * 0.35)], fill=col, width=wd)
        d.arc([cx - h * 0.8, cy - h * 0.15, cx + h * 0.2 + wd / 2, cy + h * 0.9], 0, 180, fill=col, width=wd)
        d.line([(cx - h * 0.76, cy + h * 0.38), (cx - h * 0.76, cy - h * 0.1), (cx - h * 0.4, cy + h * 0.2)],
               fill=col, width=wd, joint="curve")
    elif name == "play":
        d.rounded_rectangle([cx - h * 0.62, cy - h * 0.95, cx + h * 0.62, cy + h * 0.95], int(h * 0.24), outline=col, width=wd)
        d.polygon([(cx - h * 0.2, cy - h * 0.32), (cx - h * 0.2, cy + h * 0.32), (cx + h * 0.34, cy)], fill=col)
    elif name == "heart":
        pts = [(cx + h * 0.06 * 16 * math.sin(a) ** 3, cy - h * 0.06 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a)
               - math.cos(4 * a))) for a in (k * math.pi / 24 for k in range(49))]
        d.line(pts, fill=col, width=wd, joint="curve")
    elif name == "bookmark":
        d.line([(cx - h * 0.62, cy + h * 0.9), (cx - h * 0.62, cy - h * 0.9), (cx + h * 0.62, cy - h * 0.9), (cx + h * 0.62, cy + h * 0.9),
                (cx, cy + h * 0.35), (cx - h * 0.62, cy + h * 0.9)], fill=col, width=wd, joint="curve")
    elif name == "hash":
        for k in (-0.35, 0.35):
            d.line([(cx + h * (k + 0.15), cy - h * 0.85), (cx + h * (k - 0.15), cy + h * 0.85)], fill=col, width=wd)
            d.line([(cx - h * 0.85, cy + h * k), (cx + h * 0.85, cy + h * k)], fill=col, width=wd)
    elif name == "trash":
        d.line([cx - h * 0.8, cy - h * 0.55, cx + h * 0.8, cy - h * 0.55], fill=col, width=wd)
        d.line([cx - h * 0.25, cy - h * 0.55, cx - h * 0.2, cy - h * 0.85, cx + h * 0.2, cy - h * 0.85,
                cx + h * 0.25, cy - h * 0.55], fill=col, width=wd, joint="curve")
        d.line([cx - h * 0.62, cy - h * 0.55, cx - h * 0.5, cy + h * 0.9, cx + h * 0.5, cy + h * 0.9,
                cx + h * 0.62, cy - h * 0.55], fill=col, width=wd, joint="curve")
        for k in (-0.2, 0.2):
            d.line([cx + h * k, cy - h * 0.25, cx + h * k, cy + h * 0.6], fill=col, width=wd)
    elif name == "card":
        d.rounded_rectangle([cx - h, cy - h * 0.62, cx + h, cy + h * 0.62], h * 0.16, outline=col, width=wd)
        d.line([cx - h, cy - h * 0.22, cx + h, cy - h * 0.22], fill=col, width=wd)
        d.line([cx - h * 0.7, cy + h * 0.3, cx - h * 0.2, cy + h * 0.3], fill=col, width=wd)
    elif name == "lock":
        d.rounded_rectangle([cx - h * 0.72, cy - h * 0.1, cx + h * 0.72, cy + h * 0.9], h * 0.14, outline=col, width=wd)
        d.arc([cx - h * 0.45, cy - h * 0.9, cx + h * 0.45, cy + h * 0.1], 180, 360, fill=col, width=wd)
        d.line([cx - h * 0.45, cy - h * 0.42, cx - h * 0.45, cy - h * 0.1], fill=col, width=wd)
        d.line([cx + h * 0.45, cy - h * 0.42, cx + h * 0.45, cy - h * 0.1], fill=col, width=wd)
        d.ellipse([cx - h * 0.1, cy + h * 0.25, cx + h * 0.1, cy + h * 0.45], fill=col)
    elif name == "code":
        d.line([cx - h * 0.35, cy - h * 0.6, cx - h * 0.9, cy, cx - h * 0.35, cy + h * 0.6], fill=col, width=wd)
        d.line([cx + h * 0.35, cy - h * 0.6, cx + h * 0.9, cy, cx + h * 0.35, cy + h * 0.6], fill=col, width=wd)
    elif name == "chat":
        d.rounded_rectangle([cx - h, cy - h * 0.75, cx + h, cy + h * 0.45], h * 0.3, outline=col, width=wd)
        d.line([cx - h * 0.4, cy + h * 0.45, cx - h * 0.55, cy + h * 0.9, cx, cy + h * 0.45], fill=col, width=wd)
    else:
        d.ellipse([cx - h * 0.8, cy - h * 0.8, cx + h * 0.8, cy + h * 0.8], outline=col, width=wd)


class MindMap(Effect):
    """A two-word title above the head, then a line draws out to each thing as it is said, with its icon and label.
    cfg: title (with *stars*), nodes [{label, icon, at}]"""

    def __init__(self, cfg, clip):
        super().__init__(cfg, clip)
        self.nodes = cfg["nodes"][:4]
        hd = self.head
        self.ts = cfg.get("title_size", 140)
        self.ty = int(clamp(cfg.get("title_y", hd["top"] - self.ts * 1.9), 230, 800))
        self.hub = (W / 2, self.ty + self.ts * 1.35)
        # either side of the head, then on the chest: never across the face
        side = hd["top"] + hd["width"] * 0.45
        lx = clamp(hd["left"] - 120, 150, W / 2 - 200)
        rx = clamp(hd["right"] + 120, W / 2 + 200, W - 150)
        chest = clamp(chest_y(hd, 1.95), side + 330, 1560)
        pos = [(lx, side), (rx, side), (W / 2 + 250, chest), (W / 2 - 250, chest)]
        self.pos = [tuple(p) for p in cfg.get("pos", pos)][:len(self.nodes)]

    def path(self, i):
        (x0, y0), (x1, y1) = self.hub, self.pos[i]
        y1 -= 120
        if i >= 2 and len(self.pos) > 1:
            # a chest node hangs off the side node above it, swinging out round the shoulder, never across the face
            px, py = self.pos[1 if i == 2 else 0]
            x0, y0 = px, py + 160
            out = math.copysign(170, x0 - W / 2)
            c0, c1 = (x0 + out, y0 + (y1 - y0) * 0.4), (x1 + out * 0.6, y1 - 40)
        else:
            if abs(x1 - x0) > 250:  # to a side node: out along the title, then down
                x0 += math.copysign(min(260, abs(x1 - x0) * 0.6), x1 - x0)
            c0, c1 = (x0 + (x1 - x0) * 0.6, y0), (x1, y0 + (y1 - y0) * 0.35)
        pts = [self.hub] if i < 2 or len(self.pos) < 2 else []  # side nodes stay joined to the dot under the title
        for k in range(41):
            u = k / 40
            x = (1 - u) ** 3 * x0 + 3 * (1 - u) ** 2 * u * c0[0] + 3 * (1 - u) * u * u * c1[0] + u ** 3 * x1
            y = (1 - u) ** 3 * y0 + 3 * (1 - u) ** 2 * u * c0[1] + 3 * (1 - u) * u * u * c1[1] + u ** 3 * y1
            pts.append((x, y))
        return pts

    def draw(self, t):
        if t < 0.08:
            return None, None
        im = layer()
        d = Pen(im)
        pt = ease((t - 0.08) / 0.35)
        draw_rich_line(d, W / 2, self.ty + (1 - pt) * 30, rich(self.cfg["title"]), self.ts, 255 * pt,
                       accent=(255, 255, 255) if self.cfg.get("plain_title") else YELLOW)
        hx, hy = self.hub
        d.ellipse([hx - 9, hy - 9, hx + 9, hy + 9], fill=(*YELLOW, int(255 * pt)))
        for i, nd in enumerate(self.nodes):
            at = nd["at"]
            f = ease((t - (at - 0.32)) / 0.32)
            if f <= 0:
                continue
            pts = self.path(i)
            k = max(2, int(len(pts) * f))
            d.line(pts[:k], fill=(255, 255, 255, 210), width=5, joint="curve")
            if f >= 1:
                u = ((t - at) / 1.3 + i * 0.3) % 1.0
                px, py = pts[int(u * (len(pts) - 1))]
                d.ellipse([px - 7, py - 7, px + 7, py + 7], fill=(*YELLOW, 255))
            p = ease((t - at) / 0.25)
            if p > 0:
                x, y = self.pos[i]
                s = 160 * (0.7 + 0.3 * p)
                icon(d, nd.get("icon", "dot"), x, y - 30, s, (255, 255, 255, int(255 * p)), 9)
                lf = inter(62, "ExtraBold")
                d.text((x + 3, y + 79), nd["label"], font=lf, fill=(0, 0, 0, int(110 * p)), anchor="mt")
                d.text((x, y + 76), nd["label"], font=lf, fill=(255, 255, 255, int(255 * p)), anchor="mt")
        return None, im


class ShowProof(Effect):
    """The real page (a screenshot) slides in above the head with its address on top and the key line marked.
    cfg: image, crop [x0,y0,x1,y1], at, url, mark [x0,y0,x1,y1] (image px, optional)"""

    def __init__(self, cfg, clip):
        super().__init__(cfg, clip)
        img = Image.open(cfg["image"])
        x0, y0, x1, y1 = cfg["crop"]
        page = img.crop((x0, y0, x1, y1)).convert("RGB")
        # bleed (default): the page fills the width from the top edge down to just above the head, like a screenshot
        # pasted over the frame; otherwise a rounded card with its address
        self.bleed = cfg.get("bleed", True)
        self.cw = W if self.bleed else cfg.get("width", 960)
        self.k = self.cw / page.width
        self.off = (x0, y0)
        self.page = page.resize((self.cw, round(page.height * self.k)), Image.LANCZOS)
        if self.bleed:
            room = int(clamp(self.head["top"] + self.head["width"] * 0.3, 420, 1100))
            self.page = self.page.crop((0, 0, W, min(self.page.height, room)))
        self.ch = self.page.height
        top = cfg.get("top", 0 if self.bleed else self.head["top"] - 80 - self.ch)
        self.top = int(clamp(top, 0 if self.bleed else 300, 1500 - self.ch))
        self.mask = Image.new("L", self.page.size, 255) if self.bleed else rounded(self.page.size, 28)
        self.mark = cfg.get("mark")

    def draw(self, t):
        at = self.cfg.get("at", 0.1)
        if t < at:
            return None, None
        p = ease((t - at) / 0.32)
        pg = self.page
        if self.mark:
            m = ease((t - at - 0.45) / 0.5)
            if m > 0:
                mx0, my0, mx1, my1 = ((self.mark[0] - self.off[0]) * self.k, (self.mark[1] - self.off[1]) * self.k,
                                      (self.mark[2] - self.off[0]) * self.k, (self.mark[3] - self.off[1]) * self.k)
                mx1 = mx0 + (mx1 - mx0) * m
                hl = Image.new("RGB", pg.size, (255, 255, 255))
                ImageDraw.Draw(hl).rectangle([mx0, my0, mx1, my1], fill=YELLOW)
                pg = Image.fromarray((np.asarray(pg, np.float32) * np.asarray(hl, np.float32) / 255).astype(np.uint8))
        im = layer()
        d = Pen(im)
        a = int(255 * p)
        if self.bleed:  # drops down from the top edge, with a soft shadow under it
            y = int(self.top - (1 - p) * self.ch * 0.35)
            sh = Image.new("L", (W, 90), 0)
            ImageDraw.Draw(sh).rectangle([0, 0, W, 30], fill=int(140 * p))
            im.paste((0, 0, 0, 255), (0, y + self.ch - 10), sh.filter(ImageFilter.GaussianBlur(18)))
            card = pg.convert("RGBA")
            card.putalpha(int(255 * clamp(p * 1.6)))
            if y >= 0:
                im.alpha_composite(card, (0, y))
            else:
                im.alpha_composite(card, (0, 0), (0, -y))
            return (im, None) if self.cfg.get("behind", True) else (None, im)
        sc = 1 + 0.03 * clamp((t - at) / max(0.5, self.seconds() - at))
        pg = pg.resize((round(pg.width * sc), round(pg.height * sc)), Image.BILINEAR)
        mask = self.mask.resize(pg.size)
        x = (W - pg.width) / 2
        y = self.top - (1 - p) * 50 - (pg.height - self.ch) / 2
        d.rounded_rectangle([x + 8, y + 18, x + pg.width + 8, y + pg.height + 18], 30, fill=(0, 0, 0, int(120 * p)))
        card = pg.convert("RGBA")
        card.putalpha(mask.point(lambda v: int(v * p)))
        im.alpha_composite(card, (int(x), int(y)))
        url = self.cfg.get("url")
        if url:
            f = inter(34, "Medium")
            uw = text_w(f, url) + 70
            ux, uy = W / 2 - uw / 2, y - 76
            d.rounded_rectangle([ux, uy, ux + uw, uy + 56], 28, fill=(32, 32, 38, a), outline=(70, 70, 80, a), width=2)
            d.ellipse([ux + 22, uy + 22, ux + 34, uy + 34], fill=(120, 200, 120, a))
            d.text((ux + 46, uy + 28), url, font=f, fill=(220, 220, 228, a), anchor="lm")
        return None, im


class LyricCaptions(Effect):
    """Big captions above the head, a line at a time; each word lights up as it is said, like song lyrics.
    cfg: accent [words to light in yellow], size, max_words, y"""

    def __init__(self, cfg, clip):
        super().__init__(cfg, clip)
        acc = {re.sub(r"[^a-z0-9]", "", w.lower()) for w in cfg.get("accent", [])}
        fix = cfg.get("fix", {})
        ws = [[s, e, fix.get(w, w)] for s, e, w in clip.words]
        lines, cur = [], []
        for i, (s, e, w) in enumerate(ws):
            cur.append([s, e, w, re.sub(r"[^a-z0-9]", "", w.lower()) in acc])
            gap = ws[i + 1][0] - e if i + 1 < len(ws) else 9
            if w[-1:] in ".?!," or gap > 0.35 or len(cur) >= cfg.get("max_words", 4):
                lines.append(cur)
                cur = []
        if cur:
            lines.append(cur)
        if cfg.get("lines"):  # the line breaks given by hand, as word counts taken from the text
            flat, lines, k = [w for ln in lines for w in ln], [], 0
            for txt in cfg["lines"]:
                n = len(txt.split())
                lines.append(flat[k:k + n])
                k += n
            if k < len(flat):
                lines.append(flat[k:])
            lines = [ln for ln in lines if ln]
        self.lines = lines
        self.size = cfg.get("size", 116)
        self.align = cfg.get("align", "left")
        self.y = int(clamp(cfg.get("y", chest_y(self.head, 2.3)), 300, 1560))

    def draw_line(self, d, words, y, alpha, t):
        s = self.size
        while text_w(inter(s, "ExtraBold"), " ".join(w[2] for w in words)) > 940 and s > 56:
            s -= 4
        f = inter(s, "ExtraBold")
        sp = text_w(f, " ")
        total = sum(text_w(f, w[2]) for w in words) + sp * (len(words) - 1)
        x = 80 if self.align == "left" else W / 2 - total / 2
        for s0, e0, w, acc in words:
            lit = clamp((t - s0) / max(0.1, min(0.35, e0 - s0)))
            base = YELLOW if acc else (255, 255, 255)
            a = (0.3 + 0.7 * lit) * alpha
            d.text((x + 3, y + 4), w, font=f, fill=(0, 0, 0, int(90 * a)), anchor="ls")
            d.text((x, y), w, font=f, fill=(*base, int(255 * a)), anchor="ls")
            x += text_w(f, w) + sp

    def draw(self, t):
        """the line being said sits on the chest; the one before moves up a line and fades as the next comes in"""
        im = layer()
        d = Pen(im)
        shown = False
        step = self.size * 1.08
        for i, ln in enumerate(self.lines):
            start = ln[0][0] - 0.12
            nxt = self.lines[i + 1][0][0] - 0.12 if i + 1 < len(self.lines) else 1e9
            after = self.lines[i + 2][0][0] - 0.12 if i + 2 < len(self.lines) else 1e9
            if not (start <= t < after + 0.28):
                continue
            pin = ease((t - start) / 0.28)
            up = ease((t - nxt) / 0.28) if t >= nxt else 0
            gone = ease((t - after) / 0.28) if t >= after else 0
            y = self.y + (1 - pin) * step - up * step - gone * step
            self.draw_line(d, ln, y, pin * (1 - 0.55 * up) * (1 - gone), t)
            shown = True
        return None, (im if shown else None)


class VideoWall(Effect):
    """Starts as the edit, then pulls back on the word to a wall of the creator's own videos, all playing, the columns
    drifting. cfg: videos [paths] or folder, pull_at, pull (seconds), offset (seconds into each video),
    views [one per video, e.g. "18.3K"]: real view counts only, drawn on each tile; leave out when you have none"""

    MW, MH, TW, TH, GAP = 496, 882, 240, 427, 16  # two tiles fit exactly above and below the main video

    def __init__(self, cfg, clip):
        super().__init__(cfg, clip)
        vids = cfg.get("videos") or sorted(os.path.join(cfg["folder"], f) for f in os.listdir(cfg["folder"])
                                           if f.lower().endswith((".mp4", ".mov")))
        if len(vids) < 8:
            raise SystemExit("video-wall needs at least 8 of your own videos")
        self.vids = vids[:24]
        self.views = (cfg.get("views") or [])[:len(self.vids)]
        self.slots = []
        k = 0
        half, side = (self.TW + self.GAP) / 2, self.MW / 2 + self.GAP + self.TW / 2
        step = self.MH / 2 + self.GAP + self.TH / 2
        pitch = self.TH + self.GAP
        # nearest tiles first, so the ones on screen are all different videos
        for row in (0, 1):
            for sgn in (-1, 1):
                for cx in (-half, half):
                    self.slots.append((0, W / 2 + cx, 960 + sgn * (step + row * pitch)))
        for j in (0, -1, 1, -2, 2, -3):
            for c in (-1, 1):
                self.slots.append((c, W / 2 + c * side, 960 + self.TH / 2 * (0.4 if c < 0 else 1) + j * pitch))
        for j in (0, -1, 1, -2, 2, -3):
            for c in (-2, 2):
                self.slots.append((c, W / 2 + c / 2 * (side + self.TW + self.GAP), 960 + j * pitch))
        self.slots = [(c, x, y, k % len(self.vids)) for k, (c, x, y) in enumerate(self.slots)]
        off = cfg.get("offset", 2.0)
        vf = f"fps={FPS},scale={self.TW}:{self.TH}:force_original_aspect_ratio=increase,crop={self.TW}:{self.TH}"
        self.pipes = [subprocess.Popen(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-ss", f"{off}", "-i", v,
                                        "-an", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                       stdout=subprocess.PIPE) for v in self.vids]
        self.cur = [None] * len(self.vids)
        self.masks = {}

    def mask(self, w, h, r):
        k = (w, h, r)
        if k not in self.masks:
            self.masks[k] = rounded((w, h), r)
        return self.masks[k]

    def wall(self, t, frame):
        n = self.TW * self.TH * 3
        for i, p in enumerate(self.pipes):
            b = p.stdout.read(n)
            if len(b) == n:
                self.cur[i] = Image.frombuffer("RGB", (self.TW, self.TH), b)
        at = self.cfg.get("pull_at", 0.5)
        u = ease_io((t - at) / self.cfg.get("pull", 1.0))
        if u <= 0:
            return frame
        z0 = W / self.MW
        z = z0 + (1 - z0) * u
        out = Image.new("RGB", (W, H), (6, 6, 8))
        for c, cx, wy, vi in self.slots:
            drift = (1 if c % 2 else -1) * 34 * max(0, t - at) if c != 0 else 0
            sx, sy = W / 2 + (cx - W / 2) * z, H / 2 + (wy + drift - H / 2) * z
            w, h = round(self.TW * z), round(self.TH * z)
            if sx + w / 2 < 0 or sx - w / 2 > W or sy + h / 2 < 0 or sy - h / 2 > H or self.cur[vi] is None:
                continue
            tile = self.cur[vi].resize((w, h), Image.BILINEAR)
            if self.cfg.get("dim"):  # darken the other videos a little so the main one stands out
                tile = tile.point(lambda v: int(v * self.cfg["dim"]))
            out.paste(tile, (int(sx - w / 2), int(sy - h / 2)),
                      self.mask(w, h, max(6, round(18 * z))))
            if vi < len(self.views) and self.views[vi]:
                d = ImageDraw.Draw(out)
                fs = max(14, round(30 * z))
                bx, by = sx - w / 2 + 16 * z, sy + h / 2 - 22 * z
                d.polygon([(bx, by - fs * 0.75), (bx, by - fs * 0.05), (bx + fs * 0.6, by - fs * 0.4)], fill=(255, 255, 255))
                d.text((bx + fs * 0.85, by), str(self.views[vi]), font=inter(fs, "SemiBold"), fill=(255, 255, 255),
                       anchor="ls", stroke_width=max(1, round(2 * z)), stroke_fill=(0, 0, 0))
        w, h = round(self.MW * z), round(self.MH * z)
        main = Image.fromarray(frame).resize((w, h), Image.BILINEAR)
        out.paste(main, (int(W / 2 - w / 2), int(H / 2 - h / 2)), self.mask(w, h, max(1, round(22 * z * u))))
        return np.asarray(out).copy()

    def close(self):
        for p in self.pipes:
            p.stdout.close()
            p.kill()
            p.wait()


def num(v, p, style="full"):
    """a count on its way up: 21090 -> '21,090' or '21K'"""
    n = v * ease(p)
    return f"{n / 1000:.0f}K" if style == "short" and v >= 1000 else f"{round(n):,}"


class SideCards(Effect):
    """One or two cards lean out from behind the shoulders, each with a real number that counts up.
    cfg: cards [{label, value, unit, at}], y, card_w"""

    def __init__(self, cfg, clip):
        super().__init__(cfg, clip)
        self.cards = cfg["cards"][:2]
        self.cw = cfg.get("card_w", 336)
        self.y = int(clamp(cfg.get("y", self.head["top"] + self.head["width"] * 0.55), 330, 1200))

    def card(self, c, p):
        w, h = self.cw, round(self.cw * 0.82)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = Pen(im)
        d.rounded_rectangle([0, 0, w - 1, h - 1], 34, fill=(250, 249, 246, 255))
        d.ellipse([30, 38, 46, 54], fill=(232, 84, 52, 255))
        d.text((58, 47), c["label"], font=inter(27, "SemiBold"), fill=(110, 106, 104, 255), anchor="lm")
        s = num(c["value"], p)
        fs = 104
        while text_w(inter(fs, "ExtraBold"), f"{c['value']:,}") > w - 56 and fs > 50:
            fs -= 2
        d.text((28, h * 0.53), s, font=inter(fs, "ExtraBold"), fill=(20, 19, 19, 255), anchor="lm")
        d.text((30, h - 46), c.get("unit", "views"), font=inter(34, "Medium"), fill=(110, 106, 104, 255), anchor="lm")
        return im

    def draw(self, t):
        im = layer()
        for i, c in enumerate(self.cards):
            u = (t - c.get("at", 0.5 + 0.35 * i)) / 0.5
            if u <= 0:
                continue
            p, sgn = ease(u), -1 if i == 0 else 1
            r = self.card(c, u * 0.55).rotate(-sgn * (4 + 10 * (1 - p)), expand=True, resample=Image.BICUBIC)
            x = W / 2 + sgn * (W / 2 - self.cw / 2 - 26) * (0.45 + 0.55 * p) - r.width / 2
            y = self.y + (1 - p) * 190 - r.height / 2 + self.cw * 0.4 + math.sin(t * 1.6 + i) * 5
            sh = Image.new("RGBA", (r.width + 80, r.height + 80), (0, 0, 0, 0))
            sh.paste((0, 0, 0, 150), (40, 56), r.getchannel("A"))
            for g, gx, gy in ((sh.filter(ImageFilter.GaussianBlur(20)), x - 40, y - 40), (r, x, y)):
                im.alpha_composite(g, (max(0, int(gx)), int(gy)), (max(0, -int(gx)), 0))
        return im, None


class GlassChart(Effect):
    """A frosted glass panel on the chest: one number counts up and its bars grow.
    cfg: title, value, bars [{label, value}] (2-5), at, top"""

    def __init__(self, cfg, clip):
        super().__init__(cfg, clip)
        self.bars = cfg["bars"][:5]
        self.ph = 500
        self.top = int(clamp(cfg.get("top", chest_y(self.head, 1.95)), 300, 1580 - self.ph))

    def post(self, t, fr, px):
        u = (t - self.cfg.get("at", 0.4)) / 0.5
        if u <= 0:
            return fr
        p, x0, pw, y0 = ease(u), 80, W - 160, self.top + int((1 - ease(u)) * 90)
        reg = Image.fromarray(fr[y0:y0 + self.ph, x0:x0 + pw])
        gl = reg.resize((pw // 8, self.ph // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4)).resize(reg.size, Image.BICUBIC)
        g = np.asarray(gl, np.float32) * 0.8 + 44
        g += np.linspace(26, 0, self.ph, dtype=np.float32)[:, None, None]
        im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert("RGBA")
        d = Pen(im)
        d.rounded_rectangle([1, 1, pw - 2, self.ph - 2], 46, outline=(255, 255, 255, 120), width=3)
        d.text((46, 74), self.cfg["title"], font=inter(34, "Medium"), fill=(255, 255, 255, 220), anchor="lm")
        c = clamp((t - self.cfg.get("at", 0.4) - 0.15) / 1.5)
        d.text((pw - 44, 78), num(self.cfg["value"], c), font=inter(96, "ExtraBold"), fill=(255, 255, 255, 255), anchor="rm")
        n, mx, base = len(self.bars), max(b["value"] for b in self.bars), self.ph - 84
        bw, gap = (pw - 92 - 28 * (n - 1)) / n, 28
        for i, b in enumerate(self.bars):
            q = ease((t - self.cfg.get("at", 0.4) - 0.35 - 0.14 * i) / 0.8)
            h = max(8, 216 * b["value"] / mx * q)
            x = 46 + i * (bw + gap)
            d.rounded_rectangle([x, base - h, x + bw, base], min(18, h / 2), fill=(255, 255, 255, 226))
            if q > 0:
                d.text((x + bw / 2, base - h - 28), f"{round(b['value'] * q):,}", font=inter(34, "SemiBold"),
                       fill=(255, 255, 255, int(255 * q)), anchor="mm")
            d.text((x + bw / 2, self.ph - 44), b["label"], font=inter(31, "Medium"), fill=(255, 255, 255, 215), anchor="mm")
        out = reg.copy()
        out.paste(im.convert("RGB"), (0, 0), rounded((pw, self.ph), 46).point(lambda v: int(v * clamp(p * 1.4))))
        fr = fr.copy()
        fr[y0:y0 + self.ph, x0:x0 + pw] = np.asarray(out)
        return fr


class FreezeSticker(Effect):
    """The clip freezes, the person becomes a paper sticker with a white edge, and a name tag slaps on.
    cfg: at, name, role, color (backdrop), tag_y"""

    def __init__(self, cfg, clip):
        super().__init__(cfg, clip)
        self.at = cfg.get("at", 1.2)
        self.st = None

    def build(self, fr, al):
        a = np.zeros((H, W), np.float32)
        a[self.clip.y0:] = al[..., 0]
        m = Image.fromarray((a * 255).astype(np.uint8))
        small = m.resize((W // 4, H // 4), Image.BILINEAR).point(lambda v: 255 if v > 110 else 0)
        # paper has no pinholes: whatever the outside cannot reach belongs to the sticker
        pad = Image.new("L", (small.width + 2, small.height + 1), 0)
        pad.paste(small.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5)), (1, 1))
        ImageDraw.floodfill(pad, (0, 0), 128)
        small = pad.crop((1, 1, small.width + 1, small.height + 1)).point(lambda v: 0 if v == 128 else 255)
        m = small.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(2)).point(lambda v: int(clamp((v - 128) / 80) * 255))
        edge = small.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.ModeFilter(9)).resize((W, H), Image.BICUBIC)
        edge = edge.filter(ImageFilter.GaussianBlur(3)).point(lambda v: int(clamp((v - 110) / 36) * 255))
        col = self.cfg.get("color", "#e8542f")
        rgb = [int(col[i:i + 2], 16) for i in (1, 3, 5)]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        bg = np.ones((H, W, 3), np.float32) * rgb
        rr = np.hypot((xx % 44) - 22, (yy % 44) - 22)  # printed dots, bigger towards the bottom
        bg *= (1 - 0.16 * np.clip(3 + 13 * yy / H - rr, 0, 1))[..., None]
        bg = Image.fromarray(np.clip(bg + np.random.default_rng(3).normal(0, 3, (H, W, 1)), 0, 255).astype(np.uint8))
        st = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        st.paste((252, 251, 248, 255), (0, 0), edge)
        lit = Image.fromarray(np.clip(fr.astype(np.float32) * 1.12 + 5, 0, 255).astype(np.uint8))
        st.paste(lit, (0, 0), m)
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh.paste((0, 0, 0, 120), (14, 22), edge)
        self.st, self.bgim, self.sh = st, bg, sh.filter(ImageFilter.GaussianBlur(14))

    def post(self, t, fr, px):
        if t < self.at:
            return fr
        if self.st is None:
            self.build(fr, px[1])
        u = t - self.at
        z = 1.17 - 0.07 * ease(u / 0.28) + 0.012 * u
        out = self.bgim.copy()
        w, h = round(W * z), round(H * z)
        for s in (self.sh, self.st):
            s = s.resize((w, h), Image.BILINEAR)
            out.paste(s, ((W - w) // 2, H - h), s)
        k = ease((u - 0.35) / 0.22)
        if k > 0:
            f1, f2 = inter(92, "ExtraBold"), inter(36, "SemiBold")
            n, r = self.cfg["name"], self.cfg.get("role", "")
            tw = int(text_w(f1, n) + 90)
            tag = Image.new("RGBA", (tw + 60, 270), (0, 0, 0, 0))
            d = Pen(tag)
            d.rounded_rectangle([36, 42, 36 + tw, 182], 26, fill=(0, 0, 0, 70))
            d.rounded_rectangle([30, 30, 30 + tw, 172], 26, fill=(255, 212, 59, 255))
            d.text((30 + tw / 2, 100), n, font=f1, fill=(22, 20, 20, 255), anchor="mm")
            if r:
                rw = text_w(f2, r) + 48
                d.rounded_rectangle([30 + tw / 2 - rw / 2, 160, 30 + tw / 2 + rw / 2, 224], 16, fill=(22, 20, 20, 255))
                d.text((30 + tw / 2, 192), r, font=f2, fill=(255, 255, 255, 255), anchor="mm")
            s = 1 + 0.5 * (1 - k)
            tag = tag.resize((round(tag.width * s), round(tag.height * s)), Image.BICUBIC).rotate(5, expand=True, resample=Image.BICUBIC)
            tag.putalpha(tag.getchannel("A").point(lambda v: int(v * clamp(k * 1.5))))
            ty = self.cfg.get("tag_y", chest_y(self.head, 2.3) + 90)
            out.paste(tag, (int(self.cfg.get("tag_x", W / 2) - tag.width / 2), int(ty - tag.height / 2)), tag)
        out = np.asarray(out).copy()
        fl = clamp(1 - u / 0.16)
        return (out + (255 - out) * (0.85 * fl)).astype(np.uint8) if fl > 0 else out


class TierList(Effect):
    """An S-to-D board on the chest that fills itself in, one thing at a time.
    cfg: title, items [{label, icon, tier, at}], top"""
    ROWS = (("S", (255, 107, 94)), ("A", (255, 170, 84)), ("B", (250, 218, 94)), ("C", (126, 214, 138)), ("D", (116, 168, 250)))

    def __init__(self, cfg, clip):
        super().__init__(cfg, clip)
        self.rh = 88
        self.ph = 84 + self.rh * 5 + 22
        self.top = int(clamp(cfg.get("top", chest_y(self.head, 2.05)), 300, 1610 - self.ph))

    def draw(self, t):
        u = (t - self.cfg.get("at", 0.3)) / 0.4
        if u <= 0:
            return None, None
        p = ease(u)
        im = layer()
        d = Pen(im)
        x0, x1, y0 = 90, W - 90, self.top + (1 - p) * 80
        d.rounded_rectangle([x0, y0, x1, y0 + self.ph], 40, fill=(17, 16, 18, int(236 * p)), outline=(255, 255, 255, int(40 * p)), width=2)
        d.text((x0 + 34, y0 + 46), self.cfg["title"], font=inter(36, "SemiBold"), fill=(255, 255, 255, int(235 * p)), anchor="lm")
        for r, (name, col) in enumerate(self.ROWS):
            y = y0 + 84 + r * self.rh
            d.rounded_rectangle([x0 + 22, y, x0 + 108, y + self.rh - 12], 20, fill=(*col, int(255 * p)))
            d.text((x0 + 65, y + (self.rh - 12) / 2), name, font=inter(50, "ExtraBold"), fill=(24, 22, 22, int(255 * p)), anchor="mm")
            d.rounded_rectangle([x0 + 120, y, x1 - 22, y + self.rh - 12], 20, fill=(255, 255, 255, int(16 * p)))
            x = x0 + 134
            for it in [i for i in self.cfg["items"] if i["tier"] == name]:
                q = clamp((t - it["at"]) / 0.3)
                f = inter(40, "SemiBold")
                w = text_w(f, it["label"]) + 116
                if q > 0:  # drops in a little large and settles
                    e = ease(q)
                    dy, a = (1 - e) * -46, int(255 * clamp(q * 2))
                    d.rounded_rectangle([x, y + 8 + dy, x + w, y + self.rh - 20 + dy], 18, fill=(252, 251, 248, a))
                    icon(d, it.get("icon", ""), x + 48, y + (self.rh - 12) / 2 + dy, 40, (*(24, 22, 22), a), 5)
                    d.text((x + 86, y + (self.rh - 12) / 2 + dy), it["label"], font=f, fill=(24, 22, 22, a), anchor="lm")
                x += w + 14
        return None, im


class BigWord(Effect):
    """One huge word, or a number counting up, standing behind the head.
    cfg: word | value (+ style short|full), label, at, y"""

    def __init__(self, cfg, clip):
        super().__init__(cfg, clip)
        self.end = cfg.get("word") or num(cfg["value"], 1, cfg.get("style", "short"))
        s = 620
        while text_w(inter(s, "Black"), re.sub(r"\d", "0", self.end)) > W - 90 and s > 120:  # 0 is the widest digit
            s -= 6
        self.size = s
        self.y = cfg.get("y", self.head["top"] + s * 0.12)  # the letters' feet, a little behind the hair

    def draw(self, t):
        u = (t - self.cfg.get("at", 0.4)) / 0.45
        if u <= 0:
            return None, None
        p = ease(u)
        s = self.end if self.cfg.get("word") else num(self.cfg["value"], clamp(u / 2.6), self.cfg.get("style", "short"))
        y = self.y + (1 - p) * 260
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).text((W / 2, y), s, font=inter(self.size, "Black"), fill=int(255 * clamp(p * 1.5)), anchor="ms")
        g = np.clip(np.linspace(1.0, 0.74, H), 0, 1)
        yy = np.clip((np.arange(H) - (y - self.size * 0.73)) / (self.size * 0.73), 0, 1)
        col = 255 * (1 - 0.24 * yy * g)
        im = Image.fromarray(np.repeat(np.repeat(col[:, None, None], W, 1), 3, 2).astype(np.uint8)).convert("RGBA")
        im.putalpha(m)
        if self.cfg.get("label"):
            d = Pen(im)
            d.text((W / 2, y - self.size * 0.73 - 52), self.cfg["label"], font=inter(46, "SemiBold"),
                   fill=(255, 255, 255, int(235 * clamp(u - 0.5))), anchor="mm")
        return im, None


class BeforeAfter(Effect):
    """A line sweeps across: the footage as shot on one side, the finished look on the other.
    cfg: before (the untouched clip, same framing; without it the skill grades your clip itself), at, sweep"""

    def __init__(self, cfg, clip):
        super().__init__(cfg, clip)
        self.p = None
        if cfg.get("before"):
            self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", cfg["before"], "-an", "-vf", f"fps={FPS},scale={W}:{H}",
                                       "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.last = None

    def step(self):  # called on every frame, drawn or not, so the two clips stay together
        if self.p:
            b = self.p.stdout.read(W * H * 3)
            if len(b) == W * H * 3:
                self.last = np.frombuffer(b, np.uint8).reshape(H, W, 3)

    def grade(self, fr):
        x = fr.astype(np.float32) / 255
        lum = x.mean(2, keepdims=True)
        x = lum + (x - lum) * 1.12
        x = x * x * (3 - 2 * x) * 0.75 + x * 0.25
        x = x + np.array([-0.03, 0.0, 0.035], np.float32) * (1 - lum) + np.array([0.035, 0.01, -0.03], np.float32) * lum
        return (np.clip(x, 0, 1) * 255).astype(np.uint8)

    def post(self, t, fr, px):
        before, after = (self.last, fr) if self.p and self.last is not None else (fr, self.grade(fr))
        u, s = t - self.cfg.get("at", 0.7), self.cfg.get("sweep", 2.2)
        # in to the middle, a small look back, then all the way
        k = 0.52 * ease_io(u / (s * 0.32)) - 0.14 * ease_io((u - s * 0.36) / (s * 0.24)) + 0.62 * ease_io((u - s * 0.66) / (s * 0.34))
        x = int(clamp(k) * W)
        out = before.copy()
        out[:, :x] = after[:, :x]
        im = layer()
        d = Pen(im)
        f = inter(36, "Bold")
        for lab, side, on in (("AFTER", 0, x > 330), ("BEFORE", 1, x < W - 340)):
            if on:
                w = text_w(f, lab) + 52
                bx = 60 if side == 0 else W - 60 - w
                d.rounded_rectangle([bx, 250, bx + w, 322], 20, fill=(0, 0, 0, 165))
                d.text((bx + w / 2, 287), lab, font=f, fill=(255, 255, 255, 255), anchor="mm")
        if 4 < x < W - 4:
            d.rectangle([x - 4, 0, x + 3, H], fill=(255, 255, 255, 255))
            cy = 1300
            d.ellipse([x - 50, cy - 50, x + 50, cy + 50], fill=(255, 255, 255, 255))
            for sg in (-1, 1):
                d.line([(x + sg * 14, cy - 17), (x + sg * 30, cy), (x + sg * 14, cy + 17)], fill=(24, 22, 22, 255), width=7, joint="curve")
        return blend(out, im)

    def close(self):
        if self.p:
            self.p.stdout.close()
            self.p.kill()
            self.p.wait()


EFFECTS = {"search-hook": SearchHook, "logo-drop": LogoDrop, "mind-map": MindMap, "show-proof": ShowProof,
           "lyric-captions": LyricCaptions, "video-wall": VideoWall, "side-cards": SideCards,
           "glass-chart": GlassChart, "freeze-sticker": FreezeSticker, "tier-list": TierList, "big-word": BigWord,
           "before-after": BeforeAfter}


# ---------------------------------------------------------------- render
def render(args):
    work = os.path.abspath(args.work)
    cfg = json.load(open(args.config))
    clip = Clip(work, cfg.get("zoom"), cfg.get("headroom", 0.2))
    fx = EFFECTS[cfg["effect"]](cfg, clip)
    wall = isinstance(fx, VideoWall)
    stills = [float(x) for x in args.stills.split(",")] if args.stills else None
    out = args.out or os.path.join(work, cfg["effect"] + ".mp4")
    n_out = min(clip.frames, int(round(fx.seconds() * FPS)))
    enc = None
    if not stills:
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                "-r", str(FPS), "-i", "-", "-i", os.path.join(work, "src.mp4"), "-map", "0:v",
                                "-map", "1:a?", "-t", f"{n_out / FPS:.3f}", "-c:v", "libx264", "-crf", "17",
                                "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                                "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    want = sorted({min(n_out - 1, round(s * FPS)) for s in stills}) if stills else None
    sheet = []
    for i in range(n_out):
        px = clip.read()
        if px is None:
            break
        t = i / FPS
        fx.step()
        if want is not None and i not in want and not wall:
            continue
        behind, front = fx.draw(t)
        fr = fx.post(t, clip.compose(px, behind, front), px)
        if wall:
            fr = fx.wall(t, fr)
        if enc:
            enc.stdin.write(fr.tobytes())
        elif i in want:
            sheet.append((t, Image.fromarray(fr)))
            if len(sheet) == len(want):
                break
    clip.close()
    fx.close()
    if enc:
        enc.stdin.close()
        enc.wait()
        print("wrote", out)
    else:
        th = [im.resize((360, 640)) for _, im in sheet]
        s = Image.new("RGB", (360 * len(th), 640))
        for k, im in enumerate(th):
            s.paste(im, (360 * k, 0))
        p = os.path.join(work, cfg["effect"] + "-stills.jpg")
        s.save(p, quality=88)
        print("stills:", p, [round(t, 2) for t, _ in sheet])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("prep")
    p.add_argument("clip")
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--seconds", type=float, required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--work", default="work")
    p = sp.add_parser("words")
    p.add_argument("work")
    p = sp.add_parser("render")
    p.add_argument("work")
    p.add_argument("config")
    p.add_argument("--stills")
    p.add_argument("--out")
    a = ap.parse_args()
    if a.cmd == "prep":
        prep(a)
    elif a.cmd == "words":
        show_words(a.work)
    else:
        render(a)


if __name__ == "__main__":
    main()
