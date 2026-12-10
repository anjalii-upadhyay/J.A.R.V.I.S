# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L100 --- saved state ---
# L102-103 def state_path
# L106-112 def _load
# L115-119 def _save
# L122-125 def session: The running session, or None.
# L128-130 def is_active
# L133 --- words to numbers and sites ---
# L135-157 def parse_minutes: 45, "45", "45 minutes", "1.5 hours", "2h", "an hour", "half an hour": m…
# L160-176 def normalise_site: "https://www.Reddit.com/r/x" -> "reddit.com"; "youtube" -> "youtube.com…
# L179-182 def _sites_from
# L185-191 def saved_sites: The sites I block by default: my own list if I changed it, else DEFAULT…
# L194-196 def _covers: Blocking `site` also blocks its subdomains, so "youtube.com" covers "mu…
# L199-203 def sites_for: The saved list, plus `block`, minus anything covered by `allow` (this s…
# L212-232 def focus_sites
# L235 --- the extension ---
# L237-247 def _extension: (result, "") from Chrome's extension, or (None, why not). Never raises.
# L250-257 def _block: Ask the extension to block `sites` until `ends`: ("", open tabs it swit…
# L260-266 def _unblock: Take the blocking off; the visits it stopped, as {site: count} ({} when…
# L269-274 def _blocking_running: Does the extension block right now? None when it cannot be asked.
# L277 --- laptop and phone ---
# L279-287 def _laptop_notifications: Windows notification banners on or off. False when the setting could no…
# L290-296 def _laptop_notifications_are_on
# L299-312 def _phone_dnd: The phone's Do Not Disturb, in the background (a phone that is off or a…
# L315 --- the session ---
# L317-318 def _clock
# L321-328 def _minutes_text
# L331-374 def start: Begin (or, when one is already running, restart the clock of) a focus s…
# L377-378 def _join
# L381-400 def hold: True when an alert should wait for the end of the focus session (the ca…
# L403-419 def summary: What is said when a session ends: how long, what was held, what was blo…
# L422-435 def end: Finish the session and put everything back. "" when none was running.
# L438-444 def tell
# L455-456 def focus_start
# L464-465 def focus_stop
# L473-484 def focus_status
# L487 --- the watcher ---
# L489-542 class FocusWatcher: Ends a session when its time is up (also one left over from before a re…
#   L492-496 __init__
#   L498-499 start
#   L501-502 stop
#   L504-511 _run
#   L513-542 tick: One look: ends an expired session (and tells), else makes sure Chrome b…
# ==== END FILE MAP ====
"""Focus mode (Roadmap 3.20, D156): "focus for 45 minutes" quiets everything that could pull me away.

While a session runs:
- Windows notification banners are off (Do Not Disturb), and the phone goes on Do Not Disturb when it is linked;
- Jarvis holds every alert except the urgent ones (a meeting about to start, work overdue); the held ones are listed
  when the session ends, so nothing is lost;
- the distracting sites in my own Chrome show a "Focus" page instead (the extension's declarativeNetRequest rules,
  which also end on their own at the end time if Jarvis is gone);
- when the time is up, or I say "end focus", everything goes back as it was and Jarvis says what waited.

The session is saved in ~/.jarvis/focus.json before anything is changed, so a crash or a restart in the middle
cannot leave the laptop silent: the watcher finishes an expired session the next time Jarvis starts.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from datetime import datetime
from typing import Any, Callable

from jarvis.core.store import home
from jarvis.core.tools import quick_tool

DEFAULT_MINUTES = 45
MIN_MINUTES = 1
MAX_MINUTES = 8 * 60
# Sites blocked unless I change the list. YouTube is left out on purpose: Jarvis plays music and lectures there;
# "focus, and block YouTube too" or focus_sites add turns it on (D156).
DEFAULT_SITES = (
    "instagram.com", "facebook.com", "x.com", "twitter.com", "reddit.com", "netflix.com", "primevideo.com",
    "hotstar.com", "jiohotstar.com", "tiktok.com", "snapchat.com", "twitch.tv", "9gag.com",
)
MAX_SITES = 40
# Alerts that still come through a session at full volume: a meeting about to start, work already overdue, and
# the end of focus itself. Everything else waits for the summary.
URGENT_KINDS = frozenset({"meeting", "overdue", "focus"})
HELD_LIST_LIMIT = 200  # alerts kept for the summary
SUMMARY_LISTED = 6  # alerts named in the summary; the rest are counted
WATCH_SECONDS = 20
RECHECK_BLOCK_SECONDS = 60  # how often the watcher checks the extension still blocks (it may have connected late)
BRIDGE_TIMEOUT = 10

_lock = threading.RLock()
# Wired by the server: how an alert is shown and said (JarvisState.moodle_alert).
announce: Callable[[dict], None] | None = None

_HOST = re.compile(r"^(?=.{4,100}$)[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$")
_ADDRESS = re.compile(r"^[0-9.]+$")
_UNIT = re.compile(r"^(?P<number>\d+(?:[.,]\d+)?)\s*(?P<unit>h|hr|hrs|hour|hours|m|min|mins|minute|minutes)?$")


# --- saved state -------------------------------------------------------------------------------------------------

def state_path():
    return home() / "focus.json"


def _load() -> dict:
    with _lock:  # a read must not meet the moment a save swaps the file (Windows refuses that)
        try:
            data = json.loads(state_path().read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}


def _save(data: dict) -> None:
    path = state_path()
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data), encoding="utf-8")
    temporary.replace(path)


def session() -> dict | None:
    """The running session, or None."""
    data = _load().get("session")
    return data if isinstance(data, dict) and data.get("ends") else None


def is_active(now: float | None = None) -> bool:
    current = session()
    return bool(current) and (now or time.time()) < float(current["ends"])


# --- words to numbers and sites ----------------------------------------------------------------------------------

def parse_minutes(value: Any, default: int = DEFAULT_MINUTES) -> int:
    """45, "45", "45 minutes", "1.5 hours", "2h", "an hour", "half an hour": minutes, kept between 1 and 480."""
    text = str(value if value is not None else "").strip().lower()
    if not text:
        return default
    text = re.sub(r"(\d+)\s+and a half", r"\1.5", text)  # "1 and a half hours" -> "1.5 hours"
    words = {"hour and a half": 90, "half an hour": 30, "half hour": 30, "quarter of an hour": 15, "an hour": 60,
             "one hour": 60, "two hours": 120}  # longest phrases first: "half an hour" also contains "an hour"
    for phrase, minutes in words.items():
        if phrase in text:
            return minutes
    match = _UNIT.match(text)
    if not match:
        found = re.search(r"\d+(?:[.,]\d+)?", text)
        if not found:
            return default
        number = float(found.group(0).replace(",", "."))
        unit = "h" if re.search(r"\b(h|hr|hrs|hour|hours)\b", text) else "m"
    else:
        number = float(match.group("number").replace(",", "."))
        unit = "h" if (match.group("unit") or "m").startswith("h") else "m"
    minutes = int(round(number * (60 if unit == "h" else 1)))
    return max(MIN_MINUTES, min(minutes, MAX_MINUTES))


def normalise_site(text: Any) -> str:
    """"https://www.Reddit.com/r/x" -> "reddit.com"; "youtube" -> "youtube.com"; "" for anything that is not a plain
    site name (an address, localhost, a path-only text). Jarvis's own console can never be blocked."""
    site = str(text or "").strip().lower()
    if re.search(r"\s", site):  # a site name has no spaces; "social media" must not become social.com
        return ""
    site = re.sub(r"^[a-z][a-z0-9+.-]*://", "", site)
    site = re.split(r"[/?#\s]", site, maxsplit=1)[0]
    site = site.rsplit("@", 1)[-1].split(":", 1)[0].strip(".")
    site = site.removeprefix("www.")
    if not site or site == "localhost" or _ADDRESS.match(site):
        return ""
    if "." not in site:
        site += ".com"
    if site.endswith((".local", ".localhost", ".internal", ".lan")) or not _HOST.match(site):
        return ""
    return site


def _sites_from(text: Any) -> list[str]:
    parts = re.split(r"[,;\n]+|\band\b|\bor\b|&", str(text or ""), flags=re.I)
    found = [normalise_site(part) for part in parts]
    return list(dict.fromkeys(site for site in found if site))


def saved_sites() -> list[str]:
    """The sites I block by default: my own list if I changed it, else DEFAULT_SITES."""
    chosen = _load().get("sites")
    if isinstance(chosen, list):
        cleaned = [normalise_site(site) for site in chosen]
        return list(dict.fromkeys(site for site in cleaned if site))[:MAX_SITES]
    return list(DEFAULT_SITES)


def _covers(site: str, other: str) -> bool:
    """Blocking `site` also blocks its subdomains, so "youtube.com" covers "music.youtube.com"."""
    return other == site or other.endswith("." + site)


def sites_for(block: Any = "", allow: Any = "") -> list[str]:
    """The saved list, plus `block`, minus anything covered by `allow` (this session only)."""
    chosen = list(dict.fromkeys([*saved_sites(), *_sites_from(block)]))
    allowed = _sites_from(allow)
    return [site for site in chosen if not any(_covers(free, site) or _covers(site, free) for free in allowed)][:MAX_SITES]


@quick_tool(
    "focus_sites",
    "Show or change the websites Focus mode blocks in Chrome ('block reddit when I focus', 'stop blocking YouTube', "
    "'which sites do you block').",
    {"action": "list, add or remove", "sites": "site names, for add or remove"},
)
def focus_sites(action: str = "list", sites: str = "") -> str:
    wanted = str(action or "list").strip().lower()
    named = _sites_from(sites)
    with _lock:
        data = _load()
        current = saved_sites()
        if wanted in {"add", "block"}:
            if not named:
                return "Which sites should I block when you focus?"
            current = list(dict.fromkeys([*current, *named]))[:MAX_SITES]
            verb = f"I'll block {', '.join(named)} when you focus."
        elif wanted in {"remove", "unblock", "allow", "delete"}:
            if not named:
                return "Which sites should I stop blocking?"
            current = [site for site in current if not any(_covers(free, site) for free in named)]
            verb = f"I won't block {', '.join(named)} any more."
        else:
            return "When you focus I block: " + (", ".join(current) if current else "nothing") + "."
        data["sites"] = current
        _save(data)
    return verb + " The list is now: " + (", ".join(current) if current else "empty") + "."


# --- the extension -----------------------------------------------------------------------------------------------

def _extension(cmd: str, args: dict | None = None) -> tuple[Any, str]:
    """(result, "") from Chrome's extension, or (None, why not). Never raises."""
    try:
        from jarvis.tools.chrome_bridge import BRIDGE

        reply = BRIDGE.call(cmd, args or {}, timeout=BRIDGE_TIMEOUT)
    except Exception as error:
        return None, f"{type(error).__name__}: {error}"
    if reply.get("ok"):
        return reply.get("result"), ""
    return None, str(reply.get("error") or "no answer")


def _block(sites: list[str], ends: float) -> tuple[str, int]:
    """Ask the extension to block `sites` until `ends`: ("", open tabs it switched to the focus page) when it does,
    else (a short reason, 0)."""
    if not sites:
        return "", 0
    result, problem = _extension("focus_block", {"sites": sites, "until": int(ends * 1000)})
    moved = int(result.get("tabs", 0)) if isinstance(result, dict) and isinstance(result.get("tabs"), (int, float)) else 0
    return problem, moved


def _unblock() -> dict:
    """Take the blocking off; the visits it stopped, as {site: count} ({} when Chrome is not connected)."""
    result, problem = _extension("focus_unblock")
    if problem or not isinstance(result, dict):
        return {}
    hits = result.get("hits")
    return {str(site): int(count) for site, count in hits.items() if isinstance(count, (int, float))} if isinstance(hits, dict) else {}


def _blocking_running() -> bool | None:
    """Does the extension block right now? None when it cannot be asked."""
    result, problem = _extension("focus_state")
    if problem or not isinstance(result, dict):
        return None
    return bool(result.get("active"))


# --- laptop and phone --------------------------------------------------------------------------------------------

def _laptop_notifications(on: bool) -> bool:
    """Windows notification banners on or off. False when the setting could not be changed."""
    try:
        from jarvis.tools import system_settings

        system_settings._set_notifications(on)
        return True
    except Exception:
        return False


def _laptop_notifications_are_on() -> bool:
    try:
        from jarvis.tools import system_settings

        return bool(system_settings.notifications_on())
    except Exception:
        return True


def _phone_dnd(on: bool) -> None:
    """The phone's Do Not Disturb, in the background (a phone that is off or away must not hold Jarvis up)."""
    if os.getenv("JARVIS_FOCUS_PHONE", "on").lower() in {"0", "off", "no", "false"}:
        return

    def work() -> None:
        try:
            from jarvis.tools import phone

            phone.send("sound_dnd_on" if on else "sound_dnd_off")
        except Exception as error:
            print(f"Jarvis: the phone's Do Not Disturb was not changed ({error}).")

    threading.Thread(target=work, name="Jarvis focus phone", daemon=True).start()


# --- the session -------------------------------------------------------------------------------------------------

def _clock(stamp: float) -> str:
    return f"{datetime.fromtimestamp(stamp):%H:%M}"


def _minutes_text(minutes: float) -> str:
    minutes = max(0, int(round(minutes)))
    if minutes >= 60 and minutes % 60 == 0:
        hours = minutes // 60
        return f"{hours} hour" + ("" if hours == 1 else "s")
    if minutes >= 60:
        return f"{minutes // 60} h {minutes % 60} min"
    return f"{minutes} minute" + ("" if minutes == 1 else "s")


def start(minutes: Any = None, goal: str = "", block: Any = "", allow: Any = "", now: float | None = None) -> str:
    """Begin (or, when one is already running, restart the clock of) a focus session; what I am told."""
    length = parse_minutes(minutes)
    stamp = now or time.time()
    ends = stamp + length * 60
    goal = " ".join(str(goal or "").split())[:140]
    left_over = session()
    if left_over and stamp >= float(left_over["ends"]):
        end(finished=True, now=stamp)  # one left over from before a restart: put things back first (Chrome may be slow)
    with _lock:
        current = _load().get("session")
        again = isinstance(current, dict)
        sites = sites_for(block, allow)
        before = current if again else {"notifications_were_on": _laptop_notifications_are_on(), "started": stamp, "held": [], "dropped": 0}
        data = _load()
        data["session"] = {
            **before,
            "ends": ends, "minutes": length, "goal": goal or before.get("goal", ""), "sites": sites,
            "blocked": False, "checked": stamp,
        }
        _save(data)  # before anything is changed: a crash now still lets the next start put things back
    # Chrome and the phone can be slow: never with the lock held, or an alert waiting to be held would wait too.
    notifications_off = _laptop_notifications(False)
    if not again:
        _phone_dnd(True)
    problem, moved = _block(sites, ends)
    with _lock:
        data = _load()
        if isinstance(data.get("session"), dict):
            data["session"]["blocked"] = bool(sites) and not problem
            _save(data)
    line = f"Focus {'now ends' if again else 'is on'} at {_clock(ends)} ({_minutes_text(length)})"
    line += f", for {goal}. " if goal else ". "
    parts = ["notification banners are off"] if notifications_off else []
    if sites and not problem:
        parts.append(f"{len(sites)} sites are blocked in Chrome")
        if moved:
            parts[-1] += f" (I switched {moved} open tab{'s' if moved != 1 else ''} to the Focus page)"
    parts.append("alerts wait until the end unless they are urgent")
    said = _join(parts)
    line += said[0].upper() + said[1:] + "."
    if sites and problem:
        line += " Chrome's extension isn't answering, so the sites aren't blocked yet; I'll block them as soon as it connects."
    return line


def _join(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def hold(alert: dict, now: float | None = None) -> bool:
    """True when an alert should wait for the end of the focus session (the caller then shows and says nothing).
    Urgent alerts, and every alert when no session runs, return False. Progress steps (push: False) are dropped: the
    task's own final alert carries the result."""
    if alert.get("urgent") or alert.get("kind") in URGENT_KINDS:
        return False
    with _lock:
        data = _load()
        current = data.get("session")
        if not isinstance(current, dict) or (now or time.time()) >= float(current.get("ends", 0)):
            return False
        if alert.get("push") is False:
            current["dropped"] = int(current.get("dropped", 0)) + 1
        else:
            held = list(current.get("held", []))
            held.append({"kind": str(alert.get("kind", "")), "title": str(alert.get("title", ""))[:80],
                         "text": str(alert.get("say") or alert.get("text") or "")[:300], "at": now or time.time()})
            current["held"] = held[-HELD_LIST_LIMIT:]
        _save(data)
    return True


def summary(ended: dict, hits: dict[str, int], finished: bool, now: float) -> str:
    """What is said when a session ends: how long, what was held, what was blocked."""
    started = float(ended.get("started", now))
    spent = "less than a minute" if now - started < 60 else _minutes_text((now - started) / 60)
    head = f"Focus is over after {spent}." if finished else f"Focus ended after {spent}."
    held = [item for item in ended.get("held", []) if isinstance(item, dict)]
    if held:
        shown = "; ".join(item["text"].rstrip(".") for item in held[:SUMMARY_LISTED] if item.get("text"))
        more = len(held) - SUMMARY_LISTED
        head += f" {len(held)} thing{'s' if len(held) != 1 else ''} waited: {shown}" + (f", and {more} more." if more > 0 else ".")
    else:
        head += " Nothing waited for you."
    total = sum(hits.values())
    if total:
        top = sorted(hits.items(), key=lambda pair: -pair[1])[:3]
        head += f" I stopped {total} visit{'s' if total != 1 else ''} to " + ", ".join(f"{site} ({count})" for site, count in top) + "."
    return head


def end(finished: bool = False, now: float | None = None) -> str:
    """Finish the session and put everything back. "" when none was running."""
    stamp = now or time.time()
    with _lock:
        data = _load()
        current = data.pop("session", None)
        if not isinstance(current, dict):
            return ""
        _save(data)  # first, so no alert is held from here on and a second end does nothing
    hits = _unblock()
    if current.get("notifications_were_on", True):
        _laptop_notifications(True)
    _phone_dnd(False)
    return summary(current, hits, finished, stamp)


def tell(text: str) -> None:
    if not text or announce is None:
        return
    try:
        announce({"kind": "focus", "title": "Focus", "text": text})
    except Exception as error:
        print(f"Jarvis: the focus summary could not be shown ({error}).")


@quick_tool(
    "focus_start",
    "Start Focus mode ('focus for 45 minutes', 'I need to study for an hour', 'help me concentrate'): notification "
    "banners off, phone on Do Not Disturb, Jarvis holds its alerts except urgent ones, and distracting sites are "
    "blocked in Chrome. Ends by itself, or when told.",
    {"minutes": "how long, default 45", "goal": "what I am focusing on (optional)",
     "block": "extra sites to block this time, e.g. youtube (optional)", "allow": "sites to leave open this time (optional)"},
)  # not a do-it tool: what it says (Chrome not answering, nothing blocked) has to reach the answer
def focus_start(minutes: str = "", goal: str = "", block: str = "", allow: str = "") -> str:
    return start(minutes or None, goal, block, allow)


@quick_tool(
    "focus_stop",
    "End Focus mode now ('end focus', 'I'm done', 'stop focusing'): everything goes back, and Jarvis says what waited.",
    {},
)  # not a do-it tool: the answer is the summary of what waited
def focus_stop() -> str:
    return end(finished=False) or "Focus mode wasn't on."


@quick_tool(
    "focus_status",
    "Say whether Focus mode is on and how long is left, and how many alerts are waiting.",
    {},
)
def focus_status(now: float | None = None) -> str:
    current = session()
    stamp = now or time.time()
    if not current or stamp >= float(current["ends"]):
        return "Focus mode is off."
    left = (float(current["ends"]) - stamp) / 60
    waiting = len(current.get("held", []))
    goal = f" for {current['goal']}" if current.get("goal") else ""
    line = f"Focus is on{goal}: {_minutes_text(max(1, left))} left, until {_clock(float(current['ends']))}."
    if waiting:
        line += f" {waiting} alert{'s are' if waiting != 1 else ' is'} waiting."
    return line


# --- the watcher -------------------------------------------------------------------------------------------------

class FocusWatcher:
    """Ends a session when its time is up (also one left over from before a restart) and keeps Chrome blocking."""

    def __init__(self, on_alert: Callable[[dict], None] | None = None):
        global announce
        if on_alert is not None:
            announce = on_alert
        self._stop = threading.Event()

    def start(self) -> None:
        threading.Thread(target=self._run, name="Jarvis focus watcher", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        self._stop.wait(5)
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception as error:
                print(f"Jarvis: the focus watcher failed ({error}).")
            self._stop.wait(WATCH_SECONDS)

    def tick(self, now: float | None = None) -> str:
        """One look: ends an expired session (and tells), else makes sure Chrome blocks. Returns what happened."""
        stamp = now or time.time()
        current = session()
        if not current:
            return ""
        if stamp >= float(current["ends"]):
            text = end(finished=True, now=stamp)
            tell(text)
            return "ended"
        sites = current.get("sites") or []
        if not sites or stamp - float(current.get("checked", 0)) < RECHECK_BLOCK_SECONDS:
            return "on"
        with _lock:
            data = _load()
            latest = data.get("session")
            if not isinstance(latest, dict):
                return ""
            latest["checked"] = stamp
            _save(data)
        if _blocking_running() is not False:  # blocking, or Chrome cannot be asked: nothing to put right
            return "on"
        # Chrome connected after the start, or its rules were lost: block again, for the time that is left.
        problem, _moved = _block(sites, float(current["ends"]))
        with _lock:
            data = _load()
            if isinstance(data.get("session"), dict):
                data["session"]["blocked"] = not problem
                _save(data)
        return "waiting" if problem else "blocked"
