"""Thin client for the Instagram API with Instagram Login (Graph API): load and refresh the long-lived token,
create a reel container (as a trial reel), upload the video, poll the container and publish it. Everything
raises GraphError so a caller can stop cleanly.
"""
import argparse
import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import requests
from dotenv import dotenv_values

from socials.utils.paths import get_project_root

API = "https://graph.instagram.com"
VERSION = "v23.0"
TIMEOUT = 30
UPLOAD_TIMEOUT = 600
REFRESH_AFTER_DAYS = 7
POLL_EVERY_S = 15
POLL_FOR_S = 900
TRIAL_STRATEGIES = ("MANUAL", "SS_PERFORMANCE")


class GraphError(RuntimeError):
    """Raised for any failed Graph API call, with the method, path and the API's own message (never the
    token).
    """
    pass


def auth_dir() -> str:
    return os.environ.get("INSTAGRAM_AUTH_DIR") or os.path.expanduser("~/.config/socials/instagram")


def store_path(profile: str) -> str:
    return os.path.join(auth_dir(), f"{profile}.token.json")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()[:16]


def _write_store(profile: str, data: Dict[str, Any]) -> None:
    os.makedirs(auth_dir(), mode=0o700, exist_ok=True)
    path = store_path(profile)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def env_names(profile: str) -> Dict[str, str]:
    """Each profile has its own pair, e.g. IG_ACCESS_TOKEN_MY_NICHE and IG_USER_ID_MY_NICHE for "my-niche". There is no
    shared default, so a profile can never post to another profile's account."""
    suffix = re.sub(r"[^A-Za-z0-9]", "_", profile).upper()
    return {"token": f"IG_ACCESS_TOKEN_{suffix}", "user": f"IG_USER_ID_{suffix}"}


def _read_env(profile: str) -> Dict[str, str]:
    env = dotenv_values(os.path.join(get_project_root(), ".env"))
    names = env_names(profile)
    return {key: (env.get(names[key]) or os.environ.get(names[key]) or "").strip() for key in names}


def configured(profile: str) -> bool:
    """True when this profile has an Instagram token (in .env or already stored). Makes no network call."""
    return bool(_read_env(profile)["token"]) or os.path.exists(store_path(profile))


def _call(method: str, path: str, token: str, **kw) -> Dict[str, Any]:
    """One HTTP call to the Graph API with the bearer token. Returns the JSON body; raises GraphError on a
    network error or a non-2xx status.
    """
    url = path if path.startswith("http") else f"{API}/{VERSION}/{path}"
    try:
        r = requests.request(method, url, headers={"Authorization": f"Bearer {token}"}, timeout=kw.pop("timeout", TIMEOUT), **kw)
    except requests.RequestException as e:
        raise GraphError(f"{method} {path.split('?')[0]}: {type(e).__name__}") from None
    try:
        body = r.json()
    except ValueError:
        body = {}
    if r.status_code >= 400 or "error" in body:
        err = body.get("error") or {}
        raise GraphError(f"{method} {path.split('?')[0]}: HTTP {r.status_code} {err.get('message') or r.text[:200]}"
                         + (f" (code {err.get('code')}, subcode {err.get('error_subcode')})" if err.get("code") else ""))
    return body


def load_token(profile: str, refresh: bool = True) -> Dict[str, str]:
    """The profile's token and user id: seeded from .env into a 600-permission file under
    ~/.config/socials/instagram, refreshed when older than REFRESH_AFTER_DAYS. Raises GraphError if none is
    configured.
    """
    env = _read_env(profile)
    store = None
    if os.path.exists(store_path(profile)):
        with open(store_path(profile), encoding="utf-8") as f:
            store = json.load(f)
    if env["token"] and (not store or store.get("seed_hash") != _hash(env["token"])):
        store = {"access_token": env["token"], "user_id": env["user"],
                 "seed_hash": _hash(env["token"]), "refreshed_at": _now().isoformat()}
        _write_store(profile, store)
    if not store or not store.get("access_token"):
        names = env_names(profile)
        raise GraphError(f"no Instagram token for {profile}: put {names['token']} and {names['user']} in .env "
                         "(how to get them: docs/publishing.md)")
    if not store.get("user_id"):
        raise GraphError(f"{env_names(profile)['user']} is missing from .env (the number under the account on the Generate token row)")
    age_days = (_now() - datetime.fromisoformat(store["refreshed_at"])).total_seconds() / 86400
    if refresh and age_days >= REFRESH_AFTER_DAYS:
        body = _call("GET", f"{API}/refresh_access_token", store["access_token"],
                     params={"grant_type": "ig_refresh_token", "access_token": store["access_token"]})
        store.update(access_token=body["access_token"], refreshed_at=_now().isoformat(),
                     expires_in_s=body.get("expires_in"))
        _write_store(profile, store)
    return {"token": store["access_token"], "user_id": str(store["user_id"])}


def graph_get(auth: Dict[str, str], path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Read-only GET against the Graph API with the profile's token (path may be a full paging URL)."""
    return _call("GET", path, auth["token"], params=params or None)


def whoami(auth: Dict[str, str]) -> Dict[str, Any]:
    me = _call("GET", "me", auth["token"], params={"fields": "user_id,username,account_type"})
    if str(me.get("user_id")) != auth["user_id"]:
        raise GraphError(f"the token belongs to user {me.get('user_id')} (@{me.get('username')}), not the user id in .env, {auth['user_id']}")
    return me


def quota_left(auth: Dict[str, str]) -> int:
    body = _call("GET", f"{auth['user_id']}/content_publishing_limit", auth["token"], params={"fields": "quota_usage,config"})
    row = (body.get("data") or [{}])[0]
    return int((row.get("config") or {}).get("quota_total", 100)) - int(row.get("quota_usage") or 0)


def create_reel_container(auth: Dict[str, str], caption: str, trial: Optional[str], thumb_offset_ms: Optional[int] = None,
                          video_url: Optional[str] = None) -> Dict[str, str]:
    """Create a REELS media container (a trial reel when `trial` is set; MANUAL or SS_PERFORMANCE). With
    video_url, Instagram fetches the file itself; otherwise a resumable upload uri is returned.
    """
    body: Dict[str, Any] = {"media_type": "REELS", "caption": caption}
    body.update({"video_url": video_url} if video_url else {"upload_type": "resumable"})
    if trial:
        if trial not in TRIAL_STRATEGIES:
            raise GraphError(f"trial must be one of {TRIAL_STRATEGIES}, got {trial}")
        body["trial_params"] = {"graduation_strategy": trial}
    if thumb_offset_ms is not None:
        body["thumb_offset"] = int(thumb_offset_ms)
    out = _call("POST", f"{auth['user_id']}/media", auth["token"], json=body)
    if not out.get("id"):
        raise GraphError(f"container create returned no id: {sorted(out)}")
    return {"id": out["id"], "uri": out.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{VERSION}/{out['id']}"}


def upload_file(auth: Dict[str, str], uri: str, path: str) -> None:
    """Send the video file to a container's resumable-upload uri."""
    size = os.path.getsize(path)
    with open(path, "rb") as fh:
        try:
            r = requests.post(uri, data=fh, timeout=UPLOAD_TIMEOUT, headers={
                "Authorization": f"OAuth {auth['token']}", "offset": "0", "file_size": str(size)})
        except requests.RequestException as e:
            raise GraphError(f"upload: {type(e).__name__}") from None
    try:
        body = r.json()
    except ValueError:
        body = {}
    if r.status_code >= 400 or body.get("success") is False:
        msg = (body.get("debug_info") or {}).get("message") or (body.get("error") or {}).get("message") or r.text[:200]
        raise GraphError(f"upload: HTTP {r.status_code} {msg}")


def container_status(auth: Dict[str, str], container_id: str) -> Dict[str, Any]:
    return _call("GET", container_id, auth["token"], params={"fields": "status_code,status"})


def wait_finished(auth: Dict[str, str], container_id: str, poll_for_s: int = POLL_FOR_S) -> Dict[str, Any]:
    deadline = time.time() + poll_for_s
    while True:
        st = container_status(auth, container_id)
        if st.get("status_code") in ("FINISHED", "PUBLISHED", "ERROR", "EXPIRED") or time.time() > deadline:
            return st
        time.sleep(POLL_EVERY_S)


def publish_container(auth: Dict[str, str], container_id: str) -> str:
    out = _call("POST", f"{auth['user_id']}/media_publish", auth["token"], json={"creation_id": container_id})
    if not out.get("id"):
        raise GraphError(f"media_publish returned no id: {sorted(out)}")
    return out["id"]


def media_info(auth: Dict[str, str], media_id: str) -> Dict[str, Any]:
    return _call("GET", media_id, auth["token"], params={"fields": "permalink,shortcode,media_product_type,timestamp"})


def main() -> int:
    ap = argparse.ArgumentParser(description="Check a profile's Instagram token")
    ap.add_argument("action", choices=["whoami"])
    ap.add_argument("profile")
    args = ap.parse_args()
    auth = load_token(args.profile)
    me = whoami(auth)
    print(f"@{me['username']} ({me.get('account_type')}), user {auth['user_id']}: {quota_left(auth)} posts left in 24 h")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
