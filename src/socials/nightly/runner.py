"""The nightly run. For every account in NIGHTLY_PROFILES that is short of ideas:

    1. refresh   ./socials utils <p> refresh      Apify fetches the account's fetch list, strong posts are saved
    2. learn     ./socials utils <p> learning     the model learns why each new strong post worked
    3. ideas     ./socials instagram <p> ideas    the idea stock is topped up, using your useful/skip verdicts

An account with a full idea stock is skipped (no Apify money, no AI calls). A failing step is recorded and the
next step still runs on what is already stored. Then reports/overnight-<date>.md lists, per account, what each
step did and how many ideas wait for your verdict (`./socials instagram <p> review`).

    python -m socials.nightly.runner run [--date YYYY-MM-DD] [--dry-run]
    python -m socials.nightly.runner report [--date YYYY-MM-DD]
"""
import argparse
import json
import os
import re
import subprocess
from datetime import datetime
from typing import Any, Dict, List, Optional

from socials.utils.instagram_shortcode import DEFAULT_MAX_POST_AGE_DAYS
from socials.utils.json_io import load_json, save_json
from socials.utils.logger_util import _log as log
from socials.utils.paths import PROJECT_ROOT, ensure_dir_exists, get_base_dir

# The accounts the night runs for (each needs a creators row with creator_context and targets).
NIGHTLY_PROFILES = tuple(p.strip() for p in os.environ.get("NIGHTLY_PROFILES", "").split(",") if p.strip())
LEARN_LIMIT = 40           # most posts learned per account per night, strongest first

PYTHON = os.path.join(PROJECT_ROOT, "venv", "bin", "python")
SOCIALS = os.path.join(PROJECT_ROOT, "socials")
STEP_TIMEOUT = 60 * 60

MAX_POST_AGE_DAYS = str(DEFAULT_MAX_POST_AGE_DAYS)  # same as a plain run; 1 day dropped 960 of 1,061 posts

STEPS = (
    ("refresh", ["utils", "{p}", "refresh", "--max-post-age-days", MAX_POST_AGE_DAYS]),
    ("learn", ["utils", "{p}", "learning", "--limit", str(LEARN_LIMIT), "--max-post-age-days", MAX_POST_AGE_DAYS]),
    ("ideas", ["instagram", "{p}", "ideas"]),
)
# what each step prints that the report shows
SUMMARY = {
    "refresh": re.compile(r"(Pushed \d+ posts|No new posts to push|no Apify key with credit left|no tracked accounts to fetch)"),
    "learn": re.compile(r"(Completed processing \d+ new learning records|\d+ posts to learn from)"),
    "ideas": re.compile(r"(saved \d+ of \d+ needed ideas[^.\n]*|idea stock is full|no new learnings to make ideas from)"),
}


def night_dir(date: str) -> str:
    return ensure_dir_exists(os.path.join(get_base_dir(), "overnight", date))


def run_step(date: str, profile: str, name: str, args: List[str], dry_run: bool) -> Dict[str, Any]:
    """Run one step as a subprocess, its output appended to logs/<profile>.log. Returns {status, note}."""
    cmd = [PYTHON, SOCIALS] + [a.format(p=profile) for a in args]
    log_path = os.path.join(ensure_dir_exists(os.path.join(night_dir(date), "logs")), f"{profile}.log")
    with open(log_path, "a", encoding="utf-8") as lf:
        lf.write(f"\n$ {' '.join(cmd)}\n")
        if dry_run:
            return {"status": "dry-run", "note": ""}
        try:
            p = subprocess.run(cmd, cwd=PROJECT_ROOT, capture_output=True, text=True, errors="replace",
                               timeout=STEP_TIMEOUT, env={**os.environ, "COLUMNS": "200", "TERM": "dumb"})
            out = (p.stdout or "") + (p.stderr or "")
            code = p.returncode
        except subprocess.TimeoutExpired:
            out, code = "", 124
        lf.write(out + f"\n[exit {code}]\n")
    found = SUMMARY[name].findall(out)
    note = found[-1] if found else ("timed out" if code == 124 else "")
    return {"status": "ok" if code == 0 else f"failed (exit {code})", "note": note}


def ai_ready() -> tuple:
    """(True, "") when the model config is complete, else (False, why). Checks config only, no call."""
    from socials.ai import config
    try:
        for stage in ("default", "learn"):
            config.resolve(stage)
        return True, ""
    except config.ConfigError as e:
        return False, str(e)


def run(date: str, dry_run: bool = False, profiles: tuple = NIGHTLY_PROFILES) -> Dict[str, Any]:
    """The night: every account that needs ideas goes through refresh -> learn -> ideas. Writes the report."""
    from socials.pipeline.ideas import stock
    results: Dict[str, Any] = {"date": date, "accounts": {}}
    ai_ok, why = (True, "") if dry_run else ai_ready()
    if not ai_ok:
        results["problem"] = f"AI model not configured ({why}); learning and ideas were skipped"
    for profile in profiles:
        before = stock.check(profile)
        account: Dict[str, Any] = {"before": before, "steps": {}}
        results["accounts"][profile] = account
        if not before["need"]:
            account["skipped"] = "idea stock is full"
            continue
        for name, args in STEPS:
            if name != "refresh" and not ai_ok:
                account["steps"][name] = {"status": "skipped", "note": "AI model not configured"}
                continue
            account["steps"][name] = run_step(date, profile, name, args, dry_run)
        account["after"] = stock.check(profile)
    save_json(os.path.join(night_dir(date), "results.json"), results)
    write_report(date, results)
    return results


def write_report(date: str, results: Optional[Dict[str, Any]] = None) -> str:
    results = results or load_json(os.path.join(night_dir(date), "results.json"), {"accounts": {}})
    lines = [f"# Overnight run — {date}", ""]
    if results.get("problem"):
        lines += [f"**Problem:** {results['problem']}", ""]
    lines += ["| Account | Refresh | Learn | Ideas | Waiting for your verdict |", "|---|---|---|---|---|"]
    for profile, a in results.get("accounts", {}).items():
        if a.get("skipped"):
            lines.append(f"| {profile} | – | – | {a['skipped']} ({a['before']['open']} open) | "
                         f"{a['before']['waiting_for_review']} |")
            continue
        cell = [f"{s['status']}: {s['note']}".rstrip(": ") for s in (a["steps"].get(n, {"status": "–", "note": ""})
                                                                    for n, _ in STEPS)]
        waiting = (a.get("after") or a["before"])["waiting_for_review"]
        lines.append(f"| {profile} | {cell[0]} | {cell[1]} | {cell[2]} | {waiting} |")
    lines += ["", "Mark ideas: `./socials instagram <account> review`, then `review useful <id>` / `review skip <id>`.",
              f"Logs: tmp/overnight/{date}/logs/<account>.log"]
    path = os.path.join(ensure_dir_exists(os.path.join(PROJECT_ROOT, "reports")), f"overnight-{date}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    log(f"[overnight] report: {path}", True)
    return path


def main() -> None:
    from dotenv import load_dotenv
    load_dotenv()
    parser = argparse.ArgumentParser(description="The nightly run: refresh -> learn -> ideas for each account")
    parser.add_argument("command", choices=["run", "report"])
    parser.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    parser.add_argument("--dry-run", dest="dry_run", action="store_true")
    args = parser.parse_args()
    if args.command == "run":
        print(json.dumps(run(args.date, args.dry_run), default=str, indent=1))
    else:
        write_report(args.date)


if __name__ == "__main__":
    main()
