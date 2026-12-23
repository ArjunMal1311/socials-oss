"""The idea stage (`./socials instagram <profile> ideas`): top the account's idea stock back up.

    1. how many ideas are missing (stock.py: open ideas vs reels_per_day * stock_days); none missing -> stop
    2. build the prompt: creator context, weak spots, and the ideas the creator marked useful and skipped
    3. rank the unreviewed learnings in batches; each batch: model call -> map -> checks.py -> save the best
       up to what is still missing -> mark the batch's learnings reviewed (only after the save worked)
    4. rebuild the niche brain if its latest version is a week old

A failed batch is skipped (its learnings stay unreviewed for the next run) and makes the exit code 1.
An empty answer is not a failure: its learnings stay unreviewed too.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from socials.ai.client import AIRequestBuilder
from socials.db.ideas import InstagramIdeasStorage
from socials.db.learning import record_reviews
from socials.db.niche_brain import InstagramNicheBrainStorage
from socials.db.postgres_util import get_postgres_connection
from socials.db.scouter import InstagramScouterStorage
from socials.pipeline.context.creator_context import normalize_creator_context, render_context_block
from socials.pipeline.ideas import checks, own_winners, stock
from socials.pipeline.ideas.learning_fetcher import fetch_recent_unprocessed_learnings
from socials.pipeline.ideas.share_reason import normalize_driver
from socials.pipeline.prompts.ideas import build_prompt
from socials.pipeline.prompts.niche import build_niche_prompt
from socials.utils.logger_util import _log as log

BATCH_SIZE = 40
USEFUL_EXAMPLES = 10
SKIPPED_EXAMPLES = 15
NICHE_BRAIN_EVERY = timedelta(days=7)
_MAX_IDEAS_FOR_SYNTHESIS = 60

SUB_SCORE_KEYS = {
    "audiencePain": "audiencePainScore",
    "uniqueness": "uniquenessScore",
    "firstHand": "firstHandScore",
    "shareability": "shareabilityScore",
    "hookPotential": "hookPotentialScore",
    "credibilitySignal": "credibilitySignalScore",
    "ownFit": "ownFitScore",   # 0-3 against the creator's own best reels; only asked when own_winners has data
}


# ---- small helpers ------------------------------------------------------------------------------

def strip_markdown(text: str) -> str:
    match = re.search(r'^```[a-z]*\s*(.*?)\s*```$', text.strip(), flags=re.DOTALL | re.IGNORECASE)
    text = match.group(1).strip() if match else text.strip()
    return re.sub(r',(\s*[\]}])', r'\1', text)


def resolve_learning_id(raw_learning_id, valid_ids: set) -> Optional[str]:
    """Match a learning id the model returned to a real one (case-insensitive); None if it matches none."""
    if not raw_learning_id:
        return None
    candidate = str(raw_learning_id).strip()
    if candidate in valid_ids:
        return candidate
    return {i.lower(): i for i in valid_ids}.get(candidate.lower())


def extract_sub_scores(idea: dict) -> dict:
    return {key: idea[field] for key, field in SUB_SCORE_KEYS.items()
            if isinstance(idea.get(field), (int, float)) and not isinstance(idea.get(field), bool)}


def map_ranked_ideas(ranked_ideas: List[dict], profile_slug: str, valid_learning_ids: set,
                     verbose: bool = False) -> List[dict]:
    """The model's ranked ideas as idea rows: one per real learning id, fields renamed. Checks run after this."""
    rows, seen = [], set()
    for ri in ranked_ideas:
        learning_id = resolve_learning_id(ri.get("learning_id"), valid_learning_ids)
        if not learning_id or learning_id in seen:
            log(f"Skipping idea {ri.get('coreTopic')!r}: unknown or repeated learning_id {ri.get('learning_id')!r}.",
                verbose, is_warning=True)
            continue
        seen.add(learning_id)
        share = ri.get("share") if isinstance(ri.get("share"), dict) else None
        rows.append({
            "profile_slug": profile_slug,
            "learning_id": learning_id,
            "core_topic": ri.get("coreTopic"),
            "reframed": ri.get("reframed"),
            "hook_draft": ri.get("hookDraft"),
            "description": ri.get("description"),
            "cta_offer": ri.get("ctaOffer"),
            "quantified_outcome": ri.get("quantifiedOutcome"),
            "warning_flags": list(ri.get("warningFlags") or []),
            "share": {**share, "driver": normalize_driver(share.get("driver"))} if share else None,
            "rank": ri.get("rank"),
            "total_score": ri.get("totalScore", 0),
            "scores": extract_sub_scores(ri),
        })
    return rows


def mark_learnings_reviewed(learning_ids: List[str], profile_slug: str, verbose: bool = False) -> None:
    """Record that these learnings were judged for this creator, so they are not ranked again."""
    if not learning_ids:
        return
    try:
        conn = get_postgres_connection(verbose)
        if not conn:
            return
        count = record_reviews(conn, profile_slug, learning_ids, verbose)
        conn.close()
        log(f"Recorded {count} learnings as reviewed for {profile_slug}.", verbose)
    except Exception as e:
        log(f"Failed to record reviewed learnings: {e}", verbose, is_error=True)


def _source_text(learning: Dict[str, Any]) -> str:
    tool = json.dumps(learning.get("tool_data")) if learning.get("tool_data") else ""
    return f"{learning.get('caption') or ''} {learning.get('short_explanation') or ''} {tool}"


# ---- one batch ----------------------------------------------------------------------------------

def rank_batch(system_prompt: str, learnings: List[dict], model: str, verbose: bool) -> Optional[Tuple[list, list]]:
    """One model call over a batch of learnings. Returns (ranked ideas, hard rejected), or None on failure."""
    prompt = f"{system_prompt}\n\nHere are the learnings to process:\n{json.dumps(learnings, indent=2)}"
    builder = AIRequestBuilder().with_prompt(prompt).using_model(model).max_retries(3)
    if verbose:
        builder.verbose()
    text, _tokens = builder.build()
    if not text:
        log("No answer from the model for this batch.", verbose, is_error=True)
        return None
    try:
        data = json.loads(strip_markdown(text))
    except json.JSONDecodeError as e:
        log(f"Unreadable answer for this batch: {e}", verbose, is_error=True)
        return None
    return data.get("rankedIdeas", []) or [], data.get("hardRejected", []) or []


# ---- the run ------------------------------------------------------------------------------------

def run_idea_generator(profile_slug: str, verbose: bool = False, batch_size: int = BATCH_SIZE) -> int:
    """Make the account's missing ideas. Returns an exit code: 0 ok or nothing to do, 1 a problem."""
    config = InstagramScouterStorage(profile_slug).get_profile_config(profile_slug, verbose)
    creator_context = ((config or {}).get("prompts") or {}).get("creator_context")
    if not config or not creator_context:
        log(f"Profile '{profile_slug}' has no config or no creator_context.", True, is_error=True)
        return 1

    need = stock.check(profile_slug, verbose)["need"]
    if need == 0:
        log(f"{profile_slug}: idea stock is full; nothing to make.", True)
        return 0

    storage = InstagramIdeasStorage(profile_slug)
    try:
        system_prompt = build_prompt(
            creator_context,
            storage.get_feedback_examples(storage.USEFUL_STATUSES, USEFUL_EXAMPLES, verbose),
            storage.get_feedback_examples(storage.SKIPPED_STATUSES, SKIPPED_EXAMPLES, verbose),
            own_winners.prompt_block(profile_slug),
        )
    except ValueError as e:
        log(str(e), True, is_error=True)
        return 1

    learnings = fetch_recent_unprocessed_learnings(profile_slug, verbose)
    if not learnings:
        log(f"{profile_slug}: no new learnings to make ideas from.", True)
        return 0

    model = None  # the configured LLM_MODEL
    mode = checks.gate_mode(config)
    existing = [checks.tokens(i) for i in storage.get_open_ideas(verbose)]
    saved, failed = 0, 0
    log(f"{profile_slug}: need {need} ideas; {len(learnings)} learnings to rank.", True)

    for start in range(0, len(learnings), batch_size):
        if saved >= need:
            break
        batch = learnings[start:start + batch_size]
        answer = rank_batch(system_prompt, batch, model, verbose)
        if answer is None:
            failed += 1
            continue
        ranked, rejected = answer
        ids = {str(l["id"]) for l in batch if l.get("id")}
        ideas = map_ranked_ideas(ranked, profile_slug, ids, verbose)
        ideas = checks.check_ideas(ideas, {str(l["id"]): _source_text(l) for l in batch}, existing, mode, verbose)
        # equal scores: the idea closer to the creator's own best reels first
        ideas.sort(key=lambda i: (i.get("total_score") or 0, (i.get("scores") or {}).get("ownFit") or 0), reverse=True)
        ideas = ideas[:need - saved]

        inserted = storage.insert_ideas(ideas, verbose) if ideas else 0
        if ideas and not inserted:
            log("Saving ideas failed; this batch's learnings stay unreviewed.", True, is_error=True)
            failed += 1
            continue
        saved += inserted
        existing += [checks.tokens(i) for i in ideas]
        if ranked or rejected:   # the model judged this batch; an empty answer leaves it for the next run
            mark_learnings_reviewed(list(ids), profile_slug, verbose)

    log(f"{profile_slug}: saved {saved} of {need} needed ideas"
        + (f"; {failed} batch(es) failed" if failed else "") + ".", True)
    if saved:
        refresh_niche_brain(profile_slug, creator_context, model, verbose)
    return 1 if failed else 0


# ---- niche brain (weekly) -----------------------------------------------------------------------

def _age(created_at: Any) -> Optional[timedelta]:
    if not isinstance(created_at, datetime):
        return None
    now = datetime.now(timezone.utc) if created_at.tzinfo else datetime.now(timezone.utc).replace(tzinfo=None)
    return now - created_at


def refresh_niche_brain(profile_slug: str, creator_context: Dict[str, Any], model: str, verbose: bool = False) -> bool:
    """Rebuild the niche brain from the newest ideas when its latest version is NICHE_BRAIN_EVERY old (or none)."""
    latest = InstagramNicheBrainStorage(profile_slug).get_latest(verbose)
    age = _age((latest or {}).get("created_at"))
    if latest and age is not None and age < NICHE_BRAIN_EVERY:
        return False
    return build_niche_brain(profile_slug, creator_context, model, verbose)


def build_niche_brain(profile_slug: str, creator_context: Dict[str, Any], model_name: str, verbose: bool = False) -> bool:
    """Ask the model for an updated niche brain from the newest ideas (given the prior version) and store it."""
    ideas = InstagramIdeasStorage(profile_slug).get_ideas(profile_slug, verbose=verbose)
    if not ideas:
        return False
    ideas.sort(key=lambda i: str(i.get("generated_at", "")), reverse=True)
    recent = ideas[:_MAX_IDEAS_FOR_SYNTHESIS]

    niche_storage = InstagramNicheBrainStorage(profile_slug)
    prompt = build_niche_prompt(render_context_block(normalize_creator_context(creator_context)),
                                niche_storage.get_latest(verbose=verbose), recent)
    raw, _ = AIRequestBuilder().with_prompt(prompt).using_model(model_name).build()
    if not raw:
        log(f"Niche brain: no answer for {profile_slug}.", verbose, is_error=True)
        return False
    try:
        parsed = json.loads(re.sub(r"```(?:json)?\n?|\n?```", "", raw.strip()).strip())
    except (json.JSONDecodeError, ValueError) as e:
        log(f"Niche brain: unreadable answer for {profile_slug}: {e}", verbose, is_error=True)
        return False
    ok = niche_storage.push_version(niche_prompt=parsed.get("niche_prompt", {}), trends=parsed.get("trends", []),
                                    source_idea_count=len(recent), model_used=model_name, verbose=verbose)
    if ok:
        log(f"Niche brain updated for {profile_slug}.", True)
    return ok


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Top up a profile's idea stock from its new learnings")
    parser.add_argument("profile", type=str, help="Profile slug")
    parser.add_argument("--verbose", "-v", action="store_true")
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE, help=f"Learnings per model call (default {BATCH_SIZE})")
    args = parser.parse_args()
    sys.exit(run_idea_generator(args.profile, args.verbose, batch_size=max(args.batch_size, 1)))
