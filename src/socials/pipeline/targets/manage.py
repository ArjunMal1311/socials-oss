"""See and change which accounts a profile learns from.

    ./socials utils <profile> targets                     # the fetch list: who the next refresh fetches
    ./socials utils <profile> targets add <user> [...]    # track it: fetched for a 30-day trial, then only while
                                                          # its posts lead to ideas you do not skip
    ./socials utils <profile> targets remove <user> [...] # stop fetching it (the row stays, marked disabled)
    ./socials utils <profile> targets find "<phrase>" [...] [--min-plays N] [--top N]
                                                          # search Instagram reels for accounts to learn from
"""
import argparse
import sys
from typing import List, Optional

from socials.db.targets import InstagramTargetsStorage, normalize_handle


def add(profile: str, usernames: List[str]) -> int:
    names = [n for n in (normalize_handle(u) for u in usernames) if n]
    storage = InstagramTargetsStorage(profile)
    if not storage.push_content([{"username": n} for n in names], batch_id="manual"):
        print(f"FAILED to add accounts to {profile}")
        return 1
    enabled = storage.enable_targets(names)
    print(f"added {enabled} account(s) to {profile}; each is fetched for a 30-day trial")
    return 0 if enabled == len(names) else 1


def remove(profile: str, usernames: List[str]) -> int:
    storage = InstagramTargetsStorage(profile)
    failed = [u for u in usernames if not storage.disable_target(u, "removed by hand")]
    print(f"removed {len(usernames) - len(failed)} account(s) from {profile}'s fetch list"
          + (f"; failed: {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="See and change which accounts a profile learns from")
    parser.add_argument("profile")
    parser.add_argument("action", nargs="?", default="list", choices=["list", "add", "remove", "find"])
    parser.add_argument("usernames", nargs="*", help="accounts (add/remove) or search phrases (find)")
    parser.add_argument("--min-plays", type=int, default=None, help="find: ignore reels below this many plays")
    parser.add_argument("--top", type=int, default=None, help="find: how many accounts to list")
    args = parser.parse_args(argv)

    if args.action == "find":
        from socials.pipeline.targets import find as finder
        if not args.usernames:
            parser.error('find needs at least one search phrase, e.g. targets find "travel diary india"')
        return finder.find(args.profile, args.usernames, args.min_plays or finder.DEFAULT_MIN_PLAYS,
                           args.top or finder.DEFAULT_TOP)

    if args.action == "list":
        storage = InstagramTargetsStorage(args.profile)
        names = storage.get_fetch_list(limit=1000)
        for name in names:
            print(name)
        if not names:
            print(f'no accounts yet: find some with  socials utils {args.profile} targets find "<what your niche posts>"')
        print(f"{len(names)} accounts in {args.profile}'s fetch list "
              f"({len(storage.get_active_targets())} active targets in total)")
        return 0
    if not args.usernames:
        parser.error(f"{args.action} needs at least one username")
    return add(args.profile, args.usernames) if args.action == "add" else remove(args.profile, args.usernames)


if __name__ == "__main__":
    sys.exit(main())
