# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L123-124 def _off
# L127 --- the data file ---
# L129-130 def data_dir
# L133-134 def data_path
# L138-160 class Block
#   L149-150 id
#   L153-160 span: Spoken form of the time: "9:45 to 11:15 pm", "11:15 pm to 12:15 am".
# L163-164 def _clock_text
# L170-189 def parse_time: The page's time strings ("8:00–9:30 am", "11:15 pm–12:15 am", "7:00 am"…
# L192-311 class Roadmap: The schedule and the journey from the data file, and the page's calcula…
#   L195-217 __init__
#   L220-221 is_last_sunday
#   L223-224 alternate_week
#   L226-234 flags
#   L236-237 in_range
#   L239-262 blocks_for
#   L264-268 _make
#   L270-281 _extra_applies: An extra block (D123: e.g. the Lease module once agreed): one date, or…
#   L283-284 tasks_for
#   L286-291 block
#   L293-298 wake
#   L300-301 track_name
#   L303-305 short_name: "DSA (C++)" → "DSA"; "ML via lead-scoring model" → "ML".
#   L307-308 topics
#   L310-311 is_ongoing
# L317-332 def load: The owner's roadmap, or None without a (readable) data file. Re-read wh…
# L335 --- progress (Jarvis is the tracker) ---
# L337-345 def _db
# L349-358 class Progress
#   L353-355 status
#   L357-358 done
# L361-368 def progress
# L371-382 def record
# L385-391 def clear
# L394-404 def set_topic
# L407-412 def logged
# L415-424 def log_once: Note that `key` (a morning message, a nudge, a review) happened; False…
# L427-437 def meta
# L440 --- the page's backlog and pace ---
# L443-453 class Analysis
# L456-457 def schedule_day
# L460-576 def analyse
# L579 --- a day's blocks (Calendar first, when set up) ---
# L581-592 def day_tasks: The task blocks of a day: the schedule, or what the Roadmap calendar ho…
# L595 --- words ---
# L597-600 def hours_text
# L603-604 def day_text
# L607-619 def behind_line: 'You're 4.5 h behind on DSA and 2 h on CS fundamentals.' or ''
# L622-649 def makeup_plan: Exactly where to make up the backlog in the next days: the make-up wind…
# L652-662 def _decision_after
# L665-667 def current_stop
# L670-680 def decision_line
# L683 --- the quick tools ---
# L685-689 def _need
# L692-717 def resolve_day
# L724-725 def _words
# L728-762 def match_blocks: The block(s) the owner means: "done with DSA", "finished the workout",…
# L765-773 def _topic_key
# L776-787 def _after_marking: Close the day's review when every block is marked; the backlog in a lin…
# L790-796 def _mark_calendar
# L805-836 def roadmap_today
# L847-889 def roadmap_done
# L899-918 def roadmap_missed
# L926-960 def roadmap_status
# L969-1018 def roadmap_plan
# L1021 --- the coach ---
# L1023-1038 def laptop_in_use: Has someone touched the keyboard or mouse in the last few minutes?
# L1041-1072 def morning_text: Today's blocks, yesterday's misses (an unreviewed day's blocks count as…
# L1075-1093 def briefing_line: One line for the spoken morning briefing (proactive.py), or ''.
# L1096-1099 def review_day: When the day's review is due: the end of its last task block.
# L1102-1143 def check: The coach's alerts due now (each sent once, remembered in roadmap_log).
# L1146-1159 def open_review: A review that was started and still has unmarked blocks (today's, or la…
# L1162-1173 def _context
# L1179-1219 class Coach: One background thread: the morning plan, block nudges and the evening r…
#   L1182-1185 __init__
#   L1187-1193 start
#   L1195-1196 stop
#   L1198-1202 _run
#   L1204-1219 tick
# ==== END FILE MAP ====
"""The roadmap coach (D123): the owner's daily study schedule and journey, and Jarvis keeping them to it, strictly.

The owner's roadmap (their "route to June 2027" page) is personal, so it lives outside the repo, in
~/.jarvis/roadmap/roadmap.json: the schedule (tracks with ordered topics and hour budgets, one block list per weekday
with conditions for pitch Saturdays, light last Sundays and alternate-week blocks), the Google Calendar colours, and
the journey (stops, decisions with dates and moves). This module is only the engine, a faithful port of the page's
schedule script: the same blocks, ids (`<date>_<slot>`), hours, topic order, backlog, pace and projected finish.

Progress is Jarvis's own: SQLite tables roadmap_blocks (done, missed with the reason, removed in Calendar),
roadmap_topics (finished early) and roadmap_log (what the coach sent). The page's ticks live in claude.ai, which Jarvis
cannot reach; Claude Code copies them in with tools/sync_roadmap_ticks.py (source "page"). Only ticked or marked
blocks count as done (D124): `tracking_from` is the schedule start, so every other past block is backlog.

The coach (one thread, `Coach`): the morning plan to the phone at the day's wake time, a nudge at the start of each
task block (spoken too when the laptop is in use), and the review at the end of the day's last block. When the Roadmap
calendar is set up (roadmap_calendar.py), a day's blocks follow what is in Calendar.
"""

from __future__ import annotations

import json
import os
import re
import threading
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from jarvis.core import store
from jarvis.core.tools import context_hooks, quick_tool

DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAY_START_HOUR = 4  # until 4 am it is still the previous day: the weekday plan ends at 00:15
NUDGE_WINDOW = timedelta(minutes=10)  # a block's nudge is only sent this close to its start
MORNING_WINDOW = timedelta(hours=4)  # Jarvis started late: the morning plan still goes out within this
IDLE_IN_USE_SECONDS = 300

clock: Callable[[], datetime] = datetime.now  # tests set a fixed clock


def _off(name: str, default: str = "on") -> bool:
    return os.getenv(name, default).strip().lower() in {"0", "off", "no", "false"}


# --- the data file --------------------------------------------------------------------------------------------------

def data_dir() -> Path:
    return store.home() / "roadmap"


def data_path() -> Path:
    return data_dir() / "roadmap.json"


@dataclass(frozen=True)
class Block:
    day: date
    time: str
    label: str
    track: str | None = None  # None: a routine block (AAIC, dinner, sleep), never tracked
    hours: float = 0.0
    slot: str | None = None
    start: datetime | None = None
    end: datetime | None = None

    @property
    def id(self) -> str | None:
        return f"{self.day.isoformat()}_{self.slot}" if self.track else None

    @property
    def span(self) -> str:
        """Spoken form of the time: "9:45 to 11:15 pm", "11:15 pm to 12:15 am"."""
        if self.start and self.end:
            first, last = _clock_text(self.start), _clock_text(self.end)
            if first[-2:] == last[-2:]:
                first = first[:-3]
            return f"{first} to {last}"
        return self.time


def _clock_text(moment: datetime) -> str:
    return f"{moment.hour % 12 or 12}:{moment.minute:02d} {'am' if moment.hour < 12 else 'pm'}"


_TIME = r"(\d{1,2}):(\d{2})\s*(am|pm)?"


def parse_time(text: str, day: date) -> tuple[datetime | None, datetime | None]:
    """The page's time strings ("8:00–9:30 am", "11:15 pm–12:15 am", "7:00 am") as datetimes on `day`."""
    found = re.fullmatch(rf"\s*{_TIME}\s*(?:[–—-]\s*{_TIME})?\s*", text.strip().lower())
    if not found:
        return None, None
    h1, m1, s1, h2, m2, s2 = found.groups()

    def at(hour: str, minute: str, suffix: str | None) -> datetime:
        value = int(hour) % 12 + (12 if suffix == "pm" else 0)
        return datetime.combine(day, datetime.min.time()).replace(hour=value, minute=int(minute))

    if h2 is None:
        return (at(h1, m1, s1), None) if s1 else (None, None)
    end = at(h2, m2, s2)
    start = at(h1, m1, s1 or s2)
    if s1 is None and start > end and s2 == "pm":  # "11:00–12:30 pm" starts in the morning
        start = at(h1, m1, "am")
    if end <= start:
        end += timedelta(days=1)  # "11:15 pm–12:15 am" ends after midnight
    return start, end


class Roadmap:
    """The schedule and the journey from the data file, and the page's calculations on them."""

    def __init__(self, data: dict):
        self.data = data
        schedule = data["schedule"]
        self.start = date.fromisoformat(schedule["start"])
        self.end = date.fromisoformat(schedule["end"])
        self.target = date.fromisoformat(schedule.get("target") or schedule["end"])
        self.tracking_from = date.fromisoformat(data.get("tracking_from") or schedule["start"])
        self.pitch = set(schedule.get("pitch_saturdays", []))
        base = schedule.get("alternate_base")
        self.alternate_base = date.fromisoformat(base) if base else self.start
        self.tracks: dict[str, dict] = schedule["tracks"]
        self.days_spec: dict[str, dict] = schedule["days"]
        self.makeup: list[dict] = schedule.get("makeup", [])
        self.extra_blocks: list[dict] = [b for b in schedule.get("extra_blocks", []) if isinstance(b, dict) and b.get("time")]
        self.calendar: dict = data.get("calendar", {})
        self.journey: dict = data.get("journey", {})
        self.days = [self.start + timedelta(days=n) for n in range((self.end - self.start).days + 1)]
        self._blocks: dict[date, list[Block]] = {}
        self.planned_weekly = {}
        weeks = len(self.days) / 7
        for track in self.tracks:
            total = sum(b.hours for d in self.days for b in self.tasks_for(d) if b.track == track)
            self.planned_weekly[track] = total / weeks if weeks else 0

    # the page's blocksFor(d)
    def is_last_sunday(self, d: date) -> bool:
        return d.weekday() == 6 and (d + timedelta(days=7)).month != d.month

    def alternate_week(self, d: date) -> bool:
        return ((d - self.alternate_base).days // 7) % 2 == 0

    def flags(self, d: date) -> set[str]:
        flags = set()
        if d.isoformat() in self.pitch:
            flags.add("pitch")
        if self.is_last_sunday(d):
            flags.add("light")
        if self.alternate_week(d):
            flags.add("alternate")
        return flags

    def in_range(self, d: date) -> bool:
        return self.start <= d <= self.end

    def blocks_for(self, d: date) -> list[Block]:
        if d in self._blocks:
            return self._blocks[d]
        spec = self.days_spec.get(DAY_KEYS[d.weekday()], {})
        flags = self.flags(d)
        out = []
        for raw in spec.get("blocks", []):
            conditions = raw.get("if", [])
            if isinstance(conditions, str):
                conditions = [conditions]
            if not all((c[1:] not in flags) if c.startswith("!") else (c in flags) for c in conditions):
                continue
            out.append(self._make(d, raw))
        extras = [raw for raw in self.extra_blocks if self._extra_applies(raw, d)]
        if extras:
            for raw in extras:  # "remove" drops generated blocks (by slot or routine label); a same slot replaces
                gone = {str(x).lower() for x in raw.get("remove", [])}
                out = [b for b in out if (b.slot or "").lower() not in gone and b.label.lower() not in gone]
            for n, raw in enumerate(extras):
                block = self._make(d, {**raw, "slot": raw.get("slot") or f"{raw.get('track', 'extra')}{n + 1}"})
                out = [b for b in out if not (block.slot and b.slot == block.slot)] + [block]
            out.sort(key=lambda b: (b.start is None, b.start or datetime.min))
        self._blocks[d] = out
        return out

    def _make(self, d: date, raw: dict) -> Block:
        start, end = parse_time(raw["time"], d)
        track = raw.get("track")
        return Block(d, raw["time"], raw["label"], track, float(raw.get("hours", 0)) if track else 0.0,
                     raw.get("slot") if track else None, start, end)

    def _extra_applies(self, raw: dict, d: date) -> bool:
        """An extra block (D123: e.g. the Lease module once agreed): one date, or weekdays between from and until."""
        try:
            if raw.get("date"):
                return date.fromisoformat(raw["date"]) == d
            if DAY_KEYS[d.weekday()] not in raw.get("days", []):
                return False
            if raw.get("from") and d < date.fromisoformat(raw["from"]):
                return False
            return not (raw.get("until") and d > date.fromisoformat(raw["until"]))
        except (ValueError, TypeError):
            return False

    def tasks_for(self, d: date) -> list[Block]:
        return [b for b in self.blocks_for(d) if b.track] if self.in_range(d) else []

    def block(self, block_id: str) -> Block | None:
        try:
            d = date.fromisoformat(block_id.split("_", 1)[0])
        except ValueError:
            return None
        return next((b for b in self.tasks_for(d) if b.id == block_id), None)

    def wake(self, d: date) -> datetime | None:
        text = self.days_spec.get(DAY_KEYS[d.weekday()], {}).get("wake")
        if not text:
            return None
        hour, minute = (int(x) for x in text.split(":"))
        return datetime.combine(d, datetime.min.time()).replace(hour=hour, minute=minute)

    def track_name(self, track: str) -> str:
        return self.tracks.get(track, {}).get("name", track)

    def short_name(self, track: str) -> str:
        """"DSA (C++)" → "DSA"; "ML via lead-scoring model" → "ML"."""
        return re.split(r"\s*\(| via ", self.track_name(track))[0]

    def topics(self, track: str) -> list[tuple[str, float]]:
        return [(name, float(hours)) for name, hours in self.tracks.get(track, {}).get("topics", [])]

    def is_ongoing(self, track: str) -> bool:
        return bool(self.tracks.get(track, {}).get("ongoing"))


_cache: dict = {}


def load(path: Path | None = None) -> Roadmap | None:
    """The owner's roadmap, or None without a (readable) data file. Re-read when the file changes."""
    path = path or data_path()
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return None
    if _cache.get("key") == (str(path), mtime):
        return _cache["roadmap"]
    try:
        roadmap = Roadmap(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Jarvis: the roadmap file could not be read ({error}).")
        return None
    _cache.update(key=(str(path), mtime), roadmap=roadmap)
    return roadmap


# --- progress (Jarvis is the tracker) ------------------------------------------------------------------------------

def _db():
    connection = store.connect()
    connection.execute(
        "CREATE TABLE IF NOT EXISTS roadmap_blocks (id TEXT PRIMARY KEY, day TEXT NOT NULL, track TEXT NOT NULL,"
        " hours REAL NOT NULL, status TEXT NOT NULL, reason TEXT, topic TEXT, source TEXT, at TEXT NOT NULL)")
    connection.execute("CREATE TABLE IF NOT EXISTS roadmap_topics (key TEXT PRIMARY KEY, at TEXT NOT NULL)")
    connection.execute("CREATE TABLE IF NOT EXISTS roadmap_log (key TEXT PRIMARY KEY, at TEXT NOT NULL)")
    connection.execute("CREATE TABLE IF NOT EXISTS roadmap_meta (key TEXT PRIMARY KEY, value TEXT)")
    return connection


@dataclass
class Progress:
    blocks: dict[str, dict]  # block id -> row (status done / missed / removed)
    topics: set[str]  # "dsa:0" finished early

    def status(self, block_id: str | None) -> str | None:
        row = self.blocks.get(block_id or "")
        return row["status"] if row else None

    def done(self, block_id: str | None) -> bool:
        return self.status(block_id) == "done"


def progress() -> Progress:
    connection = _db()
    try:
        rows = {row["id"]: dict(row) for row in connection.execute("SELECT * FROM roadmap_blocks")}
        topics = {row["key"] for row in connection.execute("SELECT key FROM roadmap_topics")}
    finally:
        connection.close()
    return Progress(rows, topics)


def record(block: Block, status: str, reason: str = "", topic: str | None = None, source: str = "voice",
           hours: float | None = None) -> None:
    connection = _db()
    try:
        with store.write_lock(), connection:
            connection.execute(
                "INSERT OR REPLACE INTO roadmap_blocks (id, day, track, hours, status, reason, topic, source, at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (block.id, block.day.isoformat(), block.track, block.hours if hours is None else hours, status,
                 reason or None, topic, source, clock().isoformat(timespec="seconds")))
    finally:
        connection.close()


def clear(block_id: str) -> None:
    connection = _db()
    try:
        with store.write_lock(), connection:
            connection.execute("DELETE FROM roadmap_blocks WHERE id = ?", (block_id,))
    finally:
        connection.close()


def set_topic(key: str, complete: bool = True) -> None:
    connection = _db()
    try:
        with store.write_lock(), connection:
            if complete:
                connection.execute("INSERT OR REPLACE INTO roadmap_topics (key, at) VALUES (?, ?)",
                                   (key, clock().isoformat(timespec="seconds")))
            else:
                connection.execute("DELETE FROM roadmap_topics WHERE key = ?", (key,))
    finally:
        connection.close()


def logged(key: str) -> bool:
    connection = _db()
    try:
        return connection.execute("SELECT 1 FROM roadmap_log WHERE key = ?", (key,)).fetchone() is not None
    finally:
        connection.close()


def log_once(key: str) -> bool:
    """Note that `key` (a morning message, a nudge, a review) happened; False if it already had."""
    connection = _db()
    try:
        with store.write_lock(), connection:
            cursor = connection.execute("INSERT OR IGNORE INTO roadmap_log (key, at) VALUES (?, ?)",
                                        (key, clock().isoformat(timespec="seconds")))
            return cursor.rowcount == 1
    finally:
        connection.close()


def meta(key: str, value: str | None = None) -> str | None:
    connection = _db()
    try:
        if value is not None:
            with store.write_lock(), connection:
                connection.execute("INSERT OR REPLACE INTO roadmap_meta (key, value) VALUES (?, ?)", (key, value))
            return value
        row = connection.execute("SELECT value FROM roadmap_meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None
    finally:
        connection.close()


# --- the page's backlog and pace -----------------------------------------------------------------------------------

@dataclass
class Analysis:
    labels: dict[str, str | None]  # future block id -> the topic it works on (pace 1, like the page)
    missed: list[Block]  # past task blocks not done (oldest first), since tracking_from
    behind: dict[str, float]  # study hours missed per track (workouts are counted apart)
    workouts_missed: int
    ratios: dict[str, float]  # pace over the last 14 days, 0.15..1
    finish: dict[str, object]  # per track: a date, "done"
    prep_finish: date | None  # at the recent pace (None: every prep track done)
    plan_finish: date | None  # following the plan from today
    baseline: date | None  # the plan as first written
    remaining: dict[str, list[float]]


def schedule_day(now: datetime) -> date:
    return (now - timedelta(hours=DAY_START_HOUR)).date()


def analyse(rm: Roadmap, today: date, prog: Progress) -> Analysis:
    days = rm.days
    today_idx = (today - rm.start).days
    clamped = max(0, min(len(days) - 1, today_idx))
    track_from = max(0, (rm.tracking_from - rm.start).days)

    def counted(b: Block) -> bool:
        return prog.status(b.id) != "removed"

    # Before tracking_from Jarvis did not watch: a block nobody marked is assumed done (the page tracked it), so the
    # projection starts on plan; one the owner says they missed counts as missed.
    assumed = [b for d in days[:min(track_from, len(days))] for b in rm.tasks_for(d) if prog.status(b.id) is None]

    def hours_done(track: str) -> float:
        marked = sum(float(row["hours"]) for row in prog.blocks.values() if row["status"] == "done" and row["track"] == track)
        return marked + sum(b.hours for b in assumed if b.track == track)

    def remaining(track: str) -> list[float]:
        pool = hours_done(track)
        out = []
        for i, (_name, hours) in enumerate(rm.topics(track)):
            used = min(pool, hours)
            pool -= used
            out.append(0.0 if f"{track}:{i}" in prog.topics else hours - used)
        return out

    def future(track: str) -> list[Block]:
        return [b for d in days[clamped:] for b in rm.tasks_for(d)
                if b.track == track and not prog.done(b.id) and counted(b)]

    def pace(track: str) -> float:
        to = min(today_idx, len(days))
        start = max(0, to - 14, track_from)
        planned = done = 0.0
        for d in days[start:max(start, to)]:
            for b in rm.tasks_for(d):
                if b.track == track and counted(b):
                    planned += b.hours
                    if prog.done(b.id):
                        done += b.hours
        if planned < 1:
            return 1.0
        return max(0.15, min(1.0, done / planned))

    def simulate(track, rems, blocks, ratio, labels=None):
        rems = list(rems)
        topics = rm.topics(track)
        dates: list[object] = ["done" if r <= 1e-9 else None for r in rems]
        i = next((n for n, r in enumerate(rems) if r > 1e-9), -1)
        for b in blocks:
            if i < 0:
                if labels is not None:
                    labels[b.id] = None
                continue
            if labels is not None:
                labels[b.id] = topics[i][0]
            h = b.hours * ratio
            while h > 1e-9 and i >= 0:
                take = min(h, rems[i])
                rems[i] -= take
                h -= take
                if rems[i] <= 1e-9:
                    dates[i] = b.day
                    i = next((n for n, r in enumerate(rems) if r > 1e-9), -1)
        if i >= 0:
            weekly = max(0.25, rm.planned_weekly.get(track, 0) * ratio)
            cursor = rm.end
            for j in range(i, len(rems)):
                if rems[j] <= 1e-9:
                    continue
                cursor = cursor + timedelta(days=-(-rems[j] / weekly * 7 // 1))
                dates[j] = cursor
        return dates

    def last_date(values):
        found = [v for v in values if isinstance(v, date)]
        return max(found) if found else None

    labels: dict[str, str | None] = {}
    ratios, finish, rems_by = {}, {}, {}
    baseline = plan_finish = prep_finish = None
    all_done = True
    for track, spec in rm.tracks.items():
        if spec.get("ongoing"):
            continue
        full = [h for _n, h in rm.topics(track)]
        every = [b for d in days for b in rm.tasks_for(d) if b.track == track]
        base = simulate(track, full, every, 1)[-1] if full else None
        rems = remaining(track)
        rems_by[track] = rems
        upcoming = future(track)
        plain = simulate(track, rems, upcoming, 1, labels)
        ratios[track] = pace(track)
        projected = simulate(track, rems, upcoming, ratios[track])
        finish[track] = "done" if all(v == "done" for v in projected) else last_date(projected)
        if spec.get("prep"):
            if isinstance(base, date) and (baseline is None or base > baseline):
                baseline = base
            if all(v == "done" for v in plain):
                continue
            all_done = False
            f = last_date(plain)
            if f and (plan_finish is None or f > plan_finish):
                plan_finish = f
            p = finish[track]
            if isinstance(p, date) and (prep_finish is None or p > prep_finish):
                prep_finish = p
    if all_done:
        plan_finish = prep_finish = None
    missed = [b for d in days[:max(0, min(today_idx, len(days)))] for b in rm.tasks_for(d)
              if (prog.status(b.id) == "missed") or (d >= rm.tracking_from and prog.status(b.id) is None)]
    behind: dict[str, float] = {}
    for b in missed:
        if b.track != "workout":
            behind[b.track] = behind.get(b.track, 0) + b.hours
    return Analysis(labels, missed, behind, sum(1 for b in missed if b.track == "workout"), ratios, finish,
                    prep_finish, plan_finish, baseline, rems_by)


# --- a day's blocks (Calendar first, when set up) ------------------------------------------------------------------

def day_tasks(rm: Roadmap, d: date) -> list[Block]:
    """The task blocks of a day: the schedule, or what the Roadmap calendar holds when it is set up (moved times,
    deleted blocks, ✓ / ✗ marked there). Removed blocks are left out."""
    blocks = rm.tasks_for(d)
    try:
        from jarvis.tools import roadmap_calendar

        blocks = roadmap_calendar.overlay(rm, d, blocks)
    except Exception as error:
        print(f"Jarvis: the Roadmap calendar could not be read ({error}).")
    prog = progress()
    return [b for b in blocks if prog.status(b.id) != "removed"]


# --- words ---------------------------------------------------------------------------------------------------------

def hours_text(hours: float) -> str:
    if hours < 1:
        return f"{round(hours * 60)} min"
    return f"{hours:g} h" if hours == round(hours, 1) else f"{hours:.1f} h"


def day_text(d: date) -> str:
    return f"{d:%a} {d.day} {d:%b}"


def behind_line(rm: Roadmap, a: Analysis) -> str:
    """'You're 4.5 h behind on DSA and 2 h on CS fundamentals.' or ''"""
    if not a.behind and not a.workouts_missed:
        return ""
    parts = [f"{hours_text(h)} on {rm.short_name(t)}" for t, h in sorted(a.behind.items(), key=lambda kv: -kv[1])]
    line = ""
    if parts:
        parts[0] = parts[0].replace(" on ", " behind on ", 1)
        joined = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
        line = f"You're {joined}."
    if a.workouts_missed:
        line += f" {a.workouts_missed} workout{'s' if a.workouts_missed != 1 else ''} missed."
    return line.strip()


def makeup_plan(rm: Roadmap, a: Analysis, now: datetime, count: int = 3) -> list[str]:
    """Exactly where to make up the backlog in the next days: the make-up windows from the data file, biggest
    backlog first."""
    owed = sorted(((t, h) for t, h in a.behind.items() if h > 0), key=lambda kv: -kv[1])
    if not owed:
        return []
    out = []
    owed = [list(item) for item in owed]
    today = schedule_day(now)
    for n in range(0, 8):
        d = today + timedelta(days=n)
        for window in rm.makeup:
            if window.get("day") != DAY_KEYS[d.weekday()]:
                continue
            start, _end = parse_time(window.get("time", ""), d)
            if start is not None and start <= now:
                continue
            if not owed:
                return out
            track, hours = owed[0]
            give = min(hours, float(window.get("hours", 1)))
            out.append(f"{day_text(d)} {window['time']}: {rm.short_name(track)} ({hours_text(give)})")
            owed[0][1] -= give
            if owed[0][1] <= 1e-9:
                owed.pop(0)
            if len(out) >= count:
                return out
    return out


def _decision_after(rm: Roadmap, stop_id: str) -> dict | None:
    stops = rm.journey.get("stops", {})
    stop = stops.get(stop_id)
    if not stop:
        return None
    if stop.get("kind") == "decision":
        return {"id": stop_id, **stop}
    for nxt in stop.get("next", []):
        if stops.get(nxt, {}).get("kind") == "decision":
            return {"id": nxt, **stops[nxt]}
    return None


def current_stop(rm: Roadmap) -> str:
    stop = meta("journey_stop")
    return stop if stop in rm.journey.get("stops", {}) else rm.journey.get("start", "")


def decision_line(rm: Roadmap, today: date) -> str:
    decision = _decision_after(rm, current_stop(rm))
    if not decision:
        return ""
    when = decision.get("date")
    left = ""
    if when:
        days = (date.fromisoformat(when) - today).days
        left = f"in {days} days" if days > 1 else ("tomorrow" if days == 1 else ("today" if days == 0 else f"{-days} days ago: tell me how it went"))
    question = decision.get("question", "")
    return f"{decision['t']} ({decision.get('s', '')}) {left}".strip() + (f": {question}" if question else ".")


# --- the quick tools -----------------------------------------------------------------------------------------------

def _need() -> Roadmap:
    rm = load()
    if rm is None:
        raise LookupError(f"No roadmap yet: the file {data_path()} is missing.")
    return rm


def resolve_day(text: str, now: datetime) -> date:
    today = schedule_day(now)
    words = str(text or "").strip().lower()
    if words in {"", "today", "tonight", "now"}:
        return today
    if words in {"yesterday", "last night"}:
        return today - timedelta(days=1)
    if words == "tomorrow":
        return today + timedelta(days=1)
    try:
        return date.fromisoformat(words)
    except ValueError:
        pass
    for n, name in enumerate(["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]):
        if words.startswith(name[:3]):
            return today - timedelta(days=(today.weekday() - n) % 7)
    for pattern in ("%d %b", "%d %B", "%b %d", "%B %d"):
        try:
            parsed = datetime.strptime(words.title(), pattern).date()
            guess = parsed.replace(year=today.year)
            if guess > today + timedelta(days=180):
                guess = guess.replace(year=today.year - 1)
            return guess
        except ValueError:
            continue
    return today


_STOP_WORDS = {"the", "and", "with", "done", "did", "finished", "finish", "complete", "completed", "my", "for", "was",
               "practice", "i", "of", "a", "an", "today", "block", "session", "it", "that", "just", "all", "not"}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9+]+", text.lower()) if len(w) > 1 and w not in _STOP_WORDS}


def match_blocks(rm: Roadmap, what: str, blocks: list[Block], now: datetime, prog: Progress) -> list[Block]:
    """The block(s) the owner means: "done with DSA", "finished the workout", "the 9:45 one", "everything"."""
    text = str(what or "").lower().strip()
    if not blocks:
        return []
    if re.search(r"\b(everything|all of (it|them)|all blocks|whole day|every block|all)\b", text):
        return list(blocks)
    exact = [b for b in blocks if text in {b.id, b.slot}]
    if exact:
        return exact[:1]
    words = _words(text)
    scored = []
    for b in blocks:
        score = 0
        for alias in rm.tracks.get(b.track, {}).get("aliases", []) + [b.track]:
            if re.search(rf"(?<![a-z]){re.escape(alias.lower())}(?![a-z])", text):
                score += 3
                break
        score += len(words & _words(b.label))
        if b.slot == "commute" and re.search(r"\b(commute|video|videos|train|bus|cab|morning|way to)\b", text):
            score += 2
        if b.start and re.search(rf"\b{b.start.hour % 12 or 12}[:. ]?{b.start.minute:02d}\b", text):
            score += 4
        if score:
            scored.append((score, b))
    if not scored:
        return []
    best = max(s for s, _b in scored)
    tied = [b for s, b in scored if s == best]
    if len(tied) > 1:
        unmarked = [b for b in tied if prog.status(b.id) is None]
        tied = unmarked or tied
        started = [b for b in tied if b.start and b.start <= now]
        tied = [max(started, key=lambda b: b.start)] if started else [min(tied, key=lambda b: b.start or now)]
    return tied[:1]


def _topic_key(rm: Roadmap, words: str) -> tuple[str, int, str] | None:
    wanted = _words(words)
    best = None
    for track in rm.tracks:
        for i, (name, _h) in enumerate(rm.topics(track)):
            score = len(wanted & _words(name))
            if score and (best is None or score > best[0]):
                best = (score, track, i, name)
    return (best[1], best[2], best[3]) if best else None


def _after_marking(rm: Roadmap, d: date, now: datetime) -> str:
    """Close the day's review when every block is marked; the backlog in a line."""
    prog = progress()
    left = [b for b in day_tasks(rm, d) if prog.status(b.id) is None]
    note = ""
    if logged(f"review:{d.isoformat()}") and not left and log_once(f"reviewed:{d.isoformat()}"):
        note = " Review complete for " + day_text(d) + "."
    elif left and logged(f"review:{d.isoformat()}"):
        note = " Still to review: " + "; ".join(f"{b.label} ({b.time})" for b in left) + "."
    a = analyse(rm, schedule_day(now), prog)
    line = behind_line(rm, a)
    return note + (" " + line if line else " No backlog.")


def _mark_calendar(rm: Roadmap, block: Block, status: str, reason: str = "") -> None:
    try:
        from jarvis.tools import roadmap_calendar

        roadmap_calendar.mark(rm, block, status, reason)
    except Exception as error:
        print(f"Jarvis: could not mark the Roadmap calendar ({error}).")


@quick_tool(
    "roadmap_today",
    "The owner's roadmap blocks for today (or a given day) with done/missed status, and what is on now or next. "
    "Use for 'what's on my plan today', 'what should I be doing now', 'what's next'.",
    {"day": "today (default), yesterday, tomorrow, a weekday or a date"},
)
def roadmap_today(day: str = "") -> str:
    rm = _need()
    now = clock()
    d = resolve_day(day, now)
    if not rm.in_range(d):
        return f"{day_text(d)} is outside the roadmap ({day_text(rm.start)} to {day_text(rm.end)})."
    prog = progress()
    tasks = day_tasks(rm, d)
    routine = [b for b in rm.blocks_for(d) if not b.track]
    if not tasks:
        return f"{day_text(d)}: no task blocks ({'; '.join(b.label for b in routine) or 'day off'})."
    labels = analyse(rm, schedule_day(now), prog).labels
    lines = [f"Roadmap for {day_text(d)} (data):"]
    for b in tasks:
        row = prog.blocks.get(b.id)
        status = {"done": "DONE", "missed": "MISSED"}.get(row["status"], "") if row else ""
        if row and row.get("reason"):
            status += f" ({row['reason']})"
        topic = (row or {}).get("topic") or (None if rm.is_ongoing(b.track) else labels.get(b.id))
        detail = f" · {topic}" if topic else ""
        lines.append(f"- {b.time}: {b.label} [{rm.short_name(b.track)}, {hours_text(b.hours)}{detail}]"
                     + (f" {status}" if status else ""))
    if d == schedule_day(now):
        current = next((b for b in tasks if b.start and b.end and b.start <= now < b.end), None)
        upcoming = next((b for b in tasks if b.start and b.start > now), None)
        if current:
            lines.append(f"Now: {current.label} until {_clock_text(current.end)}.")
        if upcoming:
            lines.append(f"Next: {upcoming.label} at {_clock_text(upcoming.start)}.")
        if not current and not upcoming:
            lines.append("No more blocks today.")
    return "\n".join(lines)


@quick_tool(
    "roadmap_done",
    "Mark a roadmap block done from what the owner says ('done with DSA', 'finished the workout', 'I did the RHYS "
    "build'), or a topic complete. day='yesterday' during the review; what='everything' with day='before today' "
    "marks every unmarked past block done.",
    {"what": "the owner's words for the block, or 'everything'", "day": "today (default), yesterday, a date, or 'before today'",
     "topic": "a topic they finished, e.g. 'Arrays and strings'", "hours": "only if they did less than the block"},
)
def roadmap_done(what: str = "", day: str = "", topic: str = "", hours: str = "") -> str:
    rm = _need()
    now = clock()
    out = []
    if topic:
        found = _topic_key(rm, topic)
        if not found:
            return f"No roadmap topic matches '{topic}'."
        set_topic(f"{found[0]}:{found[1]}")
        out.append(f"Topic complete: {found[2]} ({rm.short_name(found[0])}).")
        if not what:
            a = analyse(rm, schedule_day(now), progress())
            return " ".join(out) + (" " + behind_line(rm, a) if behind_line(rm, a) else "")
    prog = progress()
    today = schedule_day(now)
    if re.search(r"before|so far|until|up to|till", str(day or "").lower()):
        marked = 0
        for d in rm.days:
            if d >= today:
                break
            for b in rm.tasks_for(d):
                if prog.status(b.id) is None:
                    record(b, "done", source="bulk")
                    marked += 1
        return f"Marked {marked} earlier blocks done (everything unmarked before {day_text(today)})." + _after_marking(rm, today, now)
    d = resolve_day(day, now)
    tasks = day_tasks(rm, d)
    chosen = match_blocks(rm, what, tasks, now, prog)
    if not chosen:
        names = "; ".join(f"{b.label} ({b.time})" for b in tasks) or "none, it's a day off"
        return f"No block on {day_text(d)} matches '{what}'. That day's blocks: {names}."
    labels = analyse(rm, today, prog).labels
    try:
        partial = float(hours) if str(hours).strip() else None
    except ValueError:
        partial = None
    for b in chosen:
        topic_label = None if rm.is_ongoing(b.track) else (labels.get(b.id) or (prog.blocks.get(b.id) or {}).get("topic"))
        record(b, "done", topic=topic_label, hours=min(partial, b.hours) if partial else None)
        _mark_calendar(rm, b, "done")
        out.append(f"Done: {b.label}, {day_text(d)} {b.time} ({hours_text(min(partial, b.hours) if partial else b.hours)}"
                   + (f", {topic_label}" if topic_label else "") + ").")
    return " ".join(out) + _after_marking(rm, d, now)


@quick_tool(
    "roadmap_missed",
    "Mark a roadmap block missed, with the owner's reason ('skipped DSA, too tired', 'no workout today'). Ask why if "
    "they did not say.",
    {"what": "the owner's words for the block, or 'everything'", "reason": "why, in their words",
     "day": "today (default), yesterday or a date"},
)
def roadmap_missed(what: str = "", reason: str = "", day: str = "") -> str:
    rm = _need()
    now = clock()
    d = resolve_day(day, now)
    prog = progress()
    tasks = day_tasks(rm, d)
    chosen = match_blocks(rm, what, tasks, now, prog)
    if not chosen:
        names = "; ".join(f"{b.label} ({b.time})" for b in tasks) or "none, it's a day off"
        return f"No block on {day_text(d)} matches '{what}'. That day's blocks: {names}."
    for b in chosen:
        record(b, "missed", reason=reason.strip())
        _mark_calendar(rm, b, "missed", reason.strip())
    names = ", ".join(b.label for b in chosen)
    text = f"Missed: {names} ({day_text(d)})" + (f", because {reason.strip()}." if reason.strip() else ". No reason given yet: ask why.")
    text += _after_marking(rm, d, now)
    plan = makeup_plan(rm, analyse(rm, schedule_day(now), progress()), now)
    if plan:
        text += " Make it up: " + "; ".join(plan) + "."
    return text


@quick_tool(
    "roadmap_status",
    "The owner's roadmap backlog: hours behind per track, overdue blocks, recent pace, projected finish against the "
    "31 March target, where to make it up, and the next journey decision. Use for 'how far behind am I', 'am I on track'.",
)
def roadmap_status() -> str:
    rm = _need()
    now = clock()
    today = schedule_day(now)
    a = analyse(rm, today, progress())
    study = [b for b in a.missed if b.track != "workout"]
    lines = ["Roadmap status (data):"]
    if study or a.workouts_missed:
        lines.append(f"Backlog: {len(study)} study block{'s' if len(study) != 1 else ''}, "
                     f"{hours_text(sum(b.hours for b in study))} not done. {behind_line(rm, a)}")
        recent = a.missed[-5:]
        lines.append("Overdue: " + "; ".join(f"{day_text(b.day)} {b.label}" for b in recent) + ".")
    else:
        lines.append("Backlog: nothing pending.")
    paces = [f"{rm.short_name(t)} {round(r * 100)}%" for t, r in a.ratios.items() if rm.tracks[t].get("prep")]
    lines.append("Pace over the last two weeks (share of planned hours done): " + ", ".join(paces) + ".")
    target = f"{rm.target.day} {rm.target:%B}"
    if a.prep_finish is None:
        lines.append("Placement prep: every track done.")
    else:
        diff = (a.prep_finish - rm.target).days
        verdict = f"{diff} days after your {target} target" if diff > 0 else (
            f"{-diff} days ahead of your {target} target" if diff < 0 else f"right on your {target} target")
        lines.append(f"Placement prep finishes {day_text(a.prep_finish)} at your recent pace: {verdict}.")
        if a.plan_finish and a.baseline:
            shift = (a.plan_finish - a.baseline).days
            lines.append(f"Following the plan from today it ends {day_text(a.plan_finish)}"
                         + (f" (+{shift} days on the plan)." if shift > 0 else " (on plan)."))
    plan = makeup_plan(rm, a, now)
    if plan:
        lines.append("Make it up: " + "; ".join(plan) + ".")
    decision = decision_line(rm, today)
    if decision:
        lines.append("Next decision: " + decision)
    return "\n".join(lines)


@quick_tool(
    "roadmap_plan",
    "The owner's journey to June 2027: where they are now, their moves, the next decision and this week's plan. "
    "stop records where a decision took them ('I got the internship' -> 'AI internship').",
    {"stop": "only to change the current stop: its name, e.g. 'AI internship', 'Stay at AAIC', 'RHYS full-time'"},
)
def roadmap_plan(stop: str = "") -> str:
    rm = _need()
    now = clock()
    today = schedule_day(now)
    stops = rm.journey.get("stops", {})
    lines = []
    if stop:
        wanted = stop.strip().lower()
        found = next((sid for sid, s in stops.items() if wanted in {sid, s.get("t", "").lower()}), None)
        if found is None:
            words = _words(wanted)
            ranked = sorted(((len(words & _words(s.get("t", "") + " " + s.get("tag", ""))), sid) for sid, s in stops.items()), reverse=True)
            found = ranked[0][1] if ranked and ranked[0][0] else None
        if found is None:
            return f"No stop on the journey matches '{stop}'. Stops: " + ", ".join(s["t"] for s in stops.values()) + "."
        meta("journey_stop", found)
        lines.append(f"Current stop set to {stops[found]['t']}.")
    sid = current_stop(rm)
    here = stops.get(sid, {})
    lines.append(f"Now: {here.get('t', '?')} ({here.get('when', '')}), {here.get('tag', '')}. {here.get('body', '')}")
    if here.get("moves"):
        lines.append("Moves: " + "; ".join(here["moves"]) + ".")
    if here.get("risk"):
        lines.append("Trade-off: " + here["risk"])
    decision = _decision_after(rm, sid)
    if decision:
        lines.append("Next decision: " + decision_line(rm, today))
        forks = "; ".join(f"{f['label']} → {stops.get(f['to'], {}).get('t', f['to'])} ({f['note']})" for f in decision.get("forks", []))
        if forks:
            lines.append("Where each answer leads: " + forks + ".")
    monday = today - timedelta(days=today.weekday())
    prog = progress()
    planned: dict[str, float] = {}
    done: dict[str, float] = {}
    for d in (monday + timedelta(days=n) for n in range(7)):
        for b in rm.tasks_for(d):
            planned[b.track] = planned.get(b.track, 0) + b.hours
            if prog.done(b.id):
                done[b.track] = done.get(b.track, 0) + b.hours
    if planned:
        lines.append("This week: " + ", ".join(
            f"{rm.short_name(t)} {hours_text(done.get(t, 0)) if done.get(t) else '0 h'} of {hours_text(h)}"
            for t, h in planned.items()) + ".")
    a = analyse(rm, today, prog)
    line = behind_line(rm, a)
    if line:
        lines.append(line)
    if rm.journey.get("phase_note"):
        lines.append(rm.journey["phase_note"])
    return "\n".join(lines)


# --- the coach -----------------------------------------------------------------------------------------------------

def laptop_in_use(limit: float = IDLE_IN_USE_SECONDS) -> bool:
    """Has someone touched the keyboard or mouse in the last few minutes?"""
    try:
        import ctypes

        class LastInput(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

        info = LastInput()
        info.cbSize = ctypes.sizeof(info)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return False
        idle_ms = (ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF
        return idle_ms / 1000 < limit
    except Exception:
        return False


def morning_text(rm: Roadmap, now: datetime, close_yesterday: bool = True) -> str:
    """Today's blocks, yesterday's misses (an unreviewed day's blocks count as missed) and the backlog."""
    today = schedule_day(now)
    tasks = day_tasks(rm, today)
    prog = progress()
    labels = analyse(rm, today, prog).labels
    parts = [day_text(today) + ": " + "; ".join(
        f"{b.label} {b.time}" + (f" ({labels[b.id]})" if labels.get(b.id) else "") for b in tasks) + "."]
    yesterday = today - timedelta(days=1)
    if rm.in_range(yesterday) and yesterday >= rm.tracking_from:
        before = day_tasks(rm, yesterday)
        unmarked = [b for b in before if prog.status(b.id) is None]
        if unmarked and close_yesterday:
            for b in unmarked:
                record(b, "missed", reason="not reviewed", source="coach")
                _mark_calendar(rm, b, "missed", "not reviewed")
            parts.append(f"Last night's review wasn't done: {len(unmarked)} block{'s' if len(unmarked) != 1 else ''} "
                         "unmarked, counted as missed.")
        prog = progress()
        missed = [b for b in before if prog.status(b.id) == "missed" and b not in unmarked]
        if missed:
            parts.append("Yesterday you missed " + ", ".join(
                b.label + (f" ({prog.blocks[b.id]['reason']})" if prog.blocks[b.id].get("reason") else "") for b in missed) + ".")
    line = behind_line(rm, analyse(rm, today, prog))
    if line:
        parts.append(line)
    decision = _decision_after(rm, current_stop(rm))
    if decision and decision.get("date"):
        left = (date.fromisoformat(decision["date"]) - today).days
        if 0 <= left <= 14:
            parts.append(f"{decision['t']} in {left} days.")
    return " ".join(parts)


def briefing_line(now: datetime | None = None) -> str:
    """One line for the spoken morning briefing (proactive.py), or ''."""
    rm = load()
    if rm is None:
        return ""
    now = (now or clock()).replace(tzinfo=None)
    today = schedule_day(now)
    if not rm.in_range(today):
        return ""
    tasks = day_tasks(rm, today)
    prog = progress()
    a = analyse(rm, today, prog)
    upcoming = [b for b in tasks if b.start and b.start > now and prog.status(b.id) is None]
    text = f"Roadmap: {len(tasks)} block{'s' if len(tasks) != 1 else ''} today" if tasks else "Roadmap: day off today"
    if upcoming:
        text += f", next {upcoming[0].label} at {_clock_text(upcoming[0].start)}"
    text += "."
    line = behind_line(rm, a)
    return text + (" " + line if line else "")


def review_day(rm: Roadmap, d: date) -> datetime | None:
    """When the day's review is due: the end of its last task block."""
    ends = [b.end for b in day_tasks(rm, d) if b.end]
    return max(ends) if ends else None


def check(rm: Roadmap, now: datetime, in_use: bool) -> list[dict]:
    """The coach's alerts due now (each sent once, remembered in roadmap_log)."""
    out: list[dict] = []
    today = schedule_day(now)
    if not rm.in_range(today) and not rm.in_range(today - timedelta(days=1)):
        return out
    tasks = day_tasks(rm, today) if rm.in_range(today) else []
    # Morning: today's plan to the phone (spoken in the briefing, not here).
    wake = rm.wake(today)
    if tasks and wake and wake <= now < wake + MORNING_WINDOW and log_once(f"morning:{today.isoformat()}"):
        out.append({"kind": "roadmap", "title": "Today's roadmap", "text": morning_text(rm, now), "speak": False})
    # Nudges at the start of each block.
    if not _off("JARVIS_ROADMAP_NUDGES"):
        prog = progress()
        labels = None
        for b in tasks:
            if not b.start or not (b.start <= now < b.start + NUDGE_WINDOW) or prog.status(b.id) is not None:
                continue
            if not log_once(f"nudge:{b.id}"):
                continue
            if labels is None:
                labels = analyse(rm, today, prog).labels
            topic = labels.get(b.id)
            out.append({"kind": "roadmap", "title": f"{b.label} now", "speak": in_use, "speak_in_quiet": True,
                        "text": f"{b.label} now, {b.span}." + (f" Topic: {topic}." if topic else "")})
    # The review at the end of the day's last block.
    due = review_day(rm, today)
    next_wake = rm.wake(today + timedelta(days=1)) or (due + timedelta(hours=8) if due else None)
    if due and due <= now and (next_wake is None or now < next_wake) and not logged(f"review:{today.isoformat()}"):
        log_once(f"review:{today.isoformat()}")
        prog = progress()
        open_blocks = [b for b in tasks if prog.status(b.id) is None]
        if open_blocks:
            first = open_blocks[0]
            text = (f"Review time for {day_text(today)}. {len(open_blocks)} block{'s' if len(open_blocks) != 1 else ''} "
                    f"to check: " + ", ".join(b.label for b in open_blocks) + f". First: did you do {first.label}, {first.time}?")
            out.append({"kind": "review", "title": "Review time", "text": text, "speak": in_use, "speak_in_quiet": True})
        else:
            log_once(f"reviewed:{today.isoformat()}")
            out.append({"kind": "review", "title": "Day closed", "speak": in_use, "speak_in_quiet": True,
                        "text": f"Every block on {day_text(today)} is marked. Day closed."})
    return out


def open_review(rm: Roadmap, now: datetime) -> tuple[date, list[Block]] | None:
    """A review that was started and still has unmarked blocks (today's, or last night's before the morning)."""
    today = schedule_day(now)
    for d in (today, today - timedelta(days=1)):
        if not logged(f"review:{d.isoformat()}") or logged(f"reviewed:{d.isoformat()}"):
            continue
        wake = rm.wake(d + timedelta(days=1))
        if wake and now >= wake:
            continue
        prog = progress()
        left = [b for b in day_tasks(rm, d) if prog.status(b.id) is None]
        if left:
            return d, left
    return None


def _context() -> tuple[str, tuple[str, ...]]:
    rm = load()
    if rm is None:
        return "", ()
    found = open_review(rm, clock())
    if not found:
        return "", ()
    d, left = found
    names = "; ".join(f"{b.label} ({b.time})" for b in left)
    return (f"The roadmap review for {day_text(d)} is open (day='{d.isoformat()}'). Unmarked: {names}. Go through "
            "them one at a time: done or not, and if not, why; record each with roadmap_done or roadmap_missed. "
            "Be strict but kind.", ("roadmap_done", "roadmap_missed", "roadmap_today", "roadmap_status"))


context_hooks.append(_context)


class Coach:
    """One background thread: the morning plan, block nudges and the evening review."""

    def __init__(self, on_alert: Callable[[dict], None], in_use: Callable[[], bool] = laptop_in_use):
        self.on_alert = on_alert
        self.in_use = in_use
        self._stop = threading.Event()

    def start(self) -> bool:
        global announce
        if _off("JARVIS_ROADMAP") or load() is None:
            return False
        announce = self.on_alert
        threading.Thread(target=self._run, name="Jarvis roadmap coach", daemon=True).start()
        return True

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        self._stop.wait(60)
        while not self._stop.is_set():
            self.tick()
            self._stop.wait(30)

    def tick(self, now: datetime | None = None) -> list[dict]:
        try:
            rm = load()
            if rm is None:
                return []
            now = (now or clock()).replace(tzinfo=None)
            alerts = check(rm, now, bool(self.in_use()))
        except Exception as error:
            print(f"Jarvis: the roadmap coach failed ({error}).")
            return []
        for alert in alerts:
            try:
                self.on_alert(alert)
            except Exception as error:
                print(f"Jarvis: a roadmap alert could not be shown ({error}).")
        return alerts


announce: Callable[[dict], None] | None = None  # set when the coach starts; the calendar setup reports through it
