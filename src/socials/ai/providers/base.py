"""What every provider adapter implements, and the shared HTTP retry loop."""
import time
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

import requests

from socials.ai.config import ModelConfig
from socials.ai.media import Part

RETRY_STATUSES = {408, 409, 429, 500, 502, 503, 504, 529}
MAX_WAIT_SECONDS = 30.0


class ProviderError(Exception):
    """A call failed in a way a retry will not fix (bad key, bad request, model not found)."""


@dataclass(frozen=True)
class Capabilities:
    images: bool
    video: bool
    json_mode: bool


class Provider:
    capabilities = Capabilities(images=True, video=False, json_mode=False)

    def __init__(self, cfg: ModelConfig):
        self.cfg = cfg
        # (tokens_in, tokens_out, cost_usd or None, estimated) of the last successful complete(); read by the client
        self.last_usage: Optional[tuple] = None

    def complete(self, parts: List[Part], expect_json: bool = False, timeout: float = 180,
                 max_retries: int = 3, log: Callable[[str], None] = lambda m: None) -> Tuple[str, Optional[int]]:
        """Send the parts, return (text, total_tokens). Raises ProviderError."""
        raise NotImplementedError


def _wait_seconds(resp: requests.Response, attempt: int) -> float:
    raw = resp.headers.get("Retry-After")
    try:
        if raw is not None:
            return min(float(raw), MAX_WAIT_SECONDS)
    except ValueError:
        pass
    return min(2.0 * (2 ** attempt), MAX_WAIT_SECONDS)


def _error_text(resp: requests.Response) -> str:
    try:
        body = resp.json()
    except ValueError:
        return resp.text[:300]
    err = body.get("error", body) if isinstance(body, dict) else body
    if isinstance(err, dict):
        return str(err.get("message") or err)[:300]
    return str(err)[:300]


def post_json(url: str, headers: dict, body: dict, timeout: float, max_retries: int, name: str,
              log: Callable[[str], None]) -> dict:
    """POST with retries on rate limits, overload and network errors. Returns the JSON body."""
    last = ""
    for attempt in range(max_retries + 1):
        try:
            resp = requests.post(url, headers=headers, json=body, timeout=timeout)
        except requests.RequestException as e:
            last = f"{name}: network error: {e}"
            if attempt < max_retries:
                log(f"{last}; retrying")
                time.sleep(min(2.0 * (2 ** attempt), MAX_WAIT_SECONDS))
                continue
            raise ProviderError(last)
        if resp.status_code == 200:
            return resp.json()
        last = f"{name} returned {resp.status_code}: {_error_text(resp)}"
        if resp.status_code in (401, 403):
            raise ProviderError(f"{last} (check the API key for this provider)")
        if resp.status_code in RETRY_STATUSES and attempt < max_retries:
            wait = _wait_seconds(resp, attempt)
            log(f"{last}; retrying in {wait:.0f}s ({attempt + 1}/{max_retries})")
            time.sleep(wait)
            continue
        raise ProviderError(last)
    raise ProviderError(last)
