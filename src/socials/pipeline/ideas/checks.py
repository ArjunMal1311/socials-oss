"""The one check every new idea passes before it is saved. Code only, no AI call.

Removes an idea when:
  - it has no real share reason (share_reason.share_problems; required on every idea)
  - its hook speaks in first person: the idea came from another creator's post, so "I did X" is a borrowed claim
  - it names an outdated model
  - its hook uses numbers that are not in the source post
  - it repeats an idea the account already has (same topic words)
Also flags (keeps) an idea whose text claims a first-person result, and blanks an outcome with invented numbers.

Mode, from properties.global.idea_gate: "enforce" (default) removes, "flag" keeps the idea with the reasons as
warnings, "off" runs only the share check. Taste (what this creator wants) is not checked here: it comes from the
ideas they marked useful or skipped, which the idea prompt shows the model.
"""
import re
from typing import Any, Dict, List, Set

from socials.pipeline.ideas.share_reason import share_problems
from socials.utils.logger_util import _log as log

ENFORCE, FLAG, OFF = "enforce", "flag", "off"

_FIRST_PERSON_HOOK = re.compile(r"\b(?:I(?!['’]ll)|my|we|our)\b", re.IGNORECASE)
_STALE_MODEL = re.compile(
    r"\b(?:gpt[-\s]?(?:3|3\.5|4|4o)|claude[-\s]?(?:1|2|3|3\.5|3\.7)|opus\s?(?:3|3\.5)|sonnet\s?(?:3|3\.5|3\.7)|gemini[-\s]?(?:1\.0|1\.5))\b",
    re.IGNORECASE,
)
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_WORD_NUMBERS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
                 "nine": "9", "ten": "10", "twelve": "12", "fifteen": "15", "twenty": "20", "thirty": "30", "fifty": "50",
                 "hundred": "100"}
_NUMBER_WORD = re.compile(r"\b(" + "|".join(_WORD_NUMBERS) + r")\b", re.IGNORECASE)
_STOP = {"this", "that", "with", "your", "from", "have", "into", "stop", "here", "what", "when", "just", "than", "about",
         "their", "they", "them", "does", "dont", "will", "only", "more", "most", "need", "using", "make", "like"}

BORROWED_CLAIM_FLAG = ("borrowed_claim: first-person result/number in the idea — confirm it is the creator's own, "
                       "else reframe as attribution, a question, or the creator's own test")
_FIRST_PERSON = re.compile(r"\b(?:I|I've|my|me|we|our)\b(?!/)", re.IGNORECASE)
_RESULT = re.compile(
    r"\b(?:deleted|killed|cut|saved|reduced|dropped|built|made|grew|hit|reached|replaced|gained|lost"
    r"|earned|scaled|shipped|got|went|doubled|tripled)\b|%|\b\d+x\b",
    re.IGNORECASE,
)


def numbers_in(text: str) -> Set[str]:
    found = {n.replace(",", "").rstrip(".") for n in _NUMBER.findall(text or "")}
    return found | {_WORD_NUMBERS[w.lower()] for w in _NUMBER_WORD.findall(text or "")}


def tokens(idea: Dict[str, Any]) -> Set[str]:
    text = f"{idea.get('core_topic') or ''} {idea.get('hook_draft') or ''}".lower()
    return {w for w in re.findall(r"[a-z][a-z0-9]{3,}", text) if w not in _STOP}


def similar(a: Set[str], b: Set[str], threshold: float = 0.5) -> bool:
    return bool(a and b) and len(a & b) / len(a | b) >= threshold


def has_borrowed_claim(idea: Dict[str, Any]) -> bool:
    text = " ".join(str(idea.get(key) or "") for key in ("hook_draft", "reframed", "description"))
    return any(_FIRST_PERSON.search(s) and re.search(r"\d", s) and _RESULT.search(s)
               for s in re.split(r"(?<=[.!?])\s+", text))


def problems(idea: Dict[str, Any], source: str, existing: List[Set[str]]) -> List[str]:
    """Why this idea should not be saved ([] = fine). `source` is the source post's text, `existing` the topic
    words of the account's ideas so far."""
    found: List[str] = []
    hook = str(idea.get("hook_draft") or "")
    if _FIRST_PERSON_HOOK.search(hook):
        found.append("hook claims the creator's own experience (first person)")
    if _STALE_MODEL.search(f"{idea.get('core_topic') or ''} {hook} {idea.get('description') or ''}"):
        found.append("names an outdated model")
    if source:
        loose = numbers_in(hook) - numbers_in(source)
        if loose:
            found.append(f"hook uses numbers not in the source post ({', '.join(sorted(loose))})")
    if any(similar(tokens(idea), seen) for seen in existing):
        found.append("repeats an idea the account already has")
    return found


def check_ideas(ideas: List[Dict[str, Any]], sources: Dict[str, str], existing: List[Set[str]],
                mode: str = ENFORCE, verbose: bool = False) -> List[Dict[str, Any]]:
    """The ideas that pass, in order. Ideas kept in this batch count as existing for the ones after them."""
    seen = list(existing)
    kept: List[Dict[str, Any]] = []
    for idea in ideas:
        topic = idea.get("core_topic")
        share = share_problems(idea.get("share"))
        if share:
            log(f"Dropping idea {topic!r}: no real share reason ({'; '.join(share)}).", verbose, is_warning=True)
            continue
        flags = list(idea.get("warning_flags") or [])
        if has_borrowed_claim(idea) and BORROWED_CLAIM_FLAG not in flags:
            flags.append(BORROWED_CLAIM_FLAG)
        source = sources.get(str(idea.get("learning_id")), "")
        if source and numbers_in(str(idea.get("quantified_outcome") or "")) - numbers_in(source):
            idea["quantified_outcome"] = None
            flags.append("unsourced_number: removed an outcome with numbers not in the source post")
        found = problems(idea, source, seen) if mode != OFF else []
        if found and mode == ENFORCE:
            log(f"Dropping idea {topic!r}: {'; '.join(found)}.", verbose, is_warning=True)
            continue
        idea["warning_flags"] = flags + found
        kept.append(idea)
        seen.append(tokens(idea))
    return kept


def gate_mode(profile_config: Dict[str, Any]) -> str:
    mode = (((profile_config or {}).get("properties") or {}).get("global") or {}).get("idea_gate")
    return mode if mode in (ENFORCE, FLAG, OFF) else ENFORCE
