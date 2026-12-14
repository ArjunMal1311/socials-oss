from socials.pipeline.ideas.learning_fetcher import _rank_by_engagement
from socials.pipeline.prompts.ideas import build_prompt
from socials.pipeline.learn.instagram_learning import _is_video_post


def test_rank_by_engagement_orders_strongest_first_and_unknowns_last():
    items = [{"id": "a", "score": 0.2}, {"id": "b", "score": None}, {"id": "c", "score": 0.9}, {"id": "d", "score": 0.5}]
    _rank_by_engagement(items)
    assert [i["id"] for i in items] == ["c", "d", "a", "b"]
    assert items[0]["engagementPercentile"] == 100
    assert items[2]["engagementPercentile"] == 0
    assert items[3]["engagementPercentile"] is None


def test_is_video_post_uses_media_not_just_url():
    assert _is_video_post({"video_urls": ["https://cdn/x.mp4"]}, "https://www.instagram.com/p/ABC/")
    assert _is_video_post({"video_urls": '["https://cdn/x.mp4"]'}, "https://www.instagram.com/p/ABC/")
    assert _is_video_post({}, "https://www.instagram.com/reel/ABC/")
    assert not _is_video_post({"video_urls": [], "image_urls": ["i.jpg"]}, "https://www.instagram.com/p/ABC/")
    assert not _is_video_post({"video_urls": "[]"}, "https://www.instagram.com/p/ABC/")


def test_prompt_shows_picked_ideas_and_engagement_rule():
    ctx = {"identity": {"niche": "AI tools"}}
    prompt = build_prompt(ctx, [{"core_topic": "ECC harness", "reframed": "A month running ECC daily"}])
    assert "ECC harness: A month running ECC daily" in prompt
    assert "engagementPercentile" in prompt
    assert "none yet" in build_prompt(ctx, None)
