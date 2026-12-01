# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L37-38 def url_path
# L41-46 def calendar_url
# L49-57 def _unfold: iCalendar lines can be folded: a line starting with a space continues t…
# L60-61 def _value
# L64-73 def _time
# L76-99 def parse_events: The events of a Moodle calendar: title, course, when, and a short descr…
# L102-110 def fetch_events
# L113-117 def deadlines: Moodle events from 2 days ago to `days` ahead, soonest first.
# L120-127 def describe
# L130 --- Moodle's app connection: submission status (D93) ---
# L139-140 def token_path
# L143-148 def token
# L151-170 def call: One read-only Moodle web-service call. Raises LookupError with a speaka…
# L176-185 def _submitted
# L188-221 def items: What Moodle expects of the owner: key, course, title, due, and submitte…
# ==== END FILE MAP ====
"""College deadlines from Moodle (moodle.mitaoe.ac.in), read only, through its calendar export (D92).

Moodle can publish a private calendar link (Calendar, Export calendar, "Get calendar URL") with every assignment, quiz
and course event. Jarvis reads that link; it never needs the owner's Moodle password and cannot change anything.
The link holds a private token, so it is kept in ~/.jarvis/moodle_calendar_url.txt, not in the project.
"""

from __future__ import annotations

import html
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx


def url_path() -> Path:
    return Path(os.getenv("JARVIS_HOME") or Path.home() / ".jarvis") / "moodle_calendar_url.txt"


def calendar_url() -> str:
    try:
        url = url_path().read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return url if url.startswith("https://") and "/calendar/export_execute.php" in url else ""


def _unfold(text: str) -> list[str]:
    """iCalendar lines can be folded: a line starting with a space continues the previous one."""
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").split("\n"):
        if raw[:1] in {" ", "\t"} and lines:
            lines[-1] += raw[1:]
        elif raw:
            lines.append(raw)
    return lines


def _value(text: str) -> str:
    return text.replace("\\n", " ").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\").strip()


def _time(value: str) -> datetime | None:
    value = value.strip()
    try:
        if value.endswith("Z"):
            return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).astimezone()
        if "T" in value:
            return datetime.strptime(value, "%Y%m%dT%H%M%S").astimezone()
        return datetime.strptime(value, "%Y%m%d").replace(hour=23, minute=59).astimezone()
    except ValueError:
        return None


def parse_events(ics: str) -> list[dict]:
    """The events of a Moodle calendar: title, course, when, and a short description."""
    events, current = [], None
    for line in _unfold(ics):
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT":
            if current is not None and current.get("when"):
                events.append(current)
            current = None
        elif current is not None and ":" in line:
            key, value = line.split(":", 1)
            name = key.split(";", 1)[0].upper()
            if name == "UID":
                current["uid"] = value.strip()
            elif name == "SUMMARY":
                current["title"] = _value(value)
            elif name == "CATEGORIES":
                current["course"] = _value(value)
            elif name == "DESCRIPTION":
                current["details"] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _value(value)))[:200]
            elif name == "DTSTART":
                current["when"] = _time(value)
    return sorted(events, key=lambda event: event["when"])


def fetch_events() -> list[dict]:
    url = calendar_url()
    if not url:
        raise LookupError("Moodle is not connected yet")
    response = httpx.get(url, timeout=20, follow_redirects=True)
    response.raise_for_status()
    if "BEGIN:VCALENDAR" not in response.text:
        raise LookupError("Moodle did not send a calendar (the link may have been reset)")
    return parse_events(response.text)


def deadlines(days: int = 14, now: datetime | None = None, events: list[dict] | None = None) -> list[dict]:
    """Moodle events from 2 days ago to `days` ahead, soonest first."""
    now = (now or datetime.now()).astimezone()
    events = fetch_events() if events is None else events
    return [event for event in events if now - timedelta(days=2) <= event["when"] <= now + timedelta(days=days)]


def describe(found: list[dict], now: datetime | None = None) -> str:
    now = (now or datetime.now()).astimezone()
    lines = []
    for event in found:
        past = " (already passed)" if event["when"] < now else ""
        course = f"{event['course']}: " if event.get("course") else ""
        lines.append(f"- {course}{event.get('title', '(untitled)')}, {event['when']:%a %d %b %H:%M}{past}")
    return "\n".join(lines)


# --- Moodle's app connection: submission status (D93) -----------------------------------------------------------
# The owner signs in once with tools/setup_moodle.py --login (the password is sent to Moodle and forgotten); Moodle
# answers with a token for its mobile-app service, kept in ~/.jarvis/moodle_token.txt. The token could do anything the
# Moodle app can, so Jarvis only ever calls the read-only functions listed here.

SITE = "https://moodle.mitaoe.ac.in"
READ_ONLY = frozenset({"core_webservice_get_site_info", "mod_assign_get_assignments", "mod_assign_get_submission_status"})


def token_path() -> Path:
    return url_path().with_name("moodle_token.txt")


def token() -> str:
    try:
        value = token_path().read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return value if re.fullmatch(r"[0-9a-f]{32}", value) else ""


def call(function: str, **params) -> dict | list:
    """One read-only Moodle web-service call. Raises LookupError with a speakable reason."""
    if function not in READ_ONLY:
        raise PermissionError(f"{function} is not a read-only Moodle function")
    if not token():
        raise LookupError("Moodle's app connection is not set up")
    data = {"wstoken": token(), "wsfunction": function, "moodlewsrestformat": "json"}
    for key, value in params.items():
        if isinstance(value, (list, tuple)):
            data.update({f"{key}[{index}]": item for index, item in enumerate(value)})
        else:
            data[key] = value
    response = httpx.post(f"{SITE}/webservice/rest/server.php", data=data, timeout=30)
    response.raise_for_status()
    answer = response.json()
    if isinstance(answer, dict) and answer.get("exception"):
        if answer.get("errorcode") in {"invalidtoken", "accessexception"}:
            raise LookupError("the Moodle sign-in has expired; run tools/setup_moodle.py --login again")
        raise LookupError(f"Moodle said: {answer.get('message', answer.get('errorcode'))}")
    return answer


_items_cache: dict[str, tuple[float, list[dict]]] = {}


def _submitted(assign_id: int) -> bool | None:
    try:
        status = call("mod_assign_get_submission_status", assignid=assign_id)
    except LookupError:
        return None
    attempt = status.get("lastattempt") or {}
    for key in ("submission", "teamsubmission"):
        if (attempt.get(key) or {}).get("status") == "submitted":
            return True
    return False if attempt else None


def items(now: datetime | None = None, horizon_days: int = 60) -> list[dict]:
    """What Moodle expects of the owner: key, course, title, due, and submitted (True, False, or None when unknown).
    With the app connection: every assignment, with its submission status for those due between 14 days ago and
    `horizon_days` ahead. Without it: the calendar's events, status unknown."""
    now = (now or datetime.now()).astimezone()
    if not token():
        return [
            {"key": f"event:{event.get('uid') or event.get('title')}", "course": event.get("course", ""),
             "title": re.sub(r"\s+is due$", "", event.get("title", "")), "due": event["when"], "submitted": None}
            for event in fetch_events()
        ]
    cached = _items_cache.get("app")
    if cached and time.monotonic() - cached[0] < 600:  # the briefing, "what's due?" and the watcher share one read
        return cached[1]
    found, relevant = [], []
    started = time.monotonic()
    for course in call("mod_assign_get_assignments").get("courses", []):
        for assignment in course.get("assignments", []):
            due_at = assignment.get("duedate") or 0
            due = datetime.fromtimestamp(due_at, timezone.utc).astimezone() if due_at else None
            entry = {
                "key": f"assign:{assignment['id']}", "course": html.unescape(course.get("shortname") or course.get("fullname", "")),
                "title": html.unescape(assignment.get("name", "(untitled)")), "due": due, "submitted": None,
            }
            found.append(entry)
            if due is not None and now - timedelta(days=14) <= due <= now + timedelta(days=horizon_days):
                relevant.append((entry, assignment["id"]))
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=6) as pool:  # one status call per assignment, side by side (D99)
        for (entry, _id), submitted in zip(relevant, pool.map(lambda pair: _submitted(pair[1]), relevant)):
            entry["submitted"] = submitted
    _items_cache["app"] = (started, found)
    return found
