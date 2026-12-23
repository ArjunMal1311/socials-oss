import json

import pytest

from socials.pipeline.script import save_skill_script as sss
from socials.reels.tracking.idea_metrics import edit_pct

IDEA = "11111111-1111-1111-1111-111111111111"
SHARE = {"driver": "Social Currency", "recipient": "a teammate still writing regex by hand",
         "sendLine": "you didn't know this parses receipts?", "portableFact": "it reads 2,000 rows in 3.5s"}
FINDINGS = "=== FINDINGS ===\nMEASURED RESULTS:\n- 2,000 rows — parsed — 3.5s on my laptop\n=== END ==="

THINKING = {"belief": "people type receipts by hand", "opinion": "a parser should be the default now",
            "because": "it read 2,000 rows in 3.5s", "different": "nobody says to drop the regex",
            "said_in": "It reads 2,000 rows in 3.5s"}
VOICES = [{"url": f"https://www.instagram.com/reel/R{i}/", "user": f"c{i}", "plays": 1000 * i,
           "transcript": f"creator {i} talks about invoices and scanning paper at the office", "caption": ""} for i in (1, 2, 3)]


def _payload(**over):
    p = {"idea_id": IDEA, "hook": "It reads 2,000 rows in 3.5s", "beats": ["I ran it on my receipts.", "No regex."],
         "close": "Comment OCR and I'll send the repo.", "cta_keyword": "OCR", "dm": "https://github.com/x/y",
         "share": SHARE, "findings": FINDINGS, "sources": ["https://github.com/x/y"],
         "similar_reels": [{"url": f"https://www.instagram.com/reel/R{i}/", "plays": 1000 * i, "hook": f"hook {i}"}
                           for i in (1, 2, 3)],
         "thinking": THINKING, "topic_voices": sss.TEST_VOICES, "track": "creator", "shape_from": "https://www.instagram.com/reel/R3/",
         "context_used": list(sss.REQUIRED_CONTEXT),
         "style_from": [f"https://www.instagram.com/p/OWN{i}/" for i in (1, 2, 3)],
         "source_transcripts": [{"url": f"https://www.instagram.com/reel/R{i}/", "plays": 1000 * i, "text": "word " * 40}
                                for i in (2, 3)]}
    p.update(over)
    return p


def test_script_must_be_checked_against_his_own_reels(monkeypatch, capsys):
    _stub(monkeypatch)
    monkeypatch.setattr(sss, "own_reels_read", lambda *a: 5)
    assert sss.save("my-niche", _payload(style_from=["https://www.instagram.com/p/OWN1/"])) == 1
    assert "style_from" in capsys.readouterr().out and not _Scripts.rows


def test_creator_track_needs_the_spoken_script_of_winning_reels(monkeypatch, capsys):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload(source_transcripts=[{"url": "https://www.instagram.com/reel/R3/", "text": "caption only"}])) == 1
    assert "source_transcripts" in capsys.readouterr().out


def test_creator_track_has_no_gaps(monkeypatch, capsys):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload(beats=["I ran it in [FILL: minutes] minutes.", "No regex."])) == 1
    assert "no gaps" in capsys.readouterr().out


def test_research_track_may_keep_gaps_for_his_run(monkeypatch):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload(track="research", source_transcripts=[],
                                        beats=["I ran it in [FILL: minutes] minutes.", "No regex."])) == 0


def test_script_without_all_context_is_not_saved(monkeypatch, capsys):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload(context_used=["kb", "lessons"])) == 1
    assert "creator_context" in capsys.readouterr().out and not _Scripts.rows


def test_context_can_be_waived_with_a_reason(monkeypatch):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload(context_used=[], context_waived="no db today, the creator said so")) == 0


def test_script_needs_a_track(monkeypatch, capsys):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload(track="")) == 1
    assert "creator" in capsys.readouterr().out and not _Scripts.rows


def test_creator_track_must_name_the_reel_it_follows(monkeypatch, capsys):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload(shape_from="https://www.instagram.com/reel/NOPE/")) == 1
    assert "shape_from" in capsys.readouterr().out


def test_second_track_is_saved_as_a_file_and_never_overwrites_the_first(monkeypatch, tmp_path):
    _stub(monkeypatch)
    monkeypatch.setattr(sss, "get_project_root", lambda: str(tmp_path))
    monkeypatch.setattr(_Ideas, "get_idea_by_id", lambda self, i, v=False: {"id": i, "profile_slug": "my-niche", "core_topic": "reviews"})
    assert sss.save("my-niche", _payload()) == 0
    assert sss.save("my-niche", _payload(track="research", beats=["I ran it on my own repo.", "No regex."])) == 0
    assert len(_Scripts.rows) == 1 and _Scripts.rows[0]["quality_checklist"]["track"] == "creator"
    files = list((tmp_path / "reports" / "reels" / "my-niche" / "scripts").glob("*.json"))
    assert len(files) == 1 and '"label": "11111111-research"' in files[0].read_text()


class _Scripts:
    rows = []
    def __init__(self, *a, **k): pass
    def get_script_by_idea(self, idea_id, verbose=False):
        return next((r for r in _Scripts.rows if r["idea_id"] == idea_id), None)
    def get_scripts(self, profile, verbose=False):
        return list(_Scripts.rows)
    def insert_script(self, record, verbose=False):
        _Scripts.rows.append(dict(record))
        return record["id"]
    def update_script_content(self, script_id, updates, verbose=False):
        row = next(r for r in _Scripts.rows if r["id"] == script_id)
        row.update(updates)
        return True


class _Ideas:
    status = {}
    def __init__(self, *a, **k): pass
    def get_idea_by_id(self, idea_id, verbose=False):
        return {"id": idea_id, "profile_slug": "my-niche"} if idea_id == IDEA else None
    def update_idea_status(self, idea_id, status, verbose=False):
        _Ideas.status[idea_id] = status


@pytest.fixture(autouse=True)
def _voices_file(monkeypatch, tmp_path_factory):
    path = tmp_path_factory.mktemp("voices") / "topic-voices.json"
    path.write_text(json.dumps({"reels": VOICES}))
    monkeypatch.setattr(sss, "TEST_VOICES", str(path), raising=False)


def _stub(monkeypatch, rows=()):
    _Scripts.rows, _Ideas.status = [dict(r) for r in rows], {}
    monkeypatch.setattr(sss, "InstagramScriptsStorage", _Scripts)
    monkeypatch.setattr(sss, "InstagramIdeasStorage", _Ideas)
    monkeypatch.setattr(sss.originality, "borrowed_ideas", lambda *a, **k: ("keep", []))  # no model call
    monkeypatch.setattr(sss, "_creator_context", lambda profile: {})  # no off_limits: no DB read, no model call
    monkeypatch.setattr(sss, "style_reference_codes", lambda profile: frozenset())  # the real reference file is not read


REF = frozenset({"KV1", "KV2", "KV3"})


def _reference(monkeypatch):
    _stub(monkeypatch)
    monkeypatch.setattr(sss, "style_reference_codes", lambda profile: REF)


def _ref_payload(**over):
    p = _payload(context_used=["kb", "creator_context", "lessons", "reference_scripts", "niche_brain", "memory"],
                 style_from=[f"https://www.instagram.com/reel/{c}/" for c in sorted(REF)])
    p.update(over)
    return p


def test_with_a_reference_file_the_reference_reels_are_the_style_source(monkeypatch):
    _reference(monkeypatch)
    assert sss.save("my-niche", _ref_payload()) == 0


def test_with_a_reference_file_his_own_past_reels_are_refused(monkeypatch, capsys):
    _reference(monkeypatch)
    assert sss.save("my-niche", _ref_payload(style_from=[f"https://www.instagram.com/p/OWN{i}/" for i in (1, 2, 3)])) == 1
    out = capsys.readouterr().out
    assert "reference-scripts" in out and not _Scripts.rows


def test_with_a_reference_file_one_own_reel_mixed_in_is_refused(monkeypatch, capsys):
    _reference(monkeypatch)
    mixed = [f"https://www.instagram.com/reel/{c}/" for c in sorted(REF)] + ["https://www.instagram.com/p/OWN1/"]
    assert sss.save("my-niche", _ref_payload(style_from=mixed)) == 1
    assert "3 and nothing else" in capsys.readouterr().out


def test_with_a_reference_file_reference_scripts_replace_own_posts_in_context(monkeypatch, capsys):
    _reference(monkeypatch)
    assert sss.save("my-niche", _payload(style_from=_ref_payload()["style_from"])) == 1  # context_used still lists own_posts
    assert "reference_scripts" in capsys.readouterr().out


def test_reference_codes_come_from_the_reel_links_in_the_file(monkeypatch, tmp_path):
    folder = tmp_path / "reports" / "reels" / "my-niche"
    folder.mkdir(parents=True)
    (folder / "reference-scripts-someone.md").write_text("x https://www.instagram.com/reel/AbC_-1/ y\nhttps://www.instagram.com/reel/Zz9/")
    from socials.pipeline.script import style_reference

    monkeypatch.setattr(style_reference, "get_project_root", lambda: str(tmp_path))
    assert style_reference.reference_codes("my-niche") == {"AbC_-1", "Zz9"}
    assert sss.style_reference_codes("other") == frozenset()


def test_first_save_writes_script_marks_idea_and_keeps_draft(monkeypatch):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload()) == 0
    row = _Scripts.rows[0]
    assert row["idea_id"] == IDEA and row["verbal_hook"] == "It reads 2,000 rows in 3.5s"
    assert row["script_beats"] == {"hook": "It reads 2,000 rows in 3.5s", "beat_1": "I ran it on my receipts.",
                                   "beat_2": "No regex.", "close": "Comment OCR and I'll send the repo."}
    checklist = row["quality_checklist"]
    assert checklist["generator"] == "write-script" and checklist["groundingIssues"] == []
    assert checklist["share"]["driver"] == "social_currency"
    assert checklist["draftSnapshot"]["verbalHook"] == row["verbal_hook"]
    assert _Ideas.status == {IDEA: "scripted"}


def test_resave_updates_content_but_keeps_the_first_draft_as_baseline(monkeypatch):
    _stub(monkeypatch)
    sss.save("my-niche", _payload())
    assert sss.save("my-niche", _payload(beats=["I ran it on 2,000 receipts from my inbox.", "Zero regex, zero setup."])) == 0
    assert len(_Scripts.rows) == 1
    row = _Scripts.rows[0]
    assert row["script_beats"]["beat_1"] == "I ran it on 2,000 receipts from my inbox."
    assert row["quality_checklist"]["draftSnapshot"]["scriptBeats"]["beat_1"] == "I ran it on my receipts."
    assert edit_pct(row["quality_checklist"]["draftSnapshot"], row) > 0


def test_failing_share_block_is_not_saved(monkeypatch):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload(share={**SHARE, "recipient": "friends"})) == 1
    assert _Scripts.rows == [] and _Ideas.status == {}


def test_unsourced_number_and_reused_trigger_are_saved_as_issues(monkeypatch, capsys):
    _stub(monkeypatch, [{"id": "s0", "idea_id": "other", "manychat_trigger": "OCR"}])
    assert sss.save("my-niche", _payload(beats=["It cut my parsing time by 87%."])) == 0
    issues = _Scripts.rows[-1]["quality_checklist"]["groundingIssues"]
    assert any("87%" in i for i in issues) and any("OCR" in i for i in issues)
    assert "SAVED WITH ISSUES" in capsys.readouterr().out


def test_never_overwrites_a_script_from_another_generator(monkeypatch):
    _stub(monkeypatch, [{"id": "crm1", "idea_id": IDEA, "manychat_trigger": "X",
                         "quality_checklist": {"applicableImprovements": []}}])
    assert sss.save("my-niche", _payload()) == 1
    assert _Scripts.rows[0]["id"] == "crm1" and "verbal_hook" not in _Scripts.rows[0]


def test_other_profiles_idea_is_refused(monkeypatch):
    _stub(monkeypatch)
    assert sss.save("someone-else", _payload()) == 1
    assert _Scripts.rows == []


def test_no_idea_goes_to_a_file_not_the_db(monkeypatch, tmp_path):
    _stub(monkeypatch)
    monkeypatch.setattr(sss, "get_project_root", lambda: str(tmp_path))
    assert sss.save("my-niche", _payload(idea_id=None)) == 0
    assert _Scripts.rows == []
    files = list((tmp_path / "reports" / "reels" / "my-niche" / "scripts").iterdir())
    assert len(files) == 1 and files[0].suffix == ".json"


def test_planned_style_is_saved_with_the_script(monkeypatch):
    _stub(monkeypatch)
    sss.save("my-niche", _payload(style="Screen recording"))
    assert _Scripts.rows[0]["quality_checklist"]["style"] == "screen_recording"


def test_script_without_researched_reels_is_not_saved(monkeypatch, capsys):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload(similar_reels=[{"url": "u", "plays": 5}])) == 1
    assert "no research on similar reels" in capsys.readouterr().out
    assert sss.save("my-niche", _payload(similar_reels=[{"url": "u", "plays": 5, "hook": "h"}] * 2)) == 1


def test_research_can_be_waived_with_a_reason(monkeypatch):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload(similar_reels=[], research_waived="the creator said this topic needs none", track="research")) == 0


# ---- the off-limits check ------------------------------------------------------------------

OFF = {"content_strategy": {"off_limits": ["Subjects about making, analysing, growing or posting content"]}}


def _judge(monkeypatch, answer):
    calls = []
    monkeypatch.setattr(sss, "_creator_context", lambda profile: OFF)
    monkeypatch.setattr(sss, "_generate", lambda prompt, verbose: (calls.append(prompt), (answer, "raw"))[1])
    return calls


def test_a_script_that_breaks_his_off_limits_list_is_not_saved_and_says_why(monkeypatch, capsys):
    _stub(monkeypatch)
    calls = _judge(monkeypatch, {"verdict": "revise", "reasons": ["The subject is posting tools"]})
    assert sss.save("my-niche", _payload()) == 1
    out = capsys.readouterr().out
    assert "off-limits" in out and "The subject is posting tools" in out and not _Scripts.rows and _Ideas.status == {}
    assert len(calls) == 1 and "Subjects about making" in calls[0] and "It reads 2,000 rows in 3.5s" in calls[0]


def test_a_script_the_critic_keeps_is_saved_without_a_flag(monkeypatch):
    _stub(monkeypatch)
    _judge(monkeypatch, {"verdict": "keep", "reasons": []})
    assert sss.save("my-niche", _payload()) == 0
    assert "criticSkipped" not in _Scripts.rows[0]["quality_checklist"]


def test_an_unreadable_critic_answer_saves_but_says_it_was_not_checked(monkeypatch, capsys):
    _stub(monkeypatch)
    _judge(monkeypatch, None)
    assert sss.save("my-niche", _payload()) == 0
    assert _Scripts.rows[0]["quality_checklist"]["criticSkipped"] is True
    assert "NOT checked" in capsys.readouterr().out


def test_no_off_limits_list_means_the_model_is_never_asked(monkeypatch):
    _stub(monkeypatch)
    calls = []
    monkeypatch.setattr(sss, "_generate", lambda prompt, verbose: (calls.append(prompt), ({"verdict": "revise"}, "raw"))[1])
    assert sss.save("my-niche", _payload()) == 0 and calls == []


def test_the_check_comes_after_the_cheap_checks_so_a_structural_failure_costs_no_model_call(monkeypatch):
    _stub(monkeypatch)
    calls = _judge(monkeypatch, {"verdict": "keep"})
    monkeypatch.setattr(sss, "own_reels_read", lambda *a: 5)
    assert sss.save("my-niche", _payload(style_from=[])) == 1 and calls == []


def test_a_new_account_with_no_reels_can_save_a_script_and_sees_it(monkeypatch, capsys):
    _stub(monkeypatch)
    monkeypatch.setattr(sss, "own_reels_read", lambda *a: 0)
    p = _payload(style_from=[])
    assert sss.save("my-niche", p) == 0
    out = capsys.readouterr().out
    assert "voice in your profile" in out and p["hook"] in out and "Film it" in out


def test_a_script_with_no_idea_row_is_checked_too(monkeypatch, tmp_path, capsys):
    _stub(monkeypatch)
    monkeypatch.setattr(sss, "get_project_root", lambda: str(tmp_path))
    _judge(monkeypatch, {"verdict": "revise", "reasons": ["off-limits topic"]})
    assert sss.save("my-niche", _payload(idea_id=None)) == 1
    assert not list(tmp_path.rglob("*.json"))


# ---- an opinion of its own, and nobody else's words -----------------------------------------

def _refused(monkeypatch, capsys, reason, **over):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload(**over)) == 1
    assert reason in capsys.readouterr().out and not _Scripts.rows


def test_a_script_with_no_opinion_is_refused(monkeypatch, capsys):
    _refused(monkeypatch, capsys, "thinking.opinion is missing", thinking={**THINKING, "opinion": ""})
    _refused(monkeypatch, capsys, "not a line of the script", thinking={**THINKING, "said_in": "this line is nowhere in it"})


def test_a_news_reel_can_waive_the_opinion(monkeypatch):
    _stub(monkeypatch)
    assert sss.save("my-niche", _payload(thinking=None, thinking_waived="the creator wants news only")) == 0


def test_other_creators_must_be_looked_at_first(monkeypatch, capsys):
    _refused(monkeypatch, capsys, "topic_voices is missing", topic_voices=None)
    _refused(monkeypatch, capsys, "could not be read", topic_voices="/nope.json")


def test_words_copied_from_another_reel_are_refused(monkeypatch, capsys):
    _refused(monkeypatch, capsys, "is also in @c1",
             beats=["I ran it on my receipts.", "It talks about invoices and scanning paper at the office."])


def test_the_voices_file_fills_similar_reels_and_transcripts():
    filled = sss.originality.fill_from_voices({}, VOICES)
    assert [r["plays"] for r in filled["similar_reels"]] == [1000, 2000, 3000] and len(filled["source_transcripts"]) == 3


def test_reworded_lines_are_listed_but_still_saved(monkeypatch, capsys):
    _stub(monkeypatch)
    monkeypatch.setattr(sss.originality, "borrowed_ideas", lambda *a, **k: ("revise", ["ours repeats theirs"]))
    assert sss.save("my-niche", _payload()) == 0
    assert "ours repeats theirs" in capsys.readouterr().out
    assert _Scripts.rows[0]["quality_checklist"]["closenessWarnings"] == ["ours repeats theirs"]
    monkeypatch.setattr(sss.originality, "borrowed_ideas", lambda *a, **k: ("unreadable", []))
    assert sss.save("my-niche", _payload()) == 0
    assert _Scripts.rows[0]["quality_checklist"]["closenessSkipped"] is True
