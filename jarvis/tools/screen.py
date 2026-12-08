# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L33-40 def _screenshot_jpeg
# L43-86 def _window_jpeg: A picture of one window, even when another window (such as Jarvis's own…
# L89-95 def _active_window_title
# L98 --- the window the owner is working in (Roadmap 2.2, D88) ---
# L107-119 def _foreground: The title, program and handle of the window in front ("", "", 0 when it…
# L122-126 def note_foreground: Remember the window in front, unless it is Jarvis itself, the taskbar o…
# L129-141 def start_watching: Check the window in front once a second, in the background. Only its ti…
# L144-148 def working_window: One line for the language model: the owner's window in front (seen in t…
# L161-220 def look_at_screen
# ==== END FILE MAP ====
"""Seeing the screen, only when asked (Roadmap 2.1, D76).

`look_at_screen` takes one screenshot of the owner's display, sends it with the question to a Gemini vision model
and returns the answer in words. Nothing is stored: not the picture, and not the answer in the activity log. The
picture leaves the laptop only for that one request.
"""

from __future__ import annotations

import base64
import io
import os
import re
import threading
import time

import httpx

from jarvis.core.tools import quick_tool


def _screenshot_jpeg() -> bytes:
    from PIL import ImageGrab

    image = ImageGrab.grab().convert("RGB")
    image.thumbnail((1600, 1600))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=80)
    return buffer.getvalue()


def _window_jpeg(handle: int) -> bytes | None:
    """A picture of one window, even when another window (such as Jarvis's own) covers it (D96). Windows draws the
    window into memory for us (PrintWindow with full-content rendering, which works for Chrome and VS Code). None
    when the window is gone, minimised, tiny or came out blank."""
    try:
        import ctypes

        import win32gui
        import win32ui
        from PIL import Image

        if not handle or not win32gui.IsWindow(handle) or win32gui.IsIconic(handle):
            return None
        try:  # real pixels on a scaled (125 %, 150 %) display, for this thread only
            ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:
            pass
        left, top, right, bottom = win32gui.GetWindowRect(handle)
        width, height = right - left, bottom - top
        if width < 80 or height < 80:
            return None
        window_dc = win32gui.GetWindowDC(handle)
        source = win32ui.CreateDCFromHandle(window_dc)
        memory = source.CreateCompatibleDC()
        bitmap = win32ui.CreateBitmap()
        bitmap.CreateCompatibleBitmap(source, width, height)
        memory.SelectObject(bitmap)
        try:
            drawn = ctypes.windll.user32.PrintWindow(handle, memory.GetSafeHdc(), 2)
            info = bitmap.GetInfo()
            image = Image.frombuffer("RGB", (info["bmWidth"], info["bmHeight"]), bitmap.GetBitmapBits(True), "raw", "BGRX", 0, 1)
        finally:
            win32gui.DeleteObject(bitmap.GetHandle())
            memory.DeleteDC()
            source.DeleteDC()
            win32gui.ReleaseDC(handle, window_dc)
        if not drawn or max(high for _low, high in image.getextrema()) < 10:
            return None
        image.thumbnail((1600, 1600))
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=85)
        return buffer.getvalue()
    except Exception:
        return None


def _active_window_title() -> str:
    try:
        import win32gui

        return win32gui.GetWindowText(win32gui.GetForegroundWindow())
    except Exception:
        return ""


# --- the window the owner is working in (Roadmap 2.2, D88) -----------------------------------------------------

# Jarvis's own console window never counts as "what you're doing" (D138: the console's title changed with the HUD,
# D114, and the old one alone let the console count as the owner's window).
JARVIS_TITLES = ("J.A.R.V.I.S // Command Console", "JARVIS // Desktop Assistant")
_last_window: dict[str, object] = {}
_watcher_started = False


def _foreground() -> tuple[str, str, int]:
    """The title, program and handle of the window in front ("", "", 0 when it cannot be read)."""
    try:
        import psutil
        import win32gui
        import win32process

        handle = win32gui.GetForegroundWindow()
        title = win32gui.GetWindowText(handle).strip()
        program = psutil.Process(win32process.GetWindowThreadProcessId(handle)[1]).name()
        return title, program, handle
    except Exception:
        return "", "", 0


def note_foreground(title: str, program: str, handle: int = 0, now: float | None = None) -> None:
    """Remember the window in front, unless it is Jarvis itself, the taskbar or a nameless window."""
    if not title or any(title.startswith(own) for own in JARVIS_TITLES) or title == "Program Manager":
        return
    _last_window.update(title=title[:120], program=program, handle=handle, seen=time.monotonic() if now is None else now)


def start_watching(interval: float = 1.0) -> None:
    """Check the window in front once a second, in the background. Only its title is kept, nothing else."""
    global _watcher_started
    if _watcher_started or os.getenv("JARVIS_SCREEN_CONTEXT", "on").lower() in {"0", "off", "no", "false"}:
        return
    _watcher_started = True

    def watch() -> None:
        while True:
            note_foreground(*_foreground())
            time.sleep(interval)

    threading.Thread(target=watch, name="Jarvis window watcher", daemon=True).start()


def working_window() -> str:
    """One line for the language model: the owner's window in front (seen in the last 10 minutes), or ""."""
    if not _last_window or time.monotonic() - float(_last_window["seen"]) > 600:
        return ""
    return f"The window the owner is working in: \"{_last_window['title']}\" ({_last_window['program']})."


_resting: dict[str, float] = {}  # vision model -> when it may be tried again


@quick_tool(
    "look_at_screen",
    "Look at the owner's screen right now and answer a question about it (what is open, which section of a course, "
    "what an error says), or read the text on the screen aloud. Use it whenever the owner says 'this' or 'here', or "
    "asks about what they are looking at.",
    {"question": "what the owner wants to know about the screen"},
)
def look_at_screen(question: str = "") -> str:
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key:
        return "I can't look at the screen: no Gemini key is set."
    # Newest first, then older ones: one overloaded model (503) or an exhausted quota (429) must not leave Jarvis
    # blind (D97). JARVIS_VISION_MODEL (one) or JARVIS_VISION_MODELS (a list) change it.
    models = [m.strip() for m in (os.getenv("JARVIS_VISION_MODELS") or os.getenv("JARVIS_VISION_MODEL")
              or "gemini-3.5-flash-lite,gemini-flash-latest,gemini-3.8-flash,gemini-2.5-flash").split(",") if m.strip()]
    # The lite model first: reading text and describing a screen is easy, and on 2026-12-01 it answered in 3 s while
    # the others were overloaded (503) or hung. A model that just failed rests for two minutes.
    models = [m for m in models if _resting.get(m, 0) <= time.monotonic()] or models
    question = str(question or "").strip() or "Describe what is on the screen."
    try:
        title = _active_window_title()
        working = _last_window.get("title") if _last_window else None
        reading = bool(re.search(r"read|word for word|text", question, re.I))
        picture = None
        if working and (reading or any(title.startswith(own) for own in JARVIS_TITLES)):
            # Jarvis's own window is in front (the owner is talking to it), or the owner wants text read: look at the
            # window they were working in, not at whatever covers it (D96).
            picture = _window_jpeg(int(_last_window.get("handle") or 0))
        if picture is not None:
            what = f"This is a picture of the window the user is working in, \"{working}\"."
            hint = ""
        else:
            picture = _screenshot_jpeg()
            what = f"This is a screenshot of the user's screen (active window title: {title or 'unknown'})."
            hint = f" The user was last working in \"{working}\"; when they say 'this' or 'here' they mean that window." if working and working != title else ""
        image = base64.b64encode(picture).decode("ascii")
        prompt = (
            f"{what}{hint} "
            "If the user wants text read out, copy the visible text word for word, in reading order, from the window "
            "they mean (skip menus, toolbars and ads); otherwise answer briefly and concretely, in plain words, for "
            f"someone who will hear it spoken. Question: {question}"
        )
        body = {"contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": image}}]}]}
    except Exception as error:
        return f"I couldn't look at the screen: {error}"
    problems = []
    for model in models:
        try:
            response = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                params={"key": key}, json=body, timeout=12,
            )
            if response.status_code in (404, 429) or response.status_code >= 500:
                problems.append(f"{model} {response.status_code}")
                _resting[model] = time.monotonic() + 120
                continue  # busy, out of quota or gone: the next model
            response.raise_for_status()
            parts = response.json()["candidates"][0]["content"]["parts"]
            text = " ".join(part.get("text", "") for part in parts if not part.get("thought")).strip()
            return text[:2500] or "I couldn't make anything out."
        except (httpx.TimeoutException, httpx.TransportError) as error:
            problems.append(f"{model} {type(error).__name__}")
            _resting[model] = time.monotonic() + 120
        except Exception as error:
            return f"I couldn't look at the screen: {error}"
    print(f"Jarvis: every vision model failed ({', '.join(problems)}).")
    return "I couldn't look at the screen: Google's vision models are all busy right now. Try again in a minute."
