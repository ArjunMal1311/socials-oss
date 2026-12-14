from datetime import datetime, timedelta, timezone

from socials.pipeline.ideas.learning_fetcher import _rank_by_engagement
from socials.pipeline.refresh.apify_ingest_utils import views_baseline, views_multiple

NOW = datetime(2026, 10, 9, tzinfo=timezone.utc)
SETTLED_BEFORE = NOW - timedelta(days=4)


def _post(days_ago, views):
    return {"timestamp": (NOW - timedelta(days=days_ago)).isoformat().replace("+00:00", "Z"),
            "videoViewCount": views}


def test_baseline_is_median_of_settled_posts_only():
    posts = [_post(1, 90_000), _post(2, 50_000),
             _post(6, 1_000), _post(8, 2_000), _post(9, 3_000), _post(12, 400_000)]
    assert views_baseline(posts, SETTLED_BEFORE) == 2_500.0


def test_baseline_needs_three_settled_posts():
    posts = [_post(1, 9_000), _post(6, 1_000), _post(8, 2_000)]
    assert views_baseline(posts, SETTLED_BEFORE) is None


def test_baseline_skips_posts_without_views():
    posts = [_post(6, 1_000), _post(7, None), _post(8, 2_000), {"videoViewCount": 5_000}, _post(9, 3_000)]
    assert views_baseline(posts, SETTLED_BEFORE) == 2_000.0


def test_views_multiple():
    assert views_multiple(_post(1, 9_000), 3_000.0) == 3.0
    assert views_multiple(_post(1, None), 3_000.0) is None
    assert views_multiple(_post(1, 9_000), None) is None
    assert views_multiple({"videoPlayCount": 1_500}, 3_000.0) == 0.5


def test_reach_leads_and_engagement_is_the_fallback():
    items = [
        {"id": "liked", "score": 0.9, "viewsMultiple": 0.4},
        {"id": "sent", "score": 0.1, "viewsMultiple": 6.0},
        {"id": "old", "score": 0.5, "viewsMultiple": None},
        {"id": "blank", "score": None, "viewsMultiple": None},
    ]
    _rank_by_engagement(items)
    assert [i["id"] for i in items] == ["sent", "old", "liked", "blank"]
    assert items[0]["reachPercentile"] == 100
    assert items[1]["reachPercentile"] is None and items[1]["engagementPercentile"] == 50
