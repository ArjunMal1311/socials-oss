"""`./socials utils <profile> refresh [--max-profiles N] [--dry-run]`: scrape the profile's tracked accounts with
Apify's instagram-profile-scraper (REST, one run, the key with credit left) and load the new posts, i.e. the
refresh stage as one command. Who is fetched: InstagramTargetsStorage.get_fetch_list. The nightly runner calls
this for every account that needs ideas. Exit codes: 0 ok, 1 profile or targets missing, 2 no Apify credit,
3 the Apify run failed.
"""
import argparse
import os
import sys
from argparse import Namespace
from datetime import datetime

from dotenv import load_dotenv

from socials.apify import apify_runs as ar
from socials.db.storage_factory import get_storage
from socials.pipeline.refresh.apify_ingest_utils import run_apify_refresh
from socials.utils.instagram_shortcode import DEFAULT_MAX_POST_AGE_DAYS
from socials.db.learning import default_post_age_days
from socials.utils.logger_util import _log as log
from socials.utils.paths import get_project_root, initialize_directories

DEFAULT_MAX_PROFILES = 100
WAIT_S = 20 * 60
EST_COST_PER_PROFILE_USD = 0.0023  # about $2.30 per 1000 profiles


def fetch_limit(config: dict) -> int:
    """How many accounts one refresh fetches: the profile's properties.global.max_active_targets, else the default."""
    value = (((config or {}).get("properties") or {}).get("global") or {}).get("max_active_targets")
    return value if isinstance(value, int) and value > 0 else DEFAULT_MAX_PROFILES


def fetch_profiles_dataset(usernames: list, folder: str) -> str:
    """Run Apify's profile scraper on these accounts (each comes back with its latest posts) and download the
    dataset under tmp/refresh/<folder>/. Returns the file path. Raises RuntimeError when there is no key or
    credit, or the run fails."""
    if not ar.get_token():
        raise RuntimeError("APIFY_TOKEN missing or out of credit (see `python -m socials.apify.apify_runs credits`)")
    run = ar.start_run(ar.PROFILE_SCRAPER, {"usernames": [f"https://www.instagram.com/{u}/" for u in usernames]},
                       max_items=len(usernames))
    run = ar.wait_for_run(run["id"], WAIT_S, poll_s=10)
    if run.get("status") != "SUCCEEDED":
        if run.get("status") not in ar.TERMINAL:
            ar.abort_run(run["id"])
        raise RuntimeError(f"Apify run {run['id']} ended as {run.get('status')}")
    out_dir = os.path.join(get_project_root(), "tmp", "refresh", folder)
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"dataset-{datetime.now():%Y%m%d-%H%M%S}.json")
    ar.download_dataset(run["defaultDatasetId"], out)
    return out


def main() -> None:
    load_dotenv()
    initialize_directories()
    p = argparse.ArgumentParser(description="Scrape a profile's tracked accounts with Apify and load the new posts")
    p.add_argument("profile")
    p.add_argument("--max-profiles", type=int, default=None, help=f"Most accounts to fetch (default: the profile's max_active_targets, else {DEFAULT_MAX_PROFILES})")
    p.add_argument("--max-post-age-days", type=int, default=None,
                   help=f"Don't push posts older than this many days (default {DEFAULT_MAX_POST_AGE_DAYS}; "
                        "30 while the profile has no learnings yet)")
    p.add_argument("--dry-run", action="store_true", help="Show who would be fetched and the estimated cost, start nothing")
    p.add_argument("--verbose", action="store_true")
    args = p.parse_args()
    if args.max_post_age_days is None:
        args.max_post_age_days = default_post_age_days(args.profile, args.verbose)
        if args.max_post_age_days != DEFAULT_MAX_POST_AGE_DAYS:
            print(f"[refresh] first run for {args.profile}: keeping posts from the last {args.max_post_age_days} days")

    scouter = get_storage("instagram", args.profile, "scouter", args.verbose)
    config = scouter.get_profile_config(args.profile, args.verbose) if scouter else None
    if not config:
        log(f"[refresh] profile '{args.profile}' not found.", True, is_error=True)
        sys.exit(1)
    targets = get_storage("instagram", args.profile, "targets", args.verbose)
    names = targets.get_fetch_list(args.max_profiles or fetch_limit(config), verbose=args.verbose)
    if not names:
        log(f"[refresh] {args.profile}: no tracked accounts to fetch. Find some: "
            f'socials utils {args.profile} targets find "<what your niche posts>"', True, is_error=True)
        sys.exit(1)
    estimate = round(len(names) * EST_COST_PER_PROFILE_USD, 3)
    print(f"[refresh] {args.profile}: {len(names)} accounts, about ${estimate} of Apify credit: {', '.join(names[:12])}{' …' if len(names) > 12 else ''}")
    if args.dry_run:
        print("[refresh] dry run: nothing started.")
        return
    if not ar.get_token():
        log("[refresh] APIFY_TOKEN missing or out of credit (see `python -m socials.apify.apify_runs credits`); nothing started.", True, is_error=True)
        sys.exit(2)

    actor_input = {"usernames": [f"https://www.instagram.com/{u}/" for u in names]}
    run = ar.start_run(ar.PROFILE_SCRAPER, actor_input, max_items=len(names))
    print(f"[refresh] started Apify run {run['id']}, waiting (up to {WAIT_S // 60} min)…", flush=True)
    run = ar.wait_for_run(run["id"], WAIT_S, poll_s=15)
    if run.get("status") != "SUCCEEDED":
        if run.get("status") not in ar.TERMINAL:
            ar.abort_run(run["id"])
        log(f"[refresh] Apify run {run['id']} ended as {run.get('status')}; nothing loaded.", True, is_error=True)
        sys.exit(3)

    out_dir = os.path.join(get_project_root(), "tmp", "refresh", args.profile)
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"dataset-{datetime.now():%Y%m%d-%H%M%S}.json")
    count = ar.download_dataset(run["defaultDatasetId"], out)
    print(f"[refresh] downloaded {count} profiles to {out}")

    run_apify_refresh(Namespace(profile=args.profile, from_file=out, max_post_age_days=args.max_post_age_days,
                                dry_run=False, verbose=args.verbose), config)


if __name__ == "__main__":
    main()
