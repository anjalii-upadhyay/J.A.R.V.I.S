# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L35-42 def _get_toaster
# L45-73 def notify_laptop
# L76-77 def _profile_path
# L80-94 def phone_topic: The private ntfy topic for the owner's phone; made up and saved in prof…
# L104-117 def notify_phone
# L120-121 def _ntfy_server
# L124-134 def notify_phone_message: Something sent to the phone on purpose ("send this to my phone", D111):…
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


def notify_phone_message(title: str, text: str, click: str | None = None) -> bool:
    """Something sent to the phone on purpose ("send this to my phone", D111): opens `click` when tapped."""
    try:
        headers = {"Title": title.encode("latin-1", "replace").decode("latin-1"), "Priority": "high", "Tags": "iphone"}
        if click:
            headers["Click"] = click
        response = httpx.post(f"{_ntfy_server()}/{phone_topic()}", content=text.encode("utf-8"), headers=headers, timeout=10)
        return response.status_code < 300
    except Exception:
        log.exception("phone message failed")
        return False
