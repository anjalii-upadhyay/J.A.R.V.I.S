# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L43-44 def _enabled
# L47-51 def _is_jarvis_window
# L54-70 class _com: Windows audio needs COM set up in every thread that uses it (Jarvis cal…
#   L57-64 __enter__
#   L66-70 __exit__
# L73-86 def _sessions
# L89-107 def duck: Lower other apps now (and keep them lowered until `quiet()` or the quie…
# L110-114 def keep_ducked: The owner is still talking: push the quiet timer back.
# L117-124 def _rearm
# L127-143 def restore: Put every app back to the volume it had before ducking.
# ==== END FILE MAP ====
"""Turn other apps down while the owner talks to Jarvis, and back up afterwards (Roadmap 1.x, D79).

Like a phone assistant: when Jarvis wakes or hears the owner start to speak, every other app's volume (a YouTube video in
Chrome, Spotify...) drops to a quarter, so the owner's voice stands out; a little after the conversation goes quiet,
everything is put back exactly as it was. Per-app volume uses the Windows audio session API (pycaw), the same sliders
as the Volume Mixer, so the system volume is untouched.

Never ducked: Jarvis's own window (the Chrome started with the "chrome-console" profile, which speaks Jarvis's voice) and
audio drivers that process everything (FxSound). Everything is restored on quiet, on sleep, on shutdown, and after 90 s
at the latest, so a crash cannot leave the owner's music quiet for long.
"""

from __future__ import annotations

import atexit
import os
import threading
import time

DUCK_FACTOR = float(os.getenv("JARVIS_DUCK_FACTOR", "0.25"))
QUIET_SECONDS = float(os.getenv("JARVIS_DUCK_QUIET_SECONDS", "6"))
MAX_SECONDS = 90.0
SKIP_PROCESSES = {"fxsound.exe", "audiodg.exe", "system", "systemsounds"}

_lock = threading.RLock()
_original: dict[int, float] = {}  # process id -> its volume before ducking
_timer: threading.Timer | None = None
_ducked_at = 0.0


def _enabled() -> bool:
    return os.getenv("JARVIS_DUCKING", "on").lower() not in {"0", "off", "no", "false"}


def _is_jarvis_window(process) -> bool:
    try:
        return "chrome-console" in " ".join(process.cmdline()).lower()
    except Exception:
        return False


class _com:
    """Windows audio needs COM set up in every thread that uses it (Jarvis calls ducking from short-lived threads)."""

    def __enter__(self):
        try:
            import comtypes

            comtypes.CoInitialize()
            self.ready = True
        except Exception:
            self.ready = False

    def __exit__(self, *_):
        if self.ready:
            import comtypes

            comtypes.CoUninitialize()


def _sessions():
    from pycaw.pycaw import AudioUtilities

    for session in AudioUtilities.GetAllSessions():
        process = session.Process
        if process is None:
            continue
        try:
            name = process.name().lower()
        except Exception:
            continue
        if name in SKIP_PROCESSES or _is_jarvis_window(process):
            continue
        yield session, process


def duck() -> None:
    """Lower other apps now (and keep them lowered until `quiet()` or the quiet timer)."""
    global _ducked_at, _timer
    if not _enabled():
        return
    with _lock, _com():
        try:
            for session, process in _sessions():
                if process.pid in _original:
                    continue
                volume = session.SimpleAudioVolume
                current = volume.GetMasterVolume()
                _original[process.pid] = current
                volume.SetMasterVolume(max(0.0, min(1.0, current * DUCK_FACTOR)), None)
        except Exception as error:  # never let ducking break a conversation
            print(f"Jarvis: could not lower other apps ({error}).")
            return
        _ducked_at = _ducked_at or time.monotonic()
        _rearm(QUIET_SECONDS)


def keep_ducked() -> None:
    """The owner is still talking: push the quiet timer back."""
    with _lock:
        if _original:
            _rearm(QUIET_SECONDS)


def _rearm(seconds: float) -> None:
    global _timer
    if _timer is not None:
        _timer.cancel()
    remaining = max(1.0, min(seconds, MAX_SECONDS - (time.monotonic() - _ducked_at if _ducked_at else 0)))
    _timer = threading.Timer(remaining, restore)
    _timer.daemon = True
    _timer.start()


def restore() -> None:
    """Put every app back to the volume it had before ducking."""
    global _ducked_at, _timer
    with _lock, _com():
        if _timer is not None:
            _timer.cancel()
            _timer = None
        if not _original:
            return
        try:
            for session, process in _sessions():
                if process.pid in _original:
                    session.SimpleAudioVolume.SetMasterVolume(_original[process.pid], None)
        except Exception as error:
            print(f"Jarvis: could not restore other apps' volume ({error}).")
        _original.clear()
        _ducked_at = 0.0


atexit.register(restore)
