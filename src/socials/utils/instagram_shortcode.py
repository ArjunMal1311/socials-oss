"""Instagram post ids hide their posting time: the shortcode in a url is a base-64 media id whose high bits
are a timestamp. These helpers decode it, so a post's age is known without scraping it.
"""
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
_INDEX = {ch: i for i, ch in enumerate(ALPHABET)}

EPOCH_MS = 1314220021721
TIMESTAMP_SHIFT = 23

_MIN_PLAUSIBLE = datetime(2010, 10, 6)
_FUTURE_TOLERANCE = timedelta(days=1)

_SHORTCODE_RE = re.compile(r"/(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)")


def extract_shortcode(post_url: str) -> Optional[str]:
    if not post_url:
        return None
    match = _SHORTCODE_RE.search(post_url)
    return match.group(1) if match else None


def shortcode_to_datetime(shortcode: str) -> Optional[datetime]:
    """Decode a shortcode to its posting time (UTC), or None if it is not valid or the date is implausible."""
    if not shortcode:
        return None

    media_id = 0
    for char in shortcode:
        if char not in _INDEX:
            return None
        media_id = media_id * 64 + _INDEX[char]

    try:
        posted_at = datetime.utcfromtimestamp(((media_id >> TIMESTAMP_SHIFT) + EPOCH_MS) / 1000)
    except (ValueError, OverflowError, OSError):
        return None

    if posted_at < _MIN_PLAUSIBLE or posted_at > datetime.now(timezone.utc).replace(tzinfo=None) + _FUTURE_TOLERANCE:
        return None

    return posted_at


def post_url_to_posted_at(post_url: str) -> Optional[datetime]:
    return shortcode_to_datetime(extract_shortcode(post_url))


# Age filter for refresh and learning. 1 dropped 960 of 1,061 posts on an every-other-day cron, so a plain run found
# no ideas (2026-12-02); the nightly runner passes the same 3.
DEFAULT_MAX_POST_AGE_DAYS = 3
# A profile with no learnings yet looks back this far, so a first run finds posts even from accounts that post weekly.
FIRST_RUN_MAX_POST_AGE_DAYS = 30
# A post older than this has settled: its views count toward the author's usual-views baseline.
SETTLED_AFTER_DAYS = 1


def is_recent_post_url(post_url: str, max_age_days: int = DEFAULT_MAX_POST_AGE_DAYS) -> bool:
    posted_at = post_url_to_posted_at(post_url)
    if posted_at is None:
        return True
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=max_age_days)
    return posted_at >= cutoff
