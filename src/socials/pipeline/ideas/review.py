"""Mark each day's ideas as useful or skipped. The next idea run reads these verdicts: ideas marked useful are
shown to the model as "more like these", skipped ones as "do not bring ideas like these".

    ./socials instagram <profile> review                    # today's work: the ideas waiting for a verdict
    ./socials instagram <profile> review useful <id> [...]  # keep it (counts as stock, can be scripted)
    ./socials instagram <profile> review skip <id> [...]    # not for this account (teaches the next run)
    ./socials instagram <profile> review posted <id> [...]
    ./socials instagram <profile> review list --status all

Ids are the first characters of an idea's uuid (8 are shown). Status flow: new -> accepted (useful) | rejected
(skip); accepted -> scripted (set when a script is saved) -> posted. `accept` and `reject` still work.
"""
import argparse
import json
import sys
from typing import Any, Dict, List, Optional

from socials.db.ideas import InstagramIdeasStorage

ACTIONS = {"useful": "accepted", "skip": "rejected", "posted": "posted",
           "accept": "accepted", "reject": "rejected"}


def load_field(value: Any) -> Dict[str, Any]:
    """A JSON column as a dict, whether the database returned it parsed or as text."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def _line(idea: Dict[str, Any]) -> str:
    short = str(idea.get("id", ""))[:8]
    hook = (idea.get("hook_draft") or idea.get("reframed") or "").strip().replace("\n", " ")
    topic = (idea.get("core_topic") or "").strip().replace("\n", " ")
    scores = load_field(idea.get("scores"))
    fit = f"  fits your best reels {scores['ownFit']}/3" if "ownFit" in scores else ""
    return f"{short}  [{idea.get('total_score')}]{fit}  {idea.get('status')}  {topic} | {hook}"


def list_ideas(profile: str, status: Optional[str] = "new") -> List[Dict[str, Any]]:
    ideas = InstagramIdeasStorage(profile).get_ideas(profile, status=status)
    return sorted(ideas, key=lambda i: i.get("total_score") or 0, reverse=True)


def set_status(profile: str, prefixes: List[str], status: str) -> Dict[str, str]:
    """Set the status of each idea by id prefix. Returns {prefix: full id, or an error message}."""
    storage = InstagramIdeasStorage(profile)
    done: Dict[str, str] = {}
    for prefix in prefixes:
        try:
            idea_id = storage.resolve_idea_id(profile, prefix)
        except Exception as e:  # unknown or ambiguous prefix
            done[prefix] = f"ERROR {e}"
            continue
        storage.update_idea_status(idea_id, status)
        done[prefix] = idea_id
    return done


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="List ideas and mark them useful, skipped or posted")
    parser.add_argument("profile")
    parser.add_argument("action", nargs="?", default="list", choices=["list", *ACTIONS])
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--status", default="new", help="list: which status to show (default new; 'all' for every status)")
    args = parser.parse_args(argv)

    if args.action == "list":
        ideas = list_ideas(args.profile, None if args.status == "all" else args.status)
        for idea in ideas:
            print(_line(idea))
        print(f"{len(ideas)} {args.status} ideas for {args.profile}"
              + ("  ->  review useful <id> ... / review skip <id> ..." if args.status == "new" and ideas else ""))
        return 0

    if not args.ids:
        parser.error(f"{args.action} needs at least one idea id")
    result = set_status(args.profile, args.ids, ACTIONS[args.action])
    for prefix, outcome in result.items():
        print(f"{prefix}: {outcome if outcome.startswith('ERROR') else args.action}")
    return 1 if any(v.startswith("ERROR") for v in result.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
