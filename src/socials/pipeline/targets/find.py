"""Find accounts to learn from, for a new profile that has none yet.

    socials utils <profile> targets find "pondicherry travel" "travel diary india" [--min-plays 20000] [--top 25]

Each search phrase is one Instagram reel search on Apify (about $0.02). The reels are grouped by the account that
posted them; accounts are ranked by how many hits they have, then their best reel's plays. Nothing is added: the
list ends with the `targets add` line for you to edit and run.
"""
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Optional

from socials.apify import apify_runs as ar
from socials.db.targets import InstagramTargetsStorage, normalize_handle
from socials.pipeline.research.topic_scan import build_pool

DEFAULT_MIN_PLAYS = 10_000
DEFAULT_TOP = 25


def rank_accounts(reels: Iterable[Dict[str, Any]], skip: Iterable[str] = ()) -> List[Dict[str, Any]]:
    """Reels (from topic_scan.normalize) -> one row per account, best first. Accounts in `skip` are left out."""
    skipped = {normalize_handle(s) for s in skip}
    by_user: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for reel in reels:
        user = normalize_handle(reel.get("user"))
        if user and user not in skipped:
            by_user[user].append(reel)
    rows = []
    for user, items in by_user.items():
        best = max(items, key=lambda r: r.get("plays") or 0)
        followers = best.get("followers") or 0
        plays = best.get("plays") or 0
        rows.append({
            "username": user,
            "reels": len(items),
            "best_plays": plays,
            "followers": followers,
            "x_followers": round(plays / followers, 1) if followers else None,
            "best_reel": f"https://www.instagram.com/reel/{best['code']}/",
            "caption": best.get("caption") or "",
        })
    return sorted(rows, key=lambda r: (-r["reels"], -r["best_plays"]))


def _fmt(n: Optional[float]) -> str:
    if not n:
        return "-"
    return f"{n / 1_000_000:.1f}M" if n >= 1_000_000 else f"{n / 1000:.0f}k" if n >= 1000 else str(int(n))


def find(profile: str, queries: List[str], min_plays: int = DEFAULT_MIN_PLAYS, top: int = DEFAULT_TOP) -> int:
    """Search, print the ranked accounts and the add command. 0 = found some, 1 = none, 2 = no key or credit."""
    if not ar.token_from_env():
        print("APIFY_TOKEN is not set in .env")
        return 2
    if not ar.get_token():
        print("Apify credit is below APIFY_MIN_CREDIT_USD; nothing searched "
              "(`python -m socials.apify.apify_runs credits`).")
        return 2
    print(f"searching Instagram reels for {len(queries)} phrase(s), about ${0.02 * len(queries):.2f} of Apify credit…",
          flush=True)
    reels = build_pool(queries, min_plays)
    tracked = InstagramTargetsStorage(profile).get_active_targets()
    rows = rank_accounts(reels, skip=tracked)[:top]
    if not rows:
        print(f"no reels with {min_plays:,}+ plays from new accounts in the last 120 days; "
              "try other phrases or a lower --min-plays")
        return 1
    print(f"\n{'account':<28} {'reels':>5} {'best':>7} {'followers':>9} {'x':>6}  best reel")
    for r in rows:
        x = f"{r['x_followers']}x" if r["x_followers"] is not None else "-"
        print(f"{r['username']:<28} {r['reels']:>5} {_fmt(r['best_plays']):>7} {_fmt(r['followers']):>9} {x:>6}  "
              f"{r['best_reel']}  {r['caption'][:60]}")
    print(f"\n{len(rows)} accounts (x = best reel's plays over the account's followers). Open a few, keep the ones that "
          "post the kind of reels you want to make, then:")
    print(f"  socials utils {profile} targets add {' '.join(r['username'] for r in rows[:10])}")
    return 0
