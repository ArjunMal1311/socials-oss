"""Hook study: take one or more accounts' recent reels, keep the best and worst by plays against the account's own
median, and cut each into what a viewer sees: a sheet of the first 3 seconds, a sheet of the whole reel and the spoken
words with times. The `hook-study` skill reads these and writes down what the hits do that the flops don't.

    socials utils <profile> hooks <handle> [<handle> ...] [--reels 30] [--top 6] [--bottom 2] [--yes]

Without --yes it prints the Apify cost and stops. Output: `reports/reels/<profile>/hooks/<handle>/`.
"""
import argparse
import os
import statistics
import subprocess
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

from socials.ai import reel_digest
from socials.apify import reels as apify_reels
from socials.utils.json_io import save_json
from socials.utils.paths import get_project_root

FULL_FRAMES = 24
DOWNLOAD_SECONDS = 90   # one slow file must not hold up the rest
DOWNLOADS_AT_ONCE = 6


def out_dir(profile: str, handle: str) -> str:
    return os.path.join(get_project_root(), "reports", "reels", profile, "hooks", handle)


def pick(rows: List[Dict[str, Any]], top: int, bottom: int) -> List[Dict[str, Any]]:
    """The `top` most-played reels and the `bottom` least-played, each marked and given plays over the median."""
    if not rows:
        return []
    median = statistics.median(r["plays"] for r in rows)
    ranked = sorted(rows, key=lambda r: -r["plays"])
    rest = ranked[top:]
    flops = [{**r, "group": "flop"} for r in rest[-bottom:]] if bottom > 0 else []
    hits = [{**r, "group": "hit"} for r in ranked[:top]]
    return [{**r, "x_median": round(r["plays"] / median, 1) if median else None} for r in hits + flops]


def _whole(mp4: str) -> bool:
    """Every frame decodes. A half download keeps the full length in its header, so the duration alone can't tell."""
    run = subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-map", "0:v:0", "-f", "null", "-"],
                         capture_output=True, text=True)
    return run.returncode == 0 and not run.stderr.strip()


def download(url: Optional[str], mp4: str) -> Optional[str]:
    """Save the video at mp4. Returns None when it is there and complete, else the reason it is not."""
    if os.path.exists(mp4) and _whole(mp4):
        return None
    if not url:
        return "the scrape gave no video link"
    # A .part file, so an interrupted run never leaves a half video that looks finished.
    got = subprocess.run(["curl", "-sSfL", "--retry", "1", "--max-time", str(DOWNLOAD_SECONDS), "-o", mp4 + ".part", url],
                         capture_output=True, text=True)
    if got.returncode != 0:
        return f"download failed: {got.stderr.strip()[-200:]}"
    if not _whole(mp4 + ".part"):
        return "the download is cut short or damaged"
    os.replace(mp4 + ".part", mp4)
    return None


def _sheet(mp4: str, out: str, vf: str, seconds: Optional[float] = None) -> bool:
    limit = ["-t", str(seconds)] if seconds else []
    run = subprocess.run(["ffmpeg", "-v", "error", "-y", *limit, "-i", mp4, "-vf", vf, "-frames:v", "1", out], check=False)
    return run.returncode == 0 and os.path.exists(out)


def cut(r: Dict[str, Any], folder: str) -> Dict[str, Any]:
    """The two picture sheets and the speech of one downloaded reel."""
    base = os.path.join(folder, r["code"])
    mp4 = base + ".mp4"
    out = {k: v for k, v in r.items() if k != "video_url"}
    try:
        duration = reel_digest.duration_seconds(mp4)
    except reel_digest.DigestError as e:
        return {**out, "error": str(e)}
    # 12 frames, one every 0.25 s: what a scrolling viewer gets before deciding.
    if _sheet(mp4, base + "-hook.jpg", "fps=4,scale=270:-2,tile=6x2", seconds=3):
        out["hook_sheet"] = os.path.basename(base) + "-hook.jpg"
    if _sheet(mp4, base + "-full.jpg", f"fps={FULL_FRAMES / max(duration, 1.0):.4f},scale=200:-2,tile=8x3"):
        out["full_sheet"] = os.path.basename(base) + "-full.jpg"
        out["seconds_per_frame"] = round(duration / FULL_FRAMES, 2)
    out["speech"] = reel_digest.speech(mp4)
    return out


def study(profile: str, handle: str, reels: int, top: int, bottom: int) -> Optional[str]:
    """Scrape, download and cut one account. Returns the path of its study.json, or None when there were no reels."""
    rows = apify_reels.scrape(handle, reels)
    if not rows:
        print(f"@{handle}: the scrape returned no reels")
        return None
    folder = out_dir(profile, handle)
    os.makedirs(folder, exist_ok=True)
    picked = pick(rows, top, bottom)
    with ThreadPoolExecutor(DOWNLOADS_AT_ONCE) as ex:
        errors = list(ex.map(lambda r: download(r["video_url"], os.path.join(folder, r["code"] + ".mp4")), picked))
    studied = [{**{k: v for k, v in r.items() if k != "video_url"}, "error": e} if e else cut(r, folder)
               for r, e in zip(picked, errors)]
    path = os.path.join(folder, "study.json")
    save_json(path, {"handle": handle, "reels_scraped": len(rows),
                     "median_plays": int(statistics.median(r["plays"] for r in rows)), "studied": studied})
    failed = sum(1 for s in studied if s.get("error"))
    print(f"@{handle}: {len(studied) - failed} of {len(studied)} reels cut" + (f", {failed} failed (see study.json)" if failed else ""))
    return path


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("profile")
    parser.add_argument("handles", nargs="+")
    parser.add_argument("--reels", type=int, default=30, help="reels scraped per account")
    parser.add_argument("--top", type=int, default=6)
    parser.add_argument("--bottom", type=int, default=2)
    parser.add_argument("--yes", action="store_true", help="spend the Apify credit; without it only the cost is printed")
    args = parser.parse_args(argv)
    handles = [h.lstrip("@") for h in args.handles]
    cost = len(handles) * args.reels * apify_reels.USD_PER_REEL
    if not apify_reels.confirm(cost, f"{len(handles)} account(s), up to {args.reels} reels each", args.yes):
        return 2 if args.yes else 0
    done = []
    for handle in handles:
        try:
            done.append(study(args.profile, handle, args.reels, args.top, args.bottom))
        except Exception as e:  # one account failing must not lose the others, already paid for
            print(f"@{handle}: {type(e).__name__}: {e}")
            done.append(None)
    print("\n".join(p for p in done if p))
    return 0 if all(done) else 1


if __name__ == "__main__":
    raise SystemExit(main())
