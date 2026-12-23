"""Your own most-played reels, so new ideas are judged against what already worked for your audience.

    socials instagram <profile> winners                                   show them
    socials instagram <profile> winners refresh [--handle H] [--limit 50] [--yes]   fetch them again with Apify

Saved in `reports/reels/<profile>/own-reels.json`. Reels with views in the tracking log count too, so no fetch is needed
once five are logged. From then on every idea run shows the model the top reels
(plays, and how far over your median) and each idea gets `ownFit` 0-3, shown by `review`. Without it nothing changes.
Public plays only, and Instagram's public data does not say which reels were trial reels.
"""
import argparse
import os
import re
import statistics
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from socials.apify import reels as apify_reels
from socials.reels.tracking import reel_log
from socials.utils.json_io import load_json, save_json

TOP_N = 10
MIN_REELS = 5   # with fewer, "most played" says little


def store_path(profile: str) -> str:
    return os.path.join(os.path.dirname(reel_log.default_path(profile)), "own-reels.json")


def _code(url: Any) -> Optional[str]:
    m = re.search(r"/(?:reels?|p)/([\w-]+)", str(url or ""))
    return m.group(1) if m else None


def logged(profile: str) -> List[Dict[str, Any]]:
    """Reels from the tracking log (added by hand, by publishing, or by the Insights sync) that have a view count."""
    rows = [(r, reel_log.parse_number(r.get("views"))) for r in reel_log.read_rows(reel_log.default_path(profile))]
    return [{"code": _code(r.get("post_url")), "plays": int(v), "caption": " ".join(filter(None, (r.get("label"), r.get("notes"))))}
            for r, v in rows if v]


def load(profile: str) -> List[Dict[str, Any]]:
    """The fetched reels, plus reels in the tracking log that the fetch doesn't have."""
    data = load_json(store_path(profile))
    reels = (data.get("reels") or []) if isinstance(data, dict) else []
    known = {r.get("code") for r in reels}
    return reels + [r for r in logged(profile) if not r["code"] or r["code"] not in known]


def top(reels: List[Dict[str, Any]], n: int = TOP_N) -> List[Dict[str, Any]]:
    """The n most-played reels, each with `x_median` (plays over the median reel)."""
    played = [r for r in reels if (r.get("plays") or 0) > 0]
    if not played:
        return []
    median = statistics.median(r["plays"] for r in played)
    best = sorted(played, key=lambda r: r["plays"], reverse=True)[:n]
    return [{**r, "x_median": round(r["plays"] / median, 1)} for r in best]


def prompt_block(profile: str) -> Optional[str]:
    """The winners as prompt lines, or None when there are too few reels to call any of them a winner."""
    reels = load(profile)
    if len(reels) < MIN_REELS:
        return None
    return "\n".join(f"- {r['plays']:,} plays ({r['x_median']}x the median reel): "
                     + (" ".join((r.get("caption") or "").split())[:160] or "(no caption)") for r in top(reels))


def save(profile: str, handle: str, rows: List[Dict[str, Any]]) -> int:
    """Store the scraped reels. An empty scrape keeps the old file. Returns how many were stored."""
    if not rows:
        print("The scrape returned no reels; the saved ones were left as they were.")
        return 0
    os.makedirs(os.path.dirname(store_path(profile)), exist_ok=True)
    save_json(store_path(profile), {"handle": handle, "fetched": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                    "reels": [{k: v for k, v in r.items() if k != "video_url"} for r in rows]})
    return len(rows)


def _handle(profile: str) -> Optional[str]:
    from socials.db.scouter import InstagramScouterStorage
    from socials.pipeline.analyze.analyzer import _get_instagram_handle
    config = InstagramScouterStorage(profile).get_profile_config(profile, False)
    return (_get_instagram_handle(config) if config else None) or None


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("profile")
    parser.add_argument("command", nargs="?", default="show", choices=["show", "refresh"])
    parser.add_argument("--handle", help="Instagram handle (default: the profile's instagram_handle)")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--yes", action="store_true", help="spend the Apify credit; without it only the cost is printed")
    args = parser.parse_args(argv)
    if args.command == "refresh":
        handle = (args.handle or _handle(args.profile) or "").lstrip("@")
        if not handle:
            print("No Instagram handle: set creator_context.instagram_handle in the profile, or pass --handle.")
            return 1
        if not apify_reels.confirm(args.limit * apify_reels.USD_PER_REEL, f"up to {args.limit} reels of @{handle}", args.yes):
            return 2 if args.yes else 0
        try:
            stored = save(args.profile, handle, apify_reels.scrape(handle, args.limit))
        except Exception as e:
            print(f"Not refreshed: {type(e).__name__}: {e}")
            return 1
        if not stored:
            return 1
        print(f"{stored} reels -> {store_path(args.profile)}")
    print(prompt_block(args.profile) or f"Fewer than {MIN_REELS} saved reels for {args.profile}, so ideas are not scored "
          "against them yet: socials instagram <profile> winners refresh")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
