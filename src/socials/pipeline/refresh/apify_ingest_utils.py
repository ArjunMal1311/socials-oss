"""`profiling apify-refresh`: the nightly post refresh, with no browser. Reads an Apify instagram-profile-
scraper dataset, keeps the profiles this creator already tracks, and stores only their NEW posts that are
young enough to learn from. Never writes target accounts. See CLAUDE.md, 'profiling apify-refresh'.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from rich.console import Console
from rich.table import Table

from socials.db.storage_factory import get_storage
from socials.utils.logger_util import _log as log
from socials.utils.instagram_shortcode import DEFAULT_MAX_POST_AGE_DAYS, SETTLED_AFTER_DAYS
from socials.utils.source_quality import bar_from_config, clears

console = Console()

APIFY_POSTS_PER_FETCH = 10


def _parse_apify_timestamp(raw: Any) -> Optional[datetime]:
    if not raw or not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _post_media(post: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    if post.get("type") == "Video":
        video_url = post.get("videoUrl")
        return [], ([video_url] if video_url else [])
    images = post.get("images") or []
    if images:
        return images, []
    display_url = post.get("displayUrl")
    return ([display_url] if display_url else []), []


MIN_BASELINE_POSTS = 3


def _post_views(post: Dict[str, Any]) -> Optional[int]:
    views = post.get("videoViewCount") or post.get("videoPlayCount")
    return int(views) if isinstance(views, (int, float)) and views > 0 else None


def views_baseline(posts: List[Dict[str, Any]], settled_before: datetime) -> Optional[float]:
    """An account's usual views: the median over its posts older than `settled_before` (needs at least 3),
    else None. A post's views divided by this is the reach signal.
    """
    settled = []
    for post in posts:
        views = _post_views(post)
        posted_at = _parse_apify_timestamp(post.get("timestamp"))
        if views is not None and posted_at is not None and posted_at < settled_before:
            settled.append(views)
    if len(settled) < MIN_BASELINE_POSTS:
        return None
    settled.sort()
    mid = len(settled) // 2
    return float(settled[mid]) if len(settled) % 2 else (settled[mid - 1] + settled[mid]) / 2


def views_multiple(post: Dict[str, Any], baseline: Optional[float]) -> Optional[float]:
    views = _post_views(post)
    if views is None or not baseline:
        return None
    return round(views / baseline, 2)


def run_apify_refresh(args, profile_config: dict) -> None:
    """Filter the dataset to tracked accounts, drop posts already stored or older than the age limit, push the
    rest, and only then mark the accounts as visited.
    """
    profile_name = args.profile
    verbose = getattr(args, "verbose", False)
    from_file = getattr(args, "from_file", None)

    if not from_file:
        log("apify-refresh requires --from-file <apify_dataset.json>.", True, is_error=True)
        return

    try:
        with open(from_file, "r", encoding="utf-8") as f:
            dataset: List[Dict[str, Any]] = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        log(f"Could not read/parse dataset file '{from_file}': {e}", True, is_error=True)
        return

    targets_storage = get_storage("instagram", profile_name, "targets", verbose)
    posts_storage = get_storage("instagram", profile_name, "posts", verbose)
    if not targets_storage or not posts_storage:
        log("Storage unavailable — aborting.", True, is_error=True)
        return

    dry_run = getattr(args, "dry_run", False)
    if dry_run:
        console.print("[yellow]DRY RUN — no posts pushed, no last_scouted_at written.[/yellow]")

    # the nightly runner already chose who to fetch (InstagramTargetsStorage.get_fetch_list); here any active
    # target found in the dataset is kept
    due_targets = set(targets_storage.get_active_targets(verbose))
    log(f"{len(due_targets)} active targets for {profile_name}.", True)

    already_scouted_urls = set(posts_storage.get_all_scouted_urls(verbose))

    max_post_age_days = getattr(args, "max_post_age_days", DEFAULT_MAX_POST_AGE_DAYS)
    cutoff = None
    if max_post_age_days is not None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=max_post_age_days)

    matched_profiles = [p for p in dataset if p.get("username") in due_targets]
    skipped_not_due = len(dataset) - len(matched_profiles)
    skipped_old = 0
    skipped_weak = 0
    # Only top content is stored (utils/source_quality.py): enough likes, or well past the author's own usual views.
    # A profile's own properties.global.min_post_likes makes the likes bar strict. Nothing else is learned from.
    bar = bar_from_config(profile_config)

    settled_before = datetime.now(timezone.utc) - timedelta(days=SETTLED_AFTER_DAYS)

    posts_payload = []
    for p in matched_profiles:
        username = p.get("username")
        follower_count = p.get("followersCount", -1)
        baseline = views_baseline(p.get("latestPosts", []) or [], settled_before)
        for post in p.get("latestPosts", []) or []:
            post_url = post.get("url")
            if not post_url or post_url in already_scouted_urls:
                continue
            if cutoff is not None:
                posted_at = _parse_apify_timestamp(post.get("timestamp"))
                if posted_at is not None and posted_at < cutoff:
                    skipped_old += 1
                    continue
            if not clears(bar, post.get("likesCount"), views_multiple(post, baseline), _post_views(post)):
                skipped_weak += 1
                continue
            image_urls, video_urls = _post_media(post)
            posts_payload.append({
                "post_url": post_url,
                "author_name": username,
                "caption": post.get("caption") or "",
                "num_of_followers": follower_count,
                "num_of_likes": post.get("likesCount", -1),
                "num_of_comments": post.get("commentsCount", -1),
                "num_of_reposts": -1,
                "num_of_views": _post_views(post) or -1,
                "views_multiple": views_multiple(post, baseline),
                "image_urls": image_urls,
                "video_urls": video_urls,
            })

    batch_id = f"apify_refresh_{Path(from_file).stem}"

    table = Table(title="Apify Post Refresh", show_header=True, header_style="bold magenta")
    table.add_column("Metric")
    table.add_column("Count", justify="right")
    table.add_row("Profiles in dataset", str(len(dataset)))
    table.add_row("Active targets matched", str(len(matched_profiles)))
    table.add_row("Skipped (not an active target)", str(skipped_not_due))
    age_label = "disabled" if cutoff is None else f"max {max_post_age_days}d"
    table.add_row(f"Skipped (older than age filter, {age_label})", str(skipped_old))
    table.add_row(f"Skipped (not top content: needs {bar.describe()})", str(skipped_weak))
    table.add_row("New posts to push (already-scouted + age-filtered excluded)", str(len(posts_payload)))
    console.print(table)

    if dry_run:
        console.print(
            f"[yellow]DRY RUN — would have pushed {len(posts_payload)} posts and marked "
            f"{len(matched_profiles)} targets as scouted. Nothing written.[/yellow]"
        )
        return

    push_ok = True
    if posts_payload:
        push_ok = posts_storage.push_content(posts_payload, batch_id=batch_id, verbose=verbose)
        if push_ok:
            console.print(f"[green]Pushed {len(posts_payload)} posts to posts.[/green]")
        else:
            console.print(
                "[red]Failed to push posts to posts — leaving all matched "
                "targets due for retry.[/red]"
            )
    else:
        console.print("[yellow]No new posts to push (all already scouted, or no due-target matches).[/yellow]")

    if push_ok:
        visited = [p.get("username") for p in matched_profiles if p.get("username")]
        marked = targets_storage.bulk_update_last_scouted(visited, verbose=verbose)
        if marked != len(visited):
            log(f"Marked {marked}/{len(visited)} matched targets as scouted.", True, is_warning=True)
