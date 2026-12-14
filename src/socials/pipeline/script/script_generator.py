"""Script generation entry point (`instagram <profile> script <idea-id>`) and the helpers that build the
prompt's grounding blocks. The step-by-step flow (load, build prompt, generate, validate, critic, save or
refuse) is the graph in pipeline/script/graph.py.
"""
import sys
import json
import re

from socials.db.ideas import InstagramIdeasStorage
from socials.db.scripts import InstagramScriptsStorage
from socials.db.scouter import InstagramScouterStorage
from socials.db.niche_brain import InstagramNicheBrainStorage
from socials.db.creator_posts import InstagramCreatorPostsStorage
from socials.db.learning import InstagramLearningStorage
from socials.pipeline.script import style_reference

from socials.ai.client import AIRequestBuilder



def _load_json_field(val):
    if isinstance(val, str):
        try:
            return json.loads(val)
        except (json.JSONDecodeError, TypeError):
            return val
    return val


def _build_own_kb_block(profile_slug: str, verbose: bool):
    """No self-audit block and no observed-format override: the knowledge base was deleted 2026-11-28 (in git history).
    Returns (text block, dominant content format)."""
    return "", None


def _resolve_content_format(dominant_format, creator_context: dict) -> str:
    """'talking_head' or 'silent_visual': the observed dominant format of the creator's own posts wins, else
    the declared format_prefs, else talking_head.
    """
    if dominant_format in ("talking_head", "silent_visual"):
        return dominant_format

    format_prefs = (creator_context or {}).get("format_prefs", {}) or {}
    primary_format = (format_prefs.get("primary_format") or "").lower()
    on_camera = (format_prefs.get("on_camera") or "").lower()

    if "silent" in primary_format or "visual" in primary_format or "broll" in primary_format:
        if "talking" not in primary_format and on_camera not in ("on_camera", "talking_head"):
            return "silent_visual"

    return "talking_head"


def _build_niche_block(profile_slug: str, verbose: bool) -> str:
    niche = InstagramNicheBrainStorage(profile_slug).get_latest(verbose)
    if not niche:
        return "(no niche brain available yet)"

    niche_prompt = _load_json_field(niche.get("niche_prompt"))
    trends = _load_json_field(niche.get("trends"))

    return (
        f"Niche brain (version {niche.get('version')}): {json.dumps(niche_prompt)}\n"
        f"Trends: {json.dumps(trends)}"
    )

OWN_VIDEOS_TOP = 6
OWN_VIDEOS_RECENT = 6
OWN_TRANSCRIPT_CHARS = 500


def _build_own_videos_block(profile_slug: str, verbose: bool) -> str:
    """The creator's own past videos (their best and most recent): the only record of what they have really
    made and how they talk. A placeholder if none are analysed.
    """
    posts = InstagramCreatorPostsStorage(profile_slug).get_posts_with_context(verbose)
    rows = []
    for p in posts:
        vc = _load_json_field(p.get("video_context")) or {}
        if isinstance(vc, dict):
            rows.append((p, vc))
    if not rows:
        return "(no own videos analysed yet)"

    top = sorted(rows, key=lambda r: r[1].get("engagement_rate_pct") or 0, reverse=True)[:OWN_VIDEOS_TOP]
    recent = sorted(rows, key=lambda r: str(r[0].get("scraped_at") or ""), reverse=True)
    picked, seen = [], set()
    for p, vc in top + recent:
        if p["post_url"] in seen:
            continue
        seen.add(p["post_url"])
        picked.append((p, vc))
        if len(picked) >= OWN_VIDEOS_TOP + OWN_VIDEOS_RECENT:
            break

    # With a style reference the past videos only prove what the creator has really made: no hook
    # and no transcript, so they cannot set the style.
    facts_only = bool(style_reference.reference_paths(profile_slug))
    lines = []
    for p, vc in picked:
        if facts_only:
            lines.append(f"- {vc.get('content_summary') or ''}\n  Claim: {vc.get('core_claim') or ''}")
            continue
        transcript = (vc.get("full_transcript") or "").strip()
        lines.append(
            f"- [{vc.get('engagement_rate_pct', '?')}% engagement] {vc.get('content_summary') or ''}\n"
            f"  Hook: {vc.get('hook_opening_line') or ''}\n"
            f"  Claim: {vc.get('core_claim') or ''}\n"
            f"  Transcript: {transcript[:OWN_TRANSCRIPT_CHARS]}{'…' if len(transcript) > OWN_TRANSCRIPT_CHARS else ''}"
        )
    return "\n".join(lines)


def _build_style_reference_block(profile_slug: str) -> str:
    """The successful scripts that new scripts are shaped by (reports/reels/<profile>/reference-scripts-*.md), or
    "" when the profile has none."""
    return style_reference.reference_block(profile_slug)


BREAKDOWN_CHARS = 3500


def _render_video_breakdown(vb) -> str:
    """The source reel's shot-by-shot breakdown (hook, timeline, speech, editing, CTA) as prompt text, or a note that
    there is none. Cut to BREAKDOWN_CHARS."""
    if not isinstance(vb, dict) or not vb:
        return ("(no shot-by-shot breakdown stored for this source reel: do not invent what it looked like or how the "
                "creator spoke; study the reel first)")
    hook, speech, editing, cta = (vb.get(k) or {} for k in ("hook", "speech", "editing", "cta"))
    lines = [f"Format: {vb.get('format')} · {vb.get('duration_sec')} s",
             f"HOOK 0-3 s: sees: {hook.get('first_3s_visual')} | says: \"{hook.get('first_3s_spoken')}\" | text: {hook.get('on_screen_text')}"]
    for shot in vb.get("timeline") or []:
        if isinstance(shot, dict):
            lines.append(f"[{shot.get('t')}] {shot.get('visual')} | text: {shot.get('on_screen_text')} | says: {shot.get('spoken')}")
    lines.append(f"SPEECH: {speech.get('language')}, {speech.get('words_per_second')} words/s, hook style {speech.get('hook_style')}, "
                 f"delivery: {speech.get('delivery')}")
    lines.append(f"EDITING: {editing.get('cut_count')} cuts, avg shot {editing.get('avg_shot_length_sec')} s, captions: {editing.get('captions')}, "
                 f"sound: {editing.get('music_or_sound')}")
    lines.append(f"CTA at {cta.get('t')}: \"{cta.get('line')}\" ({cta.get('mechanic')})")
    text = "\n".join(lines)
    return text[:BREAKDOWN_CHARS] + ("…" if len(text) > BREAKDOWN_CHARS else "")


def _build_source_learning_block(learning_id, verbose: bool) -> str:
    """The learning (why it worked) of the target post this idea came from, with its real numbers and its
    shot-by-shot breakdown, or a placeholder when none is recorded.
    """
    if not learning_id:
        return "(no source post recorded for this idea)"
    learning = InstagramLearningStorage("global").get_learning_by_id(str(learning_id), verbose)
    if not learning:
        return "(source post not found)"
    tool_data = _load_json_field(learning.get("tool_data"))
    raw = _load_json_field(learning.get("raw_data"))
    raw = raw if isinstance(raw, dict) else {}
    stats = ", ".join(f"{label} {raw[key]:,}" for label, key in (("likes", "num_of_likes"), ("views", "num_of_views"),
                                                                 ("comments", "num_of_comments"), ("followers", "num_of_followers"))
                      if isinstance(raw.get(key), (int, float)) and raw[key] >= 0)
    if isinstance(raw.get("views_multiple"), (int, float)):
        stats += f", {raw['views_multiple']}x its author's usual views"
    return (
        f"Post: {learning.get('post_url')}\n"
        f"Performance (public numbers): {stats or '(not recorded)'}\n"
        f"Caption: {(learning.get('caption') or '')[:600]}\n"
        f"Why it works: {learning.get('short_explanation') or ''}\n"
        f"Detail: {(learning.get('long_explanation') or '')[:1200]}\n"
        f"Tool data: {json.dumps(tool_data) if tool_data else '(none)'}\n"
        f"SHOT-BY-SHOT BREAKDOWN OF THE SOURCE REEL (what is on screen and what is said, by time):\n"
        f"{_render_video_breakdown(_load_json_field(learning.get('video_breakdown')))}"
    )


def _build_recent_scripts_block(scripts_storage, profile_slug: str, verbose: bool, limit: int = 15):
    scripts = scripts_storage.get_scripts(profile_slug, verbose=verbose)
    triggers = {(s.get("manychat_trigger") or "").strip().upper() for s in scripts} - {""}
    scripts = sorted(scripts, key=lambda s: str(s.get("generated_at") or ""), reverse=True)[:limit]
    if not scripts:
        return "(none yet)", triggers
    return "\n".join(f"- trigger {s.get('manychat_trigger')}: {s.get('verbal_hook')}" for s in scripts), triggers


_BRACKETED = re.compile(r"\[[^\]]*\]")
# a trailing "+" ("10+ hours") is a claim of its own: it is kept as the unit so the small-number exemption
# below does not wave it through
_NUMBER = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?:\s*(k\b|%|x\b)|(\+))?", re.IGNORECASE)


def _numbers_in(text: str) -> list:
    found = []
    for m in _NUMBER.finditer(text or ""):
        raw, unit = m.group(1), (m.group(2) or m.group(3) or "").lower()
        try:
            value = float(raw.replace(",", ""))
        except ValueError:
            continue
        if unit == "k":
            value *= 1000
        found.append((m.group(0).strip(), value, unit))
    return found


def _spoken_text(data: dict) -> str:
    hook = data.get("hook") or {}
    beats = data.get("scriptBeats") or data.get("shotList") or {}
    beat_text = " ".join(str(v) for v in beats.values()) if isinstance(beats, dict) else json.dumps(beats)
    return " ".join([str(hook.get("verbal") or ""), str(hook.get("written") or ""), str(hook.get("swapHook") or ""),
                     beat_text, str(data.get("caption") or "")])


def _derived_keys(nums: list) -> set:
    values = sorted({v for _, v, u in nums if u in ("", "k") and v > 0})[:40]
    out = set()
    for a in values:
        for b in values:
            if a <= b:
                continue
            pct = (a - b) / a * 100
            out |= {(round(pct), "%"), (int(pct), "%"), (round(b / a * 100), "%"),
                    (round(a / b), "x"), (round(a / b, 1), "x")}
    return {(float(v), u) for v, u in out}


def _grounding_problems(data: dict, source_text: str, used_triggers: set) -> list:
    """Check a generated script against its sources: numbers that are not in the idea, source post or past
    videos, FILL slots that were pre-filled, and a DM trigger recent scripts already use. Returns the list
    of problems.
    """
    problems = []
    sourced = _numbers_in(source_text)
    known = {(v, u if u in ("%", "x") else "") for _, v, u in sourced} | _derived_keys(sourced)
    spoken = _spoken_text(data)
    for slot in _BRACKETED.findall(spoken):
        if slot.upper().startswith("[FILL") and _numbers_in(slot):
            problems.append(f"FILL slot pre-filled with a number: {slot} — leave the value blank")
    unsourced = []
    for shown, value, unit in _numbers_in(_BRACKETED.sub(" ", spoken)):
        if (value, unit if unit in ("%", "x") else "") in known or (not unit and value <= 10):
            continue
        if shown not in unsourced:
            unsourced.append(shown)
    if unsourced:
        problems.append("numbers not in the idea, source post or past videos: " + ", ".join(unsourced)
                        + " — replace each with a [FILL: what to measure] slot or drop it")
    trigger = (data.get("manychatTrigger") or "").strip().upper()
    if trigger and trigger in used_triggers:
        problems.append(f"DM trigger '{trigger}' is already used — pick one not in: {', '.join(sorted(used_triggers))}")
    return problems


def _parse_json(response_text: str):
    clean_json = (response_text or "").strip()
    if clean_json.startswith("```"):
        clean_json = re.sub(r"```(?:json)?\n?|\n?```", "", clean_json).strip()
    return json.loads(clean_json)


def _generate(prompt: str, verbose: bool):
    response_text, _ = AIRequestBuilder().with_prompt(prompt).max_retries(3).build()
    if not response_text:
        return None, None
    try:
        return _parse_json(response_text), response_text
    except json.JSONDecodeError:
        return None, response_text


def run_script_generator(idea_id: str, verbose: bool = False):
    """Generate and save a script for an idea. The flow itself (load -> prompt -> generate -> validate ->
    retry/refuse -> save) is the graph in socials.pipeline.script.graph; this is the entry point."""
    # imported here because script_graph imports this module for the helpers above
    from socials.pipeline.script.graph import ScriptState, build_script_graph
    graph = build_script_graph(InstagramIdeasStorage(), InstagramScriptsStorage(), InstagramScouterStorage())
    state, _trace = graph.run(ScriptState(idea_id=idea_id, verbose=verbose))
    return state


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python script_generator.py <profile_slug> <idea_id> [--verbose]")
        sys.exit(1)
        
    profile_target = sys.argv[1]
    idea_target = sys.argv[2]
    is_verbose = "--verbose" in sys.argv

    try:  # `tracking ideas` prints the first 8 characters of an id; accept that or the full id
        idea_target = InstagramIdeasStorage().resolve_idea_id(profile_target, idea_target, is_verbose)
    except ValueError as e:
        print(f"ERROR: {e}")
        sys.exit(1)
    run_script_generator(idea_target, is_verbose)
