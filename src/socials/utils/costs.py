"""What a run spent: every model call (tokens in/out, $ where known) and every Apify run ($ from Apify).

Each record goes to data/costs/<date>.jsonl, and every `socials` command prints a summary of its own spending when
it exits. `socials costs [--days N]` totals the ledger.

Model $: Apify reports its own cost; claude-code reports an API-equivalent cost (billed to your Claude plan, not to
you per token); agent mode has no token count, so its tokens are estimated from the prompt and answer size. For API
models the price table below is used; set LLM_PRICE_IN_PER_M and LLM_PRICE_OUT_PER_M ($ per million tokens) for a
model not in it.
"""
import argparse
import json
import os
import sys
import threading
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

# $ per million tokens (input, output), standard API prices, short prompts.
PRICES: Dict[str, Tuple[float, float]] = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "gemini-2.5-flash": (0.30, 2.50),
}
PLAN_PROVIDERS = ("claude-code", "agent")   # paid by the user's subscription, not per token

_lock = threading.Lock()
_session: List[Dict[str, Any]] = []


def ledger_dir() -> str:
    from socials.utils.paths import get_project_root
    return os.getenv("SOCIALS_COSTS_DIR") or os.path.join(get_project_root(), "data", "costs")


def price_for(model: str) -> Optional[Tuple[float, float]]:
    pin, pout = os.getenv("LLM_PRICE_IN_PER_M"), os.getenv("LLM_PRICE_OUT_PER_M")
    if pin and pout:
        try:
            return float(pin), float(pout)
        except ValueError:
            pass
    return PRICES.get(model)


def _write(row: Dict[str, Any]) -> None:
    row = {"at": datetime.now().isoformat(timespec="seconds"), "cmd": " ".join(sys.argv[:4]), **row}
    with _lock:
        _session.append(row)
        try:
            os.makedirs(ledger_dir(), exist_ok=True)
            with open(os.path.join(ledger_dir(), f"{datetime.now():%Y-%m-%d}.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
        except OSError:
            pass   # the summary still has it


def record_ai(provider: str, model: str, stage: str, tokens_in: Optional[int], tokens_out: Optional[int],
              cost_usd: Optional[float] = None, estimated: bool = False) -> None:
    if provider == "demo":
        return
    if cost_usd is None and provider not in PLAN_PROVIDERS and tokens_in is not None:
        price = price_for(model)
        if price:
            cost_usd = (tokens_in * price[0] + (tokens_out or 0) * price[1]) / 1_000_000
    _write({"kind": "ai", "provider": provider, "model": model, "stage": stage, "in": tokens_in or 0,
            "out": tokens_out or 0, "usd": round(cost_usd, 6) if cost_usd is not None else None,
            "estimated": estimated, "plan": provider in PLAN_PROVIDERS})


def record_apify(actor: str, run_id: str, usd: Optional[float], estimated: bool = False) -> None:
    with _lock:
        if run_id and any(r.get("run_id") == run_id for r in _session):
            return
    _write({"kind": "apify", "actor": actor, "run_id": run_id,
            "usd": round(float(usd), 4) if usd is not None else None, "estimated": estimated})


def _tokens(n: float) -> str:
    return f"{n / 1_000_000:.2f}M" if n >= 1_000_000 else f"{n / 1000:.1f}k" if n >= 1000 else str(int(n))


def summarize(rows: List[Dict[str, Any]]) -> List[str]:
    """Readable lines: Apify $, then one line per provider/model with calls, tokens and $."""
    lines: List[str] = []
    apify = [r for r in rows if r.get("kind") == "apify"]
    if apify:
        usd = sum(r["usd"] or 0 for r in apify)
        unknown = sum(1 for r in apify if r["usd"] is None)
        est = any(r.get("estimated") for r in apify)
        lines.append(f"Apify: ${usd:.3f}{' (estimated)' if est else ''} over {len(apify)} run(s)"
                     + (f", {unknown} with no cost reported" if unknown else ""))
    groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        if r.get("kind") == "ai":
            groups[(r["provider"], r["model"])].append(r)
    for (provider, model), items in groups.items():
        tin, tout = sum(r["in"] for r in items), sum(r["out"] for r in items)
        approx = "~" if any(r.get("estimated") for r in items) else ""
        known = [r["usd"] for r in items if r["usd"] is not None]
        if provider == "agent":
            money = "on your agent's plan, no per-token charge"
        elif provider == "claude-code":
            money = (f"on your Claude plan (the API would charge ${sum(known):.3f})" if known
                     else "on your Claude plan")
        elif known:
            money = f"${sum(known):.3f}" + ("" if len(known) == len(items) else " for the calls with a known price")
        else:
            money = "$ unknown: set LLM_PRICE_IN_PER_M / LLM_PRICE_OUT_PER_M"
        lines.append(f"Model {provider}/{model}: {len(items)} call(s), {approx}{_tokens(tin)} tokens in, "
                     f"{approx}{_tokens(tout)} out, {money}")
    return lines


def print_session_summary() -> None:
    with _lock:
        rows = list(_session)
    if rows:
        print("\n── cost of this command ──")
        for line in summarize(rows):
            print("  " + line)


def read_ledger(days: int) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for d in range(days):
        path = os.path.join(ledger_dir(), f"{datetime.now() - timedelta(days=d):%Y-%m-%d}.jsonl")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                rows.extend(json.loads(line) for line in f if line.strip())
    return rows


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="socials costs", description="What runs spent (Apify $, model tokens and $)")
    parser.add_argument("--days", type=int, default=1, help="today and the N-1 days before (default: today)")
    args = parser.parse_args(argv)
    rows = read_ledger(args.days)
    if not rows:
        print(f"nothing recorded in the last {args.days} day(s) ({ledger_dir()})")
        return 0
    by_day: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_day[r["at"][:10]].append(r)
    for day in sorted(by_day):
        print(day)
        for line in summarize(by_day[day]):
            print("  " + line)
    if len(by_day) > 1:
        print("total")
        for line in summarize(rows):
            print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
