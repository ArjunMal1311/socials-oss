"""`./socials utils <profile> learning`: learn from the profile's pending target posts. Flags: --limit N,
--max-post-age-days N (0 disables the age filter), --backfill-missing-cdn.
"""
import sys, argparse
from dotenv import load_dotenv


from socials.utils.logger_util import _log as log
from socials.utils.paths import initialize_directories
from socials.db.storage_factory import get_storage
from socials.pipeline.learn.instagram_learning import process_instagram_learning, DEFAULT_MAX_POST_AGE_DAYS
from socials.utils.source_quality import bar_from_config

def main():
    """Parse the flags and run the learning stage (or the CDN-link backfill) for the profile."""
    load_dotenv()
    initialize_directories()

    parser = argparse.ArgumentParser(description="Instagram Learning Utility")
    parser.add_argument("profile", type=str, help="Profile name to use")
    parser.add_argument("--backfill-missing-cdn", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--max-post-age-days", type=int, default=None,
                         help=f"Skip target posts older than this many days (default {DEFAULT_MAX_POST_AGE_DAYS}; 30 while "
                              "the profile has no learnings yet). Pass 0 to disable.")

    args = parser.parse_args()
    if args.max_post_age_days is None:
        from socials.db.learning import default_post_age_days
        args.max_post_age_days = default_post_age_days(args.profile)
    profile_name = args.profile

    scouter_storage = get_storage('instagram', profile_name, 'scouter', False)
    profile_config = scouter_storage.get_profile_config(profile_name, False) if scouter_storage else None

    if not profile_config:
        log(f"Profile '{profile_name}' not found in the creators table.", True, is_error=True); sys.exit(1)

    global_props = profile_config.get('properties', {}).get('global', {})
    verbose = global_props.get('verbose', False)
    model_name = None  # provider and model come from LLM_* / LEARN_* env
    learning_prompt = profile_config.get('prompts', {}).get('learning_prompt')

    if not learning_prompt:
        log(f"No 'learning_prompt' found for profile '{profile_name}' in the database.", verbose, is_error=True); sys.exit(1)

    storage = get_storage('instagram', profile_name, 'learning', verbose)
    if not storage:
        log("Failed to initialize Instagram Learning Storage.", verbose, is_error=True); sys.exit(1)

    posts_storage = get_storage('instagram', profile_name, 'posts', verbose)

    if args.backfill_missing_cdn:
        if not hasattr(storage, "backfill_missing_cdn_links"):
            log("Storage does not support CDN backfill.", verbose, is_error=True); sys.exit(1)
        stats = storage.backfill_missing_cdn_links(verbose=verbose, limit=args.limit)
        log(f"CDN backfill finished. Checked: {stats['checked']}, updated: {stats['updated']}, failed: {stats['failed']}", True)
        return

    targets_storage = get_storage('instagram', profile_name, 'targets', verbose)
    target_profiles = targets_storage.get_active_targets(verbose) if targets_storage else []

    if not target_profiles:
        scout_config = profile_config.get('properties', {}).get('platform', {}).get('instagram', {}).get('scout', {})
        target_profiles = scout_config.get('profiles_scout', {}).get('target_profiles', [])

    if not target_profiles:
        log("No target profiles found in creator_targets.", verbose, is_error=True); sys.exit(1)

    platform_props = profile_config.get('properties', {}).get('platform', {}).get('instagram', {})
    video_props = platform_props.get('videos', {})

    log(f"Starting Instagram Learning Utility for profile '{profile_name}'", verbose)
    attempted, stored = process_instagram_learning(
        profile_name=profile_name,
        target_profiles=target_profiles,
        learning_prompt=learning_prompt,
        model_name=model_name,
        storage=storage,
        video_props=video_props,
        verbose=verbose,
        posts_storage=posts_storage,
        limit=args.limit,
        max_post_age_days=args.max_post_age_days if args.max_post_age_days > 0 else None,
        bar=bar_from_config(profile_config),
    )
    if attempted and not stored:
        log(f"All {attempted} posts failed to produce a learning.", verbose, is_error=True); sys.exit(1)
    log("Learning Utility completed successfully.", verbose)

if __name__ == "__main__":
    main()
