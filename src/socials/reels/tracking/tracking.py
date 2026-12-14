"""The `./socials utils <profile> tracking ...` commands: ideas (list ideas and their numbers), add (log a
posted reel with the numbers from Instagram's Insights), summary (write the tracking report) and compare (one reel
against the rest).
"""
import argparse
import csv
import os
import sys
from datetime import date, datetime, timedelta, timezone

from socials.utils.logger_util import _log as log
from socials.utils.paths import ensure_dir_exists
from socials.reels.tracking import reel_log
from socials.reels.tracking.idea_metrics import compute_metrics, fetch_ideas
from socials.reels.tracking.reel_styles import apply_styles, fetch_post_styles, slug
from socials.reels.tracking.summary import build_summary, compare_reel, reel_records, render_compare, render_markdown

IDEA_EXPORT_COLUMNS = [
    "idea_id", "core_topic", "hook_score", "total_score", "outcome", "scripted", "edit_pct",
    "edit_turns", "idea_generated_at", "research_saved_at", "script_generated_at",
    "hours_idea_to_script", "hours_research_to_script", "hours_idea_to_final",
]


def _since(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def _metrics(profile: str, days: int, extra_ids=(), verbose: bool = False):
    return [compute_metrics(r) for r in fetch_ideas(profile, _since(days), extra_ids, verbose)]


def resolve_idea(raw: str, metrics) -> str:
    """Turn an idea uuid, a URL containing one, or a unique 6+ character id prefix into the full idea id; raises
    ValueError otherwise.
    """
    full = reel_log.extract_uuid(raw)
    if full:
        return full
    prefix = (raw or "").strip().lower()
    matches = [m["idea_id"] for m in metrics if m["idea_id"].startswith(prefix)] if len(prefix) >= 6 else []
    if len(matches) == 1:
        return matches[0]
    raise ValueError(f"'{raw}' is not an idea id, a URL with one, or a unique 6+ character id prefix "
                     f"({len(matches)} matches) — see `tracking ideas`.")


def cmd_ideas(args) -> int:
    """Print the creator's recent ideas with hook score, total score, outcome and edit percentage."""
    metrics = _metrics(args.profile, args.days, verbose=args.verbose)
    if not metrics:
        print(f"No ideas for {args.profile} in the last {args.days} days.")
        return 0
    print(f"{'id':8}  {'hook':>4}  {'total':>5}  {'outcome':9}  {'edit%':>5}  topic")
    for m in sorted(metrics, key=lambda m: (m["outcome"] != "scripted", -(m["total_score"] or 0))):
        hook = "—" if m["hook_score"] is None else m["hook_score"]
        edit = "—" if m["edit_pct"] is None else m["edit_pct"]
        print(f"{m['short_id']:8}  {hook!s:>4}  {m['total_score']!s:>5}  {m['outcome']:9}  {edit!s:>5}  {m['core_topic'][:60]}")
    return 0


METRIC_FLAGS = {"views": "views", "saves": "saves", "shares": "shares", "comments": "comments",
                "follows": "follows", "hold_3s": "three_sec_hold_pct", "avg_watch": "avg_watch_sec"}
STYLE_FLAGS = {"style": "style", "hook_type": "hook_type", "structure": "structure", "shape": "shape"}


def cmd_add(args) -> int:
    """Create or merge a reel's line in the log (post url, idea, label and any numbers given)."""
    path = args.file or reel_log.default_path(args.profile)
    try:
        key = reel_log.normalize_post_url(args.post_url)
        exists = any(reel_log.normalize_post_url(str(r["post_url"])) == key for r in reel_log.read_rows(path))
    except ValueError as e:
        print(str(e))
        return 1

    try:
        posted_on = date.fromisoformat(args.posted_on) if args.posted_on else None
    except ValueError:
        print(f"--posted-on must be YYYY-MM-DD, got '{args.posted_on}'.")
        return 1
    if posted_on is None and not exists:
        posted_on = date.today()
    row = {"post_url": args.post_url.strip().split("?")[0],
           "posted_on": posted_on.isoformat() if posted_on else None,
           "label": args.label, "notes": args.notes}
    for flag, column in METRIC_FLAGS.items():
        value = getattr(args, flag)
        row[column] = int(value) if isinstance(value, float) and value.is_integer() else value
    if args.skip_rate is not None and args.hold_3s is None:
        row["three_sec_hold_pct"] = round(100 - args.skip_rate, 1)
    for flag, column in STYLE_FLAGS.items():
        row[column] = slug(getattr(args, flag)) or None
    if args.idea:
        metrics = _metrics(args.profile, 60, [reel_log.extract_uuid(args.idea)] if reel_log.extract_uuid(args.idea) else [],
                           verbose=args.verbose)
        try:
            idea_id = resolve_idea(args.idea, metrics)
        except ValueError as e:
            print(str(e))
            return 1
        idea = next((m for m in metrics if m["idea_id"] == idea_id), None)
        if not idea:
            print(f"Idea {idea_id} not found for profile {args.profile}.")
            return 1
        row.update(idea_id=idea_id, hook_score=idea["hook_score"], total_score=idea["total_score"])
        row["style"] = row["style"] or idea.get("planned_style")
        if not idea["scripted"]:
            log(f"Idea {idea_id[:8]} has no script in the DB — logging it anyway.", True, is_warning=True)

    status = reel_log.upsert(path, row)
    logged = next(r for r in reel_log.read_rows(path) if reel_log.normalize_post_url(str(r["post_url"])) == key)
    missing = [c for c in reel_log.METRIC_COLUMNS if reel_log.parse_number(logged[c]) is None]
    kind = f"idea {logged['idea_id'][:8]}" if logged["idea_id"] else "unscripted"
    print(f"{status.capitalize()} {row['post_url']} ({kind}) → {path}")
    if missing:
        print("Still missing from Insights: " + ", ".join(missing))
    return 0


def cmd_summary(args) -> int:
    """Write tracking-<date>.md, tracking-latest.md and ideas.csv."""
    path = args.file or reel_log.default_path(args.profile)
    try:
        rows = reel_log.read_rows(path)
    except ValueError as e:
        print(str(e))
        return 1
    reel_ids = [r["idea_id"] for r in rows if reel_log.extract_uuid(r["idea_id"])]
    metrics = _metrics(args.profile, args.days, reel_ids, verbose=args.verbose)
    apply_styles(rows, fetch_post_styles(args.profile, args.verbose))
    summary = build_summary(metrics, rows, _since(args.days))
    today = date.today().isoformat()
    report = render_markdown(args.profile, summary, today)
    print(report)

    out_dir = ensure_dir_exists(os.path.dirname(path))
    report_path = os.path.join(out_dir, f"tracking-{today}.md")
    for target in (report_path, os.path.join(out_dir, "tracking-latest.md")):
        with open(target, "w", encoding="utf-8") as f:
            f.write(report)
    ideas_path = os.path.join(out_dir, "ideas.csv")
    with open(ideas_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=IDEA_EXPORT_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(metrics)
    print(f"Report: {report_path}\nPer-idea export: {ideas_path}")
    return 0


def cmd_compare(args) -> int:
    """Rank one reel (by url or label) against the rest of the log."""
    path = args.file or reel_log.default_path(args.profile)
    try:
        rows = reel_log.read_rows(path)
    except ValueError as e:
        print(str(e))
        return 1
    reel_ids = [r["idea_id"] for r in rows if r["idea_id"]]
    metrics = {m["idea_id"]: m for m in _metrics(args.profile, 7, reel_ids, verbose=args.verbose)}
    apply_styles(rows, fetch_post_styles(args.profile, args.verbose))
    reels = reel_records(rows, metrics)
    want = reel_log.normalize_post_url(args.reel)
    target = next((r for r in reels if want and reel_log.normalize_post_url(str(r["post_url"])) == want), None) \
        or next((r for r in reels if str(r["label"]).lower() == args.reel.strip().lower()), None)
    if not target:
        print(f"No reel '{args.reel}' in {path} — log it first with `tracking add`.")
        return 1
    print(render_compare(compare_reel(reels, target)))
    return 0


def main(argv=None) -> int:
    """Parse the tracking subcommand (ideas, add, summary, compare) and run it."""
    parser = argparse.ArgumentParser(description="Reel tracking")
    parser.add_argument("profile")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("ideas", "add", "summary", "compare"):
        p = sub.add_parser(name)
        p.add_argument("--file", help="reel log path (default reports/reels/<profile>/reels.jsonl)")
        p.add_argument("--verbose", "-v", action="store_true")
        if name in ("ideas", "summary"):
            p.add_argument("--days", type=int, default=7, help="window for ideas/scripts (default 7)")
        if name == "compare":
            p.add_argument("reel", help="the reel's post URL or label")
        if name == "add":
            p.add_argument("post_url")
            p.add_argument("--idea", help="idea id, a workspace URL, or a unique id prefix from `tracking ideas`")
            p.add_argument("--posted-on", help="YYYY-MM-DD (default today for a new reel)")
            p.add_argument("--label", help="short name for the reel, e.g. pasta-swap")
            p.add_argument("--notes")
            for flag in ("views", "saves", "shares", "comments", "follows"):
                p.add_argument(f"--{flag}", type=float)
            p.add_argument("--hold-3s", dest="hold_3s", type=float, help="3-second hold %%")
            p.add_argument("--skip-rate", dest="skip_rate", type=float, help="Insights skip rate %% (hold = 100 - skip)")
            p.add_argument("--avg-watch", dest="avg_watch", type=float, help="average watch time, seconds")
            p.add_argument("--style", help="filming setup: talking_head, screen_recording, faceless_broll, ...")
            p.add_argument("--hook-type", dest="hook_type", help="from the audit: result_first, pain_first, contrarian, ...")
            p.add_argument("--structure", help="from the audit: problem_solution, but_therefore, listicle, story, ...")
            p.add_argument("--shape", help="from the audit: content shape, e.g. tutorial_howto, myth_bust")
    args = parser.parse_args(argv)
    return {"ideas": cmd_ideas, "add": cmd_add, "summary": cmd_summary, "compare": cmd_compare}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
