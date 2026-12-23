import json
from datetime import datetime, timedelta, timezone

from socials.reels.tracking import insights_sync, reel_log

AUTH = {"token": "t", "user_id": "1"}


def _ts(days_ago: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%S+0000")


def _fake_graph(media, insights):
    def graph_get(auth, path, params=None):
        if path.endswith("/media"):
            return {"data": media}
        mid = path.split("/")[0]
        return {"data": [{"name": k, "values": [{"value": v}]} for k, v in insights[mid].items()]}
    return graph_get


def test_to_row_fields_converts_units_and_derives_hold():
    fields = insights_sync.to_row_fields({"views": 1251, "saved": 20, "shares": 11, "reels_skip_rate": 62.9,
                                          "ig_reels_avg_watch_time": 5761})
    assert fields == {"views": 1251, "saves": 20, "shares": 11, "skip_rate": 62.9,
                      "three_sec_hold_pct": 37.1, "avg_watch_sec": 5.8}


def test_sync_updates_existing_row_by_shortcode_and_keeps_typed_fields(tmp_path, monkeypatch):
    log = tmp_path / "reels.jsonl"
    log.write_text(json.dumps({"post_url": "https://www.instagram.com/p/AAA111/", "label": "mine",
                               "style": "talking_head", "follows": 7}) + "\n")
    media = [{"id": "m1", "permalink": "https://www.instagram.com/reel/AAA111/", "timestamp": _ts(3),
              "media_product_type": "REELS"}]
    monkeypatch.setattr(insights_sync, "load_token", lambda profile: AUTH)
    monkeypatch.setattr(insights_sync, "graph_get",
                        _fake_graph(media, {"m1": {"views": 500, "saved": 4, "reels_skip_rate": 40.0}}))
    result = insights_sync.sync("my-niche", str(log))
    rows = [json.loads(line) for line in log.read_text().splitlines()]
    assert result == {"updated": 1, "added": 0, "skipped": 0}
    assert len(rows) == 1
    assert rows[0]["post_url"] == "https://www.instagram.com/p/AAA111/"
    assert rows[0]["views"] == 500 and rows[0]["saves"] == 4 and rows[0]["three_sec_hold_pct"] == 60.0
    assert rows[0]["style"] == "talking_head" and rows[0]["follows"] == 7 and rows[0]["label"] == "mine"


def test_sync_adds_recent_reels_and_skips_old_unknown_ones(tmp_path, monkeypatch):
    log = tmp_path / "reels.jsonl"
    media = [
        {"id": "new", "permalink": "https://www.instagram.com/reel/NEW1/", "timestamp": _ts(2), "media_product_type": "REELS"},
        {"id": "old", "permalink": "https://www.instagram.com/reel/OLD1/", "timestamp": _ts(200), "media_product_type": "REELS"},
        {"id": "img", "permalink": "https://www.instagram.com/p/IMG1/", "timestamp": _ts(1), "media_product_type": "FEED"},
    ]
    monkeypatch.setattr(insights_sync, "load_token", lambda profile: AUTH)
    monkeypatch.setattr(insights_sync, "graph_get", _fake_graph(media, {"new": {"views": 90}, "old": {"views": 5}}))
    result = insights_sync.sync("my-niche", str(log), add_days=90)
    rows = reel_log.read_rows(str(log))
    assert result == {"updated": 0, "added": 1, "skipped": 1}
    assert [r["post_url"] for r in rows] == ["https://www.instagram.com/reel/NEW1/"]
    assert rows[0]["posted_on"] == _ts(2)[:10]


def test_fetch_insights_falls_back_to_one_metric_at_a_time(monkeypatch):
    def graph_get(auth, path, params=None):
        metric = params["metric"]
        if "," in metric:
            raise insights_sync.GraphError("set rejected")
        if metric == "likes":
            raise insights_sync.GraphError("not supported")
        return {"data": [{"name": metric, "values": [{"value": 3}]}]}

    monkeypatch.setattr(insights_sync, "graph_get", graph_get)
    out = insights_sync.fetch_insights(AUTH, "m1")
    assert out["views"] == 3 and "likes" not in out


def test_sync_keeps_caption_of_added_reel(tmp_path, monkeypatch):
    log = tmp_path / "reels.jsonl"
    media = [{"id": "new", "permalink": "https://www.instagram.com/reel/NEW2/", "timestamp": _ts(1),
              "media_product_type": "REELS", "caption": "Comment  PASTA\nfor the recipe"}]
    monkeypatch.setattr(insights_sync, "load_token", lambda profile: AUTH)
    monkeypatch.setattr(insights_sync, "graph_get", _fake_graph(media, {"new": {"views": 10}}))
    insights_sync.sync("my-niche", str(log), add_days=90)
    raw = [l for l in log.read_text().splitlines() if l.strip()]
    assert '"caption": "Comment PASTA for the recipe"' in raw[0]


def test_summary_keeps_typed_numbers_when_the_profile_has_no_token(monkeypatch):
    from socials.reels.publish import graph_publish
    from socials.reels.tracking import tracking
    monkeypatch.setattr(graph_publish, "configured", lambda profile: False)
    monkeypatch.setattr(insights_sync, "sync", lambda *a, **k: 1 / 0)
    tracking._sync_if_configured("my-niche", "x")   # no call, no error


def test_a_failed_sync_never_stops_the_summary(monkeypatch):
    from socials.reels.publish import graph_publish
    from socials.reels.tracking import tracking
    monkeypatch.setattr(graph_publish, "configured", lambda profile: True)
    monkeypatch.setattr(insights_sync, "sync", lambda *a, **k: 1 / 0)
    tracking._sync_if_configured("my-niche", "x")
