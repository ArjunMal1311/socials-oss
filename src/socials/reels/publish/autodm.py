"""Comment-keyword DMs for posted reels: "comment PASTA and I'll send you the link". Makes a DRAFT automation in
SuperProfile (superprofile.bio) for each reel posted with `publish run`; a draft sends nothing. Turning drafts on is a
separate step, `publish autodm --activate`, because from then on real people get real messages.

Needs Claude Code signed in, with SuperProfile's MCP server added (docs/publishing.md): the work is done by one headless
`claude -p` call that may use only the SuperProfile tools listed here. State per reel is kept in <name>.autodm.json.
"""
import glob
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from socials.reels.publish.publish_reels import POST, POSTED, folder
from socials.utils.paths import get_project_root

MARKER = ".autodm.json"
URL_RE = re.compile(r"https?://[^\s\"'<>)]+")
TIMEOUT_S = 15 * 60
DRAFT_TOOLS = ["mcp__superprofile__get_context", "mcp__superprofile__list_automations", "mcp__superprofile__list_content",
               "mcp__superprofile__prepare_automation", "mcp__superprofile__save_auto_dm_automation"]
ACTIVATE_TOOLS = ["mcp__superprofile__get_context", "mcp__superprofile__get_automation",
                  "mcp__superprofile__activate_automation"]

DRAFT_PROMPT = """Use only the superprofile MCP tools. Create one draft Instagram comment-keyword Auto-DM per reel below. Never activate, pause or delete anything.
1. get_context: take the instagram accountId whose username is "{username}" and serverTime.
2. list_automations(accountId, platform "instagram"), following nextCursor to the end. A reel whose contentId already has an automation (any state) is "existing": do not create another; report its automationId.
3. For every other reel call prepare_automation with spec:
   {{"accountId": <accountId>, "platform": "instagram", "trigger": {{"type": "comment", "target": "specific"}},
     "contentId": <contentId>, "keywords": {{"mode": "keywords", "include": [<keyword>], "exclude": []}},
     "message": {{"kind": "text", "text": <text>}}}}
   Copy keyword and text exactly. No buttons, no comment reply, no follow gate, no follow-ups, default delay.
   If it returns errors, report "failed" with the error and go to the next reel.
4. save_auto_dm_automation(previewToken, idempotencyKey) once per prepared reel. idempotencyKey = serverTime, a colon, then 20 random letters or digits.
5. Reply with one line per reel and nothing else:
AUTODM: {{"name": "<name>", "state": "draft|existing|failed", "automationId": "<24 hex or empty>", "note": "<short>"}}

REELS:
{reels}"""

ACTIVATE_PROMPT = """Use only the superprofile MCP tools. Turn on each saved draft below so it goes live. Never create, edit, pause or delete anything.
1. get_context: take serverTime.
2. For each automationId: get_automation to read its current version and state. If state is already "active", report "active" without calling activate. Otherwise activate_automation(automationId, expectedVersion = that version, idempotencyKey = serverTime, a colon, then 20 random letters or digits).
3. Reply with one line per automation and nothing else:
AUTODM: {{"name": "<name>", "state": "active|failed", "automationId": "<id>", "note": "<short>"}}

AUTOMATIONS:
{items}"""


def _load(path: str) -> Optional[Dict[str, Any]]:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _write(path: str, data: Dict[str, Any]) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def _script_for(idea: Optional[str]) -> Dict[str, Any]:
    if not idea:
        return {}
    try:
        from socials.db.scripts import InstagramScriptsStorage
        return InstagramScriptsStorage().get_dm_fields_by_idea_prefix(idea) or {}
    except Exception as e:
        print(f"  autodm: script lookup for idea {idea} failed: {type(e).__name__}: {e}")
        return {}


def dm_text(pack: Dict[str, Any], script: Dict[str, Any]) -> Optional[str]:
    if (pack.get("dm") or "").strip():
        return pack["dm"].strip()
    if (pack.get("link") or "").strip():
        return f"Here's the link: {pack['link'].strip()}"
    m = URL_RE.search(script.get("manychat_dm") or "")
    return f"Here's the link: {m.group(0).rstrip('.,')}" if m else None


def collect(profile: str, names: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """The posted reels that still need an auto-DM, each with its keyword, DM text and any problem (for
    example no link to put in the DM).
    """
    rows = []
    for posted_path in glob.glob(os.path.join(glob.escape(folder(profile)), "*" + POSTED)):
        base = posted_path[: -len(POSTED)]
        name = os.path.basename(base)
        posted = _load(posted_path) or {}
        if (names and name not in names) or posted.get("deleted_on") or os.path.exists(base + MARKER):
            continue
        row = {"name": name, "base": base, "contentId": posted.get("media_id"), "permalink": posted.get("permalink"), "username": posted.get("username"),
               "published_at": posted.get("published_at") or "", "problem": None}
        pack = _load(base + POST) or {}
        script = _script_for(pack.get("idea"))
        row["keyword"] = (pack.get("keyword") or script.get("manychat_trigger") or "").strip()
        row["text"] = dm_text(pack, script)
        if not row["contentId"]:
            row["problem"] = "posted by hand (no media id); set it up in SuperProfile"
        elif not row["keyword"]:
            row["problem"] = "no keyword in post.json or the saved script"
        elif not row["text"]:
            row["problem"] = "needs link: add \"link\" (or \"dm\") to post.json"
        rows.append(row)
    return sorted(rows, key=lambda r: r["published_at"])


def _run_claude(prompt: str, tools: List[str]) -> subprocess.CompletedProcess:
    cmd = ["claude", "-p", prompt, "--allowedTools", *tools]
    return subprocess.run(cmd, cwd=get_project_root(), capture_output=True, text=True, errors="replace",
                          timeout=TIMEOUT_S)


def parse_results(stdout: str) -> Dict[str, Dict[str, Any]]:
    """Read the AUTODM: {...} result lines the headless run printed, keyed by reel name."""
    out = {}
    for m in re.finditer(r"AUTODM:\s*(\{.*\})", stdout or ""):
        try:
            d = json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict) and d.get("name"):
            out[d["name"]] = d
    return out


def _ok_id(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{24}", value) is not None


def make_drafts(profile: str, names: Optional[List[str]] = None, dry_run: bool = False) -> int:
    """Create draft automations for the reels that are ready and write their markers. Returns 0 on success, 1
    if any reel had a problem or failed.
    """
    rows = collect(profile, names)
    if not rows:
        print("autodm: no posted reel is waiting for an auto-DM.")
        return 0
    ready = [r for r in rows if not r["problem"]]
    for r in rows:
        print(f"  {r['name']}: " + (r["problem"] or f"{r['keyword']} -> {r['text']}"))
    if dry_run or not ready:
        return 1 if any(r["problem"] for r in rows) else 0
    reels = "\n".join(json.dumps({"name": r["name"], "contentId": r["contentId"], "keyword": r["keyword"],
                                  "text": r["text"], "permalink": r["permalink"]}) for r in ready)
    try:
        p = _run_claude(DRAFT_PROMPT.format(username=ready[0]["username"] or profile, reels=reels), DRAFT_TOOLS)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"autodm: could not run claude: {type(e).__name__}: {e}")
        return 1
    results = parse_results(p.stdout)
    failed = 0
    for r in ready:
        res = results.get(r["name"]) or {}
        state = res.get("state")
        if state in ("draft", "existing") and _ok_id(res.get("automationId")):
            _write(r["base"] + MARKER, {"automationId": res["automationId"], "state": state, "keyword": r["keyword"],
                                         "text": r["text"], "contentId": r["contentId"],
                                         "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
            print(f"  {r['name']}: auto-DM {state} ({res['automationId']})")
        else:
            failed += 1
            print(f"  {r['name']}: FAILED {res.get('note') or 'no AUTODM line in the reply (is the superprofile MCP signed in? /mcp)'}")
    if failed < len(ready):
        print(f"{len(ready) - failed} draft(s) saved; nothing is sent until: socials instagram {profile} publish autodm --activate")
    return 1 if failed or any(r["problem"] for r in rows) else 0


def activate(profile: str, names: Optional[List[str]] = None) -> int:
    """Switch draft automations live (only when asked, with --activate) and update their markers. Returns 0 on
    success.
    """
    pending = []
    for path in glob.glob(os.path.join(glob.escape(folder(profile)), "*" + MARKER)):
        marker = _load(path) or {}
        name = os.path.basename(path)[: -len(MARKER)]
        if marker.get("state") == "draft" and _ok_id(marker.get("automationId")) and (not names or name in names):
            pending.append((name, path, marker))
    if not pending:
        print("autodm: no draft is waiting to be activated.")
        return 0
    items = "\n".join(json.dumps({"name": n, "automationId": m["automationId"], "keyword": m.get("keyword")}) for n, _, m in pending)
    try:
        p = _run_claude(ACTIVATE_PROMPT.format(items=items), ACTIVATE_TOOLS)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"autodm: could not run claude: {type(e).__name__}: {e}")
        return 1
    results = parse_results(p.stdout)
    failed = 0
    for name, path, marker in pending:
        res = results.get(name) or {}
        if res.get("state") == "active":
            marker.update(state="active", activated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            _write(path, marker)
            print(f"  {name}: live ({marker['keyword']})")
        else:
            failed += 1
            print(f"  {name}: FAILED {res.get('note') or 'no AUTODM line in the reply'}")
    return 1 if failed else 0
