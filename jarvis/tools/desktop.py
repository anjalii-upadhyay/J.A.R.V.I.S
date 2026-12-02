# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L105-106 def _home
# L109-112 def _send_keys
# L115-118 def _top_windows
# L121-128 def _app_name
# L131-132 def _start
# L135-141 def _when
# L147-160 def build_search_sql: The Windows Search SQL for a file-name prefix search under the user's f…
# L163-179 def _search_index
# L182-185 def _walk_roots
# L191-194 def _words_of
# L197-207 def _name_matches: A file name said from memory (D116): "voiced first agri assistant probl…
# L210-240 def _search_walk: Slow fallback: walk the usual folders (bounded depth and count) for nam…
# L243-244 def _numbered
# L253-274 def find_files
# L277-281 def _resolve_shortcut
# L284-285 def _recent_folder
# L289-309 def recent_files
# L312-320 def _known_folder
# L330-363 def folder_contents
# L366-377 def open_path
# L383-401 def _window_rows: (window, app name, title) for visible top-level windows with a title.
# L405-412 def list_windows
# L415-427 def find_window: Best (window, app, title) for the words in `which`, or None. Title matc…
# L430-442 def _with_window
# L446-447 def focus_window
# L451-452 def minimize_window
# L456-457 def maximize_window
# L467-478 def snap_window
# L495-504 def media
# L517-542 def volume
# L553-572 def youtube_key
# L576-583 def list_apps
# L591-594 def now_playing
# ==== END FILE MAP ====
"""Desktop quick tools: find and open files, list and arrange windows, media and volume keys, YouTube shortcuts.

Everything Windows-specific (win32com, pywinauto, os.startfile) is imported lazily inside small helpers so the
module imports anywhere and tests can swap the helpers out. Closing windows is deliberately not a quick tool:
it can lose unsaved work, so it always goes through an approved action instead.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path

from jarvis.core.tools import quick_tool

MAX_RESULTS = 8
WALK_DEPTH = 4
WALK_LIMIT = 3000

KIND_FILTERS = {
    "document": "System.Kind = 'document'",
    "doc": "System.Kind = 'document'",
    "pdf": "System.FileExtension = '.pdf'",
    "image": "System.Kind = 'picture'",
    "picture": "System.Kind = 'picture'",
    "photo": "System.Kind = 'picture'",
    "video": "System.Kind = 'video'",
    "music": "System.Kind = 'music'",
    "audio": "System.Kind = 'music'",
    "folder": "System.Kind = 'folder'",
}

FOLDER_WORDS = {
    "downloads": "Downloads",
    "download": "Downloads",
    "documents": "Documents",
    "docs": "Documents",
    "desktop": "Desktop",
    "pictures": "Pictures",
    "photos": "Pictures",
}

MEDIA_KEYS = {
    "play_pause": "{VK_MEDIA_PLAY_PAUSE}",
    "play": "{VK_MEDIA_PLAY_PAUSE}",
    "pause": "{VK_MEDIA_PLAY_PAUSE}",
    "next": "{VK_MEDIA_NEXT_TRACK}",
    "previous": "{VK_MEDIA_PREV_TRACK}",
    "prev": "{VK_MEDIA_PREV_TRACK}",
}

VOLUME_KEYS = {"up": "VK_VOLUME_UP", "down": "VK_VOLUME_DOWN", "mute": "VK_VOLUME_MUTE"}

YOUTUBE_KEYS = {
    "rewind": ("j", "went back 10 seconds"),
    "forward": ("l", "skipped ahead 10 seconds"),
    "replay": ("0", "jumped to the start"),
    "faster": ("{VK_SHIFT down}.{VK_SHIFT up}", "sped it up"),
    "slower": ("{VK_SHIFT down},{VK_SHIFT up}", "slowed it down"),
    "captions": ("c", "toggled captions"),
    "fullscreen": ("f", "toggled full screen"),
    "pause": ("k", "toggled play/pause"),
    "play": ("k", "toggled play/pause"),
}


# ---------------------------------------------------------------- helpers (patched in tests)


def _home() -> Path:
    return Path.home()


def _send_keys(keys: str) -> None:
    from pywinauto.keyboard import send_keys

    send_keys(keys)


def _top_windows() -> list:
    from pywinauto import Desktop

    return Desktop(backend="uia").windows()


def _app_name(pid: int) -> str:
    try:
        import psutil

        name = psutil.Process(pid).name()
    except Exception:
        return "?"
    return name[:-4] if name.lower().endswith(".exe") else name


def _start(path: str) -> None:
    os.startfile(path)  # type: ignore[attr-defined]  # Windows only


def _when(value) -> str:
    try:
        if isinstance(value, (int, float)):
            value = datetime.fromtimestamp(value)
        return value.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(value)[:16]


# ---------------------------------------------------------------- files


def build_search_sql(query: str, kind: str = "", home: Path | None = None) -> str:
    """The Windows Search SQL for a file-name prefix search under the user's folder."""
    clean = query.replace('"', " ").replace("'", "''").replace("*", " ").strip()
    clean = " ".join(clean.split())
    scope = (home or _home()).as_posix()
    sql = (
        f"SELECT TOP {MAX_RESULTS} System.ItemPathDisplay, System.DateModified FROM SystemIndex "
        f"WHERE CONTAINS(System.FileName, '\"{clean}*\"') AND SCOPE='file:{scope}'"
    )
    kind = (kind or "").strip().lower()
    extra = KIND_FILTERS.get(kind) or KIND_FILTERS.get(kind.rstrip("s"))
    if extra:
        sql += f" AND {extra}"
    return sql + " ORDER BY System.DateModified DESC"


def _search_index(query: str, kind: str) -> list[tuple[str, str]]:
    import win32com.client

    connection = win32com.client.Dispatch("ADODB.Connection")
    connection.Open("Provider=Search.CollatorDSO;Extended Properties='Application=Windows';")
    try:
        records = win32com.client.Dispatch("ADODB.Recordset")
        records.Open(build_search_sql(query, kind), connection)
        found = []
        while not records.EOF:
            path = records.Fields.Item("System.ItemPathDisplay").Value
            found.append((str(path), _when(records.Fields.Item("System.DateModified").Value)))
            records.MoveNext()
        records.Close()
        return found
    finally:
        connection.Close()


def _walk_roots() -> list[Path]:
    home = _home()
    # Downloads first: "the file I just downloaded" is the usual case, and the walk stops after WALK_LIMIT names.
    return [home / name for name in ("Downloads", "Desktop", "OneDrive/Desktop", "Documents", "OneDrive/Documents", "Pictures", "OneDrive")]


_SKIP_WORDS = {"the", "a", "an", "of", "my", "file", "files", "pdf", "doc", "document", "folder", "and", "for", "in"}


def _words_of(text: str) -> list[str]:
    import re

    return [word for word in re.split(r"[^a-z0-9]+", text.lower()) if word]


def _name_matches(needle: str, words: list[str], name: str) -> bool:
    """A file name said from memory (D116): "voiced first agri assistant problem statement" is
    Voice_First_Agri_Assistant_Problem_Statement (2).pdf. Separators don't count, a word matches by its first four
    letters, and three quarters of the words must be there."""
    if needle in name.lower():
        return True
    if not words:
        return False
    have = {word[:4] for word in _words_of(name)}
    hits = sum(1 for word in words if word[:4] in have)
    return hits >= max(1, round(0.75 * len(words)))


def _search_walk(query: str, kind: str = "") -> list[tuple[str, str]]:
    """Slow fallback: walk the usual folders (bounded depth and count) for names like the query."""
    needle = query.lower().strip()
    words = [word for word in _words_of(needle) if word not in _SKIP_WORDS]
    want_folder = (kind or "").lower().startswith("folder")
    matches: list[tuple[float, str]] = []
    seen = 0
    for root in _walk_roots():
        if not root.is_dir():
            continue
        base_depth = len(root.parts)
        for directory, folders, files in os.walk(root):
            depth = len(Path(directory).parts) - base_depth
            if depth >= WALK_DEPTH:
                folders[:] = []
            folders[:] = [name for name in folders if not name.startswith(".")]
            names = folders if want_folder else files
            seen += len(folders) + len(files)
            for name in names:
                if _name_matches(needle, words, name):
                    full = os.path.join(directory, name)
                    try:
                        matches.append((os.path.getmtime(full), full))
                    except OSError:
                        pass
            if seen >= WALK_LIMIT:
                break
        if seen >= WALK_LIMIT:
            break
    matches.sort(reverse=True)
    return [(path, _when(stamp)) for stamp, path in matches[:MAX_RESULTS]]


def _numbered(found: list[tuple[str, str]]) -> str:
    return "\n".join(f"{number}. {path} (modified {when})" for number, (path, when) in enumerate(found, 1))


@quick_tool(
    "find_files",
    "Find files or folders on this PC by name (Windows Search index), newest first.",
    {"query": "words in the file name", "kind": "optional: document, pdf, image, video, music, folder"},
    level=0,
)
def find_files(query: str = "", kind: str = "") -> str:
    query = str(query or "").strip()
    if not query:
        return "Tell me what file name to look for."
    try:
        found = _search_index(query, kind)
        source = "index"
    except Exception:
        found, source = [], "failed"
    if not found:
        try:
            found = _search_walk(query, kind)
        except Exception as error:
            return f"Search failed: {error}"
    # Your files, not developer clutter: program caches and libraries under AppData, conda or .venv never count.
    clutter = ("\\appdata\\", "\\miniconda", "\\anaconda", "\\site-packages\\", "\\node_modules\\", "\\.venv\\", "\\__pycache__\\", "\\.git\\")
    if source == "index":  # the folder walk only covers your own folders already
        found = [item for item in found if not any(part in str(item[0]).lower() for part in clutter)]
    if not found:
        return f'No files matching "{query}" found.'
    note = "" if source == "index" else " (searched the usual folders; the search index was unavailable or empty)"
    return f'Files matching "{query}"{note}:\n{_numbered(found)}'


def _resolve_shortcut(link: str) -> str:
    import win32com.client

    shell = win32com.client.Dispatch("WScript.Shell")
    return shell.CreateShortcut(link).TargetPath


def _recent_folder() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Recent"


@quick_tool("recent_files", "The files most recently opened on this PC, newest first.", level=0)
def recent_files() -> str:
    try:
        links = sorted(_recent_folder().glob("*.lnk"), key=lambda link: link.stat().st_mtime, reverse=True)
    except Exception as error:
        return f"Could not read recent files: {error}"
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for link in links:
        try:
            target = _resolve_shortcut(str(link))
        except Exception:
            continue
        if not target or target.lower() in seen or not os.path.exists(target):
            continue
        seen.add(target.lower())
        found.append((target, _when(link.stat().st_mtime)))
        if len(found) >= 10:
            break
    if not found:
        return "No recent files found."
    return "Recent files:\n" + "\n".join(f"{n}. {path} (opened {when})" for n, (path, when) in enumerate(found, 1))


def _known_folder(word: str) -> Path | None:
    name = FOLDER_WORDS.get(word.strip().lower())
    if not name:
        return None
    home = _home()
    for candidate in (home / name, home / "OneDrive" / name):
        if candidate.is_dir():
            return candidate
    return home / name


@quick_tool(
    "folder_contents",
    "List what is in a folder (Downloads, Documents, Desktop, Pictures, ... or a full path), newest first; can keep "
    "only files changed today or in the last few days ('what did I download today?').",
    {"folder": "downloads, documents, desktop, pictures, videos, music, or a path", "since": "optional: today, yesterday, week, or a number of days"},
    level=0,
)
def folder_contents(folder: str = "downloads", since: str = "") -> str:
    text = str(folder or "downloads").strip().strip('"')
    target = _known_folder(text) or Path(os.path.expandvars(os.path.expanduser(text)))
    if not target.is_dir():
        return f"I can't find the folder {target}."
    now = datetime.now()
    word = str(since or "").strip().lower()
    start = None
    if word == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif word == "yesterday":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)
    elif word in {"week", "this week", "7"}:
        start = now - timedelta(days=7)
    elif word.isdigit():
        start = now - timedelta(days=int(word))
    try:
        entries = sorted(target.iterdir(), key=lambda item: item.stat().st_mtime, reverse=True)
    except OSError as error:
        return f"Could not read {target}: {error}"
    found = []
    for item in entries:
        changed = datetime.fromtimestamp(item.stat().st_mtime)
        if start is not None and changed < start:
            break  # newest first: everything after this is older
        if item.name.lower() in {"desktop.ini", "thumbs.db"}:
            continue
        found.append((item.name + ("\\" if item.is_dir() else ""), changed.strftime("%d %b %H:%M")))
        if len(found) >= 20:
            break
    when = f" since {start:%d %b %H:%M}" if start else ""
    if not found:
        return f"Nothing in {target}{when}."
    return f"{target}{when}, newest first:\n{_numbered(found)}"


def open_path(path: str = "") -> str:
    text = str(path or "").strip().strip('"')
    if not text:
        return "Tell me which file or folder to open."
    target = _known_folder(text) or Path(os.path.expandvars(os.path.expanduser(text)))
    if not target.exists():
        return f"I can't find {target}."
    try:
        _start(str(target))
    except Exception as error:
        return f"Could not open {target}: {error}"
    return f"Opened {target}."


# ---------------------------------------------------------------- windows


def _window_rows() -> list[tuple[object, str, str]]:
    """(window, app name, title) for visible top-level windows with a title."""
    try:  # pywinauto needs COM on whichever thread runs the tool ("CoInitialize has not been called", D98)
        import pythoncom

        pythoncom.CoInitialize()
    except Exception:
        pass
    rows = []
    for window in _top_windows():
        try:
            title = window.window_text()
            if not title or not window.is_visible():
                continue
            app = _app_name(window.process_id())
        except Exception:
            continue
        rows.append((window, app, title))
    return rows


@quick_tool("list_windows", "List the open windows (app and title).", level=0)
def list_windows() -> str:
    try:
        rows = _window_rows()
    except Exception as error:
        return f"Could not list windows: {error}"
    if not rows:
        return "No open windows."
    return "\n".join(f"{n}. {app} — {title}" for n, (_, app, title) in enumerate(rows, 1))


def find_window(which: str, rows=None):
    """Best (window, app, title) for the words in `which`, or None. Title matches count a little more."""
    words = [word for word in str(which or "").lower().split() if word not in ("the", "window", "app")]
    if not words:
        return None
    best, best_score = None, 0.0
    for row in rows if rows is not None else _window_rows():
        _, app, title = row
        title_l, app_l = title.lower(), app.lower()
        score = sum(1.0 if word in title_l else 0.9 if word in app_l else 0.0 for word in words)
        if score > best_score:
            best, best_score = row, score
    return best


def _with_window(which: str, verb: str, done: str, act) -> str:
    try:
        row = find_window(which)
    except Exception as error:
        return f"Could not look at the windows: {error}"
    if row is None:
        return f'No open window matches "{which}".'
    window, app, title = row
    try:
        act(window)
    except Exception as error:
        return f"Could not {verb} {app} — {title}: {error}"
    return f"{done} {app} — {title}."


@quick_tool("focus_window", "Bring a window to the front.", {"which": "words from its title or app name"}, level=0, final=True)
def focus_window(which: str = "") -> str:
    return _with_window(which, "focus", "Focused", lambda window: window.set_focus())


@quick_tool("minimize_window", "Minimize a window.", {"which": "words from its title or app name"}, level=0, final=True)
def minimize_window(which: str = "") -> str:
    return _with_window(which, "minimize", "Minimized", lambda window: window.minimize())


@quick_tool("maximize_window", "Maximize a window.", {"which": "words from its title or app name"}, level=0, final=True)
def maximize_window(which: str = "") -> str:
    return _with_window(which, "maximize", "Maximized", lambda window: window.maximize())


@quick_tool(
    "snap_window",
    "Snap a window to the left or right half of the screen.",
    {"which": "words from its title or app name", "side": "left or right"},
    level=0,
    final=True,
)
def snap_window(which: str = "", side: str = "left") -> str:
    side = str(side or "left").strip().lower()
    if side not in ("left", "right"):
        return 'Side must be "left" or "right".'
    arrow = "{LEFT}" if side == "left" else "{RIGHT}"

    def snap(window) -> None:
        window.set_focus()
        _send_keys("{VK_LWIN down}" + arrow + "{VK_LWIN up}")

    result = _with_window(which, "snap", "Snapped", snap)
    return result[:-1] + f" to the {side}." if result.startswith("Snapped") else result


# ---------------------------------------------------------------- media and volume


@quick_tool(
    "media",
    "Control whatever is playing (a YouTube video in Chrome, Spotify...) through Windows' media controls, whichever "
    "window is in front: play, pause, resume, next, previous, rewind or forward by some seconds, restart, or seek to a time.",
    {
        "command": "play, pause, play_pause, next, previous, rewind, forward, restart or seek",
        "seconds": "for rewind/forward: how many seconds (default 10); for seek: the position in seconds",
    },
    level=0,
    final=True,
)
def media(command: str = "play_pause", seconds: str = "10") -> str:
    from jarvis.tools.media_session import control

    command = str(command or "").strip().lower().replace(" ", "_").replace("/", "_")
    command = {"resume": "play", "skip": "next", "back": "rewind", "replay": "restart", "fast_forward": "forward"}.get(command, command)
    try:
        amount = float(seconds) if str(seconds).strip() else 10.0
    except (TypeError, ValueError):
        amount = 10.0
    return control(command, amount, prefer="chrome" if command in {"rewind", "forward", "restart", "seek"} else "")


@quick_tool(
    "volume",
    "Change the system volume.",
    {
        "command": "up, down, mute, set (to an exact level) or get (what it is now)",
        "steps": "up/down: how many steps of 2 %, default 5; set: the level from 0 to 100",
    },
    level=0,
    final=True,
)
def volume(command: str = "up", steps="5") -> str:
    from jarvis.tools.media_session import press_volume

    command = str(command or "").strip().lower()
    if command in {"set", "get"}:
        from jarvis.tools import media_session

        try:
            if command == "get":
                return f"The volume is at {media_session.get_volume()} %."
            return f"Volume set to {media_session.set_volume(float(steps))} %."
        except (TypeError, ValueError):
            return "Tell me a level from 0 to 100."
        except Exception as error:
            return f"Volume failed: {error}"
    if command not in {"up", "down", "mute"}:
        return "Volume command must be up, down, mute, set or get."
    try:
        count = max(1, min(50, int(float(steps))))
    except (TypeError, ValueError):
        count = 5
    try:
        press_volume(command, count)
    except Exception as error:
        return f"Volume key failed: {error}"
    return "Toggled mute." if command == "mute" else f"Volume {command} by {count * 2} %."


@quick_tool(
    "youtube_key",
    "YouTube player settings that only the page has: faster, slower, captions or fullscreen (needs the YouTube window "
    "to come to the front). For play, pause, rewind, forward and replay use the media tool instead.",
    {"command": "faster, slower, captions, fullscreen"},
    level=0,
    final=True,
)
def youtube_key(command: str = "pause") -> str:
    command = str(command or "").strip().lower()
    if command in {"rewind", "forward", "replay", "pause", "play", "resume"}:
        return media(command)  # Windows media controls reach the video whichever window is in front
    entry = YOUTUBE_KEYS.get(command)
    if not entry:
        return "YouTube command must be rewind, forward, replay, faster, slower, captions, fullscreen or pause."
    try:
        rows = [row for row in _window_rows() if "youtube" in row[2].lower()]
    except Exception as error:
        return f"Could not look at the windows: {error}"
    if not rows:
        return "No YouTube window is open."
    keys, done = entry
    try:
        rows[0][0].set_focus()
        _send_keys(keys)
    except Exception as error:
        return f"YouTube key failed: {error}"
    return f"YouTube: {done}."


@quick_tool("list_apps", "List the apps installed on this computer that Jarvis can open (from the Start menu).")
def list_apps() -> str:
    from jarvis.actions.chat_commands import discover_apps

    try:
        names = sorted({app.name for app in discover_apps()}, key=str.lower)
    except Exception as error:
        return f"Couldn't read the app list: {error}"
    return ", ".join(names[:120]) or "No apps found."


@quick_tool(
    "now_playing",
    "What is playing right now (a YouTube video in Chrome, a song in Spotify...): title, app, playing or paused, "
    "position. Use it for 'what video is on?' instead of looking at the screen.",
)
def now_playing() -> str:
    from jarvis.tools.media_session import now_playing as check

    return check()
