import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from socials.pipeline.refresh.apify_ingest_utils import run_apify_refresh


def _post(slug, likes):
    stamp = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat().replace("+00:00", "Z")
    return {"url": f"https://www.instagram.com/p/{slug}/", "caption": "c", "timestamp": stamp, "type": "Video",
            "videoUrl": "https://cdn.example/v.mp4", "likesCount": likes, "commentsCount": 1}


def _refresh(tmp_path, profile_config):
    dataset = [{"username": "a", "followersCount": 150000, "latestPosts": [
        _post("BIG", 26000), _post("EDGE", 5000), _post("SMALL", 4999), _post("TINY", 12), _post("HIDDEN", -1),
    ]}]
    path = tmp_path / "dataset.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")

    targets = MagicMock()
    targets.get_active_targets.return_value = ["a"]
    posts = MagicMock()
    posts.get_all_scouted_urls.return_value = []
    posts.push_content.return_value = True

    args = SimpleNamespace(profile="p", verbose=False, from_file=str(path), max_post_age_days=60,
                           dry_run=False)
    with patch("socials.pipeline.refresh.apify_ingest_utils.get_storage",
               side_effect=lambda platform, profile, kind, verbose=False: targets if kind == "targets" else posts):
        run_apify_refresh(args, profile_config)
    pushed = posts.push_content.call_args[0][0] if posts.push_content.called else []
    return sorted(p["post_url"].rsplit("/", 2)[-2] for p in pushed)


def test_min_post_likes_drops_weak_and_hidden_like_posts(tmp_path):
    config = {"properties": {"global": {"min_post_likes": 5000}}}
    assert _refresh(tmp_path, config) == ["BIG", "EDGE"]


def test_without_the_setting_the_default_top_content_bar_applies(tmp_path):
    # default bar: 1,000+ likes (no reach data in this dataset), so TINY and HIDDEN are not stored
    assert _refresh(tmp_path, {}) == ["BIG", "EDGE", "SMALL"]
