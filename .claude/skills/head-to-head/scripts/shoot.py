#!/usr/bin/env python3
"""Photograph the real product: a sharp picture of a page, and a list of what is where on it.

    python3 scripts/shoot.py https://example.com --out screens/home            # home.png + home.json
    python3 scripts/shoot.py page.html --out screens/notes --size 1200x800     # a page of your own
    python3 scripts/shoot.py app.png --out screens/app                         # a screenshot you already have; point at it with [x, y, w, h]
    python3 scripts/shoot.py screens/home --find "Pricing"                     # where a text is, without opening the page again
    python3 scripts/shoot.py https://demo.example.com --click "Reject all" --click "Try the demo" --out screens/list --next "screens/item=First row"
                                                                               # press buttons first; --next presses one more and photographs again, in the same visit

The film points its camera at things by their text, so nobody has to measure pixels: "look": "Pricing" finds it in home.json.
Needs Playwright with Chrome. Only pages anyone can open: it has no login and presses nothing but what --click and --next name: the words on
a button or link, or a CSS selector.
"""
import argparse
import asyncio
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True

OVER = """() => [...document.querySelectorAll('body *')].filter(e => { const s = getComputedStyle(e), r = e.getBoundingClientRect(); return /fixed|sticky/.test(s.position) && s.visibility !== 'hidden' && s.display !== 'none' && r.width * r.height > innerWidth * innerHeight * .05
  && r.bottom > 0 && r.top < innerHeight && /cookie|consent|privacy/i.test(e.innerText || ''); }).map(e => [...e.querySelectorAll('button, a, [role=button]')].map(b => (b.innerText || '').trim()).filter(t => t && t.length < 30))[0]"""
BUTTONS = """() => [...new Set([...document.querySelectorAll('button, a, [role=button]')].filter(b => b.offsetWidth).map(b => (b.innerText || b.getAttribute('aria-label') || '').replace(/\\s+/g, ' ').trim()).filter(t => t && t.length < 40))].slice(0, 30)"""

BOXES = """() => { const out = [], seen = new Set();
  for (const e of document.querySelectorAll('body *')) {
    const s = getComputedStyle(e); if (s.visibility === 'hidden' || s.display === 'none' || +s.opacity === 0) continue;
    const r = e.getBoundingClientRect(); if (r.width < 4 || r.height < 4) continue;
    const t = (e.innerText || e.getAttribute('aria-label') || e.getAttribute('alt') || '').replace(/\\s+/g, ' ').trim(); if (!t || t.length > 220) continue;
    const b = [r.x + scrollX, r.y + scrollY, r.width, r.height].map(v => Math.round(v * 10) / 10), k = t + b; if (seen.has(k)) continue; seen.add(k);
    out.push({ text: t, box: b, tag: e.tagName.toLowerCase() }); }
  return out }"""


def find(items, words, tight=False):
    """The smallest thing on the page that holds these words; an exact match wins. tight: the words themselves, not the button around them."""
    w = " ".join(words.lower().split())
    hit = [i for i in items if w in i["text"].lower()]
    exact = [i for i in hit if i["text"].lower() == w]
    pool = exact or hit
    return max(pool, key=lambda i: (-len(i["text"]), i["box"][2] * i["box"][3] * (-1 if tight else 1))) if pool else None


def picture(a):
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.page, "-frames:v", "1", f"{out}.png"], check=True)
    w, h = map(int, subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", f"{out}.png"], capture_output=True, text=True, check=True).stdout.strip().split(","))
    Path(f"{out}.json").write_text(json.dumps({"page": a.page, "title": "", "scale": 1, "size": [w, h], "items": []}), encoding="utf-8")
    print(f"{out}.png  {w}x{h}. It has no list of texts, so point the camera with [x, y, width, height]")


async def shoot(a):
    from playwright.async_api import async_playwright
    w, h = map(int, a.size.lower().split("x"))
    url = a.page if "://" in a.page else Path(a.page).resolve().as_uri()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        try:
            b = await p.chromium.launch(channel="chrome")
        except Exception:
            b = await p.chromium.launch()
        c = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=a.scale, color_scheme="dark" if a.dark else "light", reduced_motion="reduce")
        pg = await c.new_page()
        await pg.goto(url, wait_until="load", timeout=60000)
        await pg.wait_for_timeout(int(a.wait * 1000))
        for what in a.click or []:
            await press(pg, what, a.wait)
        await photograph(pg, a, out, w, h)
        for step in a.next or []:
            name, what = step.split("=", 1)
            await press(pg, what, a.wait)
            await photograph(pg, a, Path(name), w, h)
        await b.close()


async def press(pg, what, wait):
    """Press the button or link with these words; anything else is a CSS selector."""
    for it in (pg.get_by_role("button", name=what, exact=True), pg.get_by_role("link", name=what, exact=True), pg.get_by_text(what, exact=True), pg.locator(what)):
        try:
            n = await it.count()
            for k in range(min(n, 5)):
                if await it.nth(k).is_visible():
                    await it.nth(k).click(timeout=5000)
                    await pg.wait_for_timeout(int(wait * 1000))
                    return
        except Exception:                                     # not a selector, or something lies over it: try the next way
            continue
    sys.exit(f'could not press "{what}". Buttons and links that can be seen: {", ".join(await pg.evaluate(BUTTONS)) or "none; is the page still loading? Try --wait 8"}')


async def photograph(pg, a, out, w, h):
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.hide:
        await pg.add_style_tag(content=", ".join(a.hide) + "{visibility:hidden!important}")
    tall = await pg.evaluate("document.documentElement.scrollHeight")
    end = min(tall, a.height or h)
    if end > h:                                               # wake up things that only load when they are scrolled to
        for y in range(0, end, h):
            await pg.evaluate("y => scrollTo(0, y)", y)
            await pg.wait_for_timeout(250)
        await pg.evaluate("scrollTo(0, 0)")
        await pg.wait_for_timeout(400)
    await pg.screenshot(path=f"{out}.png", full_page=end > h, clip={"x": 0, "y": 0, "width": w, "height": end})
    items = [i for i in await pg.evaluate(BOXES) if i["box"][1] < end]
    title = await pg.title()
    Path(f"{out}.json").write_text(json.dumps({"page": pg.url, "title": title, "scale": a.scale, "size": [w, end], "full": tall, "items": items}, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{out}.png  {w}x{end} at {a.scale}x, {len(items)} things with a text  ({title})")
    if tall > end + 40:
        print(f"the page goes on down to {tall}; --height {tall} takes all of it")
    over = await pg.evaluate(OVER)
    if over is not None:
        over.sort(key=lambda b: not re.search("reject|decline|deny|necessary|refuse", b, re.I))
        print(f'look at: a cookie or privacy notice lies over the page. Press it away with --click "{over[0] if over else "..."}"' + (f" (its buttons: {', '.join(over[:6])})" if over else " or leave it out with --hide and its CSS selector"))
    if len(items) < 12:
        print("look at: hardly any text on this page. If the picture shows it still loading, use a longer --wait")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("page")
    p.add_argument("--out", default="screens/page")
    p.add_argument("--size", default="1440x900", help="window, in page pixels; make it wider when an app is cut off")
    p.add_argument("--height", type=int, help="how far down to go, for more than one window")
    p.add_argument("--scale", type=float, default=2)
    p.add_argument("--wait", type=float, default=2.5)
    p.add_argument("--hide", action="append", help="CSS selector to leave out, such as a cookie banner")
    p.add_argument("--click", action="append", help="words on a button or link to press first, or a CSS selector; repeat for more")
    p.add_argument("--next", action="append", metavar="OUT=WORDS", help="press this too, then photograph again as OUT, in the same visit; repeat for more")
    p.add_argument("--dark", action="store_true")
    p.add_argument("--find")
    a = p.parse_args()
    if a.find:
        page = json.loads(Path(f"{a.page}.json").read_text(encoding="utf-8"))
        items = page["items"]
        i = find(items, a.find)
        print(json.dumps(i, ensure_ascii=False) if i else "not in the picture" + (f", but it ends at {page['size'][1]} and the page goes on to {page['full']}: take it again with --height {page['full']}" if page.get("full", 0) > page["size"][1] + 40 else ""))
        more = [x["box"] for x in items if i and x["text"] == i["text"] and x["box"] != i["box"]]
        if more:
            print(f"the same words are also at {more[:6]}; use numbers to point at one of those")
        return
    if Path(a.page).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
        return picture(a)
    asyncio.run(shoot(a))


if __name__ == "__main__":
    main()
