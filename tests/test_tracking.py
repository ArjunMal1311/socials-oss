from datetime import datetime, timedelta, timezone

from socials.pipeline.ideas.idea_generator import extract_sub_scores, map_ranked_ideas
from socials.reels.tracking import reel_log
from socials.reels.tracking.idea_metrics import draft_snapshot, edit_pct
from socials.reels.tracking.idea_metrics import compute_metrics, outcome_of
from socials.reels.tracking.summary import build_summary, render_markdown, spearman, verdict
from socials.reels.tracking.tracking import resolve_idea

GOOD_SHARE = {"driver": "Social Currency", "recipient": "a teammate still writing regex by hand",
              "sendLine": "you didn't know this parses receipts?", "portableFact": "it reads 2,000 rows in 3.5s"}
NOW = datetime(2026, 10, 10, 12, tzinfo=timezone.utc)
IDEA_A = "11111111-1111-1111-1111-111111111111"
IDEA_B = "22222222-2222-2222-2222-222222222222"


def test_sub_scores_are_kept_on_the_idea():
    ideas = map_ranked_ideas(
        [{"learning_id": "a", "coreTopic": "t", "share": GOOD_SHARE, "totalScore": 41,
          "hookPotentialScore": 8, "shareabilityScore": 7, "audiencePainScore": "9"}],
        "p", {"a"},
    )
    assert ideas[0]["scores"] == {"hookPotential": 8, "shareability": 7}
    assert ideas[0]["total_score"] == 41


def test_sub_scores_ignore_booleans():
    assert extract_sub_scores({"hookPotentialScore": True}) == {}


ROW = {"verbal_hook": "Your CI is lying to you", "written_hook": "CI lies", "visual_hook": "red X",
       "swap_hook": "Green checks mean nothing", "script_beats": {"hook": "a b c", "reveal": "d e f"},
       "caption": "Here's why #ci", "hashtags": ["#ci"], "manychat_trigger": "CI"}


def test_untouched_script_is_zero_percent_edited():
    assert edit_pct(draft_snapshot(ROW), ROW) == 0


def test_rewritten_hook_counts_and_dm_or_hashtag_edits_do_not():
    snap = draft_snapshot(ROW)
    assert edit_pct(snap, {**ROW, "hashtags": ["#x"], "manychat_trigger": "NEW"}) == 0
    edited = edit_pct(snap, {**ROW, "verbal_hook": "Stop trusting green CI checks today"})
    assert 0 < edited < 100


def test_beats_compare_regardless_of_jsonb_key_order_and_json_strings():
    snap = draft_snapshot(ROW)
    reordered = {**ROW, "script_beats": '{"reveal": "d e f", "hook": "a b c"}'}
    assert edit_pct(snap, reordered) == 0


def test_no_snapshot_means_unknown_not_zero():
    assert edit_pct(None, ROW) is None


def test_script_generator_saves_the_draft_snapshot(monkeypatch):
    from tests.test_share_reason import _Scripts, _script, _stub
    from socials.pipeline.script import script_generator as sg
    good = _script(GOOD_SHARE)
    good["scriptBeats"] = {"hook": "It reads 2,000 rows in 3.5s"}
    _stub(monkeypatch, [good])
    sg.run_script_generator("i1")
    snap = _Scripts.saved[0]["quality_checklist"]["draftSnapshot"]
    assert snap["verbalHook"] == "It reads 2,000 rows in 3.5s"
    assert snap["scriptBeats"] == {"hook": "It reads 2,000 rows in 3.5s"}


def test_upsert_adds_then_merges_and_keeps_unknown_keys(tmp_path):
    path = str(tmp_path / "my-niche" / "reels.jsonl")
    assert reel_log.upsert(path, {"post_url": "https://instagram.com/reel/X/", "idea_id": IDEA_A, "views": None}) == "added"
    assert reel_log.upsert(path, {"post_url": "https://www.instagram.com/reel/X?igsh=1", "saves": 12}) == "updated"
    rows = reel_log.read_rows(path)
    assert len(rows) == 1 and rows[0]["idea_id"] == IDEA_A and rows[0]["saves"] == 12 and rows[0]["views"] == ""
    assert rows[0]["post_url"] == "https://instagram.com/reel/X/"


def test_hand_written_lines_with_other_key_names_are_read_and_left_intact(tmp_path):
    import json
    path = tmp_path / "reels.jsonl"
    path.write_text(json.dumps({"slug": "tool-demo", "url": "https://instagram.com/reel/L/", "date": "2026-10-03T09:00:00Z",
                                "metrics": {"plays": "2.1k", "sends": 9}, "skip_rate": "48%",
                                "retention_curve": [100, 52, 31]}) + "\n")
    row = reel_log.read_rows(str(path))[0]
    assert row["label"] == "tool-demo" and row["posted_on"] == "2026-10-03"
    assert reel_log.parse_number(row["views"]) == 2100 and row["shares"] == 9 and row["three_sec_hold_pct"] == 52.0
    reel_log.upsert(str(path), {"post_url": "https://instagram.com/reel/L", "shares": 11, "follows": 3})
    raw = json.loads(path.read_text().splitlines()[0])
    assert raw["metrics"]["sends"] == 11 and "shares" not in raw
    assert raw["retention_curve"] == [100, 52, 31] and raw["follows"] == 3


def test_malformed_line_raises_and_nothing_is_rewritten(tmp_path):
    path = tmp_path / "reels.jsonl"
    path.write_text('{"url": "a"}\nnot json\n')
    for call in (lambda: reel_log.read_rows(str(path)), lambda: reel_log.upsert(str(path), {"post_url": "b"})):
        try:
            call()
            assert False, "must raise"
        except ValueError as e:
            assert "line 2" in str(e)
    assert path.read_text() == '{"url": "a"}\nnot json\n'


def test_cli_add_and_summary_write_next_to_the_log(monkeypatch, tmp_path):
    from socials.reels.tracking import tracking
    monkeypatch.setattr(tracking, "fetch_ideas", lambda *a, **k: [_joined()])
    log_path = str(tmp_path / "reels.jsonl")
    assert tracking.main(["my-niche", "add", "https://instagram.com/reel/A/", "--idea", "111111", "--file", log_path,
                          "--views", "1200", "--skip-rate", "40"]) == 0
    assert tracking.main(["my-niche", "add", "https://instagram.com/reel/A", "--saves", "8", "--shares", "4",
                          "--file", log_path]) == 0
    row = reel_log.read_rows(log_path)[0]
    assert row["views"] == 1200 and row["three_sec_hold_pct"] == 60.0 and row["saves"] == 8 and row["hook_score"] == 8
    assert tracking.main(["my-niche", "summary", "--file", log_path]) == 0
    latest = (tmp_path / "tracking-latest.md").read_text()
    assert "Is the hook score predictive?" in latest and (tmp_path / "ideas.csv").exists()


def test_parse_number_is_lenient():
    assert reel_log.parse_number("12,345") == 12345
    assert reel_log.parse_number("12.3k") == 12300
    assert reel_log.parse_number("1.2M") == 1_200_000
    assert reel_log.parse_number("65%") == 65
    assert reel_log.parse_number("7.2s") == 7.2
    assert reel_log.parse_number("") is None and reel_log.parse_number("n/a") is None


def test_post_url_normalization_catches_share_params():
    a = reel_log.normalize_post_url("https://www.instagram.com/reel/ABC/?igsh=xyz")
    assert a == reel_log.normalize_post_url("instagram.com/reel/ABC") == "instagram.com/reel/abc"


def test_idea_resolves_from_workspace_url_or_prefix():
    metrics = [{"idea_id": IDEA_A}, {"idea_id": IDEA_B}]
    assert resolve_idea(f"https://example.com/ideas/{IDEA_A}", metrics) == IDEA_A
    assert resolve_idea("222222", metrics) == IDEA_B
    try:
        resolve_idea("2222", metrics)
        assert False, "short prefix must be rejected"
    except ValueError:
        pass


def _joined(**over):
    row = {"id": IDEA_A, "core_topic": "CI lies", "total_score": 44, "scores": {"hookPotential": 8},
           "status": "scripted", "generated_at": NOW - timedelta(hours=30), "deleted_at": None,
           "script_id": "s1", "script_generated_at": NOW - timedelta(hours=6),
           "quality_checklist": {"draftSnapshot": draft_snapshot(ROW)}, "research_at": NOW - timedelta(hours=8),
           "edit_turns": 3, "last_edit_at": NOW - timedelta(hours=5), **ROW}
    row.update(over)
    return row


def test_compute_metrics_timing_and_edit():
    m = compute_metrics(_joined(verbal_hook="Stop trusting green CI checks today"))
    assert m["hook_score"] == 8 and m["outcome"] == "scripted" and m["scripted"]
    assert m["hours_idea_to_script"] == 24.0 and m["hours_research_to_script"] == 2.0
    assert m["hours_idea_to_final"] == 25.0 and m["edit_turns"] == 3
    assert m["edit_pct"] > 0


def test_naive_timestamps_are_treated_as_utc():
    m = compute_metrics(_joined(generated_at=(NOW - timedelta(hours=30)).replace(tzinfo=None)))
    assert m["hours_idea_to_script"] == 24.0


def test_outcomes():
    assert outcome_of({"status": "deleted"}) == "deleted"
    assert outcome_of({"status": "new", "deleted_at": NOW}) == "deleted"
    assert outcome_of({"status": "new", "script_id": "s"}) == "scripted"
    assert outcome_of({"status": "new"}) == "undecided"


def test_old_idea_without_scores_or_snapshot():
    m = compute_metrics(_joined(scores=None, quality_checklist={"share": {}}))
    assert m["hook_score"] is None and m["edit_pct"] is None


def test_spearman():
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40]) == 1.0
    assert spearman([1, 2, 3, 4], [40, 30, 20, 10]) == -1.0
    assert spearman([1, 1, 1], [1, 2, 3]) is None
    assert spearman([1, 2], [1, 2]) is None


def test_verdict_refuses_to_judge_too_few_reels():
    assert "not enough" in verdict(0.9, 3)
    assert "early" in verdict(0.9, 6)
    assert verdict(0.9, 12).startswith("strong")
    assert verdict(0.0, 12).startswith("no relationship")


def _reel(idea, views, saves, shares, day):
    return {"post_url": f"https://instagram.com/reel/{day}", "idea_id": idea, "posted_on": f"2026-10-0{day}",
            "hook_score": "", "total_score": "", "views": views, "saves": saves, "shares": shares,
            "comments": "", "follows": "2", "three_sec_hold_pct": "60%", "avg_watch_sec": "", "notes": ""}


def test_summary_joins_reels_to_ideas_and_computes_lift():
    metrics = [compute_metrics(_joined()),
               compute_metrics(_joined(id=IDEA_B, scores={"hookPotential": 4}, total_score=30))]
    rows = [_reel(IDEA_A, "4,000", "40", "20", 3), _reel(IDEA_B, "1k", "5", "", 4),
            _reel(IDEA_A, "3000", "1", "1", 5),
            _reel("", "500", "1", "0", 1), _reel("", "800", "", "", 2), _reel("", "1000", "2", "2", 6)]
    s = build_summary(metrics, rows, NOW - timedelta(days=7))
    first = next(r for r in s["reels"] if r["views"] == 4000)
    assert first["hook_score"] == 8 and first["saves_shares"] == 60 and first["saves_shares_per_1k"] == 15.0
    assert s["scripted_vs_unscripted"]["scripted"]["n"] == 3
    assert s["scripted_vs_unscripted"]["views_lift"] == round(3000 / 800, 2)
    assert s["funnel"] == {"generated": 2, "deleted": 0, "scripted": 2, "undecided": 0, "posted": 2}
    md = render_markdown("p", s, "2026-10-10")
    assert "Is the hook score predictive?" in md and "saves, shares" in md


def test_summary_with_nothing_logged_still_renders():
    s = build_summary([], [], NOW - timedelta(days=7))
    md = render_markdown("p", s, "2026-10-10")
    assert "no reels logged yet" in md and "not enough reels yet (0/5" in md


def test_compare_ranks_one_reel_against_the_others():
    from socials.reels.tracking.summary import compare_reel, reel_records, render_compare
    rows = [_reel("", "1000", "5", "5", 1), _reel("", "3000", "10", "20", 2), _reel(IDEA_A, "2000", "30", "30", 3)]
    reels = reel_records(rows, {IDEA_A: compute_metrics(_joined())})
    target = next(r for r in reels if r["idea_id"] == IDEA_A)
    c = compare_reel(reels, target)
    views = next(m for m in c["metrics"] if m["key"] == "views")
    assert views["value"] == 2000 and views["others_median"] == 2000 and views["rank"] == 2 and views["of"] == 3
    per_1k = next(m for m in c["metrics"] if m["key"] == "saves_shares_per_1k")
    assert per_1k["rank"] == 1
    md = render_compare(c)
    assert "idea 11111111" in md and "other 2 logged reels" in md


def test_cli_compare_by_label(monkeypatch, tmp_path, capsys):
    from socials.reels.tracking import tracking
    monkeypatch.setattr(tracking, "fetch_ideas", lambda *a, **k: [])
    log_path = str(tmp_path / "reels.jsonl")
    tracking.main(["my-niche", "add", "https://instagram.com/reel/A", "--label", "reel-a", "--views", "900", "--file", log_path])
    tracking.main(["my-niche", "add", "https://instagram.com/reel/B", "--label", "reel-b", "--views", "2100", "--file", log_path])
    capsys.readouterr()
    assert tracking.main(["my-niche", "compare", "reel-b", "--file", log_path]) == 0
    assert "| views | 2100 | 900 (n=1) | 1 of 2 |" in capsys.readouterr().out
    assert tracking.main(["my-niche", "compare", "nope", "--file", log_path]) == 1


def test_style_helpers():
    from socials.reels.tracking.reel_styles import shortcode, slug, style_of
    assert slug("Screen recording") == slug("screen-recording") == "screen_recording"
    assert slug("unclear") == "" and slug(None) == ""
    assert shortcode("https://www.instagram.com/reel/DXy_z-1/?igsh=a") == "DXy_z-1"
    assert shortcode("https://instagram.com/p/ABC/") == "ABC"
    assert style_of({"hook_type": "pain_first", "script_structure": "problem_solution",
                     "content_category": "myth_bust", "has_spoken_dialogue": False}) == \
        {"hook_type": "pain_first", "structure": "problem_solution", "shape": "myth_bust", "voice": "silent"}


def test_typed_style_wins_and_overnight_analysis_fills_the_rest():
    from socials.reels.tracking.reel_styles import apply_styles
    rows = [{"post_url": "https://instagram.com/reel/AAA/", "style": "Screen Recording", "hook_type": "contrarian"},
            {"post_url": "https://instagram.com/reel/BBB/"}]
    posts = {"AAA": {"hook_type": "pain_first", "structure": "story", "shape": "", "voice": "spoken"},
             "BBB": {"hook_type": "question", "structure": "", "shape": "tutorial_howto", "voice": "silent"}}
    assert apply_styles(rows, posts) == 2
    assert rows[0]["style"] == "screen_recording" and rows[0]["hook_type"] == "contrarian"
    assert rows[0]["structure"] == "story" and rows[0]["voice"] == "spoken"
    assert rows[1]["style"] == "" and rows[1]["shape"] == "tutorial_howto"


def test_summary_breaks_reels_down_by_style():
    rows = []
    for day, (views, style, hook) in enumerate([("3000", "screen_recording", "pain_first"),
                                                ("2600", "screen_recording", "question"),
                                                ("900", "talking_head", "pain_first")], 1):
        r = _reel("", views, "5", "5", day)
        r.update(style=style, hook_type=hook)
        rows.append(r)
    s = build_summary([], rows, NOW - timedelta(days=7))
    styles = s["by_style"]["style"]
    assert [g["value"] for g in styles] == ["screen_recording", "talking_head"]
    assert styles[0]["n"] == 2 and styles[0]["median_views"] == 2800
    assert "hook_type" in s["by_style"] and "structure" not in s["by_style"]
    md = render_markdown("p", s, "2026-10-11")
    assert "## By style" in md and "| screen_recording | 2 | 2800 |" in md


def test_summary_says_when_there_is_no_style_variety():
    s = build_summary([], [_reel("", "100", "1", "1", 1)], NOW - timedelta(days=7))
    assert s["by_style"] == {} and "Not enough variety yet: 0 of 1 reels" in render_markdown("p", s, "x")


def test_add_logs_style_flags_and_defaults_to_the_scripts_planned_style(monkeypatch, tmp_path):
    from socials.reels.tracking import tracking
    planned = _joined(quality_checklist={"draftSnapshot": draft_snapshot(ROW), "style": "screen_recording"})
    monkeypatch.setattr(tracking, "fetch_ideas", lambda *a, **k: [planned])
    monkeypatch.setattr(tracking, "fetch_post_styles", lambda *a, **k: {})
    log_path = str(tmp_path / "reels.jsonl")
    tracking.main(["my-niche", "add", "https://instagram.com/reel/A", "--idea", IDEA_A, "--hook-type", "Pain First",
                   "--file", log_path])
    tracking.main(["my-niche", "add", "https://instagram.com/reel/B", "--style", "talking head", "--file", log_path])
    a, b = reel_log.read_rows(log_path)
    assert a["style"] == "screen_recording" and a["hook_type"] == "pain_first"
    assert b["style"] == "talking_head" and b["idea_id"] == ""

