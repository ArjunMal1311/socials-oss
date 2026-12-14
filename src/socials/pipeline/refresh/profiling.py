"""Command-line entry for `./socials utils <profile> profiling apify-refresh --from-file <dataset.json>`."""
import sys
import argparse

from dotenv import load_dotenv

from socials.db.storage_factory import get_storage

from socials.utils.paths import initialize_directories
from socials.utils.logger_util import _log as log

from socials.pipeline.refresh.apify_ingest_utils import run_apify_refresh
from socials.utils.instagram_shortcode import DEFAULT_MAX_POST_AGE_DAYS


def main():
    """Parse the command and run the Apify refresh for the profile."""
    load_dotenv()
    initialize_directories()

    parser = argparse.ArgumentParser(description="Instagram Profiling Utility")
    parser.add_argument("profile", type=str, help="Profile name from profiles.py")
    parser.add_argument("command", choices=["apify-refresh"], help="Command to run")
    parser.add_argument("--from-file", dest="from_file", default=None, help="Path to an Apify instagram-profile-scraper dataset JSON")
    parser.add_argument("--max-post-age-days", dest="max_post_age_days", type=int, default=DEFAULT_MAX_POST_AGE_DAYS, help=f"Don't push posts older than this many days (default {DEFAULT_MAX_POST_AGE_DAYS}, matches the learning stage's own cutoff). Pass a very large number to effectively disable — 0 does NOT disable, it means 'only posts from right now'")
    parser.add_argument("--dry-run", dest="dry_run", action="store_true", help="Report what would be pushed, then exit without writing anything")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")

    args = parser.parse_args()

    scouter_storage = get_storage('instagram', args.profile, 'scouter', args.verbose)
    profile_config = scouter_storage.get_profile_config(args.profile, args.verbose) if scouter_storage else None

    if not profile_config:
        log(f"Profile '{args.profile}' not found in the creators table.", True, is_error=True)
        sys.exit(1)

    if args.command == "apify-refresh":
        run_apify_refresh(args, profile_config)


if __name__ == "__main__":
    main()
