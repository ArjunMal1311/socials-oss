"""Every run says what it spent: Apify $, model tokens in/out, and $ (or that it is on the user's plan)."""
from socials.utils import costs


def test_api_model_cost_comes_from_the_price_table(monkeypatch):
    monkeypatch.delenv("LLM_PRICE_IN_PER_M", raising=False)
    monkeypatch.setattr(costs, "_session", [])
    costs.record_ai("anthropic", "claude-sonnet-5-5", "learn", 1_000_000, 100_000)
    [line] = costs.summarize(costs._session)
    assert "1 call(s)" in line and "1.00M tokens in" in line and "100.0k out" in line and "$3.000" in line


def test_plan_providers_show_tokens_but_no_charge(monkeypatch):
    monkeypatch.setattr(costs, "_session", [])
    costs.record_ai("claude-code", "sonnet", "ideas", 20_000, 2_000, cost_usd=0.08)
    costs.record_ai("agent", "agent", "learn", 15_000, 500, estimated=True)
    text = "\n".join(costs.summarize(costs._session))
    assert "on your Claude plan (the API would charge $0.080)" in text
    assert "~15.0k tokens in" in text and "on your agent's plan" in text


def test_unknown_model_price_says_how_to_set_it(monkeypatch):
    monkeypatch.delenv("LLM_PRICE_IN_PER_M", raising=False)
    monkeypatch.setattr(costs, "_session", [])
    costs.record_ai("openai", "some-local-model", "learn", 1000, 10)
    assert "LLM_PRICE_IN_PER_M" in costs.summarize(costs._session)[0]
    monkeypatch.setenv("LLM_PRICE_IN_PER_M", "1")
    monkeypatch.setenv("LLM_PRICE_OUT_PER_M", "2")
    assert costs.price_for("some-local-model") == (1.0, 2.0)


def test_apify_runs_are_counted_once_and_the_ledger_totals_by_day(monkeypatch, capsys):
    monkeypatch.setattr(costs, "_session", [])
    costs.record_apify("actor", "run1", 0.113)
    costs.record_apify("actor", "run1", 0.113)
    costs.record_apify("search", "run2", 0.02)
    assert costs.summarize(costs._session)[0] == "Apify: $0.133 over 2 run(s)"
    assert costs.main(["--days", "1"]) == 0
    assert "Apify: $0.133 over 2 run(s)" in capsys.readouterr().out


def test_demo_calls_are_not_counted(monkeypatch):
    monkeypatch.setattr(costs, "_session", [])
    costs.record_ai("demo", "demo", "learn", 10, 10)
    assert costs._session == []
