"""The demo's stand-ins: shortcodes decode to the date they were made for, the dataset clears the refresh bar
the right way, and the demo model's answers pass the real idea and script checks."""
import json
import random
from datetime import datetime, timedelta, timezone

from socials.ai.media import Text
from socials.ai.providers.demo import DemoProvider, IDEAS_MARK, LEARN_MARK
from socials.demo.__main__ import build_dataset, shortcode_for
from socials.demo.data import STRONG_POSTS
from socials.pipeline.ideas import checks
from socials.pipeline.ideas.idea_generator import map_ranked_ideas
from socials.pipeline.ideas.share_reason import share_problems
from socials.pipeline.refresh.apify_ingest_utils import views_baseline, views_multiple
from socials.utils.instagram_shortcode import shortcode_to_datetime


def test_shortcode_decodes_to_its_date():
    when = datetime(2026, 12, 1, 10, 30, tzinfo=timezone.utc)
    decoded = shortcode_to_datetime(shortcode_for(when, random.Random(1)))
    assert abs(decoded - when.replace(tzinfo=None)) < timedelta(seconds=1)


def test_dataset_has_exactly_the_strong_posts_above_twice_usual_views():
    now = datetime.now(timezone.utc)
    strong = 0
    for profile in build_dataset(now):
        base = views_baseline(profile["latestPosts"], now - timedelta(days=1))
        strong += sum(1 for p in profile["latestPosts"] if (views_multiple(p, base) or 0) >= 2)
    assert strong == len(STRONG_POSTS)


def _ask(prompt):
    text, _ = DemoProvider(None).complete([Text(prompt)])
    return json.loads(text)


def test_learning_answer_has_breakdown_for_video_posts():
    post = STRONG_POSTS[0]
    out = _ask(f"{LEARN_MARK}\n... video_breakdown ...\nContext/Caption from post:\n{post['caption']}")
    assert out["short_explanation"] == post["lesson"]
    assert out["video_breakdown"]["hook"]["first_3s_spoken"] == post["hook_spoken"]


def test_idea_answers_pass_the_real_checks():
    learnings = [{"id": f"id-{i}", "caption": p["caption"]} for i, p in enumerate(STRONG_POSTS)]
    ranked = _ask(f"system\n\n{IDEAS_MARK}\n{json.dumps(learnings)}")["rankedIdeas"]
    rows = map_ranked_ideas(ranked, "demo", {l["id"] for l in learnings})
    kept = checks.check_ideas(rows, {l["id"]: l["caption"] for l in learnings}, [])
    assert len(kept) == len(STRONG_POSTS)


def test_script_answer_has_a_passing_share_block():
    from socials.ai.providers.demo import SCRIPT_MARK
    from socials.pipeline.script.script_generator import _spoken_text
    out = _ask(f"{SCRIPT_MARK}\n{STRONG_POSTS[2]['idea']['coreTopic']}")
    assert share_problems(out["share"], _spoken_text(out)) == []
