# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L67-90 def _connection: A connection with the table ready. The first open per process also drop…
# L93-94 def _clean
# L97-125 def log_activity: Record one thing Jarvis did. kind: action|tool|trust_reset; approval: y…
# L128-129 def action_level
# L132-139 def _domain
# L142-164 def trust_target: What an approval is 'for': trusting Spotify should not trust every app,…
# L167-183 def approvals: How many times you approved this action on this target since the last r…
# L186-195 def is_trusted: True when this action may run without asking.
# L198-200 def reset_trust: Forget earned trust for one action, or for everything when name is empt…
# L203-219 def trusted_list: (name, target, approvals) for everything currently automatic, for the s…
# L222-230 def activity_since
# L254-269 def summary_text: Short plain lines ("09:14 opened app spotify (auto)") for the language…
# ==== END FILE MAP ====
"""The activity log and the trust ladder built on it.

Every action and tool Jarvis runs is written here, so "what did you do today?" has a real answer and the
"trusted after 3 approvals" rule (docs/vision.md, "Trust rules") can count past approvals instead of guessing.
Requests and results pass through the secret guard first; callers log descriptions, never clipboard or screen text.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from urllib.parse import urlparse

from jarvis.core import secrets, store

TRUST_AFTER = 3
KEEP_DAYS = 90
MAX_TEXT = 500

# 0 = instant, 1 = trusted after TRUST_AFTER approvals, 2 = always ask. Unknown actions are level 2.
ACTION_LEVELS = {
    "calculator": 0,
    "read_page": 0,
    "open_app": 1,
    "open_project": 1,
    "open_chrome_profile": 1,
    "open_claude_code": 1,
    "prefill_claude_code": 1,
    "youtube_search": 1,
    "web_search": 1,
    "open_website": 1,
    "open_result": 1,
    "close_browser": 1,
    "set_browser": 1,
    "delete_file": 2,
    "open_path": 1,
    "whatsapp_reply": 2,
    "telegram_reply": 2,
    "phone_whatsapp_reply": 2,  # a message from the phone (D165)
    "phone_tap": 2,
    "phone_type": 2,
    "restart_jarvis": 1,  # asks the first three times (D164)
    "create_document": 1,  # a new private file, never overwriting one (D158)
    "knowledge_add_folder": 1,  # lets Jarvis read a folder; asks the first three times for each folder (D155)
}
# Sending for the owner never becomes automatic, whatever its level says (D66 item 7, D120); nor does installing
# code Jarvis wrote himself (D126).
NEVER_TRUSTED = frozenset({"whatsapp_reply", "telegram_reply", "install_skill", "fix_jarvis_error", "run_command",  # D162: Claude changing my code always asks
                           "phone_whatsapp_reply", "phone_tap", "phone_type"})  # D165: touching my phone always asks

_prepared: set[str] = set()  # database files already created and pruned in this process


def _connection():
    """A connection with the table ready. The first open per process also drops rows older than KEEP_DAYS."""
    connection = store.connect()
    key = str(store.db_path())
    with store.write_lock(), connection:  # cheap, and safe even if the file was replaced meanwhile
        connection.execute(
            """CREATE TABLE IF NOT EXISTS activity (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    at TEXT NOT NULL,
                    request TEXT NOT NULL DEFAULT '',
                    kind TEXT NOT NULL,
                    name TEXT NOT NULL DEFAULT '',
                    target TEXT NOT NULL DEFAULT '',
                    approval TEXT NOT NULL DEFAULT 'instant',
                    result TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT 'voice'
                )"""
        )
    if key not in _prepared:
        cutoff = (datetime.now() - timedelta(days=KEEP_DAYS)).isoformat(timespec="seconds")
        with store.write_lock(), connection:
            connection.execute("DELETE FROM activity WHERE at < ?", (cutoff,))
        _prepared.add(key)
    return connection


def _clean(text: str) -> str:
    return secrets.redact(str(text or ""))[:MAX_TEXT]


def log_activity(
    request: str,
    kind: str,
    name: str,
    target: str = "",
    approval: str = "instant",
    result: str = "",
    source: str = "voice",
) -> None:
    """Record one thing Jarvis did. kind: action|tool|trust_reset; approval: you|auto|instant|refused."""
    connection = _connection()
    try:
        with store.write_lock(), connection:
            connection.execute(
                "INSERT INTO activity (at, request, kind, name, target, approval, result, source)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    datetime.now().isoformat(timespec="seconds"),
                    _clean(request),
                    kind,
                    name or "",
                    _clean(target),
                    approval,
                    _clean(result),
                    source,
                ),
            )
    finally:
        connection.close()


def action_level(name: str) -> int:
    return ACTION_LEVELS.get(name, 2)


def _domain(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    if "://" not in url:
        url = "https://" + url  # "github.com/x" has no scheme, so urlparse would read it as a path
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def trust_target(name: str, arguments: dict) -> str:
    """What an approval is 'for': trusting Spotify should not trust every app, so the target is part of the key."""
    arguments = arguments or {}
    if name in ("open_app", "open_project"):
        return str(arguments.get("name", "")).strip().lower()
    if name == "open_chrome_profile":
        domain = _domain(str(arguments.get("url", "")))
        return domain or f"profile:{str(arguments.get('name', '')).strip().lower()}"
    if name == "prefill_claude_code":
        return str(arguments.get("project", "")).strip().lower()
    if name == "open_website":
        return _domain(str(arguments.get("url", "")))
    if name == "open_path":
        return str(arguments.get("path", "")).strip().strip('"').lower()  # this exact file or folder
    if name in {"whatsapp_reply", "telegram_reply", "phone_whatsapp_reply"}:
        return str(arguments.get("chat", "")).strip()  # the log shows who it went to; never trusted anyway
    if name == "phone_tap":
        return str(arguments.get("target", "")).strip()
    if name == "knowledge_add_folder":
        return str(arguments.get("path", "")).strip().strip('"').lower()  # trust is per folder, never for all folders
    if name == "create_document":
        return str(arguments.get("kind", "")).strip().lower()  # trusting PDFs does not trust Google files
    return ""  # the action itself is the thing being trusted


def approvals(name: str, target: str) -> int:
    """How many times you approved this action on this target since the last reset that covers it."""
    connection = _connection()
    try:
        row = connection.execute(
            "SELECT COALESCE(MAX(id), 0) FROM activity WHERE kind = 'trust_reset' AND (name = '' OR name = ?)",
            (name,),
        ).fetchone()
        since = row[0]
        row = connection.execute(
            "SELECT COUNT(*) FROM activity WHERE kind != 'trust_reset' AND approval = 'you'"
            " AND name = ? AND target = ? AND id > ?",
            (name, target, since),
        ).fetchone()
        return int(row[0])
    finally:
        connection.close()


def is_trusted(name: str, arguments: dict) -> bool:
    """True when this action may run without asking."""
    if name in NEVER_TRUSTED:
        return False
    level = action_level(name)
    if level == 0:
        return True
    if level >= 2:
        return False
    return approvals(name, trust_target(name, arguments)) >= TRUST_AFTER


def reset_trust(name: str = "", source: str = "voice") -> None:
    """Forget earned trust for one action, or for everything when name is empty."""
    log_activity("reset trust", "trust_reset", name, approval="you", source=source)


def trusted_list() -> list[tuple[str, str, int]]:
    """(name, target, approvals) for everything currently automatic, for the settings screen."""
    connection = _connection()
    try:
        pairs = connection.execute(
            "SELECT DISTINCT name, target FROM activity WHERE kind != 'trust_reset' AND approval = 'you'"
        ).fetchall()
    finally:
        connection.close()
    result = []
    for row in pairs:
        if action_level(row["name"]) != 1:
            continue
        count = approvals(row["name"], row["target"])
        if count >= TRUST_AFTER:
            result.append((row["name"], row["target"], count))
    return sorted(result)


def activity_since(start: datetime) -> list[dict]:
    connection = _connection()
    try:
        rows = connection.execute(
            "SELECT * FROM activity WHERE at >= ? ORDER BY id", (start.isoformat(timespec="seconds"),)
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


_VERBS = {
    "open_app": "opened app",
    "open_project": "opened project",
    "open_chrome_profile": "opened Chrome profile",
    "open_claude_code": "opened Claude Code",
    "prefill_claude_code": "wrote a prompt into Claude Code",
    "fix_jarvis_error": "asked Claude Code to fix a bug of mine",
    "restart_jarvis": "restarted myself",
    "run_command": "ran a command",
    "youtube_search": "searched YouTube",
    "web_search": "searched the web",
    "open_website": "opened website",
    "open_result": "opened a search result",
    "read_page": "read the page",
    "close_browser": "closed the browser",
    "set_browser": "changed the browser",
    "calculator": "calculated",
    "delete_file": "deleted file",
}


def summary_text(start: datetime) -> str:
    """Short plain lines ("09:14 opened app spotify (auto)") for the language model to answer from."""
    lines = []
    for row in activity_since(start):
        time = row["at"][11:16]
        if row["kind"] == "trust_reset":
            lines.append(f"{time} reset trust for {row['name'] or 'everything'}")
            continue
        verb = _VERBS.get(row["name"], f"ran {row['name']}")
        if row["approval"] == "refused":
            verb = f"was refused: {verb}"
        text = f"{time} {verb}"
        if row["target"]:
            text += f" {row['target']}"
        lines.append(f"{text} ({row['approval']})")
    return "\n".join(lines)
