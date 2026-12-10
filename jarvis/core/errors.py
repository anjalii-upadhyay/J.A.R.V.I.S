# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L58-70 def _frames: The frames inside Jarvis's own code (not the standard library or packag…
# L73-74 def is_code_bug
# L77-79 def _signature
# L82-116 def record: Keep one caught error and return its record. Never raises.
# L119-123 def describe: One line: "UnboundLocalError in jarvis/vision/gestures.py line 459 (sta…
# L126-131 def tool_note: What the model is told after a tool crashed on a code bug, so it names…
# L134-137 def latest
# L140-146 def find
# L149-150 def logs_folder
# L153-163 def _write
# L166-181 def _maybe_announce
# L184-197 def install_hooks: Background threads that die on an exception are recorded too (the defau…
# L200-204 def _reset_for_tests
# ==== END FILE MAP ====
"""Bugs Jarvis catches in itself (D162), so it can name them exactly and offer to fix them.

Until now a failing tool came back as one line ("gesture_mode failed: cannot access local variable 'enrolling'..."),
and the model had to guess where it came from; on 2026-12-08 it first blamed the wrong file. Now every crash in a
quick tool, an approved action, a console request or a background thread is recorded here with:
- where it was caught ("tool gesture_mode", "console POST /api/gestures", "thread gesture-camera");
- the exception and the frames inside Jarvis's own code (file, line, function, the line of code);
- how many times it happened today.
Secrets are hidden before anything is kept. Records live in memory (the newest 30) and in
~/.jarvis/logs/errors-YYYY-MM-DD.log.

Only a *code* bug is offered for fixing: the deepest frame is in Jarvis's own code and the error is a programming
kind (NameError, AttributeError, TypeError, KeyError, ...). Bad model output (ValueError), timeouts, network trouble, missing files and the
RuntimeErrors Jarvis raises on purpose to explain a refusal are recorded but never offered. The fix itself is the
approved action `fix_jarvis_error` (jarvis/tools/self_fix.py).
"""

from __future__ import annotations

import os
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
KEEP = 30
ALERT_EVERY_SECONDS = 3600  # the same bug is announced at most once an hour
# Programming mistakes. Not ValueError (a model's bad JSON is one) nor RuntimeError (Jarvis raises it on purpose to
# explain a refusal), nor OSError (files, network, devices: the world, not the code).
CODE_BUGS = (NameError, AttributeError, TypeError, KeyError, IndexError, AssertionError, ZeroDivisionError,
             ImportError, SyntaxError, RecursionError, StopIteration)

announce: Callable[[dict], None] | None = None  # set by the server: speaks up once per new bug

_records: list[dict] = []
_lock = threading.Lock()
_counter = 0


def _frames(error: BaseException) -> list[dict]:
    """The frames inside Jarvis's own code (not the standard library or packages), innermost last."""
    frames = []
    for frame in traceback.extract_tb(error.__traceback__):
        try:
            path = Path(frame.filename).resolve()
        except (OSError, ValueError):
            continue
        if not path.is_relative_to(ROOT) or ".venv" in path.parts or "site-packages" in path.parts:
            continue
        frames.append({"file": path.relative_to(ROOT).as_posix(), "line": frame.lineno or 0,
                       "function": frame.name, "code": (frame.line or "").strip()[:160]})
    return frames[-6:]


def is_code_bug(error: BaseException, frames: list[dict]) -> bool:
    return bool(frames) and isinstance(error, CODE_BUGS)


def _signature(kind: str, frames: list[dict]) -> str:
    last = frames[-1] if frames else {}
    return f"{kind}@{last.get('file', '?')}:{last.get('function', '?')}"


def record(where: str, error: BaseException) -> dict:
    """Keep one caught error and return its record. Never raises."""
    global _counter
    from jarvis.core.secrets import redact

    try:
        frames = _frames(error)
        kind = type(error).__name__
        message = redact(" ".join(str(error).split()))[:300]
        for frame in frames:
            frame["code"] = redact(frame["code"])
        signature = _signature(kind, frames)
        now = time.time()
        with _lock:
            same = next((r for r in _records if r["signature"] == signature), None)
            if same is not None:
                same.update(count=same["count"] + 1, at=now, where=where, message=message, frames=frames)
                entry, new = same, False
                _records.remove(same)
                _records.append(same)
            else:
                _counter += 1
                entry = {"id": f"E{_counter}", "signature": signature, "where": where, "kind": kind,
                         "message": message, "frames": frames, "count": 1, "at": now, "first": now,
                         "bug": is_code_bug(error, frames), "alerted": 0.0, "fixing": False}
                _records.append(entry)
                del _records[:-KEEP]
                new = True
        _write(entry)
        if entry["bug"]:
            _maybe_announce(entry, new)
        return entry
    except Exception as failure:  # the catcher itself must never become the next bug
        print(f"Jarvis errors: couldn't record an error ({failure}).")
        return {"id": "", "bug": False}


def describe(entry: dict) -> str:
    """One line: "UnboundLocalError in jarvis/vision/gestures.py line 459 (start): cannot access ..."."""
    last = entry["frames"][-1] if entry.get("frames") else None
    place = f" in {last['file']} line {last['line']} ({last['function']})" if last else ""
    return f"{entry['kind']}{place}: {entry['message']}"


def tool_note(entry: dict) -> str:
    """What the model is told after a tool crashed on a code bug, so it names the real place and can offer a fix."""
    if not entry.get("bug"):
        return ""
    return (f" [Bug {entry['id']} in my own code: {describe(entry)}. Say what broke in plain words and offer to fix "
            f"it; fixing is the action fix_jarvis_error with error_id {entry['id']}.]")


def latest(only_bugs: bool = True, limit: int = 5) -> list[dict]:
    with _lock:
        found = [dict(r) for r in reversed(_records) if r["bug"] or not only_bugs]
    return found[:limit]


def find(error_id: str) -> dict | None:
    wanted = str(error_id or "").strip().upper()
    with _lock:
        for entry in reversed(_records):
            if entry["id"] == wanted or (wanted in {"", "LATEST", "LAST"} and entry["bug"]):
                return entry
    return None


def logs_folder() -> Path:
    return Path(os.getenv("JARVIS_HOME") or Path.home() / ".jarvis") / "logs"


def _write(entry: dict) -> None:
    try:
        folder = logs_folder()
        folder.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%H:%M:%S", time.localtime(entry["at"]))
        lines = [f"{stamp} {entry['id']} ({entry['where']}, seen {entry['count']}x) {describe(entry)}"]
        lines += [f"    {f['file']}:{f['line']} {f['function']}: {f['code']}" for f in entry["frames"]]
        with open(folder / time.strftime("errors-%Y-%m-%d.log"), "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    except OSError:
        pass


def _maybe_announce(entry: dict, new: bool) -> None:
    if announce is None or entry.get("fixing"):
        return
    now = time.time()
    if not new and now - entry["alerted"] < ALERT_EVERY_SECONDS:
        return
    entry["alerted"] = now
    last = entry["frames"][-1]
    where = Path(last["file"]).stem.replace("_", " ")
    try:
        announce({"kind": "bug", "title": "I hit a bug in myself",
                  "text": f"{describe(entry)} (caught in {entry['where']}). Say \"fix it\" and I'll hand it to Claude Code.",
                  "say": f"I hit a bug in my {where} code. Want me to get Claude Code to fix it?",
                  "push": False})
    except Exception as failure:
        print(f"Jarvis errors: couldn't announce {entry['id']} ({failure}).")


def install_hooks() -> None:
    """Background threads that die on an exception are recorded too (the default printing still happens)."""
    previous = threading.excepthook

    def hook(arguments: threading.ExceptHookArgs) -> None:
        if arguments.exc_value is not None and not isinstance(arguments.exc_value, SystemExit):
            name = arguments.thread.name if arguments.thread is not None else "?"
            record(f"thread {name}", arguments.exc_value)
        previous(arguments)

    if getattr(threading.excepthook, "_jarvis", False):
        return
    hook._jarvis = True  # type: ignore[attr-defined]
    threading.excepthook = hook


def _reset_for_tests() -> None:
    global _counter
    with _lock:
        _records.clear()
        _counter = 0
