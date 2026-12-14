from socials.utils.source_quality import bar_from_config, clears
from socials.pipeline.learn import instagram_learning as il
from socials.pipeline.script import script_generator as sg


def test_default_bar_needs_likes_or_real_reach():
    bar = bar_from_config(None)
    assert clears(bar, 1500, None)
    assert not clears(bar, 47, None)                    # a median source post
    assert not clears(bar, -1, None)                    # hidden likes
    assert clears(bar, 250, 2.0)                        # outran its author's usual views
    assert not clears(bar, 5, 9.0)                      # a tiny account's noise is not top content
    assert not clears(bar, 800, 1.2)


def test_hidden_likes_are_judged_by_views():
    bar = bar_from_config(None)
    assert clears(bar, -1, None, 150_000)               # likes hidden, big views
    assert clears(bar, None, 2.0, 8_000)                # hidden, past its author's usual with real views
    assert not clears(bar, -1, None, 900)
    assert not clears(bar, -1, None, None)              # nothing to judge by
    strict = bar_from_config({"properties": {"global": {"min_post_likes": 5000}}})
    assert not clears(strict, -1, 9.0, 1_000_000)       # a likes floor stays a likes floor


def test_profile_min_post_likes_is_a_strict_floor():
    bar = bar_from_config({"properties": {"global": {"min_post_likes": 5000}}})
    assert bar.strict and bar.min_likes == 5000
    assert clears(bar, 5000, None)
    assert not clears(bar, 3000, 40.0)                  # reach does not substitute on a strict bar


def test_learning_prompt_asks_for_breakdown_on_video_posts_only(tmp_path):
    post = {"post_url": "https://www.instagram.com/reel/abc/", "caption": "c", "video_urls": ["https://cdn/x.mp4"]}
    ctx = il._prepare_post(post, "p", "BASE", None)
    assert "video_breakdown" in ctx["prompt"] and ctx["prompt"].startswith("BASE")
    image = il._prepare_post({"post_url": "https://www.instagram.com/p/abc/", "caption": "c", "image_urls": ["https://cdn/x.jpg"]}, "p", "BASE", None)
    assert "video_breakdown" not in image["prompt"]


def test_learning_item_keeps_the_breakdown():
    answer = '{"short_explanation": "s", "long_explanation": "l", "video_breakdown": {"format": "talking_head", "timeline": []}}'
    item = il._build_learning_item({"post": {"profile_name": "a"}, "post_url": "https://www.instagram.com/reel/abc/", "cdn_link": None,
                                    "caption": "", "media_path": None, "media_available": True}, answer)
    assert item["video_breakdown"] == {"format": "talking_head", "timeline": []}


def test_breakdown_renders_for_script_prompt_and_says_when_missing():
    text = sg._render_video_breakdown({"format": "talking_head", "duration_sec": 20, "hook": {"first_3s_visual": "face", "first_3s_spoken": "stop"},
                                       "timeline": [{"t": "0-2", "visual": "face full-frame", "spoken": "stop"}], "speech": {"words_per_second": 3},
                                       "editing": {"cut_count": 4}, "cta": {"t": "18", "line": "comment X", "mechanic": "keyword"}})
    assert "[0-2] face full-frame" in text and "3 words/s" in text
    assert "no shot-by-shot breakdown" in sg._render_video_breakdown(None)


def test_profile_views_floor_sits_on_top_of_the_other_rules():
    bar = bar_from_config({"properties": {"global": {"min_post_views": 5000}}})
    assert bar.min_views == 5000
    assert clears(bar, 1500, None, 9000)
    assert not clears(bar, 1500, None, 3000)             # enough likes, but fewer views than the own grid reels
    assert clears(bar, 1500, None, None)                 # views unknown: the other rules decide
    assert not clears(bar, -1, None, 4000)
