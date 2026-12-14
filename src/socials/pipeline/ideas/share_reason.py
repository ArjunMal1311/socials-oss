"""The share block every idea and script must carry: {driver, recipient, sendLine, portableFact} says why one
person would send this video to another. share_problems checks it in code; the ranker drops ideas that
fail, and the script generator refuses to save a script that fails.
"""
import re
from typing import Any, List, Optional

SHARE_DRIVERS = ("social_currency", "practical_utility", "relatability", "perspective_flip", "high_arousal")
FACT_DRIVERS = {"social_currency", "practical_utility", "perspective_flip"}

SHARE_PROMPT_BLOCK = """SHARE BLOCK (required): who a viewer would send this to and what they would type. Sends, not
likes, carry a reel past the creator's followers.
  "share": {
    "driver": one of "social_currency" (sending it makes the sender look smart or early),
              "practical_utility" ("you need this" to someone with the problem),
              "relatability" ("this is literally you"), "perspective_flip" (changes someone's mind),
              "high_arousal" (awe, indignation, amusement, excitement),
    "recipient": a specific person, at least 3 words (e.g. "a teammate still writing regex by hand"),
                 never "friends", "anyone", "people", "followers",
    "sendLine": the exact message they type when sending it, at least 4 words. "lol", "nice",
                "check this out" and "watch this" do not count,
    "portableFact": the one concrete fact or number the sender can restate without the video.
                    Required for social_currency, practical_utility and perspective_flip
  }"""

_VAGUE_RECIPIENTS = {
    "friend", "friends", "anyone", "someone", "somebody", "people", "everyone", "everybody", "others",
    "peers", "followers", "audience", "viewers", "their friends", "their network", "colleagues",
    "a friend", "a peer", "a colleague", "other creators", "other people", "their followers",
}
_WEAK_LINES = {
    "lol", "lmao", "nice", "wow", "omg", "so true", "this", "same", "check this out", "watch this",
    "look at this", "must watch", "you need to see this", "you have to see this", "this is cool",
    "this is so cool", "this is amazing", "this is useful", "so useful",
}
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _norm(text: Any) -> str:
    return re.sub(r"[^\w\s]", "", str(text or "")).strip().lower()


def normalize_driver(driver: Any) -> str:
    return re.sub(r"[\s\-/]+", "_", str(driver or "").strip().lower())


def share_problems(share: Any, spoken_text: Optional[str] = None) -> List[str]:
    """List what is wrong with a share block (missing, unknown driver, recipient not a specific person,
    sendLine not a real send, missing portableFact, a number in portableFact the video never says). Empty
    list means it passes.
    """
    if not isinstance(share, dict):
        return ["share block missing — add share {driver, recipient, sendLine, portableFact}"]
    problems = []
    driver = normalize_driver(share.get("driver"))
    if driver not in SHARE_DRIVERS:
        problems.append(f"share.driver {share.get('driver')!r} is not one of {', '.join(SHARE_DRIVERS)}")

    recipient = _norm(share.get("recipient"))
    bare = re.sub(r"^(?:a|an|the|your|their|my)\s+", "", recipient)
    if len(recipient.split()) < 3 or recipient in _VAGUE_RECIPIENTS or bare in _VAGUE_RECIPIENTS:
        problems.append(f"share.recipient {share.get('recipient')!r} is not a specific person — "
                        "name who, with the problem or trait that makes them the one you'd send it to")

    line = _norm(share.get("sendLine"))
    if len(line.split()) < 4 or line in _WEAK_LINES:
        problems.append(f"share.sendLine {share.get('sendLine')!r} is not a real send — write the exact "
                        "message they'd type, carrying the reason (e.g. \"you didn't know X does Y?\")")

    fact = str(share.get("portableFact") or "").strip()
    if driver in FACT_DRIVERS:
        if len(fact.split()) < 4:
            problems.append(f"share.portableFact is required for {driver} — the one concrete fact or "
                            "number the sender can restate without the video")
        elif spoken_text is not None:
            spoken = spoken_text.replace(",", "")
            missing = [n for n in _NUMBER.findall(fact) if n.replace(",", "") not in spoken]
            if missing:
                problems.append(f"share.portableFact cites {', '.join(missing)} but the video never says it — "
                                "put the fact in the script or change the fact")
    return problems


def format_share_reason(share: dict) -> str:
    driver = normalize_driver(share.get("driver")).replace("_", " ")
    text = f"{driver.capitalize()} — sent to {share.get('recipient')}: \"{share.get('sendLine')}\""
    if share.get("portableFact"):
        text += f" (fact passed on: {share.get('portableFact')})"
    return text
