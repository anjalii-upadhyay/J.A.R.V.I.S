# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L41-42 def state_path
# L45-50 def _load
# L53-58 def _save
# L61-67 def _when
# L70-99 def alerts: The alerts to send now for Moodle's current items, updating `state` (pu…
# L102-154 class MoodleWatcher
#   L103-107 __init__
#   L109-112 start
#   L114-115 stop
#   L117-120 due_today: True when today's check has not happened yet and it is past the check h…
#   L122-127 _run
#   L129-154 check
# ==== END FILE MAP ====
"""Watching Moodle for the owner (D93): a new assignment, one reminder before it is due, and an overdue alert.

Once a day, the first time Jarvis is running after 8:00 (JARVIS_MOODLE_CHECK_HOUR), Jarvis reads Moodle (see moodle.items) and compares with what it has
already told the owner, kept in ~/.jarvis/moodle_state.json. Each alert is sent once:
- new:      an assignment Jarvis has not seen before. The very first check only learns what is there (no flood).
- reminder: once, when it is due within 36 hours (JARVIS_MOODLE_REMIND_HOURS) and not submitted; with one check a
            day, 36 hours means work due early the next morning is still mentioned the day before.
- overdue:  once, at the next daily check after the due time (within 7 days), when it is not submitted.
Assignments come once or twice a month and Moodle sends no emails about them (checked 2026-12-01), so a daily look
is enough and email cannot be the trigger (D93).
Without the app connection the submission status is unknown: reminders still come ("if you haven't submitted"),
and instead of "overdue" there is one "the deadline just passed" note.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

from jarvis.tools import moodle


def state_path() -> Path:
    return moodle.url_path().with_name("moodle_state.json")


def _load() -> dict:
    try:
        data = json.loads(state_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(state: dict) -> None:
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state), encoding="utf-8")
    temporary.replace(path)


def _when(due: datetime, now: datetime) -> str:
    hours = (due - now).total_seconds() / 3600
    if 0 < hours < 1:
        return f"in {max(1, round(hours * 60))} minutes"
    if 0 < hours < 24:
        return f"in {round(hours)} hours, at {due:%H:%M}"
    return f"{due:%A %d %B, %H:%M}"


def alerts(found: list[dict], state: dict, now: datetime) -> list[dict]:
    """The alerts to send now for Moodle's current items, updating `state` (pure: no Moodle, no files)."""
    remind = timedelta(hours=float(os.getenv("JARVIS_MOODLE_REMIND_HOURS", "36")))
    seen, reminded, overdue = set(state.get("seen", [])), set(state.get("reminded", [])), set(state.get("overdue", []))
    first = not state.get("initialised")
    out = []
    for item in found:
        key, due, submitted = item["key"], item.get("due"), item.get("submitted")
        name = f"{item['course']}: {item['title']}" if item.get("course") else item["title"]
        if key not in seen:
            seen.add(key)
            if not first and (due is None or due > now):
                when = f", due {_when(due, now)}" if due else ""
                out.append({"kind": "new", "key": key, "title": "New on Moodle", "text": f"New on Moodle: {name}{when}."})
        if due is None or submitted is True:
            continue
        if now < due <= now + remind and key not in reminded:
            reminded.add(key)
            maybe = " if you haven't submitted it yet" if submitted is None else ", and it isn't submitted yet"
            out.append({"kind": "reminder", "key": key, "title": "Due soon", "text": f"Heads up: {name} is due {_when(due, now)}{maybe}."})
        elif due <= now and now - due <= timedelta(days=7) and key not in overdue and not first:
            overdue.add(key)
            if submitted is False:
                out.append({"kind": "overdue", "key": key, "title": "Overdue", "text": f"{name} is overdue: it was due {due:%A %H:%M} and isn't submitted."})
            elif now - due <= timedelta(days=1):
                out.append({"kind": "passed", "key": key, "title": "Deadline passed", "text": f"The deadline for {name} just passed ({due:%A %H:%M}). If you didn't submit it, it's now overdue."})
        elif due <= now and first:
            overdue.add(key)  # already past when Jarvis first looked: no alert for old work
    state.update(seen=sorted(seen), reminded=sorted(reminded), overdue=sorted(overdue), initialised=True)
    return out


class MoodleWatcher:
    def __init__(self, on_alert: Callable[[dict], None]):
        self.on_alert = on_alert
        self.hour = int(os.getenv("JARVIS_MOODLE_CHECK_HOUR", "8"))
        self._stop = threading.Event()
        self.last_error = ""

    def start(self) -> None:
        if not (moodle.calendar_url() or moodle.token()):
            return  # Moodle is not connected
        threading.Thread(target=self._run, name="Jarvis Moodle watcher", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def due_today(self, now: datetime | None = None) -> bool:
        """True when today's check has not happened yet and it is past the check hour (no network needed)."""
        now = (now or datetime.now()).astimezone()
        return now.hour >= self.hour and _load().get("last_check") != now.date().isoformat()

    def _run(self) -> None:
        self._stop.wait(60)  # let Jarvis finish starting first
        while not self._stop.is_set():
            if self.due_today():
                self.check()
            self._stop.wait(15 * 60)  # only looks at the clock; Moodle itself is read once a day

    def check(self, now: datetime | None = None) -> list[dict]:
        now = (now or datetime.now()).astimezone()
        try:
            found = moodle.items(now)
        except Exception as error:
            if str(error) != self.last_error:
                print(f"Jarvis: Moodle check failed ({error}).")
            self.last_error = str(error)
            return []
        self.last_error = ""
        state = _load()
        source = "app" if moodle.token() else "calendar"
        if state.get("initialised") and state.get("source", "calendar") != source:
            # Switching between the calendar and the app connection changes every item's key: learn them quietly,
            # so nothing is announced as "new", while due and overdue checks still apply (now with real status).
            state["seen"] = sorted(set(state.get("seen", [])) | {item["key"] for item in found})
        state["source"] = source
        sent = alerts(found, state, now)
        state["last_check"] = now.date().isoformat()
        _save(state)
        for alert in sent:
            try:
                self.on_alert(alert)
            except Exception as error:
                print(f"Jarvis: a Moodle alert could not be shown ({error}).")
        return sent
