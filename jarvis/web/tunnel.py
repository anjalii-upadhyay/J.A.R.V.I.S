# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L50-52 def enabled
# L55-65 def current_url: The https address ngrok forwards to Jarvis right now, or "" when no tun…
# L68-81 def _start_ngrok
# L84-87 def _sent_file
# L90-96 def _last_sent
# L99-117 def send_link: Send the link to the owner's phone once per new address (or again when…
# L120-135 def ensure: Make sure a tunnel is up and the phone has its link. Returns the addres…
# L138-141 def start_in_background: At start-up: bring the tunnel up and send the link, without slowing Jar…
# L149-157 def phone_link
# L160 --- the Jarvis Android app (roadmap 3.14, D125) ---
# L165-167 def app_link: The link that hands a new Jarvis address to the Android app: jarvisapp:…
# L170-175 def apk_path: Where the newest built app is: JARVIS_APK, or Android Studio's debug bu…
# L183-207 def send_app_link
# ==== END FILE MAP ====
"""Jarvis on the phone through a changing ngrok link (Roadmap 3.7, D122).

The phone console already shares everything with the laptop: it is the same server, so the same memory, conversation
and alerts. What was missing was getting there: the ngrok link changes every time it starts. The owner chose to keep
the changing link (no fixed domain, no Tailscale), so Jarvis now:

  * starts ngrok by itself when remote access is on (JARVIS_REMOTE_PIN set) and JARVIS_TUNNEL is not "off", or reuses
    an ngrok that is already running;
  * reads the public address from ngrok's local API (http://127.0.0.1:4040/api/tunnels);
  * sends it to the owner's phone as a notification that opens it when tapped, once per new address;
  * answers "send me the Jarvis link" / "what's my phone link?" with the `phone_link` quick tool.

The PIN login (D35) still protects the console; the link alone is not enough.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import quote

import httpx

from jarvis.core.tools import quick_tool

API = "http://127.0.0.1:4040/api/tunnels"
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_state: dict = {"url": "", "sent": "", "process": None}


def enabled() -> bool:
    pin = os.getenv("JARVIS_REMOTE_PIN", "")
    return len(pin) >= 6 and os.getenv("JARVIS_TUNNEL", "on").lower() not in {"0", "off", "no", "false"}


def current_url(timeout: float = 3) -> str:
    """The https address ngrok forwards to Jarvis right now, or "" when no tunnel is up."""
    try:
        tunnels = httpx.get(API, timeout=timeout).json().get("tunnels", [])
    except Exception:
        return ""
    port = os.getenv("JARVIS_PORT", "8765")
    https = [t.get("public_url", "") for t in tunnels if str(t.get("public_url", "")).startswith("https://")]
    ours = [t.get("public_url", "") for t in tunnels
            if str(t.get("public_url", "")).startswith("https://") and port in str(t.get("config", {}).get("addr", ""))]
    return (ours or https or [""])[0]


def _start_ngrok() -> bool:
    ngrok = shutil.which("ngrok")
    if ngrok is None:
        print("Jarvis: ngrok is not installed, so the phone link is off.")
        return False
    port = os.getenv("JARVIS_PORT", "8765")
    try:
        _state["process"] = subprocess.Popen([ngrok, "http", port, "--log=stdout", "--log-level=warn"],
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                             creationflags=_NO_WINDOW)
        return True
    except OSError as error:
        print(f"Jarvis: could not start ngrok ({error}).")
        return False


def _sent_file():
    from jarvis.core.store import home

    return home() / "phone_link_sent.txt"


def _last_sent() -> str:
    if not _state["sent"]:
        try:
            _state["sent"] = _sent_file().read_text(encoding="utf-8").strip()
        except OSError:
            pass
    return _state["sent"]


def send_link(url: str, force: bool = False) -> bool:
    """Send the link to the owner's phone once per new address (or again when asked). ngrok keeps running across
    Jarvis restarts, so the address is remembered on disk: a restart with the same link sends nothing."""
    if not url or (url == _last_sent() and not force):
        return False
    from jarvis.reminders.notify import notify_phone_message

    # Tapping the notification still opens the console in the browser; the button hands the new address to the
    # Jarvis Android app (D125), which saves it and reconnects.
    ok = notify_phone_message("Jarvis is ready", "Tap to open Jarvis on your phone (PIN needed).", click=url,
                              actions=[{"action": "view", "label": "Open in app", "url": app_link(url), "clear": True}])
    if ok:
        _state["sent"] = url
        try:
            _sent_file().write_text(url, encoding="utf-8")
        except OSError:
            pass
        print(f"Jarvis: sent the phone link to your phone ({url}).")
    return ok


def ensure(wait_seconds: float = 25) -> str:
    """Make sure a tunnel is up and the phone has its link. Returns the address, or "". Never raises."""
    try:
        url = current_url()
        if not url and _start_ngrok():
            deadline = time.monotonic() + wait_seconds
            while not url and time.monotonic() < deadline:
                time.sleep(1)
                url = current_url()
        if url:
            _state["url"] = url
            send_link(url)
        return url
    except Exception as error:
        print(f"Jarvis: the phone link failed ({error}).")
        return ""


def start_in_background() -> None:
    """At start-up: bring the tunnel up and send the link, without slowing Jarvis down."""
    if enabled():
        threading.Thread(target=ensure, name="Jarvis phone link", daemon=True).start()


@quick_tool(
    "phone_link",
    "The link to open Jarvis on the owner's phone (it changes when Jarvis restarts); sends it to the phone again. "
    "For 'send me the Jarvis link', 'how do I open you on my phone?'.",
)
def phone_link() -> str:
    if not enabled():
        return "Phone access is off: it needs JARVIS_REMOTE_PIN (6+ characters) in the .env file."
    url = current_url() or ensure()
    if not url:
        return "I couldn't bring the phone link up: ngrok didn't start. Is ngrok installed and signed in?"
    sent = send_link(url, force=True)
    return f"The phone link is {url}." + (" I sent it to your phone; tap the notification." if sent else
                                          " I couldn't reach your phone's notifications.")


# --- the Jarvis Android app (roadmap 3.14, D125) -------------------------------------------------------------------

APP_SCHEME = "jarvisapp"


def app_link(url: str) -> str:
    """The link that hands a new Jarvis address to the Android app: jarvisapp://connect?url=<encoded address>."""
    return f"{APP_SCHEME}://connect?url={quote(url, safe='')}"


def apk_path() -> Path:
    """Where the newest built app is: JARVIS_APK, or Android Studio's debug build in the android folder."""
    custom = os.getenv("JARVIS_APK")
    if custom:
        return Path(custom)
    return Path(__file__).resolve().parents[2] / "android" / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"


@quick_tool(
    "send_app_link",
    "Send the owner's phone a link to download and install the Jarvis Android app (hands-free Hey Jarvis). For "
    "'send me the Jarvis app', 'how do I install the app?'.",
)
def send_app_link() -> str:
    if not enabled():
        return "Phone access is off: it needs JARVIS_REMOTE_PIN (6+ characters) in the .env file."
    if not apk_path().is_file():
        return "The Jarvis app is not built yet: build it in Android Studio (android folder, Build > Build APK) first."
    url = current_url() or ensure()
    if not url:
        return "I couldn't bring the phone link up: ngrok didn't start. Is ngrok installed and signed in?"
    from jarvis.reminders.notify import notify_phone_message
    from jarvis.web.devices import DOWNLOAD_SECONDS, mint_download_token

    # Which token goes in the link: a short-lived download token, not a device token. The link travels through the
    # ntfy server and stays in the phone's notification history, so whatever it carries should be worth little. A
    # download token only opens /api/app/download (never the console or the API), ends after 30 minutes and with a
    # Jarvis restart. A device token there would be a lasting key to everything. The PIN is never put in a link; the
    # app asks for it once when it first opens.
    token = mint_download_token()
    link = f"{url.rstrip('/')}/api/app/download?t={token}"
    minutes = DOWNLOAD_SECONDS // 60
    sent = notify_phone_message("Jarvis app", f"Tap to download the Jarvis app (link works for {minutes} minutes), "
                                "then open it to install.", click=link)
    if not sent:
        return "I couldn't reach your phone's notifications."
    return (f"I sent the download link to your phone; it works for {minutes} minutes. Allow installing from your "
            "browser once, then open the app and sign in with your PIN.")
