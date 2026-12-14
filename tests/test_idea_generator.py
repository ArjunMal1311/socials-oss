import json

import pytest

from socials.pipeline.ideas import idea_generator as ig

SHARE = {"driver": "Social Currency", "recipient": "a teammate still writing regex by hand",
         "sendLine": "you didn't know this parses receipts?", "portableFact": "it reads 2,000 rows in 3.5s"}


def _idea(lid, topic, score):
    return {"learning_id": lid, "coreTopic": topic, "hookDraft": f"meet {topic}", "totalScore": score,
            "share": SHARE}


class _Ideas:
    USEFUL_STATUSES = ("accepted", "scripted", "posted")
    SKIPPED_STATUSES = ("rejected",)
    inserted, insert_ok = [], True

    def __init__(self, slug):
        pass

    def get_feedback_examples(self, statuses, limit=10, verbose=False):
        return [{"core_topic": "kept topic"}] if "accepted" in statuses else [{"core_topic": "skipped topic"}]

    def get_open_ideas(self, verbose=False):
        return []

    def insert_ideas(self, ideas, verbose=False):
        if not _Ideas.insert_ok:
            return 0
        _Ideas.inserted += ideas
        return len(ideas)


@pytest.fixture
def run(monkeypatch):
    _Ideas.inserted, _Ideas.insert_ok = [], True
    state = {"answers": [], "prompts": [], "reviewed": [], "need": 3}

    class Config:
        def __init__(self, slug):
            pass

        def get_profile_config(self, slug, verbose=False):
            return {"prompts": {"creator_context": {"identity": {"niche": "AI tools"}}}, "properties": {}}

    class Builder:
        def with_prompt(self, p):
            state["prompts"].append(p)
            return self

        def using_model(self, m):
            return self

        def max_retries(self, n):
            return self

        def verbose(self):
            return self

        def build(self):
            answer = state["answers"].pop(0)
            return (json.dumps(answer) if answer is not None else None), 1

    monkeypatch.setattr(ig, "InstagramScouterStorage", Config)
    monkeypatch.setattr(ig, "InstagramIdeasStorage", _Ideas)
    monkeypatch.setattr(ig, "AIRequestBuilder", Builder)
    monkeypatch.setattr(ig.stock, "check", lambda slug, verbose=False: {"need": state["need"]})
    monkeypatch.setattr(ig, "fetch_recent_unprocessed_learnings",
                        lambda slug, verbose=False: [{"id": f"L{i}", "caption": "c"} for i in range(4)])
    monkeypatch.setattr(ig, "mark_learnings_reviewed", lambda ids, slug, verbose=False: state["reviewed"].extend(ids))
    monkeypatch.setattr(ig, "refresh_niche_brain", lambda *a, **k: False)
    state["go"] = lambda batch_size=4: ig.run_idea_generator("p", batch_size=batch_size)
    return state


def test_full_stock_makes_no_model_call(run):
    run["need"] = 0
    assert run["go"]() == 0 and run["prompts"] == []


def test_only_the_missing_ideas_are_saved_best_first(run):
    run["need"] = 2
    run["answers"] = [{"rankedIdeas": [_idea("L0", "alpha", 10), _idea("L1", "bravo", 90), _idea("L2", "charlie", 50)],
                       "hardRejected": []}]
    assert run["go"]() == 0
    assert [i["core_topic"] for i in _Ideas.inserted] == ["bravo", "charlie"]
    assert sorted(run["reviewed"]) == ["L0", "L1", "L2", "L3"]


def test_useful_and_skipped_ideas_reach_the_prompt(run):
    run["answers"] = [{"rankedIdeas": [], "hardRejected": ["L0"]}]
    run["go"]()
    assert "kept topic" in run["prompts"][0] and "skipped topic" in run["prompts"][0]
    assert "IDEAS THIS CREATOR SKIPPED" in run["prompts"][0]


def test_a_failed_batch_marks_nothing_reviewed_and_exits_1(run):
    run["answers"] = [None, {"rankedIdeas": [_idea("L2", "delta", 5)], "hardRejected": []}]
    assert run["go"](batch_size=2) == 1
    assert sorted(run["reviewed"]) == ["L2", "L3"]


def test_an_empty_answer_is_not_a_failure_and_leaves_learnings_for_next_time(run):
    run["answers"] = [{"rankedIdeas": [], "hardRejected": []}]
    assert run["go"]() == 0 and run["reviewed"] == []


def test_a_failed_save_leaves_the_batch_unreviewed(run):
    _Ideas.insert_ok = False
    run["answers"] = [{"rankedIdeas": [_idea("L0", "echo", 5)], "hardRejected": []}]
    assert run["go"]() == 1 and run["reviewed"] == []


def test_ideas_without_a_share_reason_are_not_saved(run):
    bad = {**_idea("L0", "foxtrot", 99), "share": {**SHARE, "recipient": "friends"}}
    run["answers"] = [{"rankedIdeas": [bad, _idea("L1", "golf", 1)], "hardRejected": []}]
    run["go"]()
    assert [i["core_topic"] for i in _Ideas.inserted] == ["golf"]
