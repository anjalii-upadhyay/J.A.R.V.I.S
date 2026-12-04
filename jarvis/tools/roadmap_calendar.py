# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L75-76 def spawn
# L79-80 def _settings
# L83-84 def account
# L87-90 def color_id: The colorId for a track or for 'done' / 'missed', from the names in the…
# L93-101 def _call
# L104 --- what Jarvis keeps ---
# L106-109 def _state_path
# L112-116 def calendar_id
# L119-123 def _save_calendar_id
# L126-129 def _db
# L132-137 def event_ids
# L140-146 def _save_event
# L149-150 def configured
# L153-159 def _log
# L162 --- events ---
# L164-166 def _title
# L169-175 def _description
# L178-179 def _color
# L182-195 def event_body
# L198-213 def _existing_events: Block id -> event id for the events already in the Roadmap calendar.
# L216-262 def setup: Make the Roadmap calendar (once) and an event for every task block from…
# L268-288 def start_setup: The setup_roadmap_calendar action: runs in the background and reports w…
# L291-308 def mark: Mark a block's event done or missed (in the background; nothing happens…
# L311 --- reading a day back ---
# L316-317 def _forget_day
# L320-325 def _local
# L328-374 def overlay: The day's blocks as the Roadmap calendar has them. Marks typed in Calen…
# L377-380 def schedule_day_of
# L383-400 def _from_event
# L403-408 def main
# ==== END FILE MAP ====
"""The roadmap in Google Calendar (D123): a "Roadmap" calendar Jarvis made, one event per task block, marked there.

Write access is opt-in and narrow: the personal account signs in once more with the extra scope
`calendar.app.created` (tools/setup_google.py personal --calendar-write), which lets Jarvis make secondary calendars
and change events only on calendars it made. The primary calendar, Gmail and Drive stay read-only.

- Setup (once; the owner runs `python -m jarvis.tools.roadmap_calendar setup`, or says "set up my roadmap calendar",
  an action approved every time): makes the calendar (its id in ~/.jarvis/roadmap/calendar.json) and one event per
  task block from today to the end, coloured by track, in Asia/Kolkata time. Event ids are kept (table
  roadmap_events), and events already in the calendar are found by their block id, so a re-run fills gaps and never
  duplicates.
- Marking: done → Graphite and "✓ " before the title; missed → Tomato, "✗ " and the reason in the description.
- Reading: a day's blocks follow the calendar (moved times, deleted blocks, ✓ / ✗ typed there by the owner), read at
  most every few minutes; without the calendar, or when Google does not answer, the computed schedule is used.
Every write is in the activity log.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import time
from datetime import date, datetime, timedelta
from typing import Callable

from jarvis.core import store

SCOPE = "https://www.googleapis.com/auth/calendar.app.created"
# Google Calendar's event colours (colorId), by the names Google shows (GET calendar/v3/colors, "event").
GOOGLE_COLORS = {
    "lavender": "1", "sage": "2", "grape": "3", "flamingo": "4", "banana": "5", "tangerine": "6",
    "peacock": "7", "graphite": "8", "blueberry": "9", "basil": "10", "tomato": "11",
}
DONE_MARK, MISSED_MARK = "✓ ", "✗ "
READ_EVERY_SECONDS = 300

# Tests replace these: `runner(command, params, body)` stands in for gws; `spawn(fn)` runs work in the background.
runner: Callable[[tuple, dict | None, dict | None], dict] | None = None


def spawn(function: Callable[[], None]) -> None:
    threading.Thread(target=function, name="Jarvis roadmap calendar", daemon=True).start()


def _settings(rm) -> dict:
    return rm.calendar if rm is not None else {}


def account(rm=None) -> str:
    return _settings(rm).get("account", "personal")


def color_id(rm, key: str) -> str | None:
    """The colorId for a track or for 'done' / 'missed', from the names in the data file."""
    name = str(_settings(rm).get("colors", {}).get(key, "")).strip().lower()
    return GOOGLE_COLORS.get(name)


def _call(rm, *command: str, params: dict | None = None, body: dict | None = None) -> dict:
    if runner is not None:
        return runner(command, params, body)
    from jarvis.tools.google import gws

    arguments = list(command)
    if body is not None:
        arguments += ["--json", json.dumps(body, ensure_ascii=True)]
    return gws(*arguments, params=params, account=account(rm), timeout=40)


# --- what Jarvis keeps ----------------------------------------------------------------------------------------------

def _state_path():
    from jarvis.tools.roadmap import data_dir

    return data_dir() / "calendar.json"


def calendar_id() -> str | None:
    try:
        return json.loads(_state_path().read_text(encoding="utf-8")).get("calendar_id") or None
    except (OSError, ValueError, AttributeError):
        return None


def _save_calendar_id(value: str, name: str) -> None:
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"calendar_id": value, "name": name, "made": datetime.now().isoformat(timespec="seconds")},
                               indent=2), encoding="utf-8")


def _db():
    connection = store.connect()
    connection.execute("CREATE TABLE IF NOT EXISTS roadmap_events (block_id TEXT PRIMARY KEY, event_id TEXT NOT NULL)")
    return connection


def event_ids() -> dict[str, str]:
    connection = _db()
    try:
        return {row["block_id"]: row["event_id"] for row in connection.execute("SELECT * FROM roadmap_events")}
    finally:
        connection.close()


def _save_event(block_id: str, event_id: str) -> None:
    connection = _db()
    try:
        with store.write_lock(), connection:
            connection.execute("INSERT OR REPLACE INTO roadmap_events (block_id, event_id) VALUES (?, ?)", (block_id, event_id))
    finally:
        connection.close()


def configured() -> bool:
    return calendar_id() is not None


def _log(request: str, result: str) -> None:
    try:
        from jarvis.core.activity import log_activity

        log_activity(request, "action", "roadmap_calendar", "Roadmap calendar", "you", result[:300], "voice")
    except Exception as error:
        print(f"Jarvis: could not log a calendar write ({error}).")


# --- events ---------------------------------------------------------------------------------------------------------

def _title(block, status: str | None) -> str:
    mark = {"done": DONE_MARK, "missed": MISSED_MARK}.get(status or "", "")
    return mark + block.label


def _description(rm, block, status: str | None = None, reason: str = "") -> str:
    text = f"{rm.track_name(block.track)} · {block.time} · {block.hours:g} h\nRoadmap block {block.id}"
    if status == "missed":
        text = f"Missed: {reason or 'no reason given'}\n\n" + text
    elif status == "done":
        text = "Done\n\n" + text
    return text


def _color(rm, block, status: str | None) -> str | None:
    return color_id(rm, status) if status in {"done", "missed"} else color_id(rm, block.track)


def event_body(rm, block, status: str | None = None, reason: str = "") -> dict:
    zone = _settings(rm).get("time_zone", "Asia/Kolkata")
    body = {
        "summary": _title(block, status),
        "description": _description(rm, block, status, reason),
        "start": {"dateTime": block.start.isoformat(timespec="seconds"), "timeZone": zone},
        "end": {"dateTime": block.end.isoformat(timespec="seconds"), "timeZone": zone},
        "extendedProperties": {"private": {"roadmap_block": block.id, "track": block.track}},
        "reminders": {"useDefault": False},  # the coach already pushes each block to the phone
    }
    color = _color(rm, block, status)
    if color:
        body["colorId"] = color
    return body


def _existing_events(rm, cal: str) -> dict[str, str]:
    """Block id -> event id for the events already in the Roadmap calendar."""
    found, token = {}, None
    for _page in range(20):
        params = {"calendarId": cal, "maxResults": 2500}
        if token:
            params["pageToken"] = token
        answer = _call(rm, "calendar", "events", "list", params=params)
        for event in answer.get("items", []):
            block = ((event.get("extendedProperties") or {}).get("private") or {}).get("roadmap_block")
            if block and event.get("status") != "cancelled":
                found[block] = event["id"]
        token = answer.get("nextPageToken")
        if not token:
            break
    return found


def setup(rm=None, today: date | None = None, report: Callable[[str], None] = print) -> str:
    """Make the Roadmap calendar (once) and an event for every task block from today to the end. Safe to re-run."""
    from jarvis.tools import roadmap

    rm = rm or roadmap.load()
    if rm is None:
        return "No roadmap file yet, so there is nothing to put in the calendar."
    name = _settings(rm).get("name", "Roadmap")
    cal = calendar_id()
    if cal is None:
        made = _call(rm, "calendar", "calendars", "insert",
                     body={"summary": name, "timeZone": _settings(rm).get("time_zone", "Asia/Kolkata"),
                           "description": "Made by Jarvis for the roadmap (D123). Jarvis marks blocks done (✓) or missed (✗) here."})
        cal = made["id"]
        _save_calendar_id(cal, name)
        _log(f"create calendar {name}", f"calendar {cal}")
    known = event_ids()
    try:
        for block_id, event_id in _existing_events(rm, cal).items():
            if known.get(block_id) != event_id:
                _save_event(block_id, event_id)
                known[block_id] = event_id
    except Exception as error:
        report(f"Could not list the calendar's events first ({error}); going on with what I know.")
    today = today or roadmap.schedule_day(roadmap.clock())
    prog = roadmap.progress()
    made = failed = 0
    blocks = [b for d in rm.days if d >= today for b in rm.tasks_for(d) if b.start and b.end and b.id not in known]
    for n, block in enumerate(blocks, 1):
        row = prog.blocks.get(block.id) or {}
        try:
            answer = _call(rm, "calendar", "events", "insert", params={"calendarId": cal},
                           body=event_body(rm, block, row.get("status"), row.get("reason") or ""))
            _save_event(block.id, answer["id"])
            made += 1
        except Exception as error:
            failed += 1
            if failed >= 5 and made == 0:
                result = f"Stopped: Google refused the first events ({error})."
                _log("set up the Roadmap calendar", result)
                return result
        if n % 50 == 0:
            report(f"Roadmap calendar: {n} of {len(blocks)} events.")
    result = (f"Roadmap calendar ready: {made} event{'s' if made != 1 else ''} added, "
              f"{len(known)} already there" + (f", {failed} failed (run it again to retry)" if failed else "") + ".")
    _log("set up the Roadmap calendar", result)
    return result


_setup_running = threading.Lock()


def start_setup() -> str:
    """The setup_roadmap_calendar action: runs in the background and reports when done."""
    if not _setup_running.acquire(blocking=False):
        return "The Roadmap calendar is already being set up."

    def work() -> None:
        try:
            result = setup()
        except Exception as error:
            result = f"The Roadmap calendar setup failed: {error}"
        finally:
            _setup_running.release()
        from jarvis.tools import roadmap

        if roadmap.announce:
            roadmap.announce({"kind": "roadmap", "title": "Roadmap calendar", "text": result})
        else:
            print(f"Jarvis: {result}")

    spawn(work)
    return "Setting up your Roadmap calendar in the background: a few hundred events, a few minutes. I'll tell you when it's done."


def mark(rm, block, status: str, reason: str = "") -> None:
    """Mark a block's event done or missed (in the background; nothing happens before setup)."""
    cal = calendar_id()
    event = event_ids().get(block.id or "")
    if not cal or not event or block.start is None:
        return

    def work() -> None:
        try:
            _call(rm, "calendar", "events", "patch", params={"calendarId": cal, "eventId": event},
                  body={"summary": _title(block, status), "colorId": _color(rm, block, status),
                        "description": _description(rm, block, status, reason)})
            _log(f"mark {block.label} {block.day} {status}", f"event {event}: {status}" + (f" ({reason})" if reason else ""))
            _forget_day(block.day)
        except Exception as error:
            print(f"Jarvis: could not mark {block.id} in the Roadmap calendar ({error}).")

    spawn(work)


# --- reading a day back -------------------------------------------------------------------------------------------

_days: dict[date, tuple[float, list]] = {}


def _forget_day(d: date) -> None:
    _days.pop(d, None)


def _local(value: dict | None) -> datetime | None:
    text = (value or {}).get("dateTime")
    if not text:
        return None
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return moment.astimezone().replace(tzinfo=None) if moment.tzinfo else moment


def overlay(rm, d: date, blocks: list) -> list:
    """The day's blocks as the Roadmap calendar has them. Marks typed in Calendar (✓ / ✗) are recorded; a block whose
    event was deleted is recorded as removed. Unchanged blocks when the calendar is not set up or cannot be read."""
    cal = calendar_id()
    if cal is None:
        return blocks
    cached = _days.get(d)
    if cached and time.monotonic() - cached[0] < READ_EVERY_SECONDS:
        return cached[1]
    from jarvis.tools import roadmap

    begin = datetime.combine(d, datetime.min.time()).astimezone()
    try:
        answer = _call(rm, "calendar", "events", "list", params={
            "calendarId": cal, "timeMin": begin.isoformat(), "timeMax": (begin + timedelta(hours=30)).isoformat(),
            "singleEvents": True, "maxResults": 100})
    except Exception as error:
        print(f"Jarvis: could not read the Roadmap calendar ({error}).")
        return blocks
    known = event_ids()
    prog = roadmap.progress()
    by_block = {}
    for event in answer.get("items", []):
        block_id = ((event.get("extendedProperties") or {}).get("private") or {}).get("roadmap_block")
        if block_id and event.get("status") != "cancelled":
            by_block[block_id] = event
    out = []
    for block in blocks:
        event = by_block.pop(block.id, None)
        if event is None:
            if block.id in known and prog.status(block.id) is None:
                roadmap.record(block, "removed", reason="deleted in Calendar", source="calendar")
            if block.id not in known:
                out.append(block)  # never put in the calendar (setup ran later): keep the schedule's block
            continue
        out.append(_from_event(rm, block, event, prog))
    for block_id, event in by_block.items():  # a block moved here from another day
        original = rm.block(block_id)
        if original is None:
            continue
        start, end = _local(event.get("start")), _local(event.get("end"))
        if start is None or schedule_day_of(start) != d:
            continue
        out.append(_from_event(rm, original, event, prog))
    out.sort(key=lambda b: b.start or datetime.min)
    _days[d] = (time.monotonic(), out)
    return out


def schedule_day_of(moment: datetime) -> date:
    from jarvis.tools.roadmap import schedule_day

    return schedule_day(moment)


def _from_event(rm, block, event: dict, prog):
    from dataclasses import replace

    from jarvis.tools import roadmap

    start, end = _local(event.get("start")), _local(event.get("end"))
    if start and end and (start, end) != (block.start, block.end):
        block = replace(block, start=start, end=end, time=f"{roadmap._clock_text(start)}–{roadmap._clock_text(end)}")
    title = str(event.get("summary", "")).strip()
    status = prog.status(block.id)
    if status == "removed":
        roadmap.clear(block.id)  # it is back in the calendar
        status = None
    if re.match(r"^(✓|✔|☑|\[x\])", title, re.I) and status != "done":
        roadmap.record(block, "done", source="calendar")
    elif re.match(r"^(✗|✘|❌|\[ \])", title) and status != "missed":
        roadmap.record(block, "missed", reason="marked in Calendar", source="calendar")
    return block


def main(argv: list[str]) -> int:
    if argv[:1] != ["setup"]:
        print("Usage: .venv\\Scripts\\python.exe -m jarvis.tools.roadmap_calendar setup")
        return 2
    print(setup())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
