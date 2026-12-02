# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L37-54 def vitals: CPU, memory, the drive Jarvis lives on, battery and download speed, rig…
# L57-83 def _deadline_rows
# L86-94 def _reminder_rows
# L97-105 def _refresh_lists
# L108-126 def lists: Deadlines and reminders: the last known ones, with a background refresh…
# L129-130 def snapshot
# ==== END FILE MAP ====
"""The numbers and lists on the HUD console's side panels (D115): the laptop's vitals, Moodle deadlines and pending
reminders, served together by GET /api/dashboard.

Vitals are cheap and read on every call. Deadlines and reminders are slower (Moodle is a web call) and change rarely,
so they are refreshed in the background at most every few minutes and the last answer is served meanwhile; a page
never waits on Moodle.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import psutil

LISTS_EVERY_SECONDS = 300
REMINDERS_EVERY_SECONDS = 20

_lock = threading.Lock()
_lists: dict[str, Any] = {"deadlines": [], "deadlines_note": "Checking Moodle…", "reminders": [], "at": 0.0, "reminders_at": 0.0}
_refreshing = False
_net = {"at": 0.0, "bytes": 0}
_started = time.time()


def vitals() -> dict[str, Any]:
    """CPU, memory, the drive Jarvis lives on, battery and download speed, right now."""
    battery = psutil.sensors_battery()
    counters = psutil.net_io_counters()
    now = time.monotonic()
    with _lock:
        elapsed = now - _net["at"] if _net["at"] else 0
        rate = (counters.bytes_recv - _net["bytes"]) / elapsed if elapsed > 0 else 0.0
        _net.update(at=now, bytes=counters.bytes_recv)
    return {
        "cpu": psutil.cpu_percent(interval=None),
        "memory": psutil.virtual_memory().percent,
        "disk": psutil.disk_usage(Path(__file__).anchor).percent,
        "battery": round(battery.percent) if battery else None,
        "plugged": bool(battery.power_plugged) if battery else None,
        "net_down": max(0.0, rate),  # bytes per second since the last call
        "uptime": int(time.time() - _started),
    }


def _deadline_rows(now: datetime) -> tuple[list[dict], str]:
    from jarvis.tools import moodle

    try:
        found = moodle.items(now=now)
    except Exception as error:  # not set up, offline, or Moodle refused: say so on the panel
        return [], f"Moodle unavailable: {str(error)[:80]}"
    rows = []
    for item in found:
        due = item.get("due")
        if not isinstance(due, datetime) or not now - timedelta(days=14) <= due <= now + timedelta(days=21):
            continue
        submitted = item.get("submitted")
        if submitted:
            state = "done"
        elif due < now:
            state = "overdue"
        elif due - now < timedelta(days=2):
            state = "soon"
        else:
            state = "open"
        rows.append({"title": item.get("title", ""), "course": item.get("course", ""), "due": due.isoformat(),
                     "submitted": submitted, "state": state})
    # Overdue and due-soon first, then by date.
    order = {"overdue": 0, "soon": 1, "open": 2, "done": 3}
    rows.sort(key=lambda row: (order[row["state"]], row["due"]))
    return rows[:5], "" if rows else "Nothing due in the next three weeks."


def _reminder_rows() -> list[dict]:
    from jarvis.reminders import store

    try:
        pending = store.list_pending()
    except Exception:
        return []
    return [{"text": item.get("text", ""), "due": item["due_dt"].isoformat(), "repeat": item.get("repeat") or ""}
            for item in pending[:5]]


def _refresh_lists() -> None:
    global _refreshing
    try:
        rows, note = _deadline_rows(datetime.now().astimezone())
        with _lock:
            _lists.update(deadlines=rows, deadlines_note=note, at=time.monotonic())
    finally:
        with _lock:
            _refreshing = False


def lists() -> dict[str, Any]:
    """Deadlines and reminders: the last known ones, with a background refresh when they are old."""
    global _refreshing
    now = time.monotonic()
    with _lock:
        stale = not _lists["at"] or now - _lists["at"] > LISTS_EVERY_SECONDS
        start = stale and not _refreshing
        if start:
            _refreshing = True
        refresh_reminders = now - _lists["reminders_at"] > REMINDERS_EVERY_SECONDS
    if start:
        threading.Thread(target=_refresh_lists, name="Jarvis dashboard lists", daemon=True).start()
    if refresh_reminders:  # a local database read: quick, and a new reminder should show soon
        rows = _reminder_rows()
        with _lock:
            _lists.update(reminders=rows, reminders_at=now)
    with _lock:
        return {"deadlines": list(_lists["deadlines"]), "deadlines_note": _lists["deadlines_note"],
                "reminders": list(_lists["reminders"])}


def snapshot() -> dict[str, Any]:
    return {"vitals": vitals(), **lists()}
