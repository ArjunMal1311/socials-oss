import pytest

from socials.nightly import runner
from socials.pipeline.ideas import stock


@pytest.fixture
def night(monkeypatch, tmp_path):
    calls = []
    state = {"need": {"a": 5, "b": 0}, "fail": set(), "ai": True}
    monkeypatch.setattr(runner, "get_base_dir", lambda: str(tmp_path))
    monkeypatch.setattr(runner, "PROJECT_ROOT", str(tmp_path))
    monkeypatch.setattr(runner, "ai_ready", lambda: (state["ai"], "" if state["ai"] else "Set LLM_API_KEY"))
    monkeypatch.setattr(stock, "check", lambda p, verbose=False: {"open": 9, "target": 14, "need": state["need"][p],
                                                                   "waiting_for_review": 4})

    def step(date, profile, name, args, dry_run):
        calls.append((profile, name))
        return {"status": "failed (exit 1)" if name in state["fail"] else "ok", "note": ""}
    monkeypatch.setattr(runner, "run_step", step)
    state["calls"], state["dir"] = calls, tmp_path
    return state


def test_only_accounts_short_of_ideas_run_and_steps_go_in_order(night):
    results = runner.run("2026-11-26", profiles=("a", "b"))
    assert night["calls"] == [("a", "refresh"), ("a", "learn"), ("a", "ideas")]
    assert results["accounts"]["b"]["skipped"] == "idea stock is full"


def test_a_failed_step_does_not_stop_the_next(night):
    night["fail"] = {"refresh"}
    runner.run("2026-11-26", profiles=("a",))
    assert [n for _, n in night["calls"]] == ["refresh", "learn", "ideas"]


def test_missing_ai_config_skips_the_ai_steps_and_says_so(night):
    night["ai"] = False
    results = runner.run("2026-11-26", profiles=("a",))
    assert [n for _, n in night["calls"]] == ["refresh"]
    assert "AI model not configured" in results["problem"]


def test_report_lists_each_account_and_how_to_review(night):
    runner.run("2026-11-26", profiles=("a", "b"))
    text = (night["dir"] / "reports" / "overnight-2026-11-26.md").read_text()
    assert "| a | ok | ok | ok | 4 |" in text and "| b |" in text and "review useful" in text
