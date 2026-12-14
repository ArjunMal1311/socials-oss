"""A profile as a YAML file: `./socials profile apply profiles/<slug>.yaml` and `./socials profile export <slug>`.

The file holds the slug, the niche (creator_context), a few settings and the accounts to learn from. `apply`
writes it to the creators table (properties.global, prompts.creator_context and a learning_prompt derived
from the niche) and tracks the listed accounts. See profiles/example.yaml.
"""
import argparse
import re
import sys
from typing import Any, Dict, List

import yaml

from socials.db.scouter import InstagramScouterStorage
from socials.db.targets import InstagramTargetsStorage, normalize_handle
from socials.pipeline.context.creator_context import derive_learning_prompt, normalize_creator_context

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")
SETTING_KEYS = ("reels_per_day", "stock_days", "min_post_likes", "min_post_views", "min_reach_multiple")


class ProfileFileError(Exception):
    pass


# What the idea and script steps need to know about the content. Each entry: (dotted path, what to write there).
CONTENT_FIELDS = (
    ("identity.niche", "the niche in a few words, e.g. 'budget solo travel in India'"),
    ("offer.what_they_make", "what one reel is: subject, who is in it, how it is shot"),
    ("audience.who", "who watches and saves these reels"),
    ("audience.pains", "1-3 things that audience struggles with or wants"),
    ("voice.tone", "how it sounds: e.g. 'warm, personal, a little funny'"),
    ("voice.language", "the language spoken or written on screen, e.g. English, Hinglish"),
    ("format_prefs.face_on_camera", "true / false: is a face on camera"),
    ("content_strategy.core_topics", "3 or more topics the reels are about"),
)
EXAMPLE_TEXT = ("ai coding tools for developers, tried on real projects", "your_handle",
                "screen-recorded reels that run one coding tool", "example_dev_")
MIN_WORDS = {"identity.niche": 3, "offer.what_they_make": 6, "audience.who": 4}


def _get(data: Dict[str, Any], dotted: str) -> Any:
    for key in dotted.split("."):
        data = data.get(key) if isinstance(data, dict) else None
    return data


def content_gaps(creator_context: Dict[str, Any]) -> List[str]:
    """What is missing or too vague in a profile for the idea step to know what to make. [] = ready."""
    gaps = []
    for path, hint in CONTENT_FIELDS:
        value = _get(creator_context or {}, path)
        if value is None or value == "" or value == []:
            gaps.append(f"{path}: missing ({hint})")
            continue
        text = " ".join(value) if isinstance(value, list) else str(value)
        if any(e in text.lower() for e in EXAMPLE_TEXT):
            gaps.append(f"{path}: still the example text ({hint})")
        elif path in MIN_WORDS and len(text.split()) < MIN_WORDS[path]:
            gaps.append(f"{path}: too vague, '{text}' ({hint})")
        elif path == "content_strategy.core_topics" and isinstance(value, list) and len(value) < 3:
            gaps.append(f"{path}: only {len(value)} ({hint})")
    return gaps


def load_profile_file(path: str) -> Dict[str, Any]:
    """Read and check a profile YAML. Returns {slug, settings, targets, creator_context}."""
    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    except (OSError, yaml.YAMLError) as e:
        raise ProfileFileError(f"could not read {path}: {e}")
    if not isinstance(data, dict):
        raise ProfileFileError(f"{path} must be a YAML mapping")

    slug = str(data.get("slug") or "").strip().lower()
    if not SLUG_RE.match(slug):
        raise ProfileFileError("slug must be lower-case letters, digits, '-' or '_' (e.g. my-niche)")

    cc = data.get("creator_context")
    if not isinstance(cc, dict) or not normalize_creator_context(cc).get("what_they_make"):
        raise ProfileFileError("creator_context.offer.what_they_make is required: say what you make")

    settings = data.get("settings") or {}
    if not isinstance(settings, dict):
        raise ProfileFileError("settings must be a mapping")
    unknown = sorted(set(settings) - set(SETTING_KEYS))
    if unknown:
        raise ProfileFileError(f"unknown settings: {', '.join(unknown)} (known: {', '.join(SETTING_KEYS)})")

    targets = [normalize_handle(t) for t in (data.get("targets") or []) if normalize_handle(t)]

    return {"slug": slug, "settings": settings, "targets": sorted(set(targets)), "creator_context": cc}


def apply_profile(profile: Dict[str, Any], verbose: bool = False) -> None:
    """Write the profile to the database, keeping any other properties/prompts already stored for it."""
    scouter = InstagramScouterStorage(profile["slug"])
    existing = scouter.get_profile_config(profile["slug"], verbose) or {}
    properties = dict(existing.get("properties") or {})
    properties["global"] = {**(properties.get("global") or {}), **profile["settings"]}
    prompts = dict(existing.get("prompts") or {})
    prompts["creator_context"] = profile["creator_context"]
    prompts["learning_prompt"] = derive_learning_prompt(profile["creator_context"])
    if not scouter.upsert_profile(profile["slug"], properties=properties, prompts=prompts, verbose=verbose):
        raise ProfileFileError("could not save the profile (check the database: data/socials.db, or POSTGRES_DB if set)")

    targets = InstagramTargetsStorage(profile["slug"])
    rows = [{"username": u} for u in profile["targets"]]
    if rows and not targets.push_content(rows, "profile-apply", verbose):
        raise ProfileFileError("could not save the target accounts")
    targets.enable_targets(profile["targets"], verbose)


def export_profile(slug: str, verbose: bool = False) -> str:
    """The stored profile as YAML text (the same shape `apply` reads)."""
    config = InstagramScouterStorage(slug).get_profile_config(slug, verbose, read_only=True)
    if not config:
        raise ProfileFileError(f"no profile {slug!r} in the database")
    global_props = (config.get("properties") or {}).get("global") or {}
    data = {
        "slug": slug,
        "settings": {k: global_props[k] for k in SETTING_KEYS if k in global_props},
        "targets": sorted(InstagramTargetsStorage(slug).get_active_targets(verbose, read_only=True)),
        "creator_context": (config.get("prompts") or {}).get("creator_context") or {},
    }
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=110)


def main(argv: List[str] = None) -> None:
    parser = argparse.ArgumentParser(prog="socials profile", description="Load or save a profile YAML file.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("apply").add_argument("file")
    sub.add_parser("check").add_argument("file")
    exp = sub.add_parser("export")
    exp.add_argument("slug")
    exp.add_argument("--out")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "check":
            profile = load_profile_file(args.file)
            gaps = content_gaps(profile["creator_context"])
            for gap in gaps:
                print(f"  - {gap}")
            print(f"profile {profile['slug']}: " + ("ready" if not gaps else
                  f"{len(gaps)} thing(s) to fill in before ideas can be specific"))
            if not profile["targets"]:
                print(f'  no accounts to learn from yet: socials utils {profile["slug"]} targets find "<phrase>"')
            sys.exit(1 if gaps else 0)
        if args.cmd == "apply":
            profile = load_profile_file(args.file)
            from socials.db.init_db import init_db
            try:
                init_db()   # a fresh database: create the tables first (idempotent)
            except (ConnectionError, RuntimeError) as e:
                raise ProfileFileError(str(e))
            apply_profile(profile)
            print(f"profile {profile['slug']} saved: {len(profile['targets'])} accounts to learn from")
            gaps = content_gaps(profile["creator_context"])
            if gaps:
                print("warning: ideas will be generic until these are filled in "
                      f"(`socials profile check {args.file}`):")
                for gap in gaps:
                    print(f"  - {gap}")
            if not profile["targets"]:
                print(f'next, find accounts to learn from:  socials utils {profile["slug"]} targets find "<what your niche posts>"')
        else:
            text = export_profile(args.slug)
            if args.out:
                with open(args.out, "w", encoding="utf-8") as f:
                    f.write(text)
                print(f"wrote {args.out}")
            else:
                print(text, end="")
    except ProfileFileError as e:
        print(f"profile {args.cmd} failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
