"""why-stuck: the numbers and pictures behind "why are my reels stuck?". The agent does the comparing (SKILL.md).

    why_stuck.py own   <workdir> (--handle NAME | --insights FILE) [--days 60] [--yes]
    why_stuck.py top   <workdir> --query "..." [--query "..."] [--min-plays 50000] [--yes]
    why_stuck.py look  <workdir> --keep CODE [CODE ...] [--yes]
    why_stuck.py check <workdir>

Every step that spends Apify credit prints the expected cost and stops; --yes spends it.
"""
import argparse
import csv
import json
import os
import re
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

REEL_ACTOR = "apify/instagram-reel-scraper"
USD_PER_REEL = 0.0026
USD_PER_SEARCH = 0.11    # measured 2026-12: $0.08-0.11; Apify adds most of it after the run ends, so the ledger shows less
DOWNLOAD_SECONDS = 60    # one slow file must not hold up the rest
SETTLE_DAYS = 3          # a reel younger than this is still collecting views
PICKS = 5
TOP_KEEP = 12
REPEAT_MIN_RATIO = 2.0   # two versions of one reel are worth comparing when one got twice the views
HEAR_SECONDS = 20
FRAME_TIMES = (0.0, 0.6, 1.4, 2.2, 3.0)
BANDS = ((0, 50), (50, 60), (60, 70), (70, 101))
SECTIONS = ("## Where you're stuck", "## The 3 biggest gaps", "## What isn't the problem", "## How sure is this")
REEL_PATH = r"instagram\.com/(?:[\w.]+/)?(?:reel|reels|p)/([\w-]+)"


def fail(why: str) -> None:
    sys.exit(f"FAIL: {why}")


def load(path: Path) -> Any:
    if not path.exists():
        fail(f"{path.name} is missing in {path.parent}; run the earlier step first")
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def number(v: Any) -> Optional[float]:
    try:
        return float(str(v).replace(",", "").rstrip("%"))
    except ValueError:
        return None


def code_of(url: str) -> Optional[str]:
    m = re.search(REEL_PATH, url or "")
    return m.group(1) if m else None


def confirm(usd: float, what: str, yes: bool) -> None:
    """Say what a step costs; without --yes stop before spending. The repo's credit guard has the last word."""
    print(f"Expected Apify cost: about ${usd:.2f} ({what})")
    if not yes:
        sys.exit("Nothing spent. Run again with --yes to go ahead.")
    from socials.apify import apify_runs as ar
    if not ar.get_token():
        fail("no Apify key with enough credit (APIFY_TOKEN, APIFY_MIN_CREDIT_USD)")


def scrape(who: List[str], per: int) -> List[Dict[str, Any]]:
    """Reels of a handle, or single reels by URL. Runs through apify_runs so the cost lands in the ledger."""
    from socials.apify import apify_runs as ar
    run = ar.wait_for_run(ar.start_run(REEL_ACTOR, {"username": who, "resultsLimit": per})["id"], 400, poll_s=5)
    if run.get("status") != "SUCCEEDED":
        fail(f"Apify run ended {run.get('status')}")
    ds = run["defaultDatasetId"]
    return ar._request("GET", f"/datasets/{ds}/items", params={"format": "json", "clean": "true"}, timeout=300, pin_for=ds)


def from_scrape(item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    views = item.get("videoPlayCount") or item.get("videoViewCount")
    if not item.get("shortCode") or not views:
        return None
    return {"code": item["shortCode"], "views": int(views), "posted": (item.get("timestamp") or "")[:10],
            "caption": item.get("caption") or "", "video_url": item.get("videoUrl")}


def read_insights(path: Path) -> List[Dict[str, Any]]:
    """The tracking log (reels.jsonl) or a CSV with the same column names; a row needs post_url and views."""
    text = path.read_text(encoding="utf-8")
    rows = (list(csv.DictReader(text.splitlines())) if path.suffix == ".csv"
            else [json.loads(line) for line in text.splitlines() if line.strip()])
    out = []
    for r in rows:
        code, views = code_of(r.get("post_url") or ""), number(r.get("views"))
        if code and views:
            out.append({"code": code, "views": int(views), "posted": r.get("posted_on") or "", "caption": r.get("caption") or "",
                        "skip": number(r.get("skip_rate")), "watch": number(r.get("avg_watch_sec"))})
    return out


def settled(rows: List[Dict[str, Any]], days: int, today: date) -> List[Dict[str, Any]]:
    lo, hi = (today - timedelta(days=days)).isoformat(), (today - timedelta(days=SETTLE_DAYS)).isoformat()
    return [r for r in rows if lo <= (r.get("posted") or "") <= hi]


def repeats(rows: List[Dict[str, Any]], keep: int = 3) -> List[List[str]]:
    """[better, worse] pairs of the same reel posted more than once (same caption start), widest gap first."""
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        key = re.sub(r"\W+", " ", r["caption"].lower()).strip()[:60]
        if len(key) >= 20:
            groups.setdefault(key, []).append(r)
    pairs = []
    for g in groups.values():
        g = sorted(g, key=lambda r: -r["views"])
        if len(g) > 1 and g[0]["views"] >= REPEAT_MIN_RATIO * g[-1]["views"]:
            pairs.append((g[0]["views"] / g[-1]["views"], [g[0]["code"], g[-1]["code"]]))
    return [p for _, p in sorted(pairs, reverse=True)[:keep]]


def pick(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Best and weakest reels, one per caption so five versions of one reel do not fill a list."""
    taken: set = set()

    def distinct(ordered):
        out = []
        for r in ordered:
            key = r["caption"][:60] or r["code"]
            if key not in taken and len(out) < PICKS:
                taken.add(key)
                out.append(r["code"])
        return out

    by_views = sorted(rows, key=lambda r: -r["views"])
    best = distinct(by_views)
    return {"best": best, "weak": distinct(reversed(by_views)), "repeats": repeats(rows)}


def bands(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Median views by how many viewers swiped away early; empty when too few reels carry the number."""
    known = [r for r in rows if r.get("skip") is not None]
    if len(known) < 12:
        return []
    out = []
    for lo, hi in BANDS:
        g = [r["views"] for r in known if lo <= r["skip"] < hi]
        if g:
            out.append({"skip": f"{lo}-{min(hi, 100)}%", "reels": len(g), "median_views": round(statistics.median(g))})
    return out


def cmd_own(a) -> None:
    if a.insights:
        rows = read_insights(Path(a.insights))
    else:
        confirm(a.limit * USD_PER_REEL, f"up to {a.limit} reels of @{a.handle}", a.yes)
        rows = [r for r in map(from_scrape, scrape([a.handle.lstrip("@")], a.limit)) if r]
    use = settled(rows, a.days, date.today())
    if len(use) < 2 * PICKS:
        fail(f"only {len(use)} reels between {SETTLE_DAYS} and {a.days} days old; {2 * PICKS} are needed to compare (try --days)")
    data = {"reels": {r["code"]: r for r in use}, "median": round(statistics.median(r["views"] for r in use)),
            "bands": bands(use), "has_skip": any(r.get("skip") is not None for r in use), **pick(use)}
    save(a.workdir / "own.json", data)
    print(f"{len(use)} reels, median {data['median']:,} views")
    for name in ("best", "weak"):
        print(name.upper())
        for c in data[name]:
            r = data["reels"][c]
            print(f"  {r['views']:>9,}  {c}  skip {r.get('skip')}  {r['caption'][:90]!r}")
    print("SAME REEL, DIFFERENT RESULT", data["repeats"] or "none")
    print("SWIPED AWAY EARLY", data["bands"] or "not known: add Insights numbers")


def cmd_top(a) -> None:
    own = load(a.workdir / "own.json")
    confirm(len(a.query) * USD_PER_SEARCH, f"{len(a.query)} searches", a.yes)
    from socials.pipeline.research.topic_scan import build_pool
    pool = [r for r in build_pool(a.query, a.min_plays) if r["code"] not in own["reels"]]
    if not pool:
        fail("no reels found over --min-plays; use shorter searches or a lower number")
    seen, keep = set(), []
    for r in pool:                       # one reel per account, so one big creator is not the whole comparison
        if r["user"] not in seen:
            seen.add(r["user"])
            keep.append(r)
    save(a.workdir / "top.json", keep[:3 * TOP_KEEP])
    for r in keep[:3 * TOP_KEEP]:
        print(f"  {r['plays']:>9,}  {r['code']}  @{r['user']} ({r['followers'] or 0:,})  {r['caption'][:90]!r}")
    print(f"Next: look --keep with up to {TOP_KEEP} that are on topic and in the creator's language")


def run(*cmd: str) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.stdout + p.stderr


def measure(mp4: Path) -> Dict[str, Any]:
    """Length, hard cuts in the first 15 s, and the opening frames as jpgs next to the video."""
    dur = number(run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)).strip())
    if not dur:
        return {}
    for i, t in enumerate(FRAME_TIMES):
        run("ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(mp4), "-frames:v", "1", "-vf",
            "scale=216:384:force_original_aspect_ratio=decrease,pad=216:384:(ow-iw)/2:(oh-ih)/2", str(mp4.with_suffix(f".{i}.jpg")))
    cuts = run("ffmpeg", "-hide_banner", "-threads", "2", "-t", "15", "-i", str(mp4), "-an", "-vf",
               "scale=180:-2,select='gt(scene,0.25)',showinfo", "-f", "null", "-").count("pts_time")
    return {"seconds": round(dur, 1), "cuts_15s": cuts}


def hear(files: Dict[str, Path]) -> Dict[str, Dict[str, Any]]:
    """Opening words and pace of each file. Some downloads come without sound; those get no words."""
    try:
        import numpy as np
        from faster_whisper import WhisperModel
    except ImportError:
        print("faster-whisper is not installed: no spoken words (add --extra whisper)")
        return {}
    model = WhisperModel(os.environ.get("WHISPER_MODEL") or "base", device="cpu", compute_type="int8")
    out = {}
    for code, f in files.items():
        raw = subprocess.run(["ffmpeg", "-v", "error", "-t", str(HEAR_SECONDS), "-i", str(f), "-f", "f32le", "-ac", "1", "-ar",
                              "16000", "-"], capture_output=True).stdout
        if not raw:
            continue
        words = [w for s in model.transcribe(np.frombuffer(raw, np.float32), word_timestamps=True, vad_filter=True)[0] for w in s.words]
        if len(words) > 5:
            span = max(words[-1].end - words[0].start, 1)
            out[code] = {"says": "".join(w.word for w in words if w.start < 8).strip(), "words_per_min": round(len(words) / span * 60)}
    return out


def strips(name: str, rows: List[tuple], work: Path) -> None:
    """One labelled picture: a row of opening frames per reel."""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.load_default(size=26)
    im = Image.new("RGB", (1080, 424 * len(rows)), "white")
    d = ImageDraw.Draw(im)
    for i, (code, label) in enumerate(rows):
        d.text((8, i * 424 + 4), f"{label}   {code}   at 0 / 0.6 / 1.4 / 2.2 / 3.0 s", font=font, fill="black")
        for j in range(len(FRAME_TIMES)):
            frame = work / "video" / f"{code}.{j}.jpg"
            if frame.exists():
                im.paste(Image.open(frame), (j * 216, i * 424 + 38))
    im.save(work / f"{name}.jpg", quality=85)
    print("strip:", work / f"{name}.jpg")


def cmd_look(a) -> None:
    own, top = load(a.workdir / "own.json"), load(a.workdir / "top.json")
    unknown = set(a.keep) - {r["code"] for r in top}
    if unknown or len(set(a.keep)) > TOP_KEEP:
        fail(f"--keep takes up to {TOP_KEEP} codes from the `top` list" + (f"; not in it: {', '.join(sorted(unknown))}" if unknown else ""))
    top = [r for r in top if r["code"] in a.keep]
    mine = list(dict.fromkeys(own["best"] + own["weak"] + [c for p in own["repeats"] for c in p]))
    vids = a.workdir / "video"
    vids.mkdir(exist_ok=True)
    urls = {c: own["reels"][c].get("video_url") for c in mine}
    urls.update({r["code"]: r["video_url"] for r in top})
    need = [c for c in mine if not urls[c] and not (vids / f"{c}.mp4").exists()]
    if need:
        confirm(len(need) * USD_PER_REEL, f"{len(need)} of your own reels", a.yes)
        got = scrape([f"https://www.instagram.com/reel/{c}/" for c in need], 1)
        urls.update({i["shortCode"]: i.get("videoUrl") for i in got if i.get("shortCode") in need})

    def fetch(code: str) -> tuple:
        f = vids / f"{code}.mp4"
        if not f.exists():
            if not str(urls[code] or "").startswith("https://"):
                return code, {"missing": "no video link"}
            part = f.with_suffix(".part")
            got = subprocess.run(["curl", "-sfL", "--max-time", str(DOWNLOAD_SECONDS), "-o", str(part), urls[code]])
            if got.returncode or not part.exists():
                part.unlink(missing_ok=True)
                return code, {"missing": "download failed"}
            part.replace(f)
        return code, measure(f) or {"missing": "unreadable video"}

    with ThreadPoolExecutor(6) as ex:
        seen = dict(ex.map(fetch, urls))
    missing = [c for c, m in seen.items() if "missing" in m]
    for code, words in hear({c: vids / f"{c}.mp4" for c in seen if c not in missing}).items():
        seen[code].update(words)
    views = {c: own["reels"][c]["views"] for c in mine} | {r["code"]: r["plays"] for r in top}
    groups = {"best": own["best"], "weak": own["weak"], "top": [r["code"] for r in top], "repeats": [c for p in own["repeats"] for c in p]}
    groups = {g: [c for c in codes if c not in missing] for g, codes in groups.items()}
    save(a.workdir / "look.json", {"views": {c: v for c, v in views.items() if c not in missing}, "measured": seen, "groups": groups})
    for g, codes in groups.items():
        if not codes:
            continue
        for part in range(0, len(codes), 6):
            strips(g if len(codes) <= 6 else f"{g}-{part // 6 + 1}", [(c, f"{views[c]:,}") for c in codes[part:part + 6]], a.workdir)
        med = {k: statistics.median(v) for k in ("seconds", "cuts_15s", "words_per_min") if (v := [seen[c][k] for c in codes if k in seen[c]])}
        print(f"{g.upper()}  medians {med}")
        for c in codes:
            m = seen[c]
            print(f"  {views[c]:>9,}  {c}  {m['seconds']}s  cuts {m['cuts_15s']}  {m.get('words_per_min', '-')} wpm  {m.get('says', '(no sound or speech)')[:150]!r}")
    if missing:
        print("could not get:", ", ".join(missing), "(run look again to retry)")


def problems(report: str, own: Dict[str, Any], look: Dict[str, Any]) -> List[str]:
    """What is wrong with a report: missing parts, reels nobody looked at, view counts that do not match the data."""
    out = [f"section missing: {s}" for s in SECTIONS if s not in report]
    for text, code in re.findall(r"\[([^\]]*)\]\([^)]*" + REEL_PATH + r"[^)]*\)", report):
        if code not in look["views"]:
            out.append(f"{code} was not looked at")
        elif text.replace(",", "").split()[:1] != [str(look["views"][code])]:
            out.append(f"{code} has {look['views'][code]:,} views; start the link text with that number, not {text!r}")
    m = re.search(re.escape(SECTIONS[1]) + r"\n(.*?)(?=\n## |\Z)", report, re.S)
    if m:
        gaps = re.split(r"^### ", m.group(1), flags=re.M)[1:]
        if len(gaps) != 3:
            out.append(f"{len(gaps)} gaps under '### ' headings, not 3")
        out += [f"gap {i} links no reel" for i, g in enumerate(gaps, 1) if not re.search(REEL_PATH, g)]
    if not own["has_skip"] and re.search(r"(?i)(?:swip|skip)[^.\n]{0,40}\d+\s*%|\d+\s*%[^.\n]{0,40}(?:swip|skip)", report):
        out.append("gives a swipe-away number, but no Insights numbers were given")
    return out


def cmd_check(a) -> None:
    path = a.workdir / "report.md"
    if not path.exists():
        fail("report.md is missing")
    bad = problems(path.read_text(encoding="utf-8"), load(a.workdir / "own.json"), load(a.workdir / "look.json"))
    if bad:
        fail("; ".join(bad))
    print("PASS")


def main(argv: Optional[List[str]] = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    parsers = {n: sub.add_parser(n) for n in ("own", "top", "look", "check")}
    for p in parsers.values():
        p.add_argument("workdir", type=Path)
        p.add_argument("--yes", action="store_true", help="spend the Apify credit this step needs")
    src = parsers["own"].add_mutually_exclusive_group(required=True)
    src.add_argument("--handle")
    src.add_argument("--insights", help="reels.jsonl or a CSV: post_url, views, posted_on, caption, skip_rate, avg_watch_sec")
    parsers["own"].add_argument("--days", type=int, default=60)
    parsers["own"].add_argument("--limit", type=int, default=40)
    parsers["top"].add_argument("--query", action="append", required=True)
    parsers["top"].add_argument("--min-plays", type=int, default=50_000)
    parsers["look"].add_argument("--keep", nargs="+", required=True, help="top reels to compare with")
    a = ap.parse_args(argv)
    {"own": cmd_own, "top": cmd_top, "look": cmd_look, "check": cmd_check}[a.cmd](a)


if __name__ == "__main__":
    main()
