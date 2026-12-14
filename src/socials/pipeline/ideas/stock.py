"""Idea stock: how many ideas an account still has to work with, and how many the pipeline should make.

Open ideas = 'new' (waiting for the creator's useful/skip verdict) + 'accepted' (marked useful) + 'scripted'
(script written, not posted yet). 'rejected' (skipped) and 'posted' ideas no longer count, and neither does a
'scripted' idea whose newest script is older than SCRIPTED_FRESH_DAYS: reels posted by hand never mark it 'posted'.

The account keeps reels_per_day * stock_days open ideas (properties.global; defaults 2 and 7, so 14). The night
makes only the missing ones, and an account with a full stock is not fetched at all, so it costs nothing.

    python -m socials.pipeline.ideas.stock <profile>      # prints a line, exit 0 = needs ideas, 1 = full
"""
import argparse
import sys
from typing import Any, Dict, Optional

from socials.db.ideas import InstagramIdeasStorage
from socials.db.scouter import InstagramScouterStorage

OPEN_STATUSES = ("new", "accepted", "scripted")
DEFAULT_REELS_PER_DAY = 2
DEFAULT_STOCK_DAYS = 7
SCRIPTED_FRESH_DAYS = 14


def _setting(props: Dict[str, Any], key: str, default: int) -> int:
    value = ((props or {}).get("global") or {}).get(key)
    return value if isinstance(value, int) and value > 0 else default


def decide(counts: Dict[str, int], reels_per_day: int, stock_days: int, stale_scripted: int = 0) -> Dict[str, Any]:
    """Pure rule: counts is {status: number of ideas}; stale_scripted = scripted ideas whose script is too old to
    count. Returns the open stock, the target and how many to make."""
    open_ideas = sum(counts.get(s, 0) for s in OPEN_STATUSES) - min(stale_scripted, counts.get("scripted", 0))
    target = reels_per_day * stock_days
    return {
        "open": open_ideas,
        "target": target,
        "need": max(target - open_ideas, 0),
        "waiting_for_review": counts.get("new", 0),
    }


def check(profile: str, verbose: bool = False) -> Dict[str, Any]:
    config = InstagramScouterStorage().get_profile_config(profile, verbose) or {}
    props = config.get("properties") or {}
    storage = InstagramIdeasStorage(profile)
    out = decide(storage.count_by_status(verbose),
                 _setting(props, "reels_per_day", DEFAULT_REELS_PER_DAY),
                 _setting(props, "stock_days", DEFAULT_STOCK_DAYS),
                 storage.count_stale_scripted(SCRIPTED_FRESH_DAYS, verbose))
    out["profile"] = profile
    return out


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="How many ideas does this account need? (idea stock check)")
    parser.add_argument("profile")
    args = parser.parse_args(argv)
    r = check(args.profile)
    print(f"{r['profile']}: {r['open']} open ideas ({r['waiting_for_review']} waiting for review), "
          f"target {r['target']}, need {r['need']}")
    return 0 if r["need"] else 1


if __name__ == "__main__":
    sys.exit(main())
