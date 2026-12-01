# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L38-41 def _folder
# L44-96 class _Tee: Passes everything through, and also copies error lines and guest lines…
#   L47-56 __init__
#   L58-69 write
#   L71-78 _route
#   L81-86 _append
#   L88-93 flush
#   L95-96 __getattr__
# L99-103 def install
# ==== END FILE MAP ====
"""Log files for Jarvis, written next to the main log in ~/.jarvis/logs (D75).

- errors-YYYY-MM-DD.log: every error, traceback, failed call and "unavailable" notice, with the time.
- guests-YYYY-MM-DD.log: what guests said and what Jarvis answered (their conversations are not private from the owner).
- The full output still goes to jarvis-YYYY-MM-DD.log (written by the launcher).
Installed once at start-up by `install()`, which wraps stdout and stderr; nothing else changes. Files older than 14 days
are deleted.
"""

from __future__ import annotations

import re
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from jarvis.core import store

ERROR_WORDS = re.compile(
    r"Traceback|Exception|Error|failed|unavailable|could not|couldn't|refused|stopped|429|50[0-9] ", re.IGNORECASE
)
NOISE = re.compile(r"DEBUG|ConnectionAbortedError|WinError 10053|GET /|ignored a voice|\(asleep\) heard")


def _folder() -> Path:
    folder = store.home() / "logs"
    folder.mkdir(exist_ok=True)
    return folder


class _Tee:
    """Passes everything through, and also copies error lines and guest lines into their own files."""

    def __init__(self, stream):
        self._stream = stream
        self._buffer = ""
        self._lock = threading.Lock()
        for old in _folder().glob("*.log"):
            try:
                if time.time() - old.stat().st_mtime > 14 * 86400:
                    old.unlink()
            except OSError:
                pass

    def write(self, text: str) -> int:
        if self._stream is not None:
            try:
                self._stream.write(text)
            except Exception:
                pass
        with self._lock:
            self._buffer += text
            *lines, self._buffer = self._buffer.split("\n")
        for line in lines:
            self._route(line.rstrip("\r"))
        return len(text)

    def _route(self, line: str) -> None:
        if not line.strip():
            return
        stamp = datetime.now()
        if "Jarvis guest" in line:
            self._append(f"guests-{stamp:%Y-%m-%d}.log", f"{stamp:%H:%M:%S} {line}")
        if ERROR_WORDS.search(line) and not NOISE.search(line):
            self._append(f"errors-{stamp:%Y-%m-%d}.log", f"{stamp:%H:%M:%S} {line}")

    @staticmethod
    def _append(name: str, line: str) -> None:
        try:
            with open(_folder() / name, "a", encoding="utf-8") as file:
                file.write(line + "\n")
        except OSError:
            pass

    def flush(self) -> None:
        if self._stream is not None:
            try:
                self._stream.flush()
            except Exception:
                pass

    def __getattr__(self, name):  # isatty, encoding and the rest behave like the real stream
        return getattr(self._stream, name)


def install() -> None:
    if not isinstance(sys.stdout, _Tee):
        sys.stdout = _Tee(sys.stdout)
    if not isinstance(sys.stderr, _Tee):
        sys.stderr = _Tee(sys.stderr)
