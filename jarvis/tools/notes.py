# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L34-40 def _db
# L43-44 def _now
# L47-53 def _priority
# L56-66 def _add
# L69-74 def _rows
# L77-79 def open_todos
# L82-96 def _find: By number ("3", "#3", "to-do 3") or the best word match.
# L100-105 def add_todo
# L109-118 def list_todos
# L122-133 def complete_todo
# L137-142 def add_note
# L146-153 def read_notes
# L157-169 def delete_note
# ==== END FILE MAP ====
"""Notes and to-dos by voice (Roadmap 2.9, D101), kept on the laptop in the shared SQLite file (table `notes`).

Notes are things to keep ("note that the lab is in room 204"); to-dos are things to do, with a priority (high,
normal, low) and done or not. The phone uses the same Jarvis, so they work from there too. Open to-dos appear in the
morning briefing. Deleting one note or to-do is instant; there is no tool that deletes many at once (D66).
"""

from __future__ import annotations

import re
from datetime import datetime

from jarvis.core import store
from jarvis.core.tools import quick_tool

PRIORITIES = {"high": 0, "normal": 1, "low": 2}


def _db():
    connection = store.connect()
    connection.execute(
        "CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, text TEXT NOT NULL,"
        " priority TEXT NOT NULL DEFAULT 'normal', done INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL, done_at TEXT)"
    )
    return connection


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _priority(text: str) -> str:
    text = str(text or "").strip().lower()
    if text in {"high", "urgent", "important", "top"}:
        return "high"
    if text in {"low", "later", "someday"}:
        return "low"
    return "normal"


def _add(kind: str, text: str, priority: str = "normal") -> int:
    with store.write_lock():
        connection = _db()
        try:
            cursor = connection.execute(
                "INSERT INTO notes (kind, text, priority, created) VALUES (?, ?, ?, ?)", (kind, text, priority, _now())
            )
            connection.commit()
            return int(cursor.lastrowid)
        finally:
            connection.close()


def _rows(sql: str, params: tuple = ()) -> list[dict]:
    connection = _db()
    try:
        return [dict(row) for row in connection.execute(sql, params)]
    finally:
        connection.close()


def open_todos() -> list[dict]:
    rows = _rows("SELECT * FROM notes WHERE kind = 'todo' AND done = 0")
    return sorted(rows, key=lambda row: (PRIORITIES.get(row["priority"], 1), row["id"]))


def _find(kind: str, which: str, *, open_only: bool = False) -> dict | None:
    """By number ("3", "#3", "to-do 3") or the best word match."""
    which = str(which or "").strip()
    candidates = _rows(
        "SELECT * FROM notes WHERE kind = ?" + (" AND done = 0" if open_only else "") + " ORDER BY id DESC", (kind,)
    )
    number = re.fullmatch(r"(?:#|no\.?\s*|number\s*|to-?do\s*|note\s*)?(\d+)", which.lower())
    if number:
        return next((row for row in candidates if row["id"] == int(number.group(1))), None)
    words = set(re.findall(r"[a-z0-9]+", which.lower()))
    if not words:
        return None
    scored = [(len(words & set(re.findall(r"[a-z0-9]+", row["text"].lower()))), row) for row in candidates]
    best = max(scored, key=lambda pair: pair[0], default=(0, None))
    return best[1] if best[0] else None


@quick_tool("add_todo", "Add a to-do or task to the owner's to-do list, with a priority ('add … to my list', 'remind me to do … sometime').", {"text": "what to do", "priority": "high, normal or low"})
def add_todo(text: str, priority: str = "normal") -> str:
    text = str(text or "").strip()
    if not text:
        return "What should I put on the list?"
    number = _add("todo", text[:300], _priority(priority))
    return f"Added to-do {number}: {text} ({_priority(priority)} priority)."


@quick_tool("list_todos", "Read the owner's open to-dos, most important first (or the finished ones).", {"which": "open (default) or done"})
def list_todos(which: str = "open") -> str:
    if str(which).strip().lower() == "done":
        rows = _rows("SELECT * FROM notes WHERE kind = 'todo' AND done = 1 ORDER BY done_at DESC LIMIT 10")
        return "Done recently:\n" + "\n".join(f"{r['id']}. {r['text']}" for r in rows) if rows else "Nothing finished yet."
    rows = open_todos()
    if not rows:
        return "Your to-do list is empty."
    return "Open to-dos:\n" + "\n".join(
        f"{r['id']}. {r['text']}" + (f" ({r['priority']})" if r["priority"] != "normal" else "") for r in rows[:15]
    )


@quick_tool("complete_todo", "Mark a to-do as done, by its number or some of its words.", {"which": "the number or words from it"}, final=True)
def complete_todo(which: str) -> str:
    row = _find("todo", which, open_only=True)
    if row is None:
        return f"I couldn't find an open to-do matching \"{which}\"."
    with store.write_lock():
        connection = _db()
        try:
            connection.execute("UPDATE notes SET done = 1, done_at = ? WHERE id = ?", (_now(), row["id"]))
            connection.commit()
        finally:
            connection.close()
    return f"Done: {row['text']}."


@quick_tool("add_note", "Keep a note of a fact for the owner ('note that…', 'jot down…'); not for to-dos or tasks.", {"text": "the note"})
def add_note(text: str) -> str:
    text = str(text or "").strip()
    if not text:
        return "What should the note say?"
    number = _add("note", text[:1000])
    return f"Noted ({number}): {text}"


@quick_tool("read_notes", "Read the owner's notes: the latest, or the ones about some words.", {"about": "optional words to look for"})
def read_notes(about: str = "") -> str:
    rows = _rows("SELECT * FROM notes WHERE kind = 'note' ORDER BY id DESC")
    words = set(re.findall(r"[a-z0-9]+", str(about or "").lower()))
    if words:
        rows = [r for r in rows if words & set(re.findall(r"[a-z0-9]+", r["text"].lower()))]
    if not rows:
        return "No notes" + (f" about {about}." if words else " yet.")
    return "Notes:\n" + "\n".join(f"{r['id']}. {r['text']} ({r['created'][:10]})" for r in rows[:10])


@quick_tool("delete_note", "Delete one note or to-do, by its number or words.", {"which": "the number or words from it", "kind": "note or todo"}, final=True)
def delete_note(which: str, kind: str = "note") -> str:
    kind = "todo" if "to" in str(kind).lower() else "note"
    row = _find(kind, which)
    if row is None:
        return f"I couldn't find that {'to-do' if kind == 'todo' else 'note'}."
    with store.write_lock():
        connection = _db()
        try:
            connection.execute("DELETE FROM notes WHERE id = ?", (row["id"],))
            connection.commit()
        finally:
            connection.close()
    return f"Deleted: {row['text']}."
