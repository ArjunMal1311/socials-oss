"""Script generation as a graph: "turn one saved idea into a full content brief and store it".

    load ─► build_prompt ─► generate ─► validate ─► critic ─► save ─► END
                               ▲           │           │
                               ├─ retry ───┘           │   validation retry: problems/share, attempts < MAX_GENERATIONS
                               └─ rewrite ─────────────┘   critic rewrite: its own budget, MAX_CRITIC_REWRITES
                                           └─► refuse ─► END  (share block still failing, or critic still objecting)

What each node does
    load          read the idea, make sure it has no script yet, read the creator's profile config
    build_prompt  system prompt (talking-head or silent-visual) + the idea and every grounding block
    generate      call the model; on a retry, show it its own output and exactly what broke
    validate      code checks: grounding problems (invented numbers, reused DM triggers) and the share block
    critic        ask the model whether the script breaks the creator's content_strategy.off_limits list
    refuse        stop without saving (share block still invalid, or off-limits still broken after a rewrite)
    save          build the database row, insert it, mark the idea "scripted"

The critic does nothing (no model call) when the profile has no off_limits list. The two retry budgets are
separate on purpose: a script that used its validation retry on a reused DM trigger must still get a rewrite
when it breaks off-limits.

Any node can end the run early by setting ``result`` to something other than "running" (skipped / failed);
``keep_going`` sends those straight to END.

Helpers are called as ``sg.<name>`` (the module attribute, not an imported name) so tests can patch them on
the script_generator module. script_generator imports this module inside its entry function (this module
imports it back), so do not move either import to the top of its file.
"""
import copy
import dataclasses
import json
import re
import uuid
from functools import partial
from typing import Any, Callable, Dict, List, Optional, Tuple

from socials.pipeline.context.creator_context import normalize_creator_context, render_context_block
from socials.pipeline.ideas.share_reason import format_share_reason, normalize_driver, share_problems
from socials.pipeline.prompts.script import get_idea_to_script_prompt
from socials.pipeline.prompts.script_request import CRITIC_PROMPT, build_user_message
from socials.pipeline.script import script_generator as sg
from socials.reels.tracking.idea_metrics import draft_snapshot
from socials.utils.logger_util import _log as log
from socials.utils.graph import END, Graph
from socials.pipeline.script.show import show

MAX_GENERATIONS = 2  # the first draft plus one corrected retry
MAX_CRITIC_REWRITES = 1  # extra rewrites the critic may ask for, on top of the validation retry
CRITIC_REFUSES = True  # a script still breaking off-limits after its rewrite is not saved (False: save it flagged)

AskFn = Callable[[str, bool], Tuple[Any, Any]]  # (prompt, verbose) -> (parsed json or None, raw text)


# ---------------------------------------------------------------------------------------------
# State and dependencies
# ---------------------------------------------------------------------------------------------

@dataclasses.dataclass
class ScriptState:
    idea_id: str
    verbose: bool = False
    idea: Optional[Dict[str, Any]] = None
    profile_slug: str = ""
    creator_context: Dict[str, Any] = dataclasses.field(default_factory=dict)
    base_prompt: str = ""              # system prompt + user message, reused for every retry
    source_text: str = ""              # everything a number in the script may legitimately come from
    used_triggers: List[str] = dataclasses.field(default_factory=list)  # DM triggers recent scripts already use
    data: Optional[Dict[str, Any]] = None  # the model's latest script JSON
    problems: List[str] = dataclasses.field(default_factory=list)       # grounding problems (code-checked)
    share_issues: List[str] = dataclasses.field(default_factory=list)   # share-block problems (code-checked)
    critic_issues: List[str] = dataclasses.field(default_factory=list)  # off-limits objections (model-judged)
    critic_objections: int = 0
    critic_status: str = ""  # "" (not reached) | no_off_limits | keep | revise | unreadable
    attempts: int = 0
    result: str = "running"  # running | saved | skipped | failed | refused
    reason: str = ""
    script_id: Optional[str] = None


@dataclasses.dataclass
class ScriptDeps:
    """What the nodes call but do not own: three storages and the two model calls (injectable for tests)."""
    ideas_storage: Any
    scripts_storage: Any
    scouter_storage: Any
    generate_fn: Optional[AskFn] = None
    critic_fn: Optional[AskFn] = None

    def generate(self, prompt: str, verbose: bool):
        return (self.generate_fn or sg._generate)(prompt, verbose)

    def critic(self, prompt: str, verbose: bool):
        return (self.critic_fn or self.generate_fn or sg._generate)(prompt, verbose)


# ---------------------------------------------------------------------------------------------
# The off-limits judge (also used by the skill path: save_skill_script.py)
# ---------------------------------------------------------------------------------------------

def off_limits_of(creator_context: Dict[str, Any]) -> List[str]:
    items = (normalize_creator_context(creator_context).get("content_strategy") or {}).get("off_limits") or []
    if isinstance(items, str):
        items = [items]
    return [str(i).strip() for i in items if str(i).strip()]


def judge_off_limits(creator_context: Dict[str, Any], topic: Any, spoken: str, ask: AskFn,
                     verbose: bool = False) -> Tuple[str, List[str]]:
    """Judge a script against the profile's off_limits list. Returns (status, reasons) with status one of
    no_off_limits (nothing to judge, no LLM call), keep, revise (reasons say why) or unreadable (the answer
    could not be read: callers fail open but must say the script was not checked)."""
    off_limits = off_limits_of(creator_context)
    if not off_limits:
        return "no_off_limits", []
    prompt = CRITIC_PROMPT.format(off_limits="\n".join(f"- {i}" for i in off_limits), topic=topic,
                                  spoken=spoken[:6000])
    answer, _ = ask(prompt, verbose)
    if not isinstance(answer, dict) or answer.get("verdict") not in ("keep", "revise"):
        return "unreadable", []
    if answer["verdict"] == "keep":
        return "keep", []
    reasons = [str(r) for r in (answer.get("reasons") or []) if str(r).strip()]
    return "revise", reasons or ["breaks the creator's off-limits list"]


# ---------------------------------------------------------------------------------------------
# Nodes: each returns only the fields it changed
# ---------------------------------------------------------------------------------------------

def load(d: ScriptDeps, s: ScriptState) -> Dict[str, Any]:
    """Node: read the idea, check it has no script yet and read the creator's profile config."""
    log(f"Starting script generation for idea {s.idea_id}...", s.verbose)
    idea = d.ideas_storage.get_idea_by_id(s.idea_id, s.verbose)
    if not idea:
        log(f"Idea with ID {s.idea_id} not found.", True, is_error=True)
        return {"result": "failed", "reason": "idea not found"}
    if saved := d.scripts_storage.get_script_by_idea(s.idea_id, s.verbose):
        log("This idea already has a script. Here it is:", True)
        show(saved, s.idea_id)
        return {"result": "skipped", "reason": "script already exists"}
    slug = idea.get("profile_slug")
    config = d.scouter_storage.get_profile_config(slug, s.verbose)
    if not config:
        log(f"Profile config for {slug} not found.", True, is_error=True)
        return {"result": "failed", "reason": "profile config not found"}
    return {"idea": idea, "profile_slug": slug,
            "creator_context": config.get("prompts", {}).get("creator_context", {})}


def build_prompt(d: ScriptDeps, s: ScriptState) -> Dict[str, Any]:
    """Node: build the full prompt (system prompt plus the idea and every grounding block)."""
    idea, slug, verbose = s.idea, s.profile_slug, s.verbose
    normalized = normalize_creator_context(s.creator_context)
    context_block = render_context_block(normalized)

    # the grounding blocks: everything the model may rely on besides the idea itself
    own_kb_block, dominant_format = sg._build_own_kb_block(slug, verbose)
    niche_block = sg._build_niche_block(slug, verbose)
    own_videos_block = sg._build_own_videos_block(slug, verbose)
    source_block = sg._build_source_learning_block(idea.get("learning_id"), verbose)
    recent_block, used_triggers = sg._build_recent_scripts_block(d.scripts_storage, slug, verbose)

    # which system prompt: observed format of the creator's own posts wins over the declared one
    content_format = sg._resolve_content_format(dominant_format, s.creator_context)
    dm_tool = normalized.get("format_prefs", {}).get("dm_automation_tool") or "ManyChat"
    system_prompt = get_idea_to_script_prompt(content_format, dm_tool_name=dm_tool)
    log(f"Using '{content_format}' script prompt (dominant format in their own posts: {dominant_format}).", verbose)

    style_reference_block = sg._build_style_reference_block(slug)  # "" unless the profile has a reference-scripts file
    user_message = build_user_message(idea, sg._load_json_field(idea.get("share")), context_block, own_kb_block,
                                      niche_block, source_block, own_videos_block, recent_block, style_reference_block)
    return {
        "base_prompt": f"{system_prompt}\n\n{user_message}",
        # numbers in the script must trace back to one of these (idea fields, creator context, source post, past videos)
        "source_text": "\n".join([user_message.split("CREATOR CONTEXT:")[0], context_block,
                                  source_block, own_videos_block]),
        "used_triggers": sorted(used_triggers),
    }


def generate(d: ScriptDeps, s: ScriptState) -> Dict[str, Any]:
    """Node: ask the model for the script; on a retry, show it its own output and what was wrong with it."""
    if s.attempts == 0:
        if s.verbose:
            log("Calling Gemini to generate script...", True)
        data, text = d.generate(s.base_prompt, s.verbose)
        if data is None:
            log("Gemini failed to generate a parseable response.", True, is_error=True)
            if s.verbose and text:
                log(f"Raw response: {text}", True)
            return {"attempts": 1, "result": "failed", "reason": "unparseable response"}
        return {"attempts": 1, "data": data}

    # a retry: show the model its own output and exactly what broke
    issues = s.problems + s.share_issues + s.critic_issues
    log(f"Grounding/share/critic problems, regenerating: {issues}", True)
    retry_prompt = (
        f"{s.base_prompt}\n\nYOUR PREVIOUS OUTPUT:\n{json.dumps(s.data, ensure_ascii=False)}\n\n"
        "It broke the GROUNDING RULES, the SHARE BLOCK or the creator's OFF-LIMITS list:\n" + "\n".join(f"- {p}" for p in issues)
        + "\n\nReturn the full corrected JSON with only these problems fixed."
    )
    retried, _ = d.generate(retry_prompt, s.verbose)
    # an unparseable retry keeps the first draft; validate then sees the same problems again
    return {"attempts": s.attempts + 1, "data": retried if retried is not None else s.data}


def validate(d: ScriptDeps, s: ScriptState) -> Dict[str, Any]:
    return {
        "problems": sg._grounding_problems(s.data, s.source_text, set(s.used_triggers)),
        "share_issues": share_problems(s.data.get("share"), sg._spoken_text(s.data)),
    }


def critic(d: ScriptDeps, s: ScriptState) -> Dict[str, Any]:
    status, reasons = judge_off_limits(s.creator_context, (s.idea or {}).get("core_topic"),
                                       sg._spoken_text(s.data), d.critic, s.verbose)
    if status == "unreadable":
        # fails open (the script still saves) but never silently: the status shows it was NOT reviewed
        log("Critic answer was unreadable: the script was NOT checked against off-limits.", True, is_warning=True)
    elif status == "revise":
        log(f"Critic asks for a rewrite: {reasons}", True, is_warning=True)
        return {"critic_issues": reasons, "critic_status": "revise", "critic_objections": s.critic_objections + 1}
    return {"critic_issues": [], "critic_status": status}


def refuse(d: ScriptDeps, s: ScriptState) -> Dict[str, Any]:
    if s.share_issues:
        log(f"No valid share reason after retry — script NOT saved: {s.share_issues}", True, is_error=True)
        return {"result": "refused", "reason": "; ".join(s.share_issues)[:400]}
    log(f"Still breaks the creator's off-limits list after a rewrite — script NOT saved: {s.critic_issues}",
        True, is_error=True)
    return {"result": "refused", "reason": "off-limits: " + "; ".join(s.critic_issues)[:380]}


def _finalize_script(s: ScriptState) -> Dict[str, Any]:
    """Copy the model's script and add what code knows: normalized share block, quality flags, hashtags."""
    data = copy.deepcopy(s.data)
    share = {**data["share"], "driver": normalize_driver(data["share"].get("driver"))}
    checklist = data.get("qualityChecklist") or {}
    if isinstance(checklist, dict):
        checklist["share"] = share
        checklist["strongShareReason"] = format_share_reason(share)
        checklist["groundingIssues"] = s.problems
        if s.critic_issues:
            checklist["criticIssues"] = s.critic_issues
        if s.critic_status == "unreadable":
            checklist["criticSkipped"] = True
        if s.problems:
            checklist["proofMetricIsValid"] = False
        data["qualityChecklist"] = checklist
    caption_tags = re.findall(r"#\w+", data.get("caption") or "")
    if caption_tags:
        data["hashtags"] = list(dict.fromkeys(caption_tags))  # unique, in caption order
    return data


def _script_record(s: ScriptState, data: Dict[str, Any]) -> Dict[str, Any]:
    """Map the model's camelCase script JSON to the `scripts` table columns."""
    strategy, hook = data.get("strategy", {}), data.get("hook", {})
    record = {
        "id": str(uuid.uuid4()),
        "idea_id": s.idea_id,
        "profile_slug": s.profile_slug,
        "target_eov": strategy.get("targetEov"),
        "viral_archetype": strategy.get("viralArchetype"),
        "content_layer": strategy.get("contentLayer"),
        "verbal_hook": hook.get("verbal"),
        "written_hook": hook.get("written"),
        "visual_hook": hook.get("visual"),
        "swap_hook": hook.get("swapHook"),
        "script_beats": data.get("scriptBeats") or data.get("shotList"),  # dialogue beats, or a shot list if silent
        "caption": data.get("caption"),
        "hashtags": data.get("hashtags"),
        "hidden_keywords": data.get("hiddenKeywords"),
        "manychat_trigger": data.get("manychatTrigger"),
        "manychat_dm": data.get("manychatDm"),
        "quality_checklist": data.get("qualityChecklist"),
        "status": "draft",
    }
    if isinstance(record["quality_checklist"], dict):
        # the first draft is kept so the edit rate (how much the creator changed) can be measured later
        record["quality_checklist"]["draftSnapshot"] = draft_snapshot(record)
    return record


def save(d: ScriptDeps, s: ScriptState) -> Dict[str, Any]:
    """Node: build the scripts row, insert it and mark the idea 'scripted'."""
    if s.critic_issues:
        log(f"Critic issues left after retry (saved on the script): {s.critic_issues}", True, is_warning=True)
    if s.problems:
        log(f"Grounding problems left after retry (saved on the script): {s.problems}", True, is_error=True)
    try:
        record = _script_record(s, _finalize_script(s))
        saved_id = d.scripts_storage.insert_script(record, s.verbose)
        if not saved_id:
            log("Failed to save script to database.", True, is_error=True)
            return {"result": "failed", "reason": "insert_script returned nothing"}
        d.ideas_storage.update_idea_status(s.idea_id, "scripted", s.verbose)
        log(f"Script generated and saved. Script ID: {saved_id}", True)
        show(record, s.idea_id)
        return {"result": "saved", "script_id": saved_id}
    except Exception as e:
        log(f"Error parsing or saving script: {e}", True, is_error=True)
        return {"result": "failed", "reason": f"save error: {e}"[:400]}


# ---------------------------------------------------------------------------------------------
# Routers: the conditional arrows of the diagram
# ---------------------------------------------------------------------------------------------

def keep_going(next_node: str):
    """Go on to ``next_node`` unless an earlier node already ended the run (skipped / failed)."""
    return lambda s: next_node if s.result == "running" else END


def after_validate(s: ScriptState) -> str:
    if (s.problems or s.share_issues) and s.attempts < MAX_GENERATIONS:
        return "generate"        # the loop: one corrected retry
    if s.share_issues:
        return "refuse"          # a script with no valid share reason is never saved
    return "critic"              # structurally sound: now judge the subject


def after_critic(s: ScriptState) -> str:
    if s.critic_issues:
        if s.critic_objections <= MAX_CRITIC_REWRITES:
            return "generate"    # rewrite, with the critic's reasons (its own budget)
        if CRITIC_REFUSES:
            return "refuse"
    return "save"                # leftover grounding issues (and critic issues, if not refusing) are saved flagged


# ---------------------------------------------------------------------------------------------
# Wiring
# ---------------------------------------------------------------------------------------------

def build_script_graph(ideas_storage, scripts_storage, scouter_storage,
                       generate_fn: Optional[AskFn] = None, critic_fn: Optional[AskFn] = None) -> Graph:
    """Storages and the model calls are injected so the graph can be tested with fakes."""
    deps = ScriptDeps(ideas_storage, scripts_storage, scouter_storage, generate_fn, critic_fn)

    def bind(fn):
        return partial(fn, deps)

    return Graph(
        nodes={"load": bind(load), "build_prompt": bind(build_prompt), "generate": bind(generate),
               "validate": bind(validate), "critic": bind(critic), "refuse": bind(refuse), "save": bind(save)},
        edges={"load": keep_going("build_prompt"), "build_prompt": "generate",
               "generate": keep_going("validate"), "validate": after_validate, "critic": after_critic,
               "refuse": END, "save": END},
        start="load",
    )
