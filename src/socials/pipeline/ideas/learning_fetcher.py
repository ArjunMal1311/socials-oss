"""Gets the learnings the idea stage should rank and trims them to the fields the ranking prompt needs."""
import json
from typing import List, Dict, Any
from socials.db.postgres_util import get_postgres_connection
from socials.db.learning import fetch_unreviewed_learnings
from socials.utils.logger_util import _log as log


def _decode(val):
    if isinstance(val, str):
        try:
            return json.loads(val)
        except (json.JSONDecodeError, TypeError):
            return None
    return val


_SELECTOR_TOOL_KEYS = ("tool", "description", "relevance_tier")


def format_learning_for_selector(row: Dict[str, Any]) -> Dict[str, Any]:
    """One learning row as the compact dict the ranking prompt reads (tool data cut to the keys the selector
    uses).
    """
    tool_data = _decode(row.get("tool_data"))
    if isinstance(tool_data, dict):
        tool_data = {k: v for k, v in tool_data.items() if k in _SELECTOR_TOOL_KEYS}

    return {
        "id": str(row.get("id", "")),
        "profile_slug": row.get("profile_slug", ""),
        "post_url": row.get("post_url", ""),
        "caption": row.get("caption", ""),
        "followers": row.get("followers", -1),
        "sourceLikes": row.get("source_likes"),
        "score": row.get("score") if (row.get("score") is not None and row.get("score") != -1) else None,
        "viewsMultiple": row.get("views_multiple"),
        "short_explanation": row.get("short_explanation", ""),
        "tool_data": tool_data,
        "approved": row.get("approved", False),
    }


def _percentiles(items: List[Dict[str, Any]], key: str, out: str) -> None:
    values = sorted(i[key] for i in items if i.get(key) is not None)
    n = len(values)
    for item in items:
        v = item.get(key)
        item[out] = None if v is None or n == 0 else round(100 * sum(1 for x in values if x < v) / max(n - 1, 1))


def _rank_by_engagement(items: List[Dict[str, Any]]) -> None:
    _percentiles(items, "score", "engagementPercentile")
    _percentiles(items, "viewsMultiple", "reachPercentile")

    def rank(i):
        p = i["reachPercentile"] if i.get("reachPercentile") is not None else i["engagementPercentile"]
        return (p is None, -(p or 0))

    items.sort(key=rank)


def _bar_for(profile_slug: str, verbose: bool):
    """The profile's top-content bar (its properties.global, else the default)."""
    from socials.db.scouter import InstagramScouterStorage
    from socials.utils.source_quality import bar_from_config
    try:
        return bar_from_config(InstagramScouterStorage(profile_slug).get_profile_config(profile_slug, verbose))
    except Exception as e:
        log(f"Could not read {profile_slug}'s config for the top-content bar ({e}); using the default.", verbose, is_warning=True)
        return bar_from_config(None)


def fetch_recent_unprocessed_learnings(profile_slug: str, verbose: bool = False) -> List[Dict[str, Any]]:
    """This creator's unreviewed learnings from recently scraped target posts, formatted for the selector,
    ordered by reach (views multiple), falling back to engagement.
    """
    try:
        conn = get_postgres_connection(verbose)
        if not conn:
            return []

        results = fetch_unreviewed_learnings(conn, profile_slug, verbose=verbose, bar=_bar_for(profile_slug, verbose))
        conn.close()

        formatted_results = [format_learning_for_selector(r) for r in results]
        _rank_by_engagement(formatted_results)

        log(f"Fetched {len(formatted_results)} unreviewed learnings for {profile_slug}", verbose)
        return formatted_results

    except Exception as e:
        log(f"Failed to fetch learnings for {profile_slug}: {e}", verbose, is_error=True)
        return []
