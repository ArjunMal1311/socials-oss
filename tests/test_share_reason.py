from socials.pipeline.ideas.checks import check_ideas
from socials.pipeline.ideas.idea_generator import map_ranked_ideas
from socials.pipeline.ideas.share_reason import format_share_reason, share_problems
from socials.pipeline.script import script_generator as sg

GOOD = {"driver": "Social Currency", "recipient": "a teammate still writing regex by hand",
        "sendLine": "you didn't know this parses receipts?", "portableFact": "it reads 2,000 rows in 3.5s"}


def test_good_block_passes_and_driver_is_normalized():
    assert share_problems(GOOD) == []
    assert format_share_reason(GOOD).startswith("Social currency — sent to a teammate")


def test_missing_block_and_unknown_driver_fail():
    assert share_problems(None)
    assert share_problems("people will share it")
    assert any("driver" in p for p in share_problems({**GOOD, "driver": "virality"}))


def test_vague_recipient_fails():
    for who in ("friends", "a friend", "your followers", "anyone", "dev"):
        assert any("recipient" in p for p in share_problems({**GOOD, "recipient": who})), who


def test_weak_send_line_fails():
    for line in ("lol", "check this out", "watch this!", "so useful"):
        assert any("sendLine" in p for p in share_problems({**GOOD, "sendLine": line})), line


def test_fact_drivers_need_a_portable_fact_relatability_does_not():
    assert any("portableFact" in p for p in share_problems({**GOOD, "portableFact": ""}))
    assert share_problems({**GOOD, "driver": "relatability", "portableFact": ""}) == []


def test_portable_fact_number_must_be_said_in_the_video():
    assert share_problems(GOOD, "it reads 2000 rows in 3.5s flat") == []
    assert any("never says" in p for p in share_problems(GOOD, "it is really fast"))


def test_ranker_ideas_without_a_real_share_reason_are_dropped():
    ideas = map_ranked_ideas(
        [{"learning_id": "a", "coreTopic": "kept", "share": GOOD},
         {"learning_id": "b", "coreTopic": "vague", "share": {**GOOD, "recipient": "friends"}},
         {"learning_id": "c", "coreTopic": "none"}],
        "p", {"a", "b", "c"},
    )
    ideas = check_ideas(ideas, {}, [])
    assert [i["core_topic"] for i in ideas] == ["kept"]
    assert ideas[0]["share"]["driver"] == "social_currency"


class _Ideas:
    updated = []
    def get_idea_by_id(self, idea_id, verbose=False):
        return {"id": idea_id, "profile_slug": "p", "learning_id": None, "share": GOOD}
    def update_idea_status(self, idea_id, status, verbose=False):
        _Ideas.updated.append(status)


class _Scripts:
    saved = []
    def get_script_by_idea(self, idea_id, verbose=False):
        return None
    def insert_script(self, record, verbose=False):
        _Scripts.saved.append(record)
        return record["id"]


class _Scouter:
    def get_profile_config(self, slug, verbose=False):
        return {"prompts": {"creator_context": {}}}


def _stub(monkeypatch, responses):
    _Ideas.updated, _Scripts.saved = [], []
    monkeypatch.setattr(sg, "InstagramIdeasStorage", _Ideas)
    monkeypatch.setattr(sg, "InstagramScriptsStorage", _Scripts)
    monkeypatch.setattr(sg, "InstagramScouterStorage", _Scouter)
    monkeypatch.setattr(sg, "_build_own_kb_block", lambda *a: ("", None))
    for name in ("_build_niche_block", "_build_own_videos_block", "_build_source_learning_block"):
        monkeypatch.setattr(sg, name, lambda *a: "")
    monkeypatch.setattr(sg, "_build_recent_scripts_block", lambda *a: ("", set()))
    calls = iter(responses)
    monkeypatch.setattr(sg, "_generate", lambda prompt, verbose: (next(calls), "raw"))


def _script(share):
    return {"strategy": {}, "hook": {"verbal": "It reads 2,000 rows in 3.5s"}, "scriptBeats": {},
            "caption": "", "qualityChecklist": {"strongShareReason": "people like it"}, "share": share}


def test_script_without_share_reason_after_retry_is_not_saved(monkeypatch):
    _stub(monkeypatch, [_script(None), _script({**GOOD, "recipient": "friends"})])
    sg.run_script_generator("i1")
    assert _Scripts.saved == [] and _Ideas.updated == []


def test_retry_that_fixes_the_share_block_is_saved_with_derived_reason(monkeypatch):
    _stub(monkeypatch, [_script(None), _script(GOOD)])
    sg.run_script_generator("i1")
    checklist = _Scripts.saved[0]["quality_checklist"]
    assert checklist["share"]["driver"] == "social_currency"
    assert checklist["strongShareReason"] == format_share_reason(GOOD)
    assert _Ideas.updated == ["scripted"]
