"""The profile analyzer (`instagram <profile> analyze`): checks the creator's OWN recent posts against the
built-in content rules. Stage 1 extracts what each video shows and says; Stage 2 scores each post and the
whole profile. The result is stored in creator_profile_analyses and printed.
"""
import sys
from typing import Any, Dict

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from socials.utils.logger_util import _log as log
from socials.pipeline.analyze.stage1_context import run_stage1
from socials.pipeline.analyze.stage2_analysis import run_stage2
from typing import List, Optional, Tuple
from socials.db.creator_posts import InstagramCreatorPostsStorage

console = Console()


def _get_instagram_handle(profile_config: Dict[str, Any]) -> str:
    """The profile's own Instagram handle from its config or creator_context ('' if none)."""
    creator_context = profile_config.get("prompts", {}).get("creator_context", {})
    handle = (
        profile_config.get("handle")
        or creator_context.get("identity", {}).get("instagram_handle")
        or creator_context.get("instagram_handle")
        or profile_config.get("properties", {}).get("global", {}).get("instagram_handle")
    )
    if handle:
        handle = handle.lstrip("@").strip()
    return handle or ""


def _print_summary(report: Dict[str, Any]) -> None:
    """Print the analysis: profile verdict, average rule alignment, patterns and the top improvements."""
    verdict = report.get("profile_verdict", "unknown").upper()
    verdict_reason = report.get("profile_verdict_reason", "")
    patterns = report.get("profile_patterns", {})
    avg_alignment = patterns.get("avg_overall_alignment", 0.0)
    posts_analyzed = report.get("posts_analyzed", 0)

    verdict_color = {"STRONG": "green", "AVERAGE": "yellow", "WEAK": "red"}.get(verdict, "white")

    console.print()
    console.print(Panel(
        f"[bold {verdict_color}]Verdict: {verdict}[/bold {verdict_color}]\n"
        f"[white]{verdict_reason}[/white]\n\n"
        f"Posts analyzed: {posts_analyzed}  |  "
        f"Avg rule alignment: [bold]{avg_alignment:.1f}/10[/bold]",
        title="[bold]Profile Analysis Result[/bold]",
        border_style=verdict_color,
    ))

    if patterns.get("what_you_consistently_do_well"):
        console.print("\n[bold green]✓ What you consistently do well:[/bold green]")
        for p in patterns["what_you_consistently_do_well"]:
            console.print(f"  • {p}")

    if patterns.get("what_you_consistently_miss"):
        console.print("\n[bold yellow]⚠ What you consistently miss:[/bold yellow]")
        for p in patterns["what_you_consistently_miss"]:
            console.print(f"  • {p}")

    if patterns.get("what_you_never_do"):
        console.print("\n[bold red]✗ Rules missing from ALL posts:[/bold red]")
        for p in patterns["what_you_never_do"]:
            console.print(f"  • {p}")

    improvements = report.get("top_3_profile_improvements", [])
    if improvements:
        console.print("\n[bold cyan]Top 3 Profile Improvements:[/bold cyan]")
        for imp in improvements:
            priority = imp.get("priority", "?")
            change = imp.get("improvement", "")
            impact = imp.get("expected_impact", "")
            applies = imp.get("applies_to_posts", [])
            console.print(f"\n  [{priority}] [bold]{change}[/bold]")
            console.print(f"      Impact: {impact}")
            if applies:
                posts_str = ", ".join(applies[:3])
                if len(applies) > 3:
                    posts_str += f" + {len(applies) - 3} more"
                console.print(f"      Applies to: {posts_str}")

    per_video = report.get("per_video", [])
    if per_video:
        table = Table(title="\nPer-Video Scores", show_header=True, header_style="bold magenta")
        table.add_column("Post", style="dim", width=40, no_wrap=True)
        table.add_column("Format", justify="center", width=12)
        table.add_column("Hook", justify="center", width=6)
        table.add_column("Script", justify="center", width=7)
        table.add_column("Caption", justify="center", width=8)
        table.add_column("Overall", justify="center", width=8)
        table.add_column("Verdict", justify="center", width=10)

        for v in per_video:
            post_short = v.get("post_url", "")[-40:]
            verdict_v = v.get("overall_verdict", "")
            vc = {"strong": "green", "average": "yellow", "weak": "red"}.get(verdict_v, "white")
            table.add_row(
                f"...{post_short}",
                v.get("content_format", "?"),
                str(v.get("hook_score", "?")),
                str(v.get("script_score", "?")),
                str(v.get("caption_score", "?")),
                str(v.get("overall_kb_alignment", "?")),
                f"[{vc}]{verdict_v}[/{vc}]",
            )
        console.print(table)


def run_analyze(args, profile_config: Dict[str, Any]) -> None:
    """Run the analyzer for a profile: take the own posts from an Apify dataset, run Stage 1 on the ones
    without context (the gap only), then Stage 2 (which stores the report) and print the summary.
    """
    profile_slug = args.profile
    verbose = getattr(args, "verbose", False)
    count = getattr(args, "count", 20)
    limit = getattr(args, "limit", None)
    rerun = getattr(args, "rerun", False)

    model_name = None  # provider and model come from LLM_* / LEARN_* env
    creator_context = profile_config.get("prompts", {}).get("creator_context", {})

    instagram_handle = _get_instagram_handle(profile_config)
    if not instagram_handle:
        log(
            "[analyzer] No instagram_handle found in profile config. "
            "Add it to creators.prompts.creator_context.instagram_handle",
            verbose=True,
            is_error=True,
        )
        sys.exit(1)

    log(f"[analyzer] Starting profile analysis for @{instagram_handle} (slug: {profile_slug})", True)

    from_file = getattr(args, "from_file", None)
    if not from_file:
        from socials.pipeline.refresh.apify_fetch import EST_COST_PER_PROFILE_USD, fetch_profiles_dataset
        log(f"[analyzer] Fetching @{instagram_handle}'s latest posts with Apify (one profile, about "
            f"${EST_COST_PER_PROFILE_USD:.4f}); then one model call per post (about 15k tokens in each).", True)
        try:
            from_file = fetch_profiles_dataset([instagram_handle.lstrip("@")], f"{profile_slug}-own")
        except RuntimeError as e:
            log(f"[analyzer] could not fetch your posts: {e}", True, is_error=True)
            sys.exit(2)
    log(f"[analyzer] Phase 2: Reading creator's own posts from Apify dataset {from_file}...", True)
    storage, posts_needing_context = ingest_own_posts_from_apify(
        profile_slug=profile_slug,
        instagram_handle=instagram_handle,
        dataset_path=from_file,
        count=count,
        verbose=verbose,
        rerun=rerun,
    )

    if posts_needing_context:
        if limit:
            posts_needing_context = posts_needing_context[:limit]
            log(f"[analyzer] --limit applied: processing {limit} posts for Stage 1.", True)

        log(f"[analyzer] Phase 3: Extracting context for {len(posts_needing_context)} posts...", True)
        run_stage1(
            posts=posts_needing_context,
            storage=storage,
            model_name=model_name,
            verbose=verbose,
        )
    else:
        log("[analyzer] Phase 3: All posts already have context. Skipping Stage 1.", True)

    posts_with_context = storage.get_posts_with_context(verbose)
    if from_file:
        recent = set(own_post_urls_from_apify(from_file, instagram_handle, count))
        posts_with_context = [p for p in posts_with_context if p.get("post_url") in recent]
        log(f"[analyzer] Stage 2 scoped to {len(posts_with_context)} recent posts from the dataset.", True)
    if not posts_with_context:
        log("[analyzer] No posts with context available for Stage 2. Cannot run analysis.", True, is_error=True)
        sys.exit(1)

    log(f"[analyzer] Phase 4: Scoring against the content rules: {len(posts_with_context)} posts...", True)
    report = run_stage2(
        profile_slug=profile_slug,
        posts_with_context=posts_with_context,
        creator_context=creator_context,
        model_name=model_name,
        verbose=verbose,
    )

    if not report:
        log("[analyzer] Stage 2 failed. No report generated.", True, is_error=True)
        sys.exit(1)

    _print_summary(report)


# ---- merged from own_post_scraper.py ----
def latest_own_posts(record: Optional[Dict[str, Any]], count: int) -> List[Dict[str, Any]]:
    posts = [p for p in ((record or {}).get("latestPosts") or []) if not p.get("isPinned")]
    posts.sort(key=lambda p: p.get("timestamp") or "", reverse=True)
    return posts[:count]


def own_post_urls_from_apify(dataset_path: str, instagram_handle: str, count: int = 20) -> List[str]:
    import json
    with open(dataset_path, "r", encoding="utf-8") as f:
        dataset = json.load(f)
    handle = instagram_handle.lower()
    record = next((p for p in dataset if (p.get("username") or "").lower() == handle), None)
    return [p.get("url") for p in latest_own_posts(record, count) if p.get("url")]


def ingest_own_posts_from_apify(
    profile_slug: str,
    instagram_handle: str,
    dataset_path: str,
    count: int = 20,
    verbose: bool = False,
    rerun: bool = False,
) -> Tuple[InstagramCreatorPostsStorage, List[Dict[str, Any]]]:
    """Read the newest own posts from the dataset file (pinned ones skipped, trial reels included), store the
    new ones, and return (storage, the posts to analyze).
    """
    import json
    from socials.pipeline.refresh.apify_ingest_utils import _post_media

    storage = InstagramCreatorPostsStorage(profile_slug)
    db_urls = set(storage.get_all_scraped_urls(verbose))

    with open(dataset_path, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    handle = instagram_handle.lower()
    record = next((p for p in dataset if (p.get("username") or "").lower() == handle), None)
    if not record:
        log(f"[analyzer] @{instagram_handle} not present in {dataset_path}.", True, is_warning=True)
        return storage, storage.get_posts_without_context(verbose)

    follower_count = record.get("followersCount", -1)
    posts = latest_own_posts(record, count)
    new_posts = []
    for post in posts:
        post_url = post.get("url")
        if not post_url or post_url in db_urls:
            continue
        image_urls, video_urls = _post_media(post)
        new_posts.append({
            "post_url": post_url,
            "author_name": instagram_handle,
            "caption": post.get("caption") or "",
            "num_of_followers": follower_count,
            "num_of_likes": post.get("likesCount", -1),
            "num_of_comments": post.get("commentsCount", -1),
            "num_of_reposts": -1,
            "image_urls": image_urls,
            "video_urls": video_urls,
        })

    log(f"[analyzer] {len(posts)} own posts in dataset, {len(new_posts)} new.", True)
    if new_posts:
        storage.push_content(new_posts, batch_id=profile_slug, verbose=verbose)

    if rerun:
        return storage, storage.get_posts_without_context(verbose) + storage.get_posts_with_context(verbose)
    return storage, storage.get_posts_without_context(verbose)
