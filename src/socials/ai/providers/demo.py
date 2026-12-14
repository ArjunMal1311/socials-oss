"""The model used by `socials demo` (SOCIALS_DEMO=1): no network, no key. It recognises which step is asking
(learning, ideas, niche brain, script) and answers from the made-up niche in socials.demo.data, in the same
JSON shape a real model returns, so every step after it runs for real."""
import json
import re

from socials.ai.media import Text
from socials.ai.providers.base import Capabilities, Provider

LEARN_MARK = "### TASK 1: WHAT MAKES THIS POST WORK"
IDEAS_MARK = "Here are the learnings to process:"
NICHE_MARK = 'maintaining a running "niche brain"'
SCRIPT_MARK = "short-form video strategist for a content creator"


def _learning(prompt: str) -> dict:
    from socials.demo.data import post_for_caption
    post = post_for_caption(prompt) or {}
    out = {
        "relevance_tier": "high",
        "short_explanation": post.get("lesson", "A clear before/after in the first seconds carries the post."),
        "long_explanation": "1. Main lesson: " + post.get("lesson", "show the result first") +
                            "\n2. Technique: result first, then the steps on screen with nothing skipped."
                            "\n3. Presentation: one screen recording, captions on every line.",
        "tool_analysis": None,
    }
    if "video_breakdown" in prompt:
        spoken = post.get("hook_spoken", "")
        out["video_breakdown"] = {
            "duration_sec": 28, "format": "mixed",
            "hook": {"first_3s_visual": post.get("hook_visual"), "first_3s_spoken": spoken, "on_screen_text": None},
            "timeline": [
                {"t": "0.0-2.5", "visual": post.get("hook_visual"), "on_screen_text": None, "spoken": spoken},
                {"t": "2.5-20.0", "visual": "screen recording of the tool running, no cuts", "on_screen_text": "step labels",
                 "spoken": "the steps, said as they happen"},
                {"t": "20.0-28.0", "visual": "the finished result, zoomed in", "on_screen_text": None,
                 "spoken": "that is the whole trick"},
            ],
            "speech": {"transcript": spoken + " ... that is the whole trick", "language": "English", "words_per_second": 2.6,
                       "delivery": "upbeat, stresses the time saved", "hook_style": "claim"},
            "editing": {"cut_count": 3, "avg_shot_length_sec": 9, "captions": "bold, centre", "music_or_sound": "light beat"},
            "cta": {"t": "26.0", "line": "save it for your next session", "mechanic": "none"},
        }
    return out


def _ideas(prompt: str) -> dict:
    from socials.demo.data import post_for_caption
    try:
        learnings = json.loads(prompt.split(IDEAS_MARK, 1)[1])
    except (IndexError, json.JSONDecodeError):
        return {"rankedIdeas": [], "hardRejected": []}
    ranked = []
    for i, learning in enumerate(learnings):
        post = post_for_caption(learning.get("caption") or "")
        if not post:
            continue
        idea = post["idea"]
        score = 9 - (i % 4)
        ranked.append({
            "learning_id": learning.get("id"), "rank": len(ranked) + 1,
            "coreTopic": idea["coreTopic"], "reframed": idea["reframed"], "hookDraft": idea["hookDraft"],
            "description": idea["description"], "ctaOffer": None, "quantifiedOutcome": None, "warningFlags": [],
            "share": {"driver": "practical_utility", "recipient": idea["recipient"],
                      "sendLine": idea["sendLine"], "portableFact": idea["portableFact"]},
            "totalScore": score * 10,
            "audiencePainScore": score, "uniquenessScore": score - 1, "firstHandScore": score - 2,
            "shareabilityScore": score, "hookPotentialScore": score - 1, "credibilitySignalScore": score - 2,
        })
    return {"rankedIdeas": ranked, "hardRejected": []}


def _niche() -> dict:
    return {
        "niche_prompt": {"summary": "Developer tool reels win when the result shows first and the time or mistake "
                                    "saved is proved on screen.",
                         "what_works": ["result in the first second", "one real screen recording", "a trick viewers can use today"],
                         "what_to_avoid": ["long setup intros", "cuts that hide steps"]},
        "trends": [{"trend": "running coding agents more safely (plans, rules files)", "evidence": "two of the strongest demo posts"},
                   {"trend": "fixing a named failure (the agent repeats a mistake)", "evidence": "the strongest demo post"}],
    }


def _script(prompt: str) -> dict:
    topic = re.search(r'"?core_?[tT]opic"?\s*[:=]\s*"?([^"\n]+)', prompt)
    topic_text = topic.group(1).strip().rstrip(",") if topic else "a coding agent shortcut"
    from socials.demo.data import STRONG_POSTS
    idea = next((p["idea"] for p in STRONG_POSTS if p["idea"]["coreTopic"] in prompt), STRONG_POSTS[0]["idea"])
    return {
        "ideaFilter": {"passed": True, "notes": "demo script"},
        "strategy": {"targetEov": "save", "viralArchetype": "result first", "contentLayer": "practical"},
        "share": {"driver": "relatability", "recipient": idea["recipient"], "sendLine": idea["sendLine"],
                  "portableFact": idea["portableFact"]},
        "hook": {"verbal": idea["hookDraft"], "written": idea["hookDraft"],
                 "visual": "the result in frame zero, then rewind", "swapHook": "Nobody told me this about " + topic_text.lower()},
        "scriptBeats": {
            "hook": idea["hookDraft"],
            "problem": "Coding agents guess wrong and leave you a messy diff to clean up.",
            "reveal": idea["reframed"],
            "contrast": "The usual way versus this way, side by side.",
            "insight": idea["portableFact"].capitalize() + ".",
            "ctaSeed": "Keep this one for your next session.",
            "ctaClose": "Save it and try it today.",
        },
        "caption": idea["coreTopic"] + ". Save it for your next session.",
        "hashtags": [],
        "hiddenKeywords": "coding agent, git, developer tools",
        "manychatTrigger": "",
        "manychatDm": "",
        "qualityChecklist": {"beforeAfterPresent": True, "outcomeInFirst5s": True, "oneIdeaOnly": True,
                             "resultShownNotTold": True, "proofMetricIsValid": True},
    }


class DemoProvider(Provider):
    capabilities = Capabilities(images=True, video=False, json_mode=True)

    def complete(self, parts, expect_json=False, timeout=180, max_retries=3, log=lambda m: None):
        prompt = "\n".join(p.text for p in parts if isinstance(p, Text))
        if LEARN_MARK in prompt:
            answer = _learning(prompt)
        elif IDEAS_MARK in prompt:
            answer = _ideas(prompt)
        elif NICHE_MARK in prompt:
            answer = _niche()
        elif SCRIPT_MARK in prompt:
            answer = _script(prompt)
        else:
            answer = {"verdict": "keep", "reasons": []}
        return json.dumps(answer), 0
