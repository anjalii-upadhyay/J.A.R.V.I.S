# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L32-34 class AppShortcut
# L38-40 class ChromeProfile
# L43-44 def _norm
# L47-53 def _default_app_roots
# L56-72 def discover_apps: Find apps exposed through Windows Start Menu shortcuts.
# L78-100 def _store_apps: Microsoft Store apps (ChatGPT, WhatsApp, Spotify, ...), which have no S…
# L103-114 def _find_app
# L117-120 def _launch_shortcut
# L123-129 def _chrome_user_data_dir
# L132-162 def _load_chrome_profiles
# L165-172 def list_chrome_profiles
# L175-193 def _best_profile: The profile whose name is closest to what was said ("Anjali Upathya" ->…
# L196-266 def open_chrome_profile
# L269-369 def try_handle_message: Handle a supported local action, or return None for ordinary chat.
# L372-380 def handle_message: Handle a safe local command, with a help response for unsupported input.
# ==== END FILE MAP ====
"""Safe text commands for opening installed apps and configured projects."""

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from jarvis.actions import laptop_tools


@dataclass(frozen=True)
class AppShortcut:
    name: str
    path: Path


@dataclass(frozen=True)
class ChromeProfile:
    name: str
    directory: str


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _default_app_roots() -> tuple[Path, ...]:
    roots = []
    for variable in ("APPDATA", "PROGRAMDATA"):
        value = os.getenv(variable)
        if value:
            roots.append(Path(value) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    return tuple(roots)


def discover_apps(roots: Iterable[Path] | None = None) -> list[AppShortcut]:
    """Find apps exposed through Windows Start Menu shortcuts."""
    shortcuts = []
    seen_paths = set()
    for root in _default_app_roots() if roots is None else roots:
        if not root.is_dir():
            continue
        for path in root.rglob("*.lnk"):
            resolved = path.resolve()
            key = os.path.normcase(str(resolved))
            if key not in seen_paths:
                seen_paths.add(key)
                shortcuts.append(AppShortcut(path.stem, resolved))
    if roots is None:
        known = {_norm(app.name) for app in shortcuts}
        shortcuts += [app for app in _store_apps() if _norm(app.name) not in known]
    return sorted(shortcuts, key=lambda app: (app.name.casefold(), str(app.path).casefold()))


_store_cache: tuple[float, list[AppShortcut]] = (0.0, [])


def _store_apps() -> list[AppShortcut]:
    """Microsoft Store apps (ChatGPT, WhatsApp, Spotify, ...), which have no Start Menu shortcut file. Windows lists
    them in Get-StartApps; they open through shell:AppsFolder\\<AppID>. Cached for 10 minutes (it takes about 1 s)."""
    global _store_cache
    import time

    if time.monotonic() - _store_cache[0] < 600:
        return _store_cache[1]
    apps: list[AppShortcut] = []
    try:
        done = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-StartApps | ConvertTo-Json -Compress"],
            capture_output=True, text=True, timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        entries = json.loads(done.stdout or "[]")
        for entry in entries if isinstance(entries, list) else [entries]:
            app_id, name = str(entry.get("AppID", "")), str(entry.get("Name", "")).strip()
            if "!" in app_id and name and re.fullmatch(r"[\w.\-]+![\w.\-]+", app_id):  # Store apps only
                apps.append(AppShortcut(name, Path(f"shell:AppsFolder\\{app_id}")))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    _store_cache = (time.monotonic(), apps)
    return apps


def _find_app(name: str, apps: list[AppShortcut]) -> tuple[AppShortcut | None, list[AppShortcut]]:
    wanted = _norm(name)
    exact = [app for app in apps if _norm(app.name) == wanted]
    if exact:
        # Two Start-menu shortcuts with the very same name (yours and all users') are one app (D117: live,
        # "More than one app matches 'Visual Studio Code': Visual Studio Code.").
        return exact[0], []
    matches = exact or [
        app for app in apps
        if wanted and (wanted in _norm(app.name) or _norm(app.name) in wanted)
    ]
    return (matches[0], []) if len(matches) == 1 else (None, matches)


def _launch_shortcut(path: Path) -> None:
    if not hasattr(os, "startfile"):
        raise OSError("Opening Windows Start Menu shortcuts is only supported on Windows.")
    os.startfile(str(path))


def _chrome_user_data_dir(user_data_dir: Path | None = None) -> Path | None:
    if user_data_dir is not None:
        return user_data_dir
    local_app_data = os.getenv("LOCALAPPDATA")
    if not local_app_data:
        return None
    return Path(local_app_data) / "Google" / "Chrome" / "User Data"


def _load_chrome_profiles(
    user_data_dir: Path | None = None,
) -> tuple[list[ChromeProfile], str]:
    root = _chrome_user_data_dir(user_data_dir)
    if root is None:
        return [], "Couldn't locate Chrome's user data folder."
    try:
        state = json.loads((root / "Local State").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [], "Chrome profile information wasn't found. Open Chrome once, then try again."
    except (OSError, json.JSONDecodeError) as error:
        return [], f"Couldn't read Chrome profile information: {error}"

    cache = state.get("profile", {}).get("info_cache", {})
    profiles = []
    if isinstance(cache, dict):
        for directory, metadata in cache.items():
            if (
                not isinstance(directory, str)
                or directory in {".", ".."}
                or directory.startswith("-")
                or "/" in directory
                or "\\" in directory
                or not isinstance(metadata, dict)
            ):
                continue
            name = metadata.get("name")
            if name and (root / directory).is_dir():
                profiles.append(ChromeProfile(str(name), directory))
    profiles.sort(key=lambda profile: profile.name.casefold())
    return profiles, ""


def list_chrome_profiles(user_data_dir: Path | None = None) -> str:
    profiles, error = _load_chrome_profiles(user_data_dir)
    if error:
        return error
    if not profiles:
        return "No Chrome profiles were found."
    names = ", ".join(profile.name for profile in profiles)
    return f"Chrome profiles: {names}. Use 'open Chrome profile NAME' to open one."


def _best_profile(name: str, profiles: list[ChromeProfile]) -> tuple[ChromeProfile | None, list[ChromeProfile]]:
    """The profile whose name is closest to what was said ("Anjali Upathya" -> "Anjali Upadhyay", not "Anjali").

    Returns (the profile, or None and the near ties when it is unclear)."""
    import difflib

    wanted = _norm(name)
    exact = [profile for profile in profiles if _norm(profile.name) == wanted]
    if len(exact) == 1:
        return exact[0], []
    scored = sorted(
        ((difflib.SequenceMatcher(None, wanted, _norm(profile.name)).ratio(), profile) for profile in profiles),
        key=lambda pair: pair[0],
        reverse=True,
    )
    if not scored or scored[0][0] < 0.6:
        return None, []
    close = [profile for score, profile in scored if scored[0][0] - score < 0.05]
    return (scored[0][1], []) if len(close) == 1 else (None, close)


def open_chrome_profile(
    name: str | None = None,
    url: str | None = None,
    *,
    user_data_dir: Path | None = None,
    browser_path: str | None = None,
    launch: Callable[..., object] = subprocess.Popen,
) -> str:
    root = _chrome_user_data_dir(user_data_dir)
    if root is None:
        return "Couldn't locate Chrome's user data folder."
    profiles, error = _load_chrome_profiles(root)
    if error:
        return error

    from jarvis.actions.web_tools import _load_prefs, _save_prefs, clean_url

    if not name:  # no name given: use the profile you chose last time
        name = _load_prefs().get("chrome_profile")
        if not name:
            return f"Which Chrome profile should I use? {list_chrome_profiles(root)}"
    target, ties = _best_profile(name, profiles)
    if target is None:
        if ties:
            names = ", ".join(profile.name for profile in ties)
            return f"More than one Chrome profile matches '{name}': {names}. Please name one exactly."
        return f"I couldn't find a Chrome profile named '{name}'. {list_chrome_profiles(root)}"
    address = None
    # Chrome's own pages the owner may ask for ("open my downloads in Chrome", D117). Only these, never chrome:// at large.
    chrome_pages = {"chrome://downloads", "chrome://history", "chrome://bookmarks", "chrome://settings", "chrome://extensions"}
    if url and str(url).strip().rstrip("/").lower() in chrome_pages:
        address = str(url).strip().rstrip("/").lower()
    elif url:
        address = clean_url(url)
        if address is None:
            return f"'{url}' is not a web address I can open."
    matches = [target]

    if browser_path is None:
        from jarvis.actions.web_tools import discover_installed_browsers

        chrome = next(
            (browser for browser in discover_installed_browsers() if browser["key"] == "chrome"),
            None,
        )
        if chrome is None or not chrome["path"]:
            return "Google Chrome wasn't found."
        browser_path = chrome["path"]

    profile = matches[0]
    if os.getenv("JARVIS_DRY_RUN") == "1":
        return f"[dry run] would open Chrome profile '{profile.name}'" + (f" at {address}." if address else ".")
    try:
        launch(
            [
                browser_path,
                f"--user-data-dir={root}",
                f"--profile-directory={profile.directory}",
                "--new-window",
                *([address] if address else []),
            ],
            cwd=str(root),
        )
    except OSError as error:
        return f"I couldn't open Chrome profile '{profile.name}': {error}"
    prefs = _load_prefs()
    prefs["chrome_profile"] = profile.name  # remembered, so "open YouTube on my profile" needs no name next time
    _save_prefs(prefs)
    if address:
        return f"Opened {address} in your Chrome profile '{profile.name}'."
    return f"Opened Chrome profile '{profile.name}'."


def try_handle_message(
    message: str,
    *,
    app_roots: Iterable[Path] | None = None,
    launch: Callable[[Path], None] = _launch_shortcut,
) -> str | None:
    """Handle a supported local action, or return None for ordinary chat."""
    text = (message or "").strip()
    normalized = _norm(text)
    if not text:
        return None

    if normalized in {"help", "commands", "whatcanido", "whatappscanyouopen"}:
        return (
            "Ask a question for a Gemini reply, or use the mic button to dictate. For local actions, "
            "try 'list apps', 'open calculator', 'open Claude Code', 'list Chrome profiles', "
            "or 'open Chrome profile NAME'."
        )

    if normalized in {"listapps", "showapps", "whatappsareinstalled"}:
        apps = discover_apps(app_roots)
        if not apps:
            return "I couldn't find any Start Menu app shortcuts."
        names = list(dict.fromkeys(app.name for app in apps))
        shown = names[:50]
        remainder = len(names) - len(shown)
        suffix = f"\n…and {remainder} more." if remainder else ""
        return "Installed apps: " + ", ".join(shown) + suffix

    if normalized in {"listprojects", "showprojects", "whatprojectsareavailable"}:
        return laptop_tools.list_projects()

    if normalized in {"listchromeprofiles", "showchromeprofiles", "chromeprofiles"}:
        return list_chrome_profiles()

    claude_match = re.fullmatch(
        r"(?:(?:please|can you|could you)\s+)?(?:open|launch|start)\s+"
        r"(?:the\s+)?claude(?:\s+code)?[.!?]*",
        text,
        flags=re.IGNORECASE,
    )
    if claude_match:
        return laptop_tools.open_claude_code()

    chrome_profile_match = re.fullmatch(
        r"(?:(?:please|can you|could you)\s+)?(?:open|launch|start)\s+"
        r"(?:the\s+)?(?:chrome\s+)?profile\s+(.+)",
        text,
        flags=re.IGNORECASE,
    )
    if chrome_profile_match is None:
        chrome_profile_match = re.fullmatch(
            r"(?:(?:please|can you|could you)\s+)?(?:open|launch|start)\s+"
            r"(?:the\s+)?(.+?)\s+profile(?:\s*\([^)]*\))?",
            text,
            flags=re.IGNORECASE,
        )
    if chrome_profile_match:
        profile_name = chrome_profile_match.group(1).strip(" .!?")
        return open_chrome_profile(profile_name)

    project_match = re.fullmatch(
        r"(?:(?:please|can you|could you)\s+)?(?:open|launch|start)\s+(?:the\s+)?project(?:\s+(.+))?",
        text,
        flags=re.IGNORECASE,
    )
    if project_match:
        name = (project_match.group(1) or "").strip(" .!?")
        if not name:
            return "Name a project, for example 'open project JARVIS'."
        try:
            return laptop_tools.open_project(name)
        except OSError as error:
            return f"I couldn't open project '{name}': {error}"

    app_match = re.fullmatch(
        r"(?:(?:please|can you|could you)\s+)?(?:open|launch|start|run)\s+"
        r"(?:(?:the\s+)?(?:app|application)\s+)?(.+?)"
        r"(?:\s+app)?[.!?]*",
        text,
        flags=re.IGNORECASE,
    )
    if not app_match:
        return None

    name = app_match.group(1).strip(" .!?")
    if not name:
        return "Name the app you want to open, for example 'open calculator'."

    app, matches = _find_app(name, discover_apps(app_roots))
    if app is None:
        if matches:
            names = ", ".join(dict.fromkeys(candidate.name for candidate in matches))
            return f"More than one app matches '{name}': {names}. Please name one exactly."
        return f"I couldn't find an installed app named '{name}'. Type 'list apps' to see available apps."

    try:
        launch(app.path)
    except OSError as error:
        return f"I couldn't open {app.name}: {error}"
    return f"Opened {app.name}."


def handle_message(
    message: str,
    *,
    app_roots: Iterable[Path] | None = None,
    launch: Callable[[Path], None] = _launch_shortcut,
) -> str:
    """Handle a safe local command, with a help response for unsupported input."""
    response = try_handle_message(message, app_roots=app_roots, launch=launch)
    return response or "I didn't recognize that. Type 'help' for the supported commands."
