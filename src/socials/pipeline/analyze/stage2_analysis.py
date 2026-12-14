"""Stage 2 of the analyzer: scores each post against the built-in content rules (rule set A for talking-head
videos, rule set B for silent/visual ones, chosen per post from has_spoken_dialogue), then writes a
profile-level verdict, patterns and top improvements.
"""
import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from socials.ai.client import AIRequestBuilder
from socials.utils.logger_util import _log as log
from socials.db.creator_analyses import InstagramCreatorAnalysesStorage
from socials.pipeline.context.creator_context import normalize_creator_context, render_context_block


RULE_A_TERMS = [
    "verbal hook", "spoken script", "south park", "microloop", "micro-loop", "micro loop",
    "novelty spike", "but/therefore", "script structure", "hooks layer stacked",
]
RULE_B_TERMS = [
    "music sync", "music-synced", "beat-drop", "beat drop", "peak shot", "peak moment",
    "shot variety", "location legible", "striking open shot", "consistent aesthetic",
    "caption carries value",
]


_KB_RULES = """
This creator's content can be either TALKING-HEAD (on-camera, verbal narration) or SILENT/VISUAL
(faceless, music-driven, no dialogue — travel b-roll, aesthetic montages, etc). Determine which
format each post is from its video_context (music_present, hook_type, has_personal_angle,
content_summary) and score it against the matching rule set below. Do not penalize a silent/visual
post for lacking a verbal hook or spoken script — that's the wrong rubric for that format.

═══ RULE SET A — TALKING-HEAD (on-camera, verbal narration) ═══

1. IDEA FILTER — all must be true:
   - Creator has first-hand experience (not generic tutorial)
   - Real personal POV, not generic
   - Specific quantified outcome (a number: time saved, money, output count)
   - Single idea only — no two ideas in one video
   - Clear share reason and save reason

2. HOOK — 3-Layer Stack (first 0–10% of video):
   - Verbal: under 15 words, no tool/brand name in first 5 seconds, curiosity gap or fear trigger
   - Written: 3–5 word text overlay at 0:00
   - Visual: most impressive result on screen immediately
   HARD RULES: tool/brand never named in first 5 seconds; result visible within 5 seconds

3. SCRIPT STRUCTURE:
   - BUT/THEREFORE transitions — no passive "and then", "next", "also"
   - At least one curiosity micro-loop (gap opened, then closed)
   - 70% novelty spike — most counter-intuitive insight at the 70% timestamp
   Beat positions (% of video): Hook 0–10%, Problem 10–30%, Reveal 30–55%, Before/After+Spike 55–75%, Insight 75–85%, CTA 90–100%

4. VISUAL & FILMING:
   - Outcome on screen within first 10% of video
   - No static shot held longer than 5 seconds
   - Pattern interrupt before 10-second mark
   - Key result/outcome shown on screen, not only described verbally
   - Complex detail abstracted — viewer isn't forced to parse raw data/jargon on screen

5. CAPTION & DISTRIBUTION:
   - Caption must NOT start with creator name or tool name
   - Comment trigger keyword present (comment-triggered DM automation CTA, e.g. ManyChat — whatever tool this creator actually uses)
   - Specific deliverable named (not just "link in bio")
   - Hashtag count: 3–6 (not fewer, not more)

6. QUALITY CHECKLIST:
   - beforeAfterPresent, outcomeInFirst10Pct, oneIdeaOnly, resultShownNotTold
   - exactNumberUsed, ctaSeededEarly, hooksLayerStacked, 70pctSpikeSet
   - southParkTransitions, microLoopPresent

═══ RULE SET B — SILENT / VISUAL (faceless, music-driven, no dialogue) ═══

1. IDEA FILTER — all must be true:
   - Genuine first-hand footage (not stock/generic)
   - A clear single visual story or moment, not a random clip dump
   - Something specific and nameable the viewer takes away (a place, a moment, a feeling)
   - Clear share reason (aesthetic/aspirational/relatable) and save reason (a place/idea to revisit)

2. HOOK — Visual + Written Stack (first 0–10% of video):
   - Visual: most striking/beautiful/surprising shot leads, not a slow build-up
   - Written: on-screen text overlay naming the place/moment/hook within first 2 seconds (if used)
   - Music: track choice and beat-drop timing matches the visual cut, sets the tone immediately
   HARD RULE: never open on a static/dead frame — motion or a strong establishing shot in shot 1

3. STRUCTURE (visual pacing, not dialogue):
   - Clear cut rhythm synced to music beats — no random-length holds
   - A visual "peak" moment (best shot / biggest reveal) placed around 60–80% of the runtime
   - Before/after or contrast cuts where relevant (e.g. crowded vs empty, sunrise vs sunset)
   Beat positions (% of video): Hook 0–10%, Build 10–55%, Peak shot 55–80%, Close/CTA 80–100%

4. VISUAL & FILMING:
   - Shot variety (wide/close/movement) — no single static shot held longer than 3-4 seconds
   - Location/context legible within the first 10% (viewer knows roughly where/what this is)
   - Color grading / aesthetic consistency across cuts

5. CAPTION & DISTRIBUTION (this is where the "hook" work shifts to, since there's no voiceover):
   - Caption carries the value the video's audio can't: the place name, practical tip, or story
   - Specific, actionable detail in the caption (not just a vibe/emoji caption)
   - Comment trigger keyword present (comment-triggered DM automation CTA, e.g. ManyChat — whatever tool this creator actually uses) if there's an offer
   - Hashtag count: 3–6

6. QUALITY CHECKLIST:
   - strikingOpenShot, musicSyncedCuts, peakMomentPlaced, locationLegibleEarly,
   - captionCarriesValue, shotVarietyPresent, consistentAesthetic
"""


_STAGE2_PROMPT = """\
You are a short-form video content analyst.

CREATOR CONTEXT (from their profile):
{creator_context_block}

UNIVERSAL CONTENT CREATION RULES:
{kb_rules}

VIDEO CONTEXTS (one per post from this creator's profile):
{video_contexts_block}

TASK:
For EACH post, first decide "content_format": "talking_head" (RULE SET A) or "silent_visual"
(RULE SET B). Use video_context.has_spoken_dialogue if present (true → talking_head, false →
silent_visual); if it's missing or "unclear", infer from music_present/hook_type/has_personal_angle/
content_summary instead. Then evaluate that post ONLY against the matching rule set — never score
a silent_visual post on verbal/script fields, and never score a talking_head post on the
visual-only rules. Identify per-post gaps and cross-profile content patterns.

CRITICAL — this format scoping also applies to the profile-level synthesis, not just per-video
scoring: "what_you_consistently_miss", "what_you_never_do", and "top_3_profile_improvements" must
ONLY reference rules from the rule set(s) actually matched across this creator's posts. If every
post is silent_visual, NEVER list a RULE SET A concept (verbal hook, talking-head, spoken script,
South Park transitions) as something "missing" or "never done" — that rule set doesn't apply to
their format, so it cannot be a gap or a violated rule. It is fine to suggest trying a different
format as ONE improvement idea, but frame it explicitly as a strategic format-diversification
suggestion, not as a rule they're failing.

SCORING RUBRIC — applies to every *_score field and overall_kb_alignment below. ALWAYS an integer
0-10. NEVER 0-100, NEVER 0-1/a fraction, NEVER any other scale, regardless of how the rest of this
prompt is phrased:
  0-2  = almost entirely absent — this dimension's checklist items are essentially all unmet
  3-4  = weak — one or two checklist items present, most missing
  5-6  = average — roughly half the applicable checklist items met
  7-8  = strong — most items met, only minor gaps
  9-10 = fully executed — every applicable checklist item for this dimension is met
Score idea_filter_score, strategy_score, hook_score, script_score, visual_score, caption_score
independently, each against only the matched rule set's checklist for that dimension.
overall_kb_alignment is your holistic 0-10 judgment for the post, not a mechanical average of the
others. avg_hook_score / avg_script_score / avg_caption_score / avg_overall_alignment in
profile_patterns must be the arithmetic mean of the corresponding per_video values on this same
0-10 scale.

Respond ONLY as valid JSON — no prose, no markdown fences:
{{
  "profile_slug": "{profile_slug}",
  "posts_analyzed": {posts_analyzed},
  "analyzed_at": "{analyzed_at}",

  "per_video": [
    {{
      "post_url": "<url>",
      "content_format": "talking_head | silent_visual",
      "idea_filter_score": "<integer 0-10 — section 1 IDEA FILTER adherence>",
      "strategy_score": "<integer 0-10>",
      "hook_score": "<integer 0-10 — section 2 HOOK adherence for whichever rule set matched>",
      "script_score": "<integer 0-10 — section 3 adherence: SCRIPT STRUCTURE (talking_head) or STRUCTURE/visual pacing (silent_visual). This is NOT 'did they speak' — for silent_visual, score cut rhythm, peak-shot placement, before/after contrast cuts instead. Never default this to 0 just because content_format is silent_visual.>",
      "visual_score": "<integer 0-10 — section 4 VISUAL & FILMING adherence>",
      "caption_score": "<integer 0-10 — section 5 CAPTION & DISTRIBUTION adherence>",
      "overall_kb_alignment": "<integer 0-10>",
      "overall_verdict": "strong | average | weak",
      "what_works": "<one sentence>",
      "what_is_missing": "<one sentence — biggest single gap, in terms relevant to this post's content_format>",
      "improvement_tips": ["<tip 1>", "<tip 2>"],
      "eov_detected": "vindication | urgency | curiosity | relief | none",
      "archetype_detected": "absurdity | cleverness | perspective_shift | viewer_connection | tension_building | none",
      "hook_verbal_present": false,
      "hook_written_present": false,
      "hook_visual_present": false,
      "south_park_transitions": false,
      "micro_loop_present": false,
      "spike_at_70_percent": false,
      "outcome_quantified": false,
      "cta_trigger_present": false,
      "specific_offer_named": false
    }}
  ],

  "profile_patterns": {{
    "dominant_content_format": "talking_head | silent_visual | mixed",
    "most_used_archetype": "",
    "most_used_eov": "",
    "avg_hook_score": "<float 0-10>",
    "avg_script_score": "<float 0-10>",
    "avg_caption_score": "<float 0-10>",
    "avg_overall_alignment": "<float 0-10>",
    "what_you_consistently_do_well": ["<pattern>"],
    "what_you_consistently_miss": ["<gap>"],
    "what_you_never_do": ["<a rule FROM THE MATCHED RULE SET that's absent in ALL posts of that format. A per-video checklist field being false/absent on a silent_visual post does NOT make it a candidate here if that field belongs to RULE SET A (south_park_transitions, micro_loop_present, spike_at_70_percent, hook_verbal_present, exactNumberUsed) — those are N/A for silent_visual, not failed, so never list them or their prose equivalents ('verbal hooks', 'micro-loops', 'South Park transitions', 'novelty spike'). Same in reverse for talking_head posts and RULE SET B fields (musicSyncedCuts, peakMomentPlaced, strikingOpenShot, locationLegibleEarly). If you run out of genuinely-applicable gaps within the matched rule set, DO NOT reach into the other rule set to pad this list to 2-3 items — not even with a disclaimer like '(in talking-head content)' or '(in silent-visual content)' tacked onto an otherwise-wrong-ruleset item. A shorter list, or even an empty array, is correct and expected when the creator covers most of their own rule set well.>"],
    "highest_engagement_pattern": "<what top-performing posts share>",
    "lowest_engagement_pattern": "<what lowest-performing posts share>"
  }},

  "profile_verdict": "strong | average | weak",
  "profile_verdict_reason": "<one sentence>",

  "top_3_profile_improvements": [
    {{
      "priority": 1,
      "improvement": "<specific change to make, within their current content_format unless explicitly framed as a format-diversification suggestion>",
      "applies_to_posts": ["<post_url>"],
      "expected_impact": "<why this matters — metric or signal it affects>"
    }},
    {{
      "priority": 2,
      "improvement": "<specific change to make>",
      "applies_to_posts": ["<post_url>"],
      "expected_impact": "<why this matters>"
    }},
    {{
      "priority": 3,
      "improvement": "<specific change to make>",
      "applies_to_posts": ["<post_url>"],
      "expected_impact": "<why this matters>"
    }}
  ]
}}
"""


def _build_creator_context_block(creator_context: Dict[str, Any]) -> str:
    if not creator_context:
        return "(no creator context provided — evaluate against the universal rules only)"
    return render_context_block(normalize_creator_context(creator_context))


def _build_video_contexts_block(posts_with_context: List[Dict[str, Any]]) -> str:
    """The numbered Stage 1 contexts of all posts, as the text block the Stage 2 prompt reads."""
    blocks = []
    for i, post in enumerate(posts_with_context):
        post_url = post.get("post_url", "")
        context = post.get("video_context") or {}
        if isinstance(context, str):
            try:
                context = json.loads(context)
            except Exception:
                context = {}
        block = f"--- POST {i + 1}: {post_url} ---\n"
        block += json.dumps(context, indent=2)
        blocks.append(block)
    return "\n\n".join(blocks)


def _parse_stage2_response(raw: str, profile_slug: str, verbose: bool) -> Optional[Dict[str, Any]]:
    try:
        clean = raw.strip()
        if clean.startswith("```"):
            clean = re.sub(r"```(?:json)?\n?|\n?```", "", clean).strip()
        return json.loads(clean)
    except (json.JSONDecodeError, ValueError):
        log(f"[stage2] Failed to parse JSON response for {profile_slug}.", verbose, is_warning=True)
        return None


def _scrub_rule_leakage(report: Dict[str, Any], profile_slug: str, verbose: bool) -> Dict[str, Any]:
    """Remove any entry in the profile summary that cites the wrong rule set's vocabulary (the model does not
    reliably obey the prompt), using RULE_A_TERMS / RULE_B_TERMS.
    """
    patterns = report.get("profile_patterns") or {}
    dominant_format = patterns.get("dominant_content_format", "")
    wrong_terms = {"talking_head": RULE_B_TERMS, "silent_visual": RULE_A_TERMS}.get(dominant_format)
    if not wrong_terms:
        return report

    def _leaks(text: str) -> bool:
        lowered = text.lower()
        return any(term in lowered for term in wrong_terms)

    for field in ("what_you_consistently_miss", "what_you_never_do"):
        entries = patterns.get(field) or []
        kept = [e for e in entries if not _leaks(str(e))]
        if len(kept) != len(entries):
            log(f"[stage2] Scrubbed {len(entries) - len(kept)} rule-leakage entry from "
                f"{field} for {profile_slug} (profile is {dominant_format})", True, is_warning=True)
            patterns[field] = kept
    report["profile_patterns"] = patterns

    improvements = report.get("top_3_profile_improvements") or []
    kept_improvements = [imp for imp in improvements if not _leaks(str(imp.get("improvement", "")))]
    if len(kept_improvements) != len(improvements):
        log(f"[stage2] Scrubbed {len(improvements) - len(kept_improvements)} rule-leakage "
            f"improvement(s) for {profile_slug} (profile is {dominant_format})", True, is_warning=True)
        report["top_3_profile_improvements"] = kept_improvements

    return report


_SUB_SCORE_FIELDS = ("idea_filter_score", "strategy_score", "hook_score", "script_score", "visual_score", "caption_score", "overall_kb_alignment")


def _normalize_score_scale(report: Dict[str, Any], profile_slug: str, verbose: bool) -> Dict[str, Any]:
    """If the model scored 0-1 instead of the requested scale, rescale those sub-scores."""
    per_video = report.get("per_video") or []
    rescaled_count = 0
    for v in per_video:
        vals = [v.get(f) for f in _SUB_SCORE_FIELDS if isinstance(v.get(f), (int, float))]
        if vals and all(0 <= val <= 1 for val in vals) and any(val not in (0, 1) for val in vals):
            for f in _SUB_SCORE_FIELDS:
                if isinstance(v.get(f), (int, float)):
                    v[f] = round(v[f] * 10, 1)
            rescaled_count += 1
    if rescaled_count:
        log(f"[stage2] Rescaled {rescaled_count} video(s) from a 0-1 to 0-10 scale for {profile_slug} "
            f"(model violated the explicit 0-10-only instruction).", True, is_warning=True)
        report["per_video"] = per_video

    patterns = report.get("profile_patterns") or {}
    _AGG_FIELDS = ("avg_hook_score", "avg_script_score", "avg_caption_score", "avg_overall_alignment")
    agg_vals = [patterns.get(f) for f in _AGG_FIELDS if isinstance(patterns.get(f), (int, float))]
    if agg_vals and all(0 <= val <= 1 for val in agg_vals) and any(val not in (0, 1) for val in agg_vals):
        for f in _AGG_FIELDS:
            if isinstance(patterns.get(f), (int, float)):
                patterns[f] = round(patterns[f] * 10, 1)
        log(f"[stage2] Rescaled profile_patterns aggregate scores from 0-1 to 0-10 for {profile_slug}.", True, is_warning=True)
        report["profile_patterns"] = patterns

    return report


def run_stage2(
    profile_slug: str,
    posts_with_context: List[Dict[str, Any]],
    creator_context: Dict[str, Any],
    model_name: str,
    verbose: bool = False,
) -> Optional[Dict[str, Any]]:
    """Send all contexts and the creator_context to the model, clean the report, store it in
    creator_profile_analyses and return it (None if the call or parsing failed).
    """
    if not posts_with_context:
        log("[stage2] No posts with context to analyze.", verbose, is_warning=True)
        return None

    now = datetime.now().isoformat()
    prompt = _STAGE2_PROMPT.format(
        creator_context_block=_build_creator_context_block(creator_context),
        kb_rules=_KB_RULES,
        video_contexts_block=_build_video_contexts_block(posts_with_context),
        profile_slug=profile_slug,
        posts_analyzed=len(posts_with_context),
        analyzed_at=now,
    )

    log(f"[stage2] Sending batch of {len(posts_with_context)} posts to Gemini...", True)

    raw_result, _ = (
        AIRequestBuilder()
        .with_prompt(prompt)
        .using_model(model_name)
        .build()
    )

    if not raw_result:
        log("[stage2] No response from Gemini.", True, is_error=True)
        return None

    report = _parse_stage2_response(raw_result, profile_slug, verbose)
    if not report:
        return None

    report = _scrub_rule_leakage(report, profile_slug, verbose)
    report = _normalize_score_scale(report, profile_slug, verbose)

    storage = InstagramCreatorAnalysesStorage(profile_slug)
    avg_alignment = report.get("profile_patterns", {}).get("avg_overall_alignment", 0.0)
    push_data = {
        "posts_analyzed": len(posts_with_context),
        "per_video": report.get("per_video", []),
        "profile_patterns": report.get("profile_patterns", {}),
        "top_3_improvements": report.get("top_3_profile_improvements", []),
        "profile_verdict": report.get("profile_verdict", ""),
        "avg_kb_alignment": avg_alignment,
        "model_used": model_name,
    }
    storage.push_analysis(push_data, verbose=verbose)
    log(f"[stage2] Profile analysis saved to DB. Verdict: {report.get('profile_verdict', 'unknown')}", True)

    return report
