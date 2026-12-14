"""The bar a target post must clear to count as top content, so no AI call is spent learning from it and no idea is
built on it when it did not perform.

A post clears the bar when its likes reach `min_likes`, or when it outran its author's own median views by
`min_multiple` and has at least `REACH_PATH_MIN_LIKES` likes (so 1.5x of a tiny account's 100 views is not "top").
A profile that sets `properties.global.min_post_likes` itself gets a strict bar: likes must reach that number and
reach does not substitute. `properties.global.min_reach_multiple` changes the 1.5x. `properties.global.min_post_views` adds a views floor on top
(e.g. your own grid reels' median, so no source is weaker than what you already post).
"""
from dataclasses import dataclass
from typing import Any, Dict, Optional

DEFAULT_MIN_LIKES = 1000
DEFAULT_MIN_MULTIPLE = 1.5
REACH_PATH_MIN_LIKES = 200
# Likes hidden by the author (stored as -1) or not scraped: judge the post by its views instead.
HIDDEN_LIKES_MIN_VIEWS = 20_000
HIDDEN_LIKES_REACH_MIN_VIEWS = 5_000

# SQL that gives a post (alias p) a reach figure: the stored views_multiple, else its views over its author's median
# views across the posts we hold (needs 3). Join AUTHOR_MEDIAN_JOIN, then select REACH_SQL.
AUTHOR_MEDIAN_JOIN = (
    "LEFT JOIN (SELECT author_handle, percentile_cont(0.5) WITHIN GROUP (ORDER BY num_of_views) AS med "
    "FROM posts WHERE num_of_views > 0 GROUP BY author_handle HAVING count(*) >= 3) am ON am.author_handle = p.author_handle"
)
REACH_SQL = ("COALESCE(p.views_multiple, CASE WHEN p.num_of_views > 0 "
             "THEN ROUND((p.num_of_views / NULLIF(am.med, 0))::numeric, 2)::real END)")


@dataclass(frozen=True)
class Bar:
    min_likes: int = DEFAULT_MIN_LIKES
    min_multiple: float = DEFAULT_MIN_MULTIPLE
    strict: bool = False
    min_views: int = 0   # properties.global.min_post_views: a known view count below this is never top content

    def describe(self) -> str:
        views = f"; every source needs {self.min_views:,}+ views" if self.min_views else ""
        if self.strict:
            return f"at least {self.min_likes:,} likes{views}"
        return (f"at least {self.min_likes:,} likes, or {self.min_multiple:g}x the author's usual views "
                f"with {REACH_PATH_MIN_LIKES}+ likes; with likes hidden, {HIDDEN_LIKES_MIN_VIEWS:,}+ views or "
                f"{self.min_multiple:g}x usual with {HIDDEN_LIKES_REACH_MIN_VIEWS:,}+ views{views}")


def _number(value: Any) -> Optional[float]:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0 else None


def bar_from_config(profile_config: Optional[Dict[str, Any]]) -> Bar:
    props = (((profile_config or {}).get("properties") or {}).get("global") or {})
    likes = props.get("min_post_likes")
    multiple = props.get("min_reach_multiple")
    multiple = float(multiple) if isinstance(multiple, (int, float)) and multiple > 0 else DEFAULT_MIN_MULTIPLE
    views = props.get("min_post_views")
    views = views if isinstance(views, int) and views > 0 else 0
    if isinstance(likes, int) and likes > 0:
        return Bar(min_likes=likes, min_multiple=multiple, strict=True, min_views=views)
    return Bar(min_multiple=multiple, min_views=views)


def clears(bar: Bar, likes: Any, multiple: Any = None, views: Any = None) -> bool:
    """True when a post with these likes (None or negative = hidden), reach multiple (None = unknown) and views is top
    content. Hidden likes fall back to views, except on a strict bar (the profile asked for a likes floor). A profile's
    min_views is on top of that: a post with known views under it never clears.
    """
    n_views = _number(views)
    if bar.min_views and n_views is not None and n_views < bar.min_views:
        return False
    return _clears_by_likes_or_reach(bar, _number(likes), _number(multiple), n_views)


def _clears_by_likes_or_reach(bar: Bar, n_likes, n_multiple, n_views) -> bool:
    if n_likes is None:
        if bar.strict or n_views is None:
            return False
        return n_views >= HIDDEN_LIKES_MIN_VIEWS or (
            n_multiple is not None and n_multiple >= bar.min_multiple and n_views >= HIDDEN_LIKES_REACH_MIN_VIEWS)
    if n_likes >= bar.min_likes:
        return True
    if bar.strict:
        return False
    return n_multiple is not None and n_multiple >= bar.min_multiple and n_likes >= REACH_PATH_MIN_LIKES
