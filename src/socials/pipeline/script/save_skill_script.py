"""Saves a script that the write-script skill (or any agent) wrote (`python -m socials.pipeline.script.save_skill_script
<profile> <script.json>`): checks it, inserts a `scripts` row and moves the idea to 'scripted'. It refuses
a script whose share block fails, that breaks the profile's off_limits list, has no opinion of its own, or copies another
creator's words; flags unsourced numbers and
reused DM triggers in groundingIssues, and keeps the first save as draftSnapshot so edits can be measured.
"""
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from socials.db.ideas import InstagramIdeasStorage
from socials.db.scripts import InstagramScriptsStorage
from socials.utils.paths import ensure_dir_exists, get_project_root
from socials.pipeline.ideas.share_reason import format_share_reason, normalize_driver, share_problems
from socials.db.scouter import InstagramScouterStorage
from socials.pipeline.script import originality
from socials.pipeline.script.script_generator import _generate, _grounding_problems, _load_json_field, _spoken_text
from socials.pipeline.script.graph import judge_off_limits
from socials.pipeline.script.show import show
from socials.reels.tracking.idea_metrics import draft_snapshot
from socials.reels.tracking.reel_styles import slug

GENERATOR = "write-script"


def to_record(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Map the skill's script JSON (hook, beats, close, caption, ...) to a `scripts` table row."""
    beats = [str(b).strip() for b in payload.get("beats") or [] if str(b).strip()]
    script_beats = {"hook": payload.get("hook") or ""}
    script_beats.update({f"beat_{i}": b for i, b in enumerate(beats, 1)})
    if payload.get("close"):
        script_beats["close"] = payload["close"]
    return {
        "verbal_hook": payload.get("hook"),
        "written_hook": payload.get("on_screen_hook"),
        "script_beats": script_beats,
        "manychat_trigger": (payload.get("cta_keyword") or "").strip() or None,
        "manychat_dm": payload.get("dm"),
    }


def check(payload: Dict[str, Any], record: Dict[str, Any], used_triggers: set) -> Tuple[List[str], List[str]]:
    data = {
        "hook": {"verbal": record["verbal_hook"] or "", "written": record["written_hook"] or ""},
        "scriptBeats": {k: v for k, v in record["script_beats"].items() if k != "hook"},
        "caption": "",
        "manychatTrigger": record["manychat_trigger"] or "",
    }
    spoken = _spoken_text(data)
    return share_problems(payload.get("share"), spoken), _grounding_problems(data, payload.get("findings") or "", used_triggers)


def build_checklist(payload: Dict[str, Any], record: Dict[str, Any], grounding: List[str],
                    first_draft: Optional[Dict[str, Any]], critic_status: str = "",
                    closeness_status: str = "", borrowed: Optional[List[str]] = None) -> Dict[str, Any]:
    """Build the quality_checklist stored with the script: generator, share block, grounding issues, critic
    status and the first-draft snapshot.
    """
    share = {**payload["share"], "driver": normalize_driver(payload["share"].get("driver"))}
    checklist = {
        "generator": GENERATOR,
        "share": share,
        "strongShareReason": format_share_reason(share),
        "groundingIssues": grounding,
        "findings": payload.get("findings"),
        "thinking": payload.get("thinking"),
        "topicVoices": payload.get("topic_voices"),
        "sources": payload.get("sources") or [],
        "toCapture": payload.get("to_capture") or [],
        "lessonsApplied": payload.get("lessons_applied") or [],
        "style": slug(payload.get("style")),
        "track": str(payload.get("track") or "").strip().lower(),
        "shapeFrom": payload.get("shape_from"),
        "styleFrom": payload.get("style_from") or [],
        "sourceTranscripts": [{"url": t.get("url"), "plays": t.get("plays")} for t in payload.get("source_transcripts") or []
                              if isinstance(t, dict)],
        "contextUsed": payload.get("context_used") or [],
        "contextWaived": payload.get("context_waived"),
        "draftSnapshot": first_draft or draft_snapshot(record),
        "savedAt": datetime.now(timezone.utc).isoformat(),
    }
    if critic_status == "unreadable":
        checklist["criticSkipped"] = True  # the off-limits check could not read the model's answer
    if borrowed:
        checklist["closenessWarnings"] = borrowed
    if closeness_status == "unreadable":
        checklist["closenessSkipped"] = True  # same, for the check against other creators' lines
    return checklist


def _creator_context(profile: str) -> Dict[str, Any]:
    config = InstagramScouterStorage().get_profile_config(profile, False) or {}
    return (config.get("prompts") or {}).get("creator_context") or {}


def off_limits_check(profile: str, payload: Dict[str, Any], verbose: bool = False) -> Tuple[str, List[str]]:
    """The same judge the script graph's critic uses, on the script the skill wrote. A profile with no
    off_limits list costs nothing. Returns (status, reasons); see judge_off_limits."""
    spoken = " ".join([str(payload.get("hook") or ""), str(payload.get("on_screen_hook") or ""),
                       *map(str, payload.get("beats") or []), str(payload.get("close") or "")])
    topic = payload.get("topic") or payload.get("hook")
    return judge_off_limits(_creator_context(profile), topic, spoken, _generate, verbose)


def _save_file(profile: str, payload: Dict[str, Any]) -> str:
    out_dir = ensure_dir_exists(os.path.join(get_project_root(), "reports", "reels", profile, "scripts"))
    slug = re.sub(r"[^a-z0-9]+", "-", (payload.get("hook") or "script").lower()).strip("-")[:40] or "script"
    path = os.path.join(out_dir, f"{datetime.now():%Y-%m-%d}-{slug}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    return path


MIN_SIMILAR_REELS = 3
TRACKS = ("creator", "research")
REQUIRED_CONTEXT = ("creator_context", "lessons", "own_posts", "niche_brain")

# A profile can take its style from another account's successful scripts instead of its own past reels.
# While reports/reels/<profile>/reference-scripts-*.md exists, those scripts are the style source: `reference_scripts`
# replaces `own_posts` in context_used and style_from must name reels listed in that file. Rename or delete the file to go
# back to the creator's own reels. The file handling lives in style_reference.py (the script generator uses it too).
from socials.pipeline.script.style_reference import REEL_CODE as _REEL_CODE  # noqa: E402
from socials.pipeline.script.style_reference import reference_codes as style_reference_codes  # noqa: E402


def context_problems(payload: Dict[str, Any], reference: frozenset = frozenset()) -> List[str]:
    if str(payload.get("context_waived") or "").strip():
        return []
    used = {str(c).strip().lower() for c in payload.get("context_used") or []}
    required = [("reference_scripts" if c == "own_posts" else c) for c in REQUIRED_CONTEXT] if reference else REQUIRED_CONTEXT
    missing = [c for c in required if c not in used]
    if not missing:
        return []
    return [f"context_used is missing {', '.join(missing)}: read every source in the write-script skill (step 1) before "
            "writing, or set context_waived to the creator's reason"]


MIN_STYLE_POSTS = 3
MIN_SOURCE_TRANSCRIPTS = 2


def own_reels_read(profile: str, verbose: bool = False) -> int:
    """How many of the creator's own reels have a transcript to take the voice from."""
    from socials.db.creator_posts import InstagramCreatorPostsStorage
    return len(InstagramCreatorPostsStorage(profile).get_posts_with_context(verbose))


def style_problems(payload: Dict[str, Any], reference: frozenset = frozenset(), need: int = MIN_STYLE_POSTS) -> List[str]:
    """Checks that the script was written in the right cadence: enough reels in style_from (MIN_STYLE_POSTS) and
    enough usable source_transcripts (MIN_SOURCE_TRANSCRIPTS), plus the rule about unverified claims for
    creator-track scripts. With a reference-scripts file (`reference`), style_from must be reels listed in it and
    the creator's own past reels do not count. `need` is lower for a new account that has fewer reels than that.
    """
    own = [u for u in payload.get("style_from") or [] if str(u).strip()]
    problems = []
    if reference:
        listed = [u for u in own if (_REEL_CODE.search(str(u)) or [None, None])[1] in reference]
        if len(listed) < MIN_STYLE_POSTS or len(listed) < len(own):
            problems.append(f"style_from has {len(listed)} of {len(own)} reels from the reference-scripts file, need "
                            f"{MIN_STYLE_POSTS} and nothing else: the creator's own past reels are not a style source now; read "
                            "reports/reels/<profile>/reference-scripts-*.md and list the reels you followed")
    elif len(own) < need:
        problems.append(f"style_from has {len(own)} of the creator's own recent reels, need {need}: read their spoken "
                        "transcripts (creator_posts.video_context.full_transcript) and write in that cadence")
    if str(payload.get("track") or "").strip().lower() == "creator":
        good = [t for t in payload.get("source_transcripts") or []
                if isinstance(t, dict) and t.get("url") and len(str(t.get("text") or "")) >= 100]
        if len(good) < MIN_SOURCE_TRANSCRIPTS:
            problems.append(f"source_transcripts has {len(good)} usable entries (url, text), need {MIN_SOURCE_TRANSCRIPTS}: "
                            "a creator-track script starts from the spoken script of winning reels on the same topic, "
                            "not their captions")
        spoken = " ".join([str(payload.get("hook") or ""), *map(str, payload.get("beats") or []), str(payload.get("close") or "")])
        if "[FILL" in spoken:
            problems.append("a creator-track script has no gaps: verify every claim from a source or a run already done, "
                            "or leave the line out")
    return problems


def track_problems(payload: Dict[str, Any]) -> List[str]:
    """The script's track must be 'creator' (shaped by a top reel on the same topic, with shape_from) or
    'research' (our own run and findings).
    """
    track = str(payload.get("track") or "").strip().lower()
    if track not in TRACKS:
        return ["track must be 'creator' (shaped by a top reel on the same topic) or 'research' (our own run and findings): "
                "every topic gets one script of each"]
    if track == "creator":
        urls = {str(r.get("url") or r.get("code") or "") for r in payload.get("similar_reels") or [] if isinstance(r, dict)}
        if not payload.get("shape_from") or str(payload["shape_from"]) not in urls:
            return ["a creator-track script needs shape_from: the url of the similar_reels entry whose opening, beats and "
                    "close it follows"]
    return []


def research_problems(payload: Dict[str, Any]) -> List[str]:
    if str(payload.get("research_waived") or "").strip():
        return []
    reels = [r for r in payload.get("similar_reels") or [] if isinstance(r, dict)]
    good = [r for r in reels if (r.get("url") or r.get("code")) and r.get("plays") and r.get("hook")]
    if len(good) >= MIN_SIMILAR_REELS:
        return []
    return [f"similar_reels has {len(good)} usable entries (url, plays, hook), need {MIN_SIMILAR_REELS}: study the topic's "
            "best reels before the script, or set research_waived to the creator's reason"]


def save(profile: str, payload: Dict[str, Any], verbose: bool = False) -> int:
    """Check a skill-written script (hook present, grounding, share block, off-limits judge) and, if it
    passes, insert it and mark the idea scripted. Returns 0 when saved, 1 when refused; the reasons are
    printed.
    """
    if not payload.get("hook"):
        print("Not saved: the script has no hook.")
        return 1
    reference = style_reference_codes(profile)
    need = MIN_STYLE_POSTS
    if not reference and len(payload.get("style_from") or []) < need:
        need = min(need, own_reels_read(profile, verbose))
        if not need:
            print("No reels of your own have been read yet, so this script goes by the voice in your profile. Already posting? "
                  f"`socials instagram {profile} analyze` reads them.")
    reels, voice_issues = originality.load_voices(payload)
    payload = originality.fill_from_voices(payload, reels)
    for label, problems in (("context not read", context_problems(payload, reference)),
                            ("no opinion", originality.thinking_problems(payload)),
                            ("other creators not looked at", voice_issues),
                            ("no research on similar reels", research_problems(payload)),
                            ("track", track_problems(payload)),
                            ("not in the creator's style or not from the winners", style_problems(payload, reference, need)),
                            ("repeats another creator's words", originality.copied_lines(payload, reels))):
        if problems:
            print(f"Not saved: {label} —\n" + "\n".join(f"- {p}" for p in problems))
            return 1
    record = to_record(payload)
    idea_id = payload.get("idea_id")
    scripts = InstagramScriptsStorage(profile)

    existing = scripts.get_script_by_idea(idea_id, verbose) if idea_id else None
    own_trigger = ((existing or {}).get("manychat_trigger") or "").strip().upper()
    used = {(s.get("manychat_trigger") or "").strip().upper() for s in scripts.get_scripts(profile, verbose=verbose)}
    share_issues, grounding = check(payload, record, used - {"", own_trigger})
    if share_issues:
        print("Not saved: no real share reason —\n" + "\n".join(f"- {p}" for p in share_issues))
        return 1
    critic_status, critic_reasons = off_limits_check(profile, payload, verbose)
    if critic_status == "revise":
        print("Not saved: breaks the off-limits list (content_strategy.off_limits) —\n"
              + "\n".join(f"- {r}" for r in critic_reasons)
              + "\nChange the angle or the lines it names, then save again.")
        return 1
    if critic_status == "unreadable":
        print("WARNING: the off-limits check could not read the model's answer, so this script was NOT checked "
              "against the off-limits list. Saved with criticSkipped; re-save to check it again.")

    closeness_status, borrowed = originality.borrowed_ideas(payload, reels, _generate, verbose)
    if closeness_status == "revise":  # listed, not refused: the model also flags plain facts both videos need
        print("REVIEW THESE LINES, they may repeat another creator's point (a shared fact is fine, a borrowed comparison "
              "or conclusion is not; rewrite those and save again):\n" + "\n".join(f"- {b}" for b in borrowed))
    if closeness_status == "unreadable":
        print("WARNING: the check against other creators' lines could not read the model's answer, so it was NOT done. "
              "Saved with closenessSkipped; re-save to check it again.")

    if not idea_id:
        path = _save_file(profile, payload)
        print(f"No idea row, so nothing to attach it to in the DB — saved to {path}")
        _print_grounding(grounding)
        return 0

    idea = InstagramIdeasStorage(profile).get_idea_by_id(idea_id, verbose)
    if not idea or idea.get("profile_slug") != profile:
        print(f"Not saved: idea {idea_id} not found for profile {profile}.")
        return 1

    if existing:
        old = _load_json_field(existing.get("quality_checklist")) or {}
        if not isinstance(old, dict) or old.get("generator") != GENERATOR:
            print(f"Not saved: idea {idea_id[:8]} already has a script from another generator "
                  f"(script {existing['id']}). Present that one instead (write-script skill, step 2).")
            return 1
        track = str(payload.get("track") or "").strip().lower()
        if old.get("track") and old["track"] != track:
            sibling = {**payload, "label": f"{idea_id[:8]}-{track}", "topic": idea.get("core_topic") or idea_id[:8]}
            path = _save_file(profile, sibling)
            print(f"Idea {idea_id[:8]} already has its {old['track']} script in the DB; saved the {track} script "
                  f"as a file, label {sibling['label']}: {path}")
            _print_grounding(grounding)
            return 0
        record["quality_checklist"] = build_checklist(payload, record, grounding, old.get("draftSnapshot"), critic_status,
                                                      closeness_status, borrowed)
        if not scripts.update_script_content(existing["id"], record, verbose):
            print("Not saved: database update failed.")
            return 1
        print(f"Updated script {existing['id']} for idea {idea_id[:8]} (first save kept as the edit baseline).")
    else:
        record.update(id=str(uuid.uuid4()), idea_id=idea_id, profile_slug=profile, status="draft")
        record["quality_checklist"] = build_checklist(payload, record, grounding, None, critic_status, closeness_status, borrowed)
        if not scripts.insert_script(record, verbose):
            print("Not saved: database insert failed.")
            return 1
        InstagramIdeasStorage(profile).update_idea_status(idea_id, "scripted", verbose)
        print(f"Saved script {record['id']} for idea {idea_id[:8]}; idea marked scripted.")
        show({**record, "caption": payload.get("caption")}, idea_id)
    _print_grounding(grounding)
    return 0


def _print_grounding(grounding: List[str]) -> None:
    if grounding:
        print("SAVED WITH ISSUES — fix these lines and save again:\n" + "\n".join(f"- {p}" for p in grounding))


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2:
        print("Usage: python -m socials.pipeline.script.save_skill_script <profile_slug> <script.json> [--verbose]")
        return 1
    with open(argv[1], encoding="utf-8") as f:
        payload = json.load(f)
    return save(argv[0], payload, verbose="--verbose" in argv)


if __name__ == "__main__":
    sys.exit(main())
