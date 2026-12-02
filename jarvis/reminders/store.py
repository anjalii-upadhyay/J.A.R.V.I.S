# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L46-47 def is_task
# L59-60 def _now
# L63-65 def _aware: Naive datetimes are local time.
# L68-71 def _db
# L74-77 def _row
# L80-86 def get
# L89-98 def _write: Run one write; returns lastrowid for INSERT, rowcount otherwise.
# L101-108 def add
# L111-117 def list_pending
# L120-122 def _set
# L125-126 def cancel
# L129-142 def next_occurrence
# L145-156 def done: One-off reminders become done; repeating ones move to their next occurr…
# L159-161 def snooze
# L164-166 def due_now
# L169-170 def _words
# L173-187 def find: A reminder by id ("4", "#4", "reminder 4") or the pending one sharing m…
# L190-191 def describe_time
# L206-220 def set_reminder
# L224-232 def list_reminders
# L235-237 def _resolve
# L241-246 def cancel_reminder
# L254-265 def snooze_reminder
# ==== END FILE MAP ====
"""Reminder storage (table `reminders` in the shared SQLite file) and the reminder quick tools.

Due times are stored as ISO 8601 local time with offset ("2026-11-26T18:00:00+05:30").
"""

from __future__ import annotations

import calendar
import re
from datetime import datetime, timedelta

from jarvis.core.store import connect, write_lock
from jarvis.core.tools import quick_tool

REPEATS = ("", "daily", "weekdays", "weekly", "monthly")
# A scheduled task (task mode, D115) is a row whose text starts with this: "task: Morning catch-up" or
# "task: Project check | OpsRabbit". The scheduler starts the task instead of reminding; the reminder tools skip it.
TASK_PREFIX = "task: "


def is_task(item: dict) -> bool:
    return str(item.get("text", "")).startswith(TASK_PREFIX)

_SCHEMA = """CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    due TEXT NOT NULL,
    repeat TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    created TEXT NOT NULL
)"""


def _now() -> datetime:
    return datetime.now().astimezone()


def _aware(moment: datetime) -> datetime:
    """Naive datetimes are local time."""
    return moment if moment.tzinfo else moment.astimezone()


def _db():
    connection = connect()
    connection.execute(_SCHEMA)
    return connection


def _row(row) -> dict:
    item = dict(row)
    item["due_dt"] = datetime.fromisoformat(item["due"])
    return item


def get(reminder_id: int) -> dict | None:
    connection = _db()
    try:
        row = connection.execute("SELECT * FROM reminders WHERE id = ?", (int(reminder_id),)).fetchone()
    finally:
        connection.close()
    return _row(row) if row else None


def _write(sql: str, params: tuple) -> int:
    """Run one write; returns lastrowid for INSERT, rowcount otherwise."""
    with write_lock():
        connection = _db()
        try:
            with connection:
                cursor = connection.execute(sql, params)
            return int(cursor.lastrowid) if sql.lstrip().upper().startswith("INSERT") else cursor.rowcount
        finally:
            connection.close()


def add(text: str, due: datetime, repeat: str = "") -> int:
    repeat = (repeat or "").strip().lower()
    if repeat not in REPEATS:
        raise ValueError("repeat must be '', daily, weekdays, weekly or monthly")
    return _write(
        "INSERT INTO reminders (text, due, repeat, status, created) VALUES (?, ?, ?, 'pending', ?)",
        (text.strip(), _aware(due).isoformat(timespec="seconds"), repeat, _now().isoformat(timespec="seconds")),
    )


def list_pending() -> list[dict]:
    connection = _db()
    try:
        rows = [_row(r) for r in connection.execute("SELECT * FROM reminders WHERE status = 'pending'")]
    finally:
        connection.close()
    return sorted(rows, key=lambda r: r["due_dt"])


def _set(reminder_id: int, **fields) -> bool:
    columns = ", ".join(f"{key} = ?" for key in fields)
    return _write(f"UPDATE reminders SET {columns} WHERE id = ?", (*fields.values(), int(reminder_id))) > 0


def cancel(reminder_id: int) -> bool:
    return _set(reminder_id, status="cancelled")


def next_occurrence(due: datetime, repeat: str) -> datetime:
    if repeat == "daily":
        return due + timedelta(days=1)
    if repeat == "weekdays":
        step = due + timedelta(days=1)
        while step.weekday() >= 5:
            step += timedelta(days=1)
        return step
    if repeat == "weekly":
        return due + timedelta(weeks=1)
    if repeat == "monthly":
        year, month = (due.year + 1, 1) if due.month == 12 else (due.year, due.month + 1)
        return due.replace(year=year, month=month, day=min(due.day, calendar.monthrange(year, month)[1]))
    raise ValueError(f"not a repeat: {repeat!r}")


def done(reminder_id: int, now: datetime | None = None) -> bool:
    """One-off reminders become done; repeating ones move to their next occurrence after now."""
    item = get(reminder_id)
    if item is None:
        return False
    if not item["repeat"]:
        return _set(reminder_id, status="done")
    now = _aware(now or _now())
    due = next_occurrence(item["due_dt"], item["repeat"])
    while due <= now:
        due = next_occurrence(due, item["repeat"])
    return _set(reminder_id, due=due.isoformat(timespec="seconds"), status="pending")


def snooze(reminder_id: int, minutes: float, now: datetime | None = None) -> bool:
    due = _aware(now or _now()) + timedelta(minutes=float(minutes))
    return _set(reminder_id, due=due.isoformat(timespec="seconds"), status="pending")


def due_now(now: datetime | None = None) -> list[dict]:
    now = _aware(now or _now())
    return [item for item in list_pending() if item["due_dt"] <= now]


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def find(query) -> dict | None:
    """A reminder by id ("4", "#4", "reminder 4") or the pending one sharing most words with the query."""
    query = str(query).strip()
    number = re.fullmatch(r"(?:reminder\s*)?#?\s*(\d+)", query, re.IGNORECASE)
    if number:
        return get(int(number.group(1)))
    wanted = _words(query)
    best, best_score = None, 0
    for item in list_pending():
        if is_task(item):
            continue
        score = len(wanted & _words(item["text"]))
        if score > best_score:
            best, best_score = item, score
    return best


def describe_time(moment: datetime) -> str:
    return moment.strftime("%a %d %b %H:%M")


# ---- quick tools for the language model ----


@quick_tool(
    "set_reminder",
    "Set a reminder. Jarvis pops it up on the laptop, pushes it to the phone and says it aloud when it is due.",
    {
        "when": "exact local date-time in ISO 8601, e.g. 2026-11-26T18:00",
        "text": "what to remind about",
        "repeat": "'', daily, weekdays, weekly or monthly",
    },
)
def set_reminder(when: str = "", text: str = "", repeat: str = "") -> str:
    if not str(text).strip():
        return "Error: the reminder text is empty. Ask the user what to remind them about."
    try:
        due = _aware(datetime.fromisoformat(str(when).strip()))
    except ValueError:
        return f"Error: '{when}' is not an ISO 8601 date-time like 2026-11-26T18:00. Work out the exact time and try again."
    if due <= _now():
        return f"Error: {describe_time(due)} is in the past. Ask the user again for the reminder time."
    repeat = (repeat or "").strip().lower()
    if repeat not in REPEATS:
        return "Error: repeat must be '', daily, weekdays, weekly or monthly."
    reminder_id = add(str(text), due, repeat)
    every = f", repeating {repeat}" if repeat else ""
    return f"Reminder {reminder_id} set for {describe_time(due)}{every}: {str(text).strip()}."


@quick_tool("list_reminders", "List the pending reminders with their id numbers.")
def list_reminders() -> str:
    items = [item for item in list_pending() if not is_task(item)]  # scheduled tasks have their own list
    if not items:
        return "No pending reminders."
    lines = []
    for item in items:
        every = f" (repeats {item['repeat']})" if item["repeat"] else ""
        lines.append(f"{item['id']}: {describe_time(item['due_dt'])}{every} - {item['text']}")
    return "\n".join(lines)


def _resolve(which) -> dict | None:
    item = find(which)
    return item if item and item["status"] == "pending" and not is_task(item) else None


@quick_tool("cancel_reminder", "Cancel a pending reminder.", {"which": "id number or words"})
def cancel_reminder(which="") -> str:
    item = _resolve(which)
    if item is None:
        return f"No pending reminder matches '{which}'. Use list_reminders to see them."
    cancel(item["id"])
    return f"Reminder {item['id']} cancelled: {item['text']}."


@quick_tool(
    "snooze_reminder",
    "Push a pending reminder later by some minutes from now.",
    {"which": "id number or words", "minutes": "minutes from now, default 10"},
)
def snooze_reminder(which="", minutes=10) -> str:
    item = _resolve(which)
    if item is None:
        return f"No pending reminder matches '{which}'. Use list_reminders to see them."
    try:
        minutes = float(minutes or 10)
    except (TypeError, ValueError):
        return "Error: minutes must be a number."
    if minutes <= 0:
        return "Error: minutes must be more than zero."
    snooze(item["id"], minutes)
    return f"Reminder {item['id']} snoozed to {describe_time(get(item['id'])['due_dt'])}: {item['text']}."
