"""Talks to the Apify REST API with one key (APIFY_TOKEN): start an actor run, wait for it, download its
dataset. `python -m socials.apify.apify_runs credits` shows the account's use this billing cycle.
"""
import argparse
import json
import os
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_BASE = "https://api.apify.com"


def api_base() -> str:
    """APIFY_BASE_URL (e.g. a key gateway that pools several Apify accounts), else Apify itself; always ends in /v2."""
    return (os.environ.get("APIFY_BASE_URL") or DEFAULT_BASE).rstrip("/").removesuffix("/v2") + "/v2"


def behind_gateway() -> bool:
    return bool((os.environ.get("APIFY_BASE_URL") or "").strip())
PROFILE_SCRAPER = "apify/instagram-profile-scraper"
TERMINAL = ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT")
# A run is only started while the account has at least this much credit left this cycle.
MIN_CREDIT_USD = float(os.environ.get("APIFY_MIN_CREDIT_USD", "0.3"))
CREDIT_CACHE_S = 600

_checked: Dict[str, Any] = {}
# Behind a key gateway (APIFY_BASE_URL): the key that started a run, by run, dataset and store id, so polling and
# downloading go out on the same account. The gateway names its key in the x-gw-key-id header; without one this stays empty.
PIN_HEADER = "x-gw-key-id"
_pins: Dict[str, str] = {}


def token_from_env() -> Optional[str]:
    """APIFY_TOKEN from the environment or .env, or None."""
    if not os.environ.get("APIFY_TOKEN"):
        from dotenv import load_dotenv
        load_dotenv()
    t = (os.environ.get("APIFY_TOKEN") or "").strip().strip("\"'")
    return t or None


def _call(token: str, method: str, path: str, body: Any = None, params: Optional[Dict[str, Any]] = None,
          timeout: int = 60, pin: Optional[str] = None, response_headers: Optional[dict] = None) -> Any:
    """One authenticated HTTP call to the Apify API with a given key; returns the parsed JSON. `pin` asks a key
    gateway for the key that started the run; `response_headers`, when given, is filled with the answer's headers."""
    url = f"{api_base()}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    if pin:
        headers[PIN_HEADER] = pin
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if response_headers is not None:
            response_headers.update({k.lower(): v for k, v in r.headers.items()})
        raw = r.read()
    return json.loads(raw) if raw else None


def credit(token: str) -> Optional[Tuple[float, float, str]]:
    try:
        d = _call(token, "GET", "/users/me/limits", timeout=20)["data"]
        return (float(d["current"].get("monthlyUsageUsd") or 0), float(d["limits"].get("maxMonthlyUsageUsd") or 0),
                (d.get("monthlyUsageCycle") or {}).get("endAt", ""))
    except Exception:
        return None


def get_token() -> Optional[str]:
    """APIFY_TOKEN when the account has at least MIN_CREDIT_USD left (or its credit cannot be read), else
    None. The credit check is cached for a few minutes."""
    token = token_from_env()
    if not token:
        return None
    if behind_gateway():   # one account's credit says nothing about a pool; the gateway rests keys that run out
        return token
    if _checked.get("token") == token and time.time() - _checked["at"] < CREDIT_CACHE_S:
        return token if _checked["ok"] else None
    c = credit(token)
    ok = c is None or c[1] <= 0 or c[1] - c[0] >= MIN_CREDIT_USD
    _checked.update(token=token, at=time.time(), ok=ok)
    return token if ok else None


def _request(method: str, path: str, body: Any = None, params: Optional[Dict[str, Any]] = None, timeout: int = 60,
             pin_for: Optional[str] = None, response_headers: Optional[dict] = None) -> Any:
    token = token_from_env()
    if not token:
        raise RuntimeError("APIFY_TOKEN is not set in .env")
    return _call(token, method, path, body, params, timeout, pin=_pins.get(pin_for or ""),
                 response_headers=response_headers)


def remember_pin(run: Dict[str, Any], key_id: Optional[str]) -> None:
    """Tie a run and its storages to the gateway key that started it."""
    if not key_id:
        return
    for field in ("id", "defaultDatasetId", "defaultKeyValueStoreId"):
        if run.get(field):
            _pins[run[field]] = key_id


def get_run(run_id: str) -> Dict[str, Any]:
    return _request("GET", f"/actor-runs/{run_id}", pin_for=run_id)["data"]


def list_runs(limit: int = 100) -> List[Dict[str, Any]]:
    return _request("GET", "/actor-runs", params={"desc": 1, "limit": limit})["data"]["items"]


def run_input(run: Dict[str, Any]) -> Dict[str, Any]:
    store = run["defaultKeyValueStoreId"]
    return _request("GET", f"/key-value-stores/{store}/records/INPUT", pin_for=store) or {}


def usernames_of(actor_input: Dict[str, Any]) -> List[str]:
    out = []
    for u in actor_input.get("usernames") or []:
        h = str(u).strip().rstrip("/").split("/")[-1].lstrip("@").lower()
        if h:
            out.append(h)
    return sorted(set(out))


def start_run(actor: str, actor_input: Dict[str, Any], max_items: Optional[int] = None) -> Dict[str, Any]:
    params = {"maxItems": max_items} if max_items else None
    headers: dict = {}
    run = _request("POST", f"/acts/{actor.replace('/', '~')}/runs", body=actor_input, params=params,
                   response_headers=headers)["data"]
    remember_pin(run, headers.get(PIN_HEADER))
    return run


def abort_run(run_id: str) -> None:
    _request("POST", f"/actor-runs/{run_id}/abort", pin_for=run_id)


def wait_for_run(run_id: str, wait_s: int, poll_s: int = 30) -> Dict[str, Any]:
    deadline = time.time() + wait_s
    while True:
        run = get_run(run_id)
        if run.get("status") in TERMINAL:
            from socials.utils import costs
            costs.record_apify(run.get("actId") or "", run_id, run.get("usageTotalUsd"))
            return run
        if time.time() >= deadline:
            return run
        time.sleep(poll_s)


def download_dataset(dataset_id: str, out_path: str) -> int:
    items = _request("GET", f"/datasets/{dataset_id}/items", params={"format": "json", "clean": "true"}, timeout=300,
                     pin_for=dataset_id)
    tmp = out_path + ".part"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f)
    os.replace(tmp, out_path)
    return len(items)


def credits_report() -> List[str]:
    token = token_from_env()
    if not token:
        return ["APIFY_TOKEN is not set in .env"]
    c = credit(token)
    if c is None:
        return [f"…{token[-6:]}  credit unreadable"]
    return [f"…{token[-6:]}  ${c[0]:.2f} / ${c[1]:.2f} used, cycle ends {c[2][:10]}"]


def main() -> None:
    """Command line; `credits` prints the account's usage and what is left."""
    ap = argparse.ArgumentParser(description="Poll an Apify run and download its dataset; show credit")
    ap.add_argument("command", choices=["fetch", "credits", "active-token"])
    ap.add_argument("--run-id")
    ap.add_argument("--out")
    ap.add_argument("--wait-min", type=int, default=60)
    a = ap.parse_args()
    if a.command == "credits":
        print("\n".join(credits_report()))
        return
    if a.command == "active-token":
        token = get_token()
        if not token:
            raise SystemExit(1)
        print(token)
        return
    if not (a.run_id and a.out):
        ap.error("fetch needs --run-id and --out")
    run = wait_for_run(a.run_id, a.wait_min * 60)
    if run["status"] != "SUCCEEDED":
        raise SystemExit(f"run {a.run_id} is {run['status']} — nothing downloaded")
    n = download_dataset(run["defaultDatasetId"], a.out)
    print(f"{n} items → {a.out}")


if __name__ == "__main__":
    main()
