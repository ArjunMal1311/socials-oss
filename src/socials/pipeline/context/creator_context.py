"""creator_context is the rich JSON that describes a creator (identity, offer, audience, voice,
content_strategy, format_prefs). It is supplied by the CRM or derived, and every prompt that uses it must
go through normalize_creator_context + render_context_block, which fill in older flat shapes.
"""
from typing import Any, Dict, List


def _get(d: Dict[str, Any], *path, default=""):
    cur = d
    for key in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
        if cur is None:
            return default
    return cur


def normalize_creator_context(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Return the six standard sections with defaults filled in, and back-fill the older flat keys, so prompts
    can rely on one shape.
    """
    raw = raw or {}

    identity = raw.get("identity") if isinstance(raw.get("identity"), dict) else {}
    offer = raw.get("offer") if isinstance(raw.get("offer"), dict) else {}
    voice = raw.get("voice") if isinstance(raw.get("voice"), dict) else {}
    audience = raw.get("audience") if isinstance(raw.get("audience"), dict) else {}
    format_prefs = raw.get("format_prefs") if isinstance(raw.get("format_prefs"), dict) else {}
    content_strategy = raw.get("content_strategy") if isinstance(raw.get("content_strategy"), dict) else {}
    meta = raw.get("meta") if isinstance(raw.get("meta"), dict) else {}

    what_they_make = raw.get("what_they_make") or offer.get("what_they_make") or ""
    target_audience = raw.get("target_audience") or audience.get("who") or ""
    content_goal = raw.get("content_goal") or identity.get("content_goal") or ""
    first_hand_rule = raw.get("first_hand_rule") or offer.get("unique_mechanism") or ""

    normalized: Dict[str, Any] = {
        **raw,
        "what_they_make": what_they_make,
        "target_audience": target_audience,
        "content_goal": content_goal,
        "first_hand_rule": first_hand_rule,
        "identity": identity,
        "offer": offer,
        "voice": voice,
        "audience": audience,
        "format_prefs": format_prefs,
        "content_strategy": content_strategy,
        "meta": meta,
    }
    return normalized


def derive_learning_prompt(creator_context: Dict[str, Any]) -> str:
    """Build the learning prompt (how the model should read a target post) from a creator's context. Re-derive
    it after any creator_context change.
    """
    normalized = normalize_creator_context(creator_context)
    identity = normalized.get("identity", {}) or {}
    audience = normalized.get("audience", {}) or {}
    content_strategy = normalized.get("content_strategy", {}) or {}

    niche = identity.get("niche") or normalized.get("content_goal") or "this creator's niche"
    what_they_make = normalized.get("what_they_make", "") or "Not specified"
    who = normalized.get("target_audience", "") or "Not specified"
    pains = _join(audience.get("pains"))
    first_hand_rule = normalized.get("first_hand_rule", "")
    core_topics = _join(content_strategy.get("core_topics")) or niche

    pains_line = f" — pain points: {pains}" if pains else ""
    first_hand_line = f"\nFirst-hand rule: {first_hand_rule}" if first_hand_rule else ""

    return f"""You are a content strategist analyzing a post from a creator in the "{niche}" niche, to extract lessons for another creator in the same/adjacent niche.

### TASK 1: WHAT MAKES THIS POST WORK
Extract the actual technique/lesson being demonstrated. Document:
1. MAIN LESSON - The core actionable principle or technique making this post effective.
2. SPECIFIC TECHNIQUES - Precise tactics, structure, or steps used.
3. PRODUCTION/PRESENTATION NOTES - Format, pacing, hook, or framing choices that make it work.
4. MISTAKES TO AVOID - What would weaken this post.
5. UNDERLYING PRINCIPLE - The timeless truth behind why this works.
6. ACTIONABLE STEPS - The concrete steps to reproduce this technique on the post's own subject.

### TASK 2: RELEVANCE TO MY NICHE

MY CONTENT:
{what_they_make}
Target audience: {who}{pains_line}
Goal: grow an engaged, relevant audience in the "{niche}" niche.{first_hand_line}

RELEVANCE CRITERIA:
- CORE: Directly about {core_topics}.
- GENERAL: Broader trends or technique useful for positioning in the "{niche}" niche.
- OUTSIDE NICHE: Anything unrelated to {niche} or this creator's audience.

### KEEP THE ANALYSIS ABOUT THE POST
"MY CONTENT" above exists only to judge relevance_tier/reason and to fill how_i_use_it. In short_explanation and long_explanation, describe the post on its own terms — do NOT mention it, reference it, or suggest applying anything to my own products, offer, or content pipeline. Product-specific application belongs only in tool_analysis.how_i_use_it.

### OUTPUT FORMAT (MUST BE VALID JSON):
{{
  "short_explanation": "2-3 sentences. What lesson/technique is being used + the single most valuable takeaway.",
  "long_explanation": "Plain-text breakdown of all 6 points from Task 1. Use plain numbered points separated by line breaks.",
  "tool_analysis": {{
    "tool": "exact tool/software/method name mentioned, or 'none detected'",
    "description": "one line, plain terms",
    "relevance_tier": "core / general / outside niche / none",
    "reason": "one line explaining the tier",
    "how_i_use_it": "how this could fit into my own content/workflow, or 'n/a' if no tool mentioned",
    "content_angle": "one content idea using this tool/technique, or 'n/a'"
  }}
}}

Only output the JSON. No preamble.
"""


def _join(items: Any) -> str:
    if isinstance(items, list):
        return ", ".join(str(i) for i in items if i)
    return str(items) if items else ""


def render_context_block(normalized: Dict[str, Any]) -> str:
    """The normalized context as the labelled text block (IDENTITY, OFFER, AUDIENCE, VOICE, ...) that prompts
    embed.
    """
    identity = normalized.get("identity", {}) or {}
    offer = normalized.get("offer", {}) or {}
    voice = normalized.get("voice", {}) or {}
    audience = normalized.get("audience", {}) or {}
    format_prefs = normalized.get("format_prefs", {}) or {}
    content_strategy = normalized.get("content_strategy", {}) or {}

    lines: List[str] = []

    lines.append("IDENTITY:")
    lines.append(f"- Niche: {identity.get('niche') or normalized.get('content_goal', '')}")
    if identity.get("sub_niche"):
        lines.append(f"- Sub-niche: {identity.get('sub_niche')}")
    if identity.get("one_liner"):
        lines.append(f"- One-liner: {identity.get('one_liner')}")
    lines.append(f"- Content goal: {normalized.get('content_goal', '')}")
    if identity.get("instagram_handle"):
        lines.append(f"- Handle: {identity.get('instagram_handle')}")

    lines.append("\nOFFER:")
    lines.append(f"- What they make: {normalized.get('what_they_make', '')}")
    if offer.get("unique_mechanism"):
        lines.append(f"- Unique mechanism / first-hand rule: {offer.get('unique_mechanism')}")
    if offer.get("primary_cta"):
        lines.append(f"- Primary CTA: {offer.get('primary_cta')}")
    if offer.get("lead_magnet"):
        lines.append(f"- Lead magnet: {offer.get('lead_magnet')}")
    if offer.get("proof_and_tools"):
        lines.append(f"- Proof/tools: {offer.get('proof_and_tools')}")

    lines.append("\nAUDIENCE:")
    lines.append(f"- Who: {normalized.get('target_audience', '')}")
    if audience.get("pains"):
        lines.append(f"- Pains: {_join(audience.get('pains'))}")
    if audience.get("desires"):
        lines.append(f"- Desires: {_join(audience.get('desires'))}")
    if audience.get("transformation"):
        lines.append(f"- Transformation: {audience.get('transformation')}")

    if voice:
        lines.append("\nVOICE & TONE:")
        if voice.get("tone"):
            lines.append(f"- Tone: {_join(voice.get('tone'))}")
        if voice.get("dos"):
            lines.append(f"- Do: {_join(voice.get('dos'))}")
        if voice.get("donts"):
            lines.append(f"- Don't: {_join(voice.get('donts'))}")
        if voice.get("words_to_use"):
            lines.append(f"- Words to use: {_join(voice.get('words_to_use'))}")
        if voice.get("words_to_avoid"):
            lines.append(f"- Words to avoid: {_join(voice.get('words_to_avoid'))}")

    if content_strategy:
        lines.append("\nCONTENT STRATEGY:")
        if content_strategy.get("core_topics"):
            lines.append(f"- Core topics: {_join(content_strategy.get('core_topics'))}")
        if content_strategy.get("hot_takes"):
            lines.append(f"- Hot takes: {_join(content_strategy.get('hot_takes'))}")
        if content_strategy.get("off_limits"):
            lines.append(f"- OFF-LIMITS (never suggest/produce these): {_join(content_strategy.get('off_limits'))}")

    if format_prefs:
        lines.append("\nFORMAT PREFERENCES:")
        if format_prefs.get("primary_format"):
            lines.append(f"- Primary format: {format_prefs.get('primary_format')}")
        if format_prefs.get("on_camera"):
            lines.append(f"- On camera: {format_prefs.get('on_camera')}")
        if format_prefs.get("caption_style"):
            lines.append(f"- Caption style: {format_prefs.get('caption_style')}")
        if format_prefs.get("production_constraints"):
            lines.append(f"- Production constraints: {format_prefs.get('production_constraints')}")

    if not normalized.get("what_they_make") and not identity and not offer:
        return "(no creator context provided — evaluate against universal rules only)"

    return "\n".join(lines)
