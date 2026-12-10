# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L63-104 def clean_args: (args to send, "") or (None, why not). Unknown keys are ignored, number…
# L107-109 def app_online
# L112-127 def request: Queue a command for the app and wait for its answer {ok, data, error};…
# L130-132 def _drop_stale
# L135-158 def take_commands: For the poll route: block up to `wait` seconds (at most 30) for queued…
# L161-169 def _clean_data: The answer's data: a small flat dict of text, numbers and flags.
# L172-188 def deliver: For the result route: hand the app's answer to whoever is waiting. Fals…
# ==== END FILE MAP ====
"""The line between Jarvis and its own Android app, for phone actions (D147).

The app long-polls GET /api/phone/poll; Jarvis answers as soon as a command is queued. The app does the action and
posts POST /api/phone/result {"id", "ok", "data", "error"}. This module is the broker in the middle: thread-safe, no
network of its own, and the web server only calls `take_commands` and `deliver`.

`request()` is what tools use: queue a command, wait for its result. `app_online()` says whether the app polled in the
last 45 seconds. A command handed to a poll that never answers just times out on the requester's side.
"""

from __future__ import annotations

import secrets
import threading
import time

COMMANDS = (
    "ring", "alarm", "timer", "volume", "status", "torch_on", "torch_off",
    "sound_silent", "sound_vibrate", "sound_normal", "sound_dnd_on", "sound_dnd_off",
    # D165: the phone's screen, through the app's Accessibility service
    "screen", "screenshot", "open_app", "back", "home", "recents", "tap", "type", "scroll",
)

DIRECTIONS = ("up", "down", "left", "right")
# per command: arg -> longest text allowed. "type" text is sent exactly as given; the others are trimmed.
_TEXTS = {
    "open_app": {"name": 80},
    "tap": {"text": 200, "id": 120},
    "type": {"text": 2000},
}
BIG_DATA = {"nodes": 100_000, "image": 2_500_000}  # answer fields allowed to be long: the screen's JSON, a JPEG as base64

ONLINE_SECONDS = 45  # a poll this recently seen means the app is running and connected
STALE_SECONDS = 60  # a queued command nobody collected by now is dropped
MAX_WAIT = 30
DEFAULT_WAIT = 25

# per command: arg -> (low, high, required); label is the one text argument (up to 40 characters)
_NUMBERS = {
    "ring": {"seconds": (1, 60, False)},
    "torch_on": {"seconds": (1, 3600, False)},
    "alarm": {"hour": (0, 23, True), "minute": (0, 59, True)},
    "timer": {"seconds": (1, 24 * 3600, True)},
    "volume": {"level": (0, 100, True)},
    "tap": {"x": (0, 10000, False), "y": (0, 10000, False), "index": (0, 50, False)},
}

_cond = threading.Condition()
_queue: list[dict] = []  # commands waiting for a poll: {"id", "cmd", "args", "at"}
_pending: dict[str, dict] = {}  # id -> {"event", "result"} for every request still waiting
_last_seen = 0.0


def clean_args(cmd: str, args: dict | None) -> tuple[dict | None, str]:
    """(args to send, "") or (None, why not). Unknown keys are ignored, numbers are clamped to whole numbers."""
    if cmd not in COMMANDS:
        return None, f"I can't do {cmd} on the phone."
    args = args if isinstance(args, dict) else {}
    clean: dict = {}
    for name, (low, high, required) in _NUMBERS.get(cmd, {}).items():
        value = args.get(name)
        if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
            if value is not None or required:
                return None, f"The phone command {cmd} needs a number for {name}."
            continue
        if value != value or value in (float("inf"), float("-inf")):
            return None, f"The phone command {cmd} got a bad {name}."
        clean[name] = int(max(low, min(high, round(value))))
    if cmd == "alarm":
        label = args.get("label", "")
        clean["label"] = (label if isinstance(label, str) else str(label))[:40]
    for name, longest in _TEXTS.get(cmd, {}).items():
        value = args.get(name)
        if not isinstance(value, str):
            continue
        value = value[:longest] if cmd == "type" else value.strip()[:longest]
        if value or cmd == "type":
            clean[name] = value
    if cmd == "open_app" and not clean.get("name"):
        return None, "Tell me which app to open on the phone."
    if cmd == "type" and "text" not in clean:
        return None, "Tell me what to type on the phone."
    if cmd == "tap":
        spot = "x" in clean and "y" in clean
        if ("x" in clean) != ("y" in clean):
            return None, "The phone tap needs both x and y."
        if not (clean.get("text") or clean.get("id") or spot):
            return None, "Tell me what to tap on the phone: some text on its screen, an id, or a spot."
    if cmd == "scroll":
        direction = args.get("direction")
        direction = direction.strip().lower() if isinstance(direction, str) else ""
        if direction not in DIRECTIONS:
            return None, "Scroll up, down, left or right."
        clean["direction"] = direction
    return clean, ""


def app_online() -> bool:
    with _cond:
        return time.monotonic() - _last_seen < ONLINE_SECONDS and _last_seen > 0


def request(cmd: str, args: dict | None = None, timeout: float = 20) -> dict | None:
    """Queue a command for the app and wait for its answer {ok, data, error}; None when it did not answer in time."""
    clean, problem = clean_args(cmd, args)
    if clean is None:
        return {"ok": False, "data": {}, "error": problem}
    command_id = secrets.token_hex(8)
    slot = {"event": threading.Event(), "result": None}
    with _cond:
        _pending[command_id] = slot
        _queue.append({"id": command_id, "cmd": cmd, "args": clean, "at": time.monotonic()})
        _cond.notify_all()  # wakes a poll that is waiting
    slot["event"].wait(max(0.0, timeout))
    with _cond:
        _pending.pop(command_id, None)
        _queue[:] = [item for item in _queue if item["id"] != command_id]  # gave up: do not hand it out later
        return slot["result"]


def _drop_stale() -> None:
    cutoff = time.monotonic() - STALE_SECONDS
    _queue[:] = [item for item in _queue if item["at"] >= cutoff]


def take_commands(wait: float = DEFAULT_WAIT) -> list[dict]:
    """For the poll route: block up to `wait` seconds (at most 30) for queued commands, hand them out once.
    Each call counts as the app being online."""
    global _last_seen
    try:
        wait = float(wait)
    except (TypeError, ValueError):
        wait = DEFAULT_WAIT
    wait = max(0.0, min(MAX_WAIT, wait))
    deadline = time.monotonic() + wait
    with _cond:
        _last_seen = time.monotonic()
        while True:
            _drop_stale()
            if _queue:
                handed = [{"id": item["id"], "cmd": item["cmd"], "args": item["args"]} for item in _queue]
                _queue.clear()
                _last_seen = time.monotonic()
                return handed
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                _last_seen = time.monotonic()
                return []
            _cond.wait(remaining)


def _clean_data(data) -> dict:
    """The answer's data: a small flat dict of text, numbers and flags."""
    if not isinstance(data, dict):
        return {}
    clean = {}
    for key, value in list(data.items())[:20]:
        if isinstance(key, str) and (value is None or isinstance(value, (bool, int, float, str))):
            clean[key[:40]] = value[: BIG_DATA.get(key, 300)] if isinstance(value, str) else value
    return clean


def deliver(result) -> bool:
    """For the result route: hand the app's answer to whoever is waiting. False for unknown or already answered ids."""
    if not isinstance(result, dict) or not isinstance(result.get("id"), str):
        return False
    error = result.get("error", "")
    answer = {
        "ok": result.get("ok") is True,
        "data": _clean_data(result.get("data")),
        "error": error[:300] if isinstance(error, str) else "",
    }
    with _cond:
        slot = _pending.get(result["id"])
        if slot is None or slot["result"] is not None:
            return False
        slot["result"] = answer
        slot["event"].set()
    return True
