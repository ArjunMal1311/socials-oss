"""`socials demo`: the whole loop on made-up data, no keys needed (only the database).

    refresh (a generated Apify-style dataset) -> learning -> ideas -> one script

Every step is the real code; only the model answers (socials.ai.providers.demo) and the Apify dataset are
stand-ins. Safe to run again: steps that already happened report that there is nothing new to do.
"""
import json
import os
import random
import runpy
import sys
from argparse import Namespace
from datetime import datetime, timedelta, timezone

import yaml

from socials.db.ideas import InstagramIdeasStorage
from socials.db.init_db import init_db
from socials.db.scouter import InstagramScouterStorage
from socials.db.scripts import InstagramScriptsStorage
from socials.demo.data import ACCOUNTS, PROFILE_YAML, STRONG_POSTS
from socials.pipeline.context.profile_file import apply_profile, load_profile_file
from socials.utils.instagram_shortcode import ALPHABET, EPOCH_MS, TIMESTAMP_SHIFT
from socials.utils.paths import get_base_dir

SLUG = "demo"


def shortcode_for(posted_at: datetime, rng: random.Random) -> str:
    """An Instagram-style shortcode that decodes to posted_at (the date lives in the media id's high bits)."""
    media_id = ((int(posted_at.timestamp() * 1000) - EPOCH_MS) << TIMESTAMP_SHIFT) | rng.getrandbits(TIMESTAMP_SHIFT)
    out = ""
    while media_id:
        media_id, r = divmod(media_id, 64)
        out = ALPHABET[r] + out
    return out


def _post(username: str, posted_at: datetime, views: int, caption: str, rng: random.Random) -> dict:
    code = shortcode_for(posted_at, rng)
    return {
        "url": f"https://www.instagram.com/reel/{code}/", "type": "Video", "caption": caption,
        "videoUrl": f"https://demo.invalid/{code}.mp4", "displayUrl": f"https://demo.invalid/{code}.jpg",
        "likesCount": views // 25, "commentsCount": views // 400, "videoViewCount": views,
        "timestamp": posted_at.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
    }


def build_dataset(now: datetime) -> list:
    """Apify instagram-profile-scraper output for the demo accounts: a week of ordinary posts (their usual
    views), one fresh ordinary post, and the fresh posts that beat their usual views. Dates hang off the start
    of the day, so running the demo again the same day finds the same posts (nothing new to learn)."""
    rng = random.Random(7)
    now = now.replace(hour=0, minute=0, second=0, microsecond=0)
    dataset = []
    for username, acct in ACCOUNTS.items():
        posts = [_post(username, now - timedelta(days=4 + d, hours=3), int(acct["usual_views"] * rng.uniform(0.8, 1.2)),
                       f"Dev tip number {d + 1}", rng) for d in range(6)]
        posts.append(_post(username, now - timedelta(hours=6), acct["usual_views"], "Another everyday tip", rng))
        for i, sp in enumerate(p for p in STRONG_POSTS if p["account"] == username):
            posts.append(_post(username, now - timedelta(hours=12 + i), sp["views"], sp["caption"], rng))
        dataset.append({"username": username, "followersCount": acct["followers"], "latestPosts": posts})
    return dataset


def run_cli(module: str, *args: str) -> int:
    """Run a command module as `socials` would; returns its exit code."""
    saved = sys.argv
    sys.argv = [module, *args]
    try:
        runpy.run_module(module, run_name="__main__", alter_sys=True)
        return 0
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    finally:
        sys.argv = saved


def step(title: str) -> None:
    print(f"\n=== {title} ===", flush=True)


def main() -> None:
    os.environ["SOCIALS_DEMO"] = "1"          # model answers come from socials.demo.data
    step("1/5 database")
    try:
        tables = init_db()
    except ConnectionError as e:
        print(f"demo stopped: {e}\nTo use the local file instead, remove POSTGRES_DB from .env.")
        sys.exit(1)
    except RuntimeError as e:
        print(f"demo stopped: {e}")
        sys.exit(1)
    print(f"{len(tables)} tables ready")

    step("2/5 profile")
    profile_dir = os.path.join(get_base_dir(), "demo")
    os.makedirs(profile_dir, exist_ok=True)
    profile_path = os.path.join(profile_dir, "demo.yaml")
    with open(profile_path, "w", encoding="utf-8") as f:
        f.write(PROFILE_YAML)
    apply_profile(load_profile_file(profile_path))
    print(f"profile '{SLUG}' (niche: {yaml.safe_load(PROFILE_YAML)['creator_context']['identity']['niche']}), "
          f"learning from {', '.join(ACCOUNTS)}")

    step("3/5 refresh: load the accounts' posts, keep the ones that beat their usual views")
    dataset_path = os.path.join(profile_dir, "dataset.json")
    with open(dataset_path, "w", encoding="utf-8") as f:
        json.dump(build_dataset(datetime.now(timezone.utc)), f)
    from socials.pipeline.refresh.apify_ingest_utils import run_apify_refresh
    config = InstagramScouterStorage(SLUG).get_profile_config(SLUG)
    run_apify_refresh(Namespace(profile=SLUG, from_file=dataset_path, max_post_age_days=3, dry_run=False,
                                verbose=False), config)

    step("4/5 learning + ideas")
    run_cli("socials.pipeline.learn.learning", SLUG)
    from socials.pipeline.ideas.idea_generator import run_idea_generator
    run_idea_generator(SLUG)

    step("5/5 script for the top idea")
    ideas = [i for i in InstagramIdeasStorage(SLUG).get_ideas(SLUG) if not i.get("deleted_at")]
    ideas.sort(key=lambda i: (-(i.get("total_score") or 0), str(i.get("core_topic"))))
    scripts = InstagramScriptsStorage()
    if ideas and not scripts.get_script_by_idea(str(ideas[0]["id"])):
        from socials.pipeline.script.script_generator import run_script_generator
        run_script_generator(str(ideas[0]["id"]))

    print("\n=== result ===")
    if not ideas:
        print("no ideas were made; see the log above")
        sys.exit(1)
    for idea in ideas:
        print(f"idea  {str(idea['id'])[:8]}  {idea.get('core_topic')}")
    from socials.pipeline.script.show import script_text
    script = scripts.get_script_by_idea(str(ideas[0]["id"]))
    if script:
        print(f"\nscript for {str(ideas[0]['id'])[:8]}:\n{script_text(script)}")
    print("\nNext: copy profiles/example.yaml to profiles/my-niche.yaml, describe your niche, and put APIFY_TOKEN in .env\n"
          "(a model key only if you don't use agent mode), then\n"
          "  uv run socials profile apply profiles/my-niche.yaml\n  uv run socials utils my-niche refresh --dry-run")
    print("socials demo ok")


if __name__ == "__main__":
    main()
