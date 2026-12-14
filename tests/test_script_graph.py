"""Behaviour of the script graph. The pre-graph run_script_generator was checked against it scenario by scenario
(same records, status updates and prompts) before it was replaced; tests/test_share_reason.py and
tests/test_tracking.py keep covering the entry point."""
import copy

import pytest

from socials.pipeline.script import script_generator as sg
from socials.pipeline.script import graph as script_graph
from socials.pipeline.script.graph import build_script_graph, ScriptState

IDEA = {"id": "idea-1", "profile_slug": "my-niche", "learning_id": "L1", "core_topic": "topic",
        "reframed": "angle", "hook_draft": "hook", "cta_offer": "offer", "quantified_outcome": "412k tokens",
        "warning_flags": [], "share": None}


def good(**over):
    d = {"hook": {"verbal": "hook"}, "scriptBeats": {"a": "burned 412k tokens"}, "caption": "cap #ai #dev #ai",
         "manychatTrigger": "NEWONE", "strategy": {"targetEov": 1},
         "share": {"driver": "relatability", "recipient": "a solo dev who burns tokens daily",
                   "sendLine": "this is literally you with the agent", "portableFact": ""}}
    d.update(over)
    return d


class FakeIdeas:
    def __init__(self, idea=IDEA):
        self.idea, self.status = idea, []

    def get_idea_by_id(self, idea_id, verbose=False):
        return self.idea

    def update_idea_status(self, idea_id, status, verbose=False):
        self.status.append((idea_id, status))


class FakeScripts:
    def __init__(self, existing=None):
        self.existing, self.inserted = existing, []

    def get_script_by_idea(self, idea_id, verbose=False):
        return self.existing

    def insert_script(self, record, verbose=False):
        self.inserted.append(copy.deepcopy(record))
        return record["id"]


class FakeScouter:
    def __init__(self, off_limits=None):
        self.ctx = {"content_strategy": {"off_limits": off_limits}} if off_limits else {}

    def get_profile_config(self, slug, verbose=False):
        return {"prompts": {"creator_context": self.ctx}}


@pytest.fixture(autouse=True)
def _no_db_blocks(monkeypatch):
    monkeypatch.setattr(sg, "_build_own_kb_block", lambda slug, v: ("kb", "talking_head"))
    monkeypatch.setattr(sg, "_build_niche_block", lambda slug, v: "niche")
    monkeypatch.setattr(sg, "_build_own_videos_block", lambda slug, v: "videos")
    monkeypatch.setattr(sg, "_build_source_learning_block", lambda lid, v: "source")
    monkeypatch.setattr(sg, "_build_recent_scripts_block", lambda st, slug, v, limit=15: ("none", set()))


def run_both(monkeypatch, responses, existing=None, idea=IDEA, off_limits=None, critic_answers=None):
    """Run the graph with scripted LLM answers; return what it did."""
    ideas, scripts, prompts, queue = FakeIdeas(idea), FakeScripts(existing), [], list(responses)

    def fake_generate(prompt, verbose):
        prompts.append(prompt)
        data = queue.pop(0) if queue else None
        return copy.deepcopy(data), ("raw" if data is None else "ok")

    critic_prompts, critic_queue = [], list(critic_answers or [])

    def fake_critic(prompt, verbose):
        critic_prompts.append(prompt)
        data = critic_queue.pop(0) if critic_queue else None
        return copy.deepcopy(data), ("raw" if data is None else "ok")

    graph = build_script_graph(ideas, scripts, FakeScouter(off_limits), generate_fn=fake_generate, critic_fn=fake_critic)
    state, trace = graph.run(ScriptState(idea_id="idea-1"))
    records = [{k: v for k, v in r.items() if k != "id"} for r in scripts.inserted]
    return {"graph": {"records": records, "status": ideas.status, "prompts": prompts, "trace": trace,
                      "state": state, "critic_prompts": critic_prompts}}


def nodes(out):
    return [t["node"] for t in out["graph"]["trace"]]


def test_clean_first_draft_saves(monkeypatch):
    out = run_both(monkeypatch, [good()])
    assert len(out["graph"]["records"]) == 1 and out["graph"]["status"] == [("idea-1", "scripted")]
    assert out["graph"]["records"][0]["hashtags"] == ["#ai", "#dev"]
    assert nodes(out) == ["load", "build_prompt", "generate", "validate", "critic", "save"]
    assert out["graph"]["state"].result == "saved"


def test_bad_share_then_good_retry_saves(monkeypatch):
    bad = good(share=None)
    out = run_both(monkeypatch, [bad, good()])
    assert len(out["graph"]["prompts"]) == 2 and "YOUR PREVIOUS OUTPUT" in out["graph"]["prompts"][1]
    assert nodes(out).count("generate") == 2 and nodes(out)[-1] == "save"


def test_share_still_bad_after_retry_is_refused_not_saved(monkeypatch):
    out = run_both(monkeypatch, [good(share=None), good(share=None)])
    assert out["graph"]["records"] == [] and nodes(out)[-1] == "refuse"
    assert out["graph"]["state"].result == "refused" and out["graph"]["status"] == []


def test_unsourced_number_survives_retry_and_is_saved_with_issue(monkeypatch):
    bad = good(scriptBeats={"a": "cut review time by 40%"})
    out = run_both(monkeypatch, [bad, bad])
    checklist = out["graph"]["records"][0]["quality_checklist"]
    assert checklist["groundingIssues"] and checklist["proofMetricIsValid"] is False


def test_unparseable_first_answer_stops(monkeypatch):
    out = run_both(monkeypatch, [None])
    assert out["graph"]["records"] == [] and nodes(out) == ["load", "build_prompt", "generate"]
    assert out["graph"]["state"].result == "failed"


def test_unparseable_retry_keeps_first_draft(monkeypatch):
    out = run_both(monkeypatch, [good(share=None), None])
    assert out["graph"]["records"] == [] and nodes(out)[-1] == "refuse"


def test_existing_script_is_skipped(monkeypatch):
    out = run_both(monkeypatch, [good()], existing={"id": "already"})
    assert out["graph"]["prompts"] == [] and nodes(out) == ["load"]
    assert out["graph"]["state"].result == "skipped"


def test_missing_idea_stops(monkeypatch):
    out = run_both(monkeypatch, [good()], idea=None)
    assert nodes(out) == ["load"] and out["graph"]["state"].result == "failed"


# ---- critic: judges the script against the profile's off_limits list -----------------------

OFF = ["Subjects about making, analysing, growing or posting content"]
REVISE = {"verdict": "revise", "reasons": ["Core topic is automating an Instagram pipeline, which is off-limits"]}
KEEP = {"verdict": "keep", "reasons": []}


def test_no_off_limits_means_no_critic_call(monkeypatch):
    out = run_both(monkeypatch, [good()], critic_answers=[REVISE])
    assert out["graph"]["critic_prompts"] == [] and out["graph"]["state"].result == "saved"


def test_critic_keep_saves_after_one_check(monkeypatch):
    out = run_both(monkeypatch, [good()], off_limits=OFF, critic_answers=[KEEP])
    assert len(out["graph"]["critic_prompts"]) == 1 and OFF[0] in out["graph"]["critic_prompts"][0]
    assert nodes(out)[-2:] == ["critic", "save"] and len(out["graph"]["prompts"]) == 1
    assert "criticIssues" not in out["graph"]["records"][0]["quality_checklist"]


def test_critic_revise_sends_its_reasons_back_into_generate(monkeypatch):
    out = run_both(monkeypatch, [good(), good(caption="cap #craft")], off_limits=OFF, critic_answers=[REVISE, KEEP])
    assert nodes(out) == ["load", "build_prompt", "generate", "validate", "critic",
                          "generate", "validate", "critic", "save"]
    assert REVISE["reasons"][0] in out["graph"]["prompts"][1] and "OFF-LIMITS" in out["graph"]["prompts"][1]
    assert out["graph"]["state"].result == "saved" and "criticIssues" not in out["graph"]["records"][0]["quality_checklist"]


def test_critic_still_unhappy_after_its_rewrite_refuses_and_saves_nothing(monkeypatch):
    out = run_both(monkeypatch, [good(), good()], off_limits=OFF, critic_answers=[REVISE, REVISE])
    assert len(out["graph"]["prompts"]) == 2 and nodes(out)[-1] == "refuse"
    assert out["graph"]["records"] == [] and out["graph"]["status"] == []
    assert out["graph"]["state"].result == "refused" and out["graph"]["state"].reason.startswith("off-limits:")


def test_critic_can_be_set_to_save_flagged_instead_of_refusing(monkeypatch):
    monkeypatch.setattr(script_graph, "CRITIC_REFUSES", False)
    out = run_both(monkeypatch, [good(), good()], off_limits=OFF, critic_answers=[REVISE, REVISE])
    assert nodes(out)[-1] == "save"
    assert out["graph"]["records"][0]["quality_checklist"]["criticIssues"] == REVISE["reasons"]


def test_validation_retry_does_not_use_up_the_critics_rewrite(monkeypatch):
    # draft 1: bad share block (validation retry). draft 2: fine, but off-limits (critic rewrite). draft 3: fine.
    out = run_both(monkeypatch, [good(share=None), good(), good(caption="cap #craft")],
                   off_limits=OFF, critic_answers=[REVISE, KEEP])
    assert nodes(out).count("generate") == 3 and nodes(out)[-1] == "save"
    assert out["graph"]["state"].result == "saved" and len(out["graph"]["records"]) == 1


def test_share_block_failing_on_the_critics_rewrite_is_still_refused(monkeypatch):
    out = run_both(monkeypatch, [good(), good(share=None)], off_limits=OFF, critic_answers=[REVISE])
    assert nodes(out)[-1] == "refuse" and out["graph"]["records"] == []


def test_unreadable_critic_answer_fails_open_but_says_so(monkeypatch):
    out = run_both(monkeypatch, [good()], off_limits=OFF, critic_answers=[None])
    assert out["graph"]["state"].result == "saved" and len(out["graph"]["prompts"]) == 1
    assert out["graph"]["state"].critic_status == "unreadable"
    assert out["graph"]["records"][0]["quality_checklist"]["criticSkipped"] is True


def test_critic_status_is_recorded(monkeypatch):
    assert run_both(monkeypatch, [good()])["graph"]["state"].critic_status == "no_off_limits"
    assert run_both(monkeypatch, [good()], off_limits=OFF, critic_answers=[KEEP])["graph"]["state"].critic_status == "keep"


def test_critic_is_not_asked_when_the_share_block_already_forces_a_refusal(monkeypatch):
    out = run_both(monkeypatch, [good(share=None), good(share=None)], off_limits=OFF, critic_answers=[REVISE])
    assert out["graph"]["critic_prompts"] == [] and nodes(out)[-1] == "refuse"
