# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L53-61 def _profile
# L64-66 def webhook
# L69-77 def reply_topic
# L84-93 def _ask_app: Run a command in the Jarvis app. (result data, "") on success, or (None…
# L96-113 def send: Do it in the Jarvis app when it is connected, else through the MacroDro…
# L116-132 def wait_for_reply: The phone's answer posted to the reply topic after `since`: "battery=62…
# L135-139 def _said: What the owner just said (lower case); a function so tests can pin it,…
# L152-156 def find_my_phone
# L159-168 def _time
# L172-178 def phone_alarm
# L182-189 def phone_timer
# L198-205 def phone_sound
# L209-214 def phone_volume
# L217-224 def _seconds: '5', '5 seconds', '2 minutes', '1 min' -> seconds (1 to 3600); None whe…
# L233-241 def phone_flashlight
# L244-256 def _place: A rough place name for coordinates (OpenStreetMap), or "" when unknown.
# L264-291 def phone_status
# L301-320 def send_to_phone
# ==== END FILE MAP ====
"""Doing things on the owner's Android phone (D111, D147): find it, alarms and timers, sound modes, volume, flashlight,
its battery and location, and sending things to it.

The primary route is the Jarvis Android app (D147): it long-polls the laptop (jarvis/tools/phone_link.py), does the
action itself and answers with the result; battery and location come straight back in that answer. It works while
the app is running and has polled in the last 45 seconds.
The optional fallback, for when the app is not connected, is MacroDroid with ONE macro (docs/phone-setup.md). Its
trigger is a MacroDroid webhook: a private link https://trigger.macrodroid.com/<device id>/jarvis that Jarvis calls
with ?cmd=...&... ; the macro branches on `cmd`. For battery and location the macro posts its answer to a private ntfy
topic (`...-reply`), which Jarvis reads back. With neither route Jarvis says the app isn't connected.
"Send this to my phone" needs no macro or app: it is an ntfy notification on the owner's alert topic, which opens the
link when tapped.
The webhook link is a secret (anyone with it could ring the phone), so it lives in ~/.jarvis/profile.json, never in
the project. Only the commands below exist; the app and the macro ignore anything else.
"""

from __future__ import annotations

import json
import re
import secrets
import time
from urllib.parse import urlencode

import httpx

from jarvis.core.tools import quick_tool
from jarvis.tools import phone_link

COMMANDS = phone_link.COMMANDS


def _profile() -> tuple[dict, object]:
    from jarvis.reminders import notify

    path = notify._profile_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    return data, path


def webhook() -> str:
    url = str(_profile()[0].get("macrodroid_webhook", "")).strip()
    return url if url.startswith("https://trigger.macrodroid.com/") else ""


def reply_topic() -> str:
    data, path = _profile()
    topic = data.get("phone_reply_topic")
    if not topic:
        topic = "jarvis-" + secrets.token_urlsafe(18) + "-reply"
        data["phone_reply_topic"] = topic
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return topic


APP_OFFLINE = "Your phone app isn't connected right now: open the Jarvis app on your phone and keep it listening."
APP_SILENT = "Your phone app didn't answer in time; check that it is still running and online."


def _ask_app(cmd: str, **params) -> tuple[dict | None, str]:
    """Run a command in the Jarvis app. (result data, "") on success, or (None, a speakable problem)."""
    if cmd == "ring":
        params.setdefault("seconds", 20)
    result = phone_link.request(cmd, params)
    if result is None:
        return None, APP_SILENT
    if not result.get("ok"):
        return None, str(result.get("error") or "Your phone app couldn't do that.")
    return dict(result.get("data") or {}), ""


def send(cmd: str, **params) -> str:
    """Do it in the Jarvis app when it is connected, else through the MacroDroid webhook (if set up).
    Returns "" on success, or a speakable problem."""
    if cmd not in COMMANDS:
        return f"I can't do {cmd} on the phone."
    if phone_link.app_online():
        return _ask_app(cmd, **params)[1]
    url = webhook()
    if not url:
        return APP_OFFLINE
    query = {"cmd": cmd, **{key: str(value) for key, value in params.items()}}
    try:
        response = httpx.get(url + "?" + urlencode(query), timeout=15)
    except httpx.HTTPError as error:
        return f"I couldn't reach your phone's link ({type(error).__name__})."
    if response.status_code >= 300:
        return f"Your phone's link answered {response.status_code}; check the MacroDroid webhook."
    return ""


def wait_for_reply(since: float, timeout: float = 30) -> dict | None:
    """The phone's answer posted to the reply topic after `since`: "battery=62;lat=18.5;lon=73.8;acc=12"."""
    from jarvis.reminders.notify import _ntfy_server

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            response = httpx.get(f"{_ntfy_server()}/{reply_topic()}/json", params={"poll": "1", "since": str(int(since))}, timeout=10)
            for line in reversed(response.text.strip().splitlines()):
                message = json.loads(line).get("message", "")
                fields = dict(part.split("=", 1) for part in message.split(";") if "=" in part)
                if fields:
                    return {key.strip().lower(): value.strip() for key, value in fields.items()}
        except (httpx.HTTPError, ValueError):
            pass
        time.sleep(2)
    return None


def _said() -> str:
    """What the owner just said (lower case); a function so tests can pin it, since a planner thread may rewrite it."""
    from jarvis.core import tools as tool_registry

    return str(tool_registry.current_message or "").lower()


RING_WORDS = r"\b(ring|rings|ringing|find|lost|misplaced|missing|can'?t (?:find|see)|call|buzz|beep|loud|flash|make (?:it )?noise)\b"


@quick_tool(
    "find_my_phone",
    "Make the owner's phone ring loudly and flash, even on silent and locked. ONLY when the owner asks to ring it or "
    "to find it by sound ('ring my phone', 'find my phone', 'I lost my phone'). 'Where is my phone' or 'where's my "
    "phone' wants the location: use phone_status.",
    final=True,
)
def find_my_phone() -> str:
    said = _said()
    if said and not re.search(RING_WORDS, said):  # D163: ringing is loud and can't be taken back; a place name can
        return phone_status("location") + " Say 'ring my phone' if you want it to ring."
    return send("ring") or "Your phone is ringing now, at full volume."


def _time(text: str) -> tuple[int, int] | None:
    match = re.search(r"(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?", str(text or "").lower())
    if not match:
        return None
    hour, minute, half = int(match.group(1)), int(match.group(2) or 0), match.group(3)
    if half and half.startswith("p") and hour < 12:
        hour += 12
    if half and half.startswith("a") and hour == 12:
        hour = 0
    return (hour, minute) if hour < 24 and minute < 60 else None


@quick_tool("phone_alarm", "Set an alarm on the owner's phone.", {"time": "e.g. 6:30, 6:30 pm, 18:45", "label": "optional"}, final=True)
def phone_alarm(time: str, label: str = "") -> str:
    parsed = _time(time)
    if parsed is None:
        return "What time should the alarm be?"
    hour, minute = parsed
    problem = send("alarm", hour=hour, minute=minute, label=str(label or "Jarvis")[:40])
    return problem or f"Alarm set on your phone for {hour:02d}:{minute:02d}."


@quick_tool("phone_timer", "Start a timer on the owner's phone.", {"minutes": "how many minutes"}, final=True)
def phone_timer(minutes: str | int) -> str:
    try:
        seconds = int(round(float(str(minutes).split()[0]) * 60))
    except (ValueError, IndexError):
        return "How many minutes?"
    if not 1 <= seconds <= 24 * 3600:
        return "A timer has to be between a second and a day."
    return send("timer", seconds=seconds) or f"Timer started on your phone for {seconds // 60} minutes."


@quick_tool(
    "phone_sound",
    "Put the owner's phone on silent, vibrate or normal ring, or turn its Do Not Disturb on or off.",
    {"mode": "silent, vibrate, normal, dnd_on or dnd_off"},
    final=True,
)
def phone_sound(mode: str) -> str:
    mode = str(mode or "").strip().lower().replace(" ", "_").replace("-", "_")
    mode = {"do_not_disturb": "dnd_on", "dnd": "dnd_on", "ring": "normal", "loud": "normal"}.get(mode, mode)
    if mode not in {"silent", "vibrate", "normal", "dnd_on", "dnd_off"}:
        return "Silent, vibrate, normal, or Do Not Disturb on or off?"
    words = {"silent": "on silent", "vibrate": "on vibrate", "normal": "ringing normally", "dnd_on": "on Do Not Disturb", "dnd_off": "off Do Not Disturb"}
    # one value in `cmd` (sound_vibrate, ...) so each MacroDroid If has a single condition
    return send(f"sound_{mode}") or f"Your phone is {words[mode]}."


@quick_tool("phone_volume", "Set the owner's phone media and ring volume, in percent.", {"level": "0 to 100"}, final=True)
def phone_volume(level: str | int) -> str:
    match = re.search(r"\d+", str(level))
    if not match:
        return "What volume, in percent?"
    value = max(0, min(100, int(match.group())))
    return send("volume", level=value) or f"Phone volume set to {value} percent."


def _seconds(text) -> int | None:
    """'5', '5 seconds', '2 minutes', '1 min' -> seconds (1 to 3600); None when there is no time in it."""
    found = re.search(r"(\d+(?:\.\d+)?)\s*(h|hr|hour|hours|m|min|mins|minute|minutes|s|sec|secs|second|seconds)?\b", str(text or "").lower())
    if not found:
        return None
    unit = (found.group(2) or "s")[0]
    seconds = float(found.group(1)) * (3600 if unit == "h" else 60 if unit == "m" else 1)
    return max(1, min(3600, int(round(seconds)))) if seconds > 0 else None


@quick_tool(
    "phone_flashlight",
    "Turn the owner's phone flashlight on or off, optionally off again by itself after some seconds.",
    {"state": "on or off", "seconds": "optional: how long it stays on before turning itself off ('5', '2 minutes')"},
    final=True,
)
def phone_flashlight(state: str = "on", seconds: str | int = "") -> str:
    on = str(state or "on").strip().lower() not in {"off", "false", "0", "no"}
    length = _seconds(seconds) if on else None
    problem = send("torch_on", seconds=length) if on and length else send("torch_on" if on else "torch_off")
    if problem:
        return problem
    if not on:
        return "Flashlight off."
    return f"Flashlight on for {length} seconds." if length else "Flashlight on."


def _place(lat: str, lon: str) -> str:
    """A rough place name for coordinates (OpenStreetMap), or "" when unknown."""
    try:
        response = httpx.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "json", "zoom": "16"},
            headers={"User-Agent": "jarvis-desktop-assistant"}, timeout=10,
        )
        address = response.json().get("address", {})
        parts = [address.get(key) for key in ("road", "suburb", "neighbourhood", "city", "town") if address.get(key)]
        return ", ".join(dict.fromkeys(parts))[:120]
    except Exception:
        return ""


@quick_tool(
    "phone_status",
    "The owner's phone battery and where it is (its last location), asked from the phone itself.",
    {"what": "battery, location, or both"},
)
def phone_status(what: str = "both") -> str:
    if phone_link.app_online():
        data, problem = _ask_app("status")
        if data is None:
            return problem
        answer = {key: ("true" if value is True else "false" if value is False else str(value))
                  for key, value in data.items() if value is not None}
    else:
        started = time.time() - 2
        problem = send("status")
        if problem:
            return problem
        answer = wait_for_reply(started)
        if answer is None:
            return "Your phone didn't answer within 30 seconds; it may be off or offline."
    sentences, link = [], ""
    if "battery" in answer:
        charging = answer.get("charging", "").lower() in {"1", "true", "yes", "on", "charging"}
        sentences.append(f"your phone's battery is at {answer['battery']} percent" + (" and charging" if charging else ""))
    if str(what).lower() != "battery" and answer.get("lat") and answer.get("lon"):
        place = _place(answer["lat"], answer["lon"])
        accuracy = f", within about {answer['acc']} metres" if answer.get("acc") else ""
        sentences.append(f"it's {'near ' + place if place else 'at the spot on the map'}{accuracy}")
        link = f" (map: https://maps.google.com/?q={answer['lat']},{answer['lon']})"
    if not sentences:
        return "Your phone answered, but without battery or location."
    text = ", and ".join(sentences)
    return text[0].upper() + text[1:] + "." + link


@quick_tool(
    "send_to_phone",
    "Send something to the owner's phone as a notification: a link (opens when tapped), a note, or what is on the "
    "laptop's clipboard.",
    {"text": "the link or text to send, or 'clipboard'"},
    final=True,
)
def send_to_phone(text: str) -> str:
    from jarvis.reminders.notify import notify_phone_message

    text = str(text or "").strip()
    if text.lower() in {"clipboard", "what i copied", "the clipboard", "copied"}:
        try:
            import win32clipboard

            win32clipboard.OpenClipboard()
            try:
                text = win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT)
            finally:
                win32clipboard.CloseClipboard()
        except Exception:
            return "Your laptop's clipboard is empty or not text."
    if not text:
        return "What should I send to your phone?"
    link = re.search(r"https?://\S+", text)
    ok = notify_phone_message("From your laptop", text[:3000], click=link.group(0) if link else None)
    return ("Sent to your phone" + (": tap it to open the link." if link else ".")) if ok else "I couldn't reach your phone's notifications."
