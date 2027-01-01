#!/usr/bin/env python3
"""Run a real command in a real terminal and keep what it printed: a sharp picture, and a clip with the true timing.

    python3 scripts/terminal.py "ruff check" --cd ~/code/django --out screens/check     # check.png + check.json + check.mp4
    python3 scripts/terminal.py "make test" --shown "make test" --size 60x15 --dark --out screens/test

In film.json: {"shot": "screens/check", "look": [0, 0, 700, 420]} or {"clip": "screens/check.mp4", "sharp": true}.
The clip is as long as the run; a run of more than 8 seconds is played faster, so that all of it is in the clip. The picture holds the first
--lines lines. Your home folder is written as ~. It runs the command as it is, with your rights: only commands you would type yourself.
Not on Windows. Needs Playwright with Chrome and ffmpeg.
"""
import argparse
import asyncio
import fcntl
import getpass
import html
import json
import os
import pty
import re
import struct
import subprocess
import sys
import tempfile
import termios
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from shoot import BOXES                                          # noqa: E402

FONT = (Path(__file__).resolve().parent.parent / "fonts" / "JetBrainsMono.ttf").as_uri()
LIGHT = {"ground": "#ffffff", "text": "#111111", 1: "#c9262f", 2: "#2b7a2b", 3: "#96690a", 4: "#3455b4", 5: "#8b3fa8", 6: "#1c7480", 0: "#555555", 7: "#777777"}
DARK = {"ground": "#111111", "text": "#f4f4f4", 1: "#ff6b6b", 2: "#6bd968", 3: "#f2c14e", 4: "#7aa2ff", 5: "#d08cf0", 6: "#5fd0dc", 0: "#8a8a8a", 7: "#c8c8c8"}
CODE = re.compile(r"\x1b\[([\d;?]*)([A-Za-z])|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b.|([\r\n\b\t])|([^\x1b\r\n\b\t]+)", re.S)


class Screen:
    """The part of a terminal that ordinary programs use: colours, new lines, going back to redraw a line, clearing."""
    def __init__(self, cols):
        self.cols, self.rows, self.x, self.y, self.style = cols, [[]], 0, 0, (None, False, False)

    def feed(self, text):
        for m in CODE.finditer(text):
            args, what, move, plain = m.groups()
            n = int(args.split(";")[0]) if args and args.split(";")[0].isdigit() else None
            if plain:
                for ch in plain:
                    if self.x >= self.cols:
                        self.x, self.y = 0, self.y + 1
                    self.put(ch)
            elif move == "\n":
                self.y += 1
            elif move == "\r":
                self.x = 0
            elif move == "\b":
                self.x = max(0, self.x - 1)
            elif move == "\t":
                self.x = min(self.cols - 1, (self.x // 8 + 1) * 8)
            elif what == "m":
                self.colour(args)
            elif what == "K":
                row = self.row()
                del row[0 if n == 2 else self.x:]
            elif what in ("A", "F"):
                self.y = max(0, self.y - (n or 1))
            elif what in ("B", "E"):
                self.y += n or 1
            elif what == "C":
                self.x += n or 1
            elif what == "D":
                self.x = max(0, self.x - (n or 1))
            elif what == "G":
                self.x = (n or 1) - 1
            elif what == "J":
                del self.rows[self.y + 1:]
                if n in (2, 3):
                    self.rows, self.y = [[]], 0
                else:
                    del self.row()[self.x:]
            if what in ("E", "F"):
                self.x = 0
            self.row()

    def row(self):
        while len(self.rows) <= self.y:
            self.rows.append([])
        return self.rows[self.y]

    def put(self, ch):
        row = self.row()
        row += [(" ", (None, False, False))] * (self.x + 1 - len(row))
        row[self.x] = (ch, self.style)
        self.x += 1

    def colour(self, args):
        col, bold, line = self.style
        codes = [int(q or 0) for q in args.split(";")] if args else [0]
        while codes:
            q = codes.pop(0)
            if q == 0:
                col, bold, line = None, False, False
            elif q in (1, 22):
                bold = q == 1
            elif q in (4, 24):
                line = q == 4
            elif 30 <= q <= 37 or 90 <= q <= 97:
                col = q % 10
            elif q == 39:
                col = None
            elif q in (38, 48):                                  # 256 colours and true colours: kept only when they are one of the plain ones
                kind = codes.pop(0) if codes else 0
                more = [codes.pop(0) for _ in range(min(len(codes), 1 if kind == 5 else 3))]
                if q == 38:
                    col = more[0] % 8 if kind == 5 and more and more[0] < 16 else col
        self.style = (col, bold, line)

    def html(self, first=0, last=None):
        out = []
        for row in self.rows[first:last]:
            line, k = "", 0
            while k < len(row):
                j = k
                while j < len(row) and row[j][1] == row[k][1]:
                    j += 1
                (col, bold, under), text = row[k][1], html.escape("".join(c for c, _ in row[k:j]))
                line += f'<span class="{"" if col is None else f"c{col}"}{" b" if bold else ""}{" u" if under else ""}">{text}</span>' if col is not None or bold or under else text
                k = j
            out.append(f"<div>{line or '&nbsp;'}</div>")
        return "".join(out)


def run(cmd, folder, cols, rows, limit):
    """What the command printed, with the moment of every piece."""
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(folder)
        os.environ.update(TERM="xterm-256color", COLUMNS=str(cols), LINES=str(rows))
        os.execvp("/bin/sh", ["/bin/sh", "-c", cmd])
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    t0, parts = time.time(), []
    os.set_blocking(fd, False)
    while True:
        try:
            data = os.read(fd, 65536)
            if not data:
                break
            parts.append((time.time() - t0, data))
        except BlockingIOError:
            if time.time() - t0 > limit:
                os.kill(pid, 15)
                sys.exit(f"stopped after {limit:g} seconds; give more time with --limit")
            time.sleep(.002)
        except OSError:
            break
    code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    return parts, time.time() - t0, code


async def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command")
    p.add_argument("--out", default="screens/terminal")
    p.add_argument("--cd", default=".", help="the folder to run it in")
    p.add_argument("--shown", help="what stands after the $, when the real command is long; it must say the same thing")
    p.add_argument("--size", default="48x12", help="letters across x lines in the clip")
    p.add_argument("--lines", type=int, default=60, help="how many lines the picture holds")
    p.add_argument("--limit", type=float, default=300, help="stop after this many seconds")
    p.add_argument("--dark", action="store_true", help="a dark terminal; a light one is easier to see in a dark film")
    a = p.parse_args()
    cols, rows = map(int, a.size.lower().split("x"))
    folder, out = Path(a.cd).expanduser(), Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    parts, took, code = run(a.command, folder, cols, rows, a.limit)
    home, look = str(Path.home()), DARK if a.dark else LIGHT
    shown = (a.shown or a.command).replace(home, "~")
    text = b"".join(d for _, d in parts).decode("utf-8", "replace").replace(home, "~")

    def fresh():
        s = Screen(cols)
        s.feed(f"\x1b[90m$\x1b[0m \x1b[1m{shown}\x1b[0m\r\n")
        return s
    whole = fresh()
    whole.feed(text)
    while len(whole.rows) > 1 and not whole.rows[-1]:
        whole.rows.pop()
    speed, fps = max(1, took / 7.9), 30                          # film.py keeps 8 seconds of a clip
    frames, s, k, rest = [], fresh(), 0, b""
    for f in range(max(2, round(took / speed * fps)) + 1):       # what stands on the screen at each frame
        now = f / fps * speed
        while k < len(parts) and (parts[k][0] <= now or f >= took / speed * fps):
            rest += parts[k][1]
            k += 1
        cut = len(rest)
        for back in range(1, min(4, cut) + 1):                   # do not cut a letter of several bytes in two
            if rest[-back] >= 0xC0:
                cut = cut if len(rest[-back:].decode("utf-8", "ignore")) else cut - back
                break
        piece, rest = rest[:cut].decode("utf-8", "replace").replace(home, "~"), rest[cut:]
        if piece:
            s.feed(piece)
        end = len(s.rows) if s.rows[-1] else len(s.rows) - 1
        view = s.html(max(0, end - rows), end)
        if not frames or frames[-1][0] != view:
            frames.append([view, 0])
        frames[-1][1] += 1
    css = f"""@font-face{{font-family:M;src:url({FONT})}} body{{margin:0;padding:22px 24px;background:{look['ground']};color:{look['text']};font:500 18px/27px M,monospace;white-space:pre;box-sizing:border-box}}
      .b{{font-weight:700}} .u{{text-decoration:underline}} """ + "".join(f".c{i}{{color:{look[i]}}}" for i in range(8))
    from playwright.async_api import async_playwright
    with tempfile.TemporaryDirectory() as tmp:
        async with async_playwright() as pw:
            try:
                b = await pw.chromium.launch(channel="chrome")
            except Exception:
                b = await pw.chromium.launch()
            w, h = round(cols * 10.8) + 48, rows * 27 + 44
            pg = await b.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
            Path(tmp, "t.html").write_text(f'<!doctype html><meta charset="utf-8"><style>{css}</style><body>M</body>', encoding="utf-8")
            await pg.goto(Path(tmp, "t.html").as_uri())
            await pg.evaluate("document.fonts.ready")
            listing = []
            for i, (view, n) in enumerate(frames):
                await pg.evaluate("h => { document.body.innerHTML = h }", view)
                await pg.screenshot(path=f"{tmp}/{i:04d}.png")
                listing.append(f"file '{tmp}/{i:04d}.png'\nduration {n / fps:.5f}\n")
            Path(tmp, "list.txt").write_text("".join(listing) + f"file '{tmp}/{len(frames) - 1:04d}.png'\n")
            await pg.evaluate("h => { document.body.innerHTML = h }", whole.html(0, a.lines))
            tall = max(h, await pg.evaluate("document.body.offsetHeight"))
            await pg.screenshot(path=f"{out}.png", full_page=True, clip={"x": 0, "y": 0, "width": w, "height": tall})
            items = await pg.evaluate(BOXES)
            await b.close()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{tmp}/list.txt", "-vf", f"fps={fps},scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p", "-c:v", "libx264", "-crf", "14", f"{out}.mp4"], check=True)
    Path(f"{out}.json").write_text(json.dumps({"page": f"$ {shown}", "title": "terminal", "scale": 2, "size": [w, tall], "items": items}, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{out}.png  {w}x{tall}, {len(whole.rows)} lines{f' (the first {a.lines} are in the picture)' if len(whole.rows) > a.lines else ''}\n{out}.mp4  {w}x{h}, {'true speed' if speed == 1 else f'played {speed:.1f}x faster'}")
    print(f"this one run took {took:.3f} s and ended with code {code}. For a number in the film run it five times without this tool")
    who = getpass.getuser()
    if len(who) > 2 and re.search(rf"\b{re.escape(who)}\b", text + shown):
        print(f'look at: the name of this computer\'s user, "{who}", can be read in the output. Cut it out of the picture or run it in another folder')


if __name__ == "__main__":
    if os.name == "nt":
        sys.exit("scripts/terminal.py does not run on Windows")
    asyncio.run(main())
