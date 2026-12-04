# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L52-53 def _digest
# L56-146 class DeviceStore: The signed-in devices. With no path (tests) they live in memory only.
#   L59-64 __init__
#   L67-83 _reload
#   L85-95 _save
#   L97-107 add: Sign a new device in. Returns (token, public details). The token is sho…
#   L109-122 check: The device this token belongs to, or None.
#   L124-127 list
#   L129-142 revoke: Sign out the devices matching `which`: an id, a name (or part of one),…
#   L145-146 _public
# L153-162 def default_store: The store in ~/.jarvis/devices.json (or JARVIS_HOME), shared by the ser…
# L165 --- one-off download links for the app ---
# L171-178 def mint_download_token
# L181-187 def download_token_ok: Is this a live download token? It only ever opens /api/app/download, no…
# L190 --- quick tools ---
# L192-193 def _when
# L201-207 def signed_in_devices
# L220-242 def sign_out_device
# ==== END FILE MAP ====
"""Signed-in devices: the Jarvis Android app (roadmap 3.14, D125).

The phone console signs in with the PIN and gets a session cookie that ends after 12 hours. The Android app listens for
"Hey Jarvis" all day in a pocket, so it cannot ask for the PIN twice a day. Instead, `POST /api/login` with a
`"device"` name hands it a long-lived device token:

  * Only a SHA-256 hash of each token is kept, in ~/.jarvis/devices.json, so the file alone never lets anyone in.
  * A device token stands in for both the session cookie and the page token, on every route and on /api/ws.
  * It lasts until it is revoked ("sign out the Jarvis app", or "which devices are signed in?" to see them).

This module also keeps the short-lived download tokens for "send me the Jarvis app" (see tunnel.send_app_link).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from pathlib import Path

from jarvis.core.tools import quick_tool

MAX_NAME = 64
TOUCH_SECONDS = 600  # "last seen" is written to disk at most every 10 minutes per device
DOWNLOAD_SECONDS = 30 * 60


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


class DeviceStore:
    """The signed-in devices. With no path (tests) they live in memory only."""

    def __init__(self, path: str | Path | None = None):
        self._path = Path(path) if path else None
        self._lock = threading.Lock()
        self._devices: list[dict] = []
        self._mtime: int | None = None
        self._reload()

    # The file is read again whenever it changed, because the quick tools may use their own store on the same file.
    def _reload(self) -> None:
        if self._path is None:
            return
        try:
            mtime = self._path.stat().st_mtime_ns
        except OSError:
            self._devices, self._mtime = [], None
            return
        if mtime == self._mtime:
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        found = data.get("devices") if isinstance(data, dict) else None
        self._devices = [d for d in found or [] if isinstance(d, dict) and isinstance(d.get("hash"), str)]
        self._mtime = mtime

    def _save(self) -> None:
        if self._path is None:
            return
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self._path.with_suffix(".tmp")
            temporary.write_text(json.dumps({"devices": self._devices}, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(temporary, self._path)
            self._mtime = self._path.stat().st_mtime_ns
        except OSError as error:
            print(f"Jarvis: could not save the signed-in devices ({error}).")

    def add(self, name: str) -> tuple[str, dict]:
        """Sign a new device in. Returns (token, public details). The token is shown once and never stored."""
        token = secrets.token_urlsafe(32)
        now = time.time()
        device = {"id": secrets.token_hex(4), "name": name.strip()[:MAX_NAME] or "device", "hash": _digest(token),
                  "created": now, "last_seen": now}
        with self._lock:
            self._reload()
            self._devices.append(device)
            self._save()
        return token, self._public(device)

    def check(self, token: str) -> dict | None:
        """The device this token belongs to, or None."""
        if not token or len(token) > 256:
            return None
        digest = _digest(token)
        with self._lock:
            self._reload()
            for device in self._devices:
                if hmac.compare_digest(device["hash"], digest):
                    if time.time() - float(device.get("last_seen") or 0) > TOUCH_SECONDS:
                        device["last_seen"] = time.time()
                        self._save()
                    return self._public(device)
        return None

    def list(self) -> list[dict]:
        with self._lock:
            self._reload()
            return [self._public(device) for device in self._devices]

    def revoke(self, which: str) -> list[dict]:
        """Sign out the devices matching `which`: an id, a name (or part of one), or "all". Returns those removed."""
        key = which.strip().casefold()
        with self._lock:
            self._reload()
            if key == "all":
                gone = list(self._devices)
            else:
                gone = [d for d in self._devices if d["id"] == key] or [
                    d for d in self._devices if key and key in str(d.get("name", "")).casefold()]
            if gone:
                self._devices = [d for d in self._devices if d not in gone]
                self._save()
        return [self._public(device) for device in gone]

    @staticmethod
    def _public(device: dict) -> dict:
        return {key: value for key, value in device.items() if key != "hash"}


_default: DeviceStore | None = None
_default_lock = threading.Lock()


def default_store() -> DeviceStore:
    """The store in ~/.jarvis/devices.json (or JARVIS_HOME), shared by the server and the quick tools."""
    global _default
    from jarvis.core.store import home

    path = home() / "devices.json"
    with _default_lock:
        if _default is None or _default._path != path:
            _default = DeviceStore(path)
        return _default


# --- one-off download links for the app ----------------------------------------------------------------------------
# Kept in memory only: a Jarvis restart ends them, which is fine for a link that lives 30 minutes.
_downloads: dict[str, float] = {}
_downloads_lock = threading.Lock()


def mint_download_token(seconds: float = DOWNLOAD_SECONDS) -> str:
    token = secrets.token_urlsafe(24)
    with _downloads_lock:
        now = time.monotonic()
        for key in [key for key, expires in _downloads.items() if expires <= now]:
            del _downloads[key]
        _downloads[_digest(token)] = now + seconds
    return token


def download_token_ok(token: str) -> bool:
    """Is this a live download token? It only ever opens /api/app/download, nothing else."""
    if not token or len(token) > 256:
        return False
    with _downloads_lock:
        expires = _downloads.get(_digest(token))
        return expires is not None and expires > time.monotonic()


# --- quick tools ---------------------------------------------------------------------------------------------------

def _when(seconds: float) -> str:
    return time.strftime("%d %b %H:%M", time.localtime(seconds)) if seconds else "never"


@quick_tool(
    "signed_in_devices",
    "Which devices (the Jarvis Android app) are signed in to Jarvis with a long-lived token. For 'which devices are "
    "signed in?', 'is my phone app signed in?'.",
)
def signed_in_devices() -> str:
    devices = default_store().list()
    if not devices:
        return "No devices are signed in (the Jarvis app is not signed in anywhere)."
    lines = [f"{d['name']} (id {d['id']}, signed in {_when(d.get('created', 0))}, last seen {_when(d.get('last_seen', 0))})"
             for d in devices]
    return f"{len(devices)} signed in: " + "; ".join(lines) + "."


SIGN_OUT_WORDS = ("sign out", "sign-out", "signout", "log out", "logout", "log off", "revoke", "remove", "forget",
                  "disconnect", "unlink", "kick")


@quick_tool(
    "sign_out_device",
    "Sign a device out of Jarvis (revoke the Jarvis Android app's token); it then needs the PIN again. For 'sign out "
    "the Jarvis app', 'revoke my phone'. device = its name, id, or 'all'; empty when only one is signed in.",
    {"device": "name, id or 'all' (optional)"},
)
def sign_out_device(device: str = "") -> str:
    # Trust (D65): this tool is instant (level 0) on purpose. Signing out only takes access away and the PIN brings it
    # back, so it needs no approval; but it must never run on a misheard sentence (D118), so the owner's words have to
    # ask for it.
    from jarvis.core import tools

    said = (tools.current_message or "").casefold()
    if said and not any(word in said for word in SIGN_OUT_WORDS):
        return "Not done: the owner did not ask to sign a device out. Ask first."
    store = default_store()
    devices = store.list()
    if not devices:
        return "No devices are signed in, so there is nothing to sign out."
    which = str(device or "").strip()
    if not which:
        if len(devices) > 1:
            names = ", ".join(f"{d['name']} (id {d['id']})" for d in devices)
            return f"Several devices are signed in: {names}. Which one, or all?"
        which = devices[0]["id"]
    gone = store.revoke(which)
    if not gone:
        return f"No signed-in device matches '{which}'. Signed in: " + ", ".join(d["name"] for d in devices) + "."
    return "Signed out: " + ", ".join(d["name"] for d in gone) + ". It needs the PIN to sign in again."
