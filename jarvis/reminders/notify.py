# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L36-43 def _get_toaster
# L46-74 def notify_laptop
# L77-78 def _profile_path
# L81-95 def phone_topic: The private ntfy topic for the owner's phone; made up and saved in prof…
# L106-119 def notify_phone
# L122-123 def _ntfy_server
# L126-140 def actions_header: ntfy's short `Actions` header for buttons: "view, <label>, <url>, clear…
# L143-157 def notify_phone_message: Something sent to the phone on purpose ("send this to my phone", D111):…
# ==== END FILE MAP ====
"""Getting a reminder in front of the owner: a Windows toast with Snooze/Done buttons, and a phone push via ntfy.

Both functions never raise; they return True when the notification was handed over.
"""

from __future__ import annotations

import json
import logging
import os
import secrets
import threading
from typing import Callable

import httpx

from jarvis.core.store import home

log = logging.getLogger(__name__)

_toaster = None
_toaster_lock = threading.Lock()
_live_toasts: list = []  # keep toasts alive so their button callbacks are not garbage-collected


def _get_toaster():
    global _toaster
    with _toaster_lock:
        if _toaster is None:
            from windows_toasts import InteractableWindowsToaster

            _toaster = InteractableWindowsToaster("Jarvis")
        return _toaster


def notify_laptop(
    title: str,
    text: str,
    on_snooze: Callable[[], None] | None = None,
    on_done: Callable[[], None] | None = None,
) -> bool:
    try:
        from windows_toasts import Toast, ToastButton

        def activated(event) -> None:
            choice = getattr(event, "arguments", "") or ""
            try:
                if choice == "snooze" and on_snooze:
                    on_snooze()
                elif choice == "done" and on_done:
                    on_done()
            except Exception:
                log.exception("reminder toast button failed")

        toast = Toast([title, text], on_activated=activated)
        toast.AddAction(ToastButton("Snooze 10 min", "snooze"))
        toast.AddAction(ToastButton("Done", "done"))
        _get_toaster().show_toast(toast)
        _live_toasts.append(toast)
        del _live_toasts[:-20]
        return True
    except Exception:
        log.exception("laptop toast failed")
        return False


def _profile_path():
    return home() / "profile.json"


def phone_topic() -> str:
    """The private ntfy topic for the owner's phone; made up and saved in profile.json the first time."""
    path = _profile_path()
    try:
        profile = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if not isinstance(profile, dict):
            profile = {}
    except (OSError, ValueError):
        profile = {}
    topic = profile.get("ntfy_topic")
    if not topic:
        topic = "jarvis-" + secrets.token_urlsafe(18)
        profile["ntfy_topic"] = topic
        path.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
    return topic


# The icon ntfy shows for each kind of alert (ntfy tag names, D110), so the owner knows what it is at a glance.
ICONS = {
    "reminder": "alarm_clock", "briefing": "sunny", "meeting": "calendar", "mail": "email",
    "moodle": "books", "overdue": "warning", "tests_ok": "white_check_mark", "tests_failed": "x", "agent": "robot",
    "roadmap": "dart", "review": "memo",  # the roadmap coach (D123)
}


def notify_phone(title: str, text: str, priority: str = "high", icon: str = "alarm_clock") -> bool:
    try:
        server = (os.getenv("NTFY_SERVER") or "https://ntfy.sh").rstrip("/")
        headers = {
            # HTTP headers must be latin-1; ntfy reads RFC 2047 encoded titles too, but plain ASCII is safest
            "Title": title.encode("latin-1", "replace").decode("latin-1"),
            "Priority": priority,
            "Tags": icon,
        }
        response = httpx.post(f"{server}/{phone_topic()}", content=text.encode("utf-8"), headers=headers, timeout=10)
        return response.status_code < 300
    except Exception:
        log.exception("phone push failed")
        return False


def _ntfy_server() -> str:
    return (os.getenv("NTFY_SERVER") or "https://ntfy.sh").rstrip("/")


def actions_header(actions: list[dict]) -> str:
    """ntfy's short `Actions` header for buttons: "view, <label>, <url>, clear=true; ...". Only "view" buttons (open a
    link) are used. Labels lose commas and semicolons, and links must not contain them (percent-encode them first),
    because those separate the fields and the buttons."""
    parts = []
    for action in actions[:3]:  # ntfy shows at most three buttons
        label = str(action.get("label", "")).replace(",", " ").replace(";", " ").strip()
        url = str(action.get("url", ""))
        if action.get("action", "view") != "view" or not label or not url or "," in url or ";" in url:
            continue
        part = f"view, {label}, {url}"
        if action.get("clear"):
            part += ", clear=true"
        parts.append(part)
    return "; ".join(parts).encode("latin-1", "replace").decode("latin-1")


def notify_phone_message(title: str, text: str, click: str | None = None, actions: list[dict] | None = None) -> bool:
    """Something sent to the phone on purpose ("send this to my phone", D111): opens `click` when tapped. `actions`
    adds buttons, e.g. [{"action": "view", "label": "Open in app", "url": "jarvisapp://...", "clear": True}] (D125)."""
    try:
        headers = {"Title": title.encode("latin-1", "replace").decode("latin-1"), "Priority": "high", "Tags": "iphone"}
        if click:
            headers["Click"] = click
        buttons = actions_header(actions or [])
        if buttons:
            headers["Actions"] = buttons
        response = httpx.post(f"{_ntfy_server()}/{phone_topic()}", content=text.encode("utf-8"), headers=headers, timeout=10)
        return response.status_code < 300
    except Exception:
        log.exception("phone message failed")
        return False
