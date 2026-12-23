"""One account's reels through Apify, with the price said first. Used by the hook study and the winners check."""
from typing import Any, Dict, List, Optional

from socials.apify import apify_runs as ar

REEL_ACTOR = "apify/instagram-reel-scraper"
USD_PER_REEL = 0.0026     # measured 2026-12
USD_PER_SEARCH = 0.11     # one reel search; $0.08-0.11 measured 2026-12. Apify adds part of it after the run ends


def confirm(usd: float, what: str, yes: bool) -> bool:
    """Print the expected cost. True only with --yes and an Apify account that has credit left."""
    print(f"Expected Apify cost: about ${usd:.2f} ({what})")
    if not yes:
        print("Nothing spent. Run again with --yes to go ahead.")
        return False
    if not ar.get_token():
        print("Stopped: APIFY_TOKEN is missing or its credit is below APIFY_MIN_CREDIT_USD.")
        return False
    return True


def scrape(handle: str, limit: int) -> List[Dict[str, Any]]:
    """The account's newest reels as rows; raises RuntimeError when the Apify run did not succeed."""
    run = ar.start_run(REEL_ACTOR, {"username": [handle.lstrip("@")], "resultsLimit": limit})
    run = ar.wait_for_run(run["id"], 600, poll_s=5)
    if run.get("status") != "SUCCEEDED":
        raise RuntimeError(f"the Apify run for @{handle} ended {run.get('status')}")
    dataset = run["defaultDatasetId"]
    items = ar._request("GET", f"/datasets/{dataset}/items", params={"format": "json", "clean": "true"}, timeout=300,
                        pin_for=dataset)
    return [r for r in (row(i) for i in (items if isinstance(items, list) else [])) if r]


def row(item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    code = item.get("shortCode")
    plays = item.get("videoPlayCount") or item.get("videoViewCount") or 0
    if not code or plays <= 0:
        return None
    return {"code": code, "url": f"https://www.instagram.com/reel/{code}/", "plays": plays,
            "likes": item.get("likesCount"), "comments": item.get("commentsCount"), "posted": item.get("timestamp"),
            "duration": item.get("videoDuration"), "caption": (item.get("caption") or "")[:500],
            "video_url": item.get("videoUrl")}
