# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L49-52 class LockedOut
#   L50-52 __init__
# L55-239 class RemoteAccess
#   L56-89 __init__
#   L92-100 from_env
#   L102-115 _load_sessions
#   L117-129 _save_sessions
#   L132-133 enabled
#   L135-148 host_allowed: Is this Host header one of the outside addresses we accept? Always Fals…
#   L150-157 login: Return a new session id for the right PIN. Raises LockedOut after too m…
#   L159-163 login_device: (device token, device details) for the owner PIN (D125). Only the owner…
#   L165-167 device_ok: Is this a live device token? Never while remote access is off.
#   L169-183 _check_owner_pin: The clock time when `pin` is the owner PIN. Raises LockedOut after too…
#   L186-187 guests_enabled
#   L189-201 login_any: (session, role) for the owner PIN ("owner") or the guest PIN ("guest").…
#   L203-215 guest_session: (session id, page token) of a live guest pass in this cookie header, or…
#   L217-225 valid_session
#   L228-233 session_from_cookie
#   L235-239 _prune
# ==== END FILE MAP ====
"""Who may use the Jarvis console from somewhere other than the laptop itself.

The console only listens on 127.0.0.1. To use it from a phone, a tunnel (for example ngrok) forwards a
public https address to that local port. This module decides which of those outside requests to trust:

  * Remote access is OFF unless JARVIS_REMOTE_PIN is set (at least 6 characters).
  * A request is "remote" when its Host header is not the laptop's own 127.0.0.1:port.
  * A remote request must name an allowed host (ngrok addresses by default, plus JARVIS_ALLOWED_HOSTS,
    comma separated, "*." prefix allowed for a whole domain).
  * It must also carry a session cookie, which is only handed out for the right PIN.
  * Wrong PINs lock logins out for a while, because behind a tunnel every request looks like it comes
    from this machine, so the lockout has to be global.
"""

import hmac
import json
import os
import secrets
import time
from collections.abc import Callable

DEFAULT_ALLOWED_HOSTS = ("*.ngrok-free.app", "*.ngrok-free.dev", "*.ngrok.app", "*.ngrok.dev", "*.ngrok.io")
MIN_PIN_LENGTH = 6
COOKIE_NAME = "jarvis_session"
GUEST_COOKIE_NAME = "jarvis_guest"  # a guest pass: the guest page only, never the owner console


class LockedOut(Exception):
    def __init__(self, seconds: int):
        super().__init__(f"Too many wrong PINs. Try again in {seconds} seconds.")
        self.seconds = seconds


class RemoteAccess:
    def __init__(
        self,
        pin: str | None,
        extra_hosts: tuple[str, ...] = (),
        *,
        clock: Callable[[], float] = time.monotonic,
        session_seconds: int = 12 * 3600,
        max_failures: int = 5,
        lockout_seconds: int = 600,
        guest_pin: str | None = None,
        store_path: str | None = None,
        devices=None,
    ):
        self._pin = pin if pin and len(pin) >= MIN_PIN_LENGTH else None
        self._hosts = tuple(host.casefold() for host in (*DEFAULT_ALLOWED_HOSTS, *extra_hosts))
        self._clock = clock
        self._session_seconds = session_seconds
        self._max_failures = max_failures
        self._lockout_seconds = lockout_seconds
        self._sessions: dict[str, float] = {}
        # Guests (friends with the guest PIN) get their own sessions, kept apart from the owner's: a guest session is
        # never accepted where the owner's is required. Each has a token the guest page sends with every request.
        self._guest_pin = guest_pin if guest_pin and len(guest_pin) >= MIN_PIN_LENGTH and guest_pin != pin else None
        self._guest_sessions: dict[str, tuple[float, str]] = {}
        # Passes are kept in a file, so restarting Jarvis does not sign anyone out (D75). Times are saved as clock
        # time, since the monotonic clock restarts with the process.
        self._store_path = store_path
        self._load_sessions()
        self._failures = 0
        self._locked_until = 0.0
        # Long-lived device tokens for the Android app (D125); in memory only unless a store with a file is given.
        from jarvis.web.devices import DeviceStore

        self.devices = devices if devices is not None else DeviceStore(None)

    @classmethod
    def from_env(cls) -> "RemoteAccess":
        extra = tuple(part.strip() for part in os.getenv("JARVIS_ALLOWED_HOSTS", "").split(",") if part.strip())
        from jarvis.core import store
        from jarvis.web.devices import default_store

        return cls(
            os.getenv("JARVIS_REMOTE_PIN"), extra, guest_pin=os.getenv("JARVIS_GUEST_PIN"),
            store_path=str(store.home() / "sessions.json"), devices=default_store(),
        )

    def _load_sessions(self) -> None:
        if not self._store_path:
            return
        try:
            data = json.loads(open(self._store_path, encoding="utf-8").read())
        except (OSError, ValueError):
            return
        now_clock, now_wall = self._clock(), time.time()
        for session, expires in (data.get("owner") or {}).items():
            if expires > now_wall:
                self._sessions[session] = now_clock + (expires - now_wall)
        for session, (expires, token) in (data.get("guest") or {}).items():
            if expires > now_wall:
                self._guest_sessions[session] = (now_clock + (expires - now_wall), token)

    def _save_sessions(self) -> None:
        if not self._store_path:
            return
        now_clock, now_wall = self._clock(), time.time()
        data = {
            "owner": {key: now_wall + (exp - now_clock) for key, exp in self._sessions.items() if exp > now_clock},
            "guest": {key: [now_wall + (exp - now_clock), token] for key, (exp, token) in self._guest_sessions.items() if exp > now_clock},
        }
        try:
            with open(self._store_path, "w", encoding="utf-8") as file:
                json.dump(data, file)
        except OSError:
            pass

    @property
    def enabled(self) -> bool:
        return self._pin is not None

    def host_allowed(self, host_header: str) -> bool:
        """Is this Host header one of the outside addresses we accept? Always False while remote access is off."""
        if not self.enabled:
            return False
        full = host_header.strip().casefold()
        name = full.split(":")[0]  # the same address with the port removed
        for pattern in self._hosts:
            if pattern.startswith("*."):
                # "*.ngrok.app" matches "abc.ngrok.app" but not "ngrok.app" itself or "evilngrok.app".
                if name.endswith(pattern[1:]) and len(name) > len(pattern) - 1:
                    return True
            elif pattern in (full, name):
                return True
        return False

    def login(self, pin: str) -> str:
        """Return a new session id for the right PIN. Raises LockedOut after too many wrong tries."""
        now = self._check_owner_pin(pin)
        self._prune(now)
        session = secrets.token_urlsafe(32)
        self._sessions[session] = now + self._session_seconds
        self._save_sessions()
        return session

    def login_device(self, pin: str, name: str) -> tuple[str, dict]:
        """(device token, device details) for the owner PIN (D125). Only the owner PIN signs a device in; the guest
        PIN counts as a wrong one here. Same lockout as the browser login."""
        self._check_owner_pin(pin)
        return self.devices.add(name)

    def device_ok(self, token: str) -> bool:
        """Is this a live device token? Never while remote access is off."""
        return self.enabled and self.devices.check(token) is not None

    def _check_owner_pin(self, pin: str) -> float:
        """The clock time when `pin` is the owner PIN. Raises LockedOut after too many wrong tries, and
        PermissionError for a wrong PIN (counted towards the lockout)."""
        now = self._clock()
        if now < self._locked_until:
            raise LockedOut(int(self._locked_until - now) + 1)
        if self._pin is not None and hmac.compare_digest(pin.encode("utf-8"), self._pin.encode("utf-8")):
            self._failures = 0
            return now
        self._failures += 1
        if self._failures >= self._max_failures:
            self._failures = 0
            self._locked_until = now + self._lockout_seconds
            raise LockedOut(self._lockout_seconds)
        raise PermissionError("Wrong PIN.")

    @property
    def guests_enabled(self) -> bool:
        return self.enabled and self._guest_pin is not None

    def login_any(self, pin: str) -> tuple[str, str]:
        """(session, role) for the owner PIN ("owner") or the guest PIN ("guest"). Wrong PINs count towards the
        same lockout either way."""
        if self.guests_enabled and hmac.compare_digest(pin.encode("utf-8"), self._guest_pin.encode("utf-8")):
            now = self._clock()
            if now < self._locked_until:
                raise LockedOut(int(self._locked_until - now) + 1)
            self._prune(now)
            session = secrets.token_urlsafe(32)
            self._guest_sessions[session] = (now + self._session_seconds, secrets.token_urlsafe(24))
            self._save_sessions()
            return session, "guest"
        return self.login(pin), "owner"

    def guest_session(self, cookie_header: str) -> tuple[str, str] | None:
        """(session id, page token) of a live guest pass in this cookie header, or None."""
        session = None
        for part in cookie_header.split(";"):
            name, _, value = part.strip().partition("=")
            if name == GUEST_COOKIE_NAME and value:
                session = value
        entry = self._guest_sessions.get(session) if session else None
        if entry is None or entry[0] <= self._clock():
            if session:
                self._guest_sessions.pop(session, None)
            return None
        return session, entry[1]

    def valid_session(self, cookie_header: str) -> bool:
        session = self.session_from_cookie(cookie_header)
        if session is None:
            return False
        expires = self._sessions.get(session)
        if expires is None or expires <= self._clock():
            self._sessions.pop(session, None)
            return False
        return True

    @staticmethod
    def session_from_cookie(cookie_header: str) -> str | None:
        for part in cookie_header.split(";"):
            name, _, value = part.strip().partition("=")
            if name == COOKIE_NAME and value:
                return value
        return None

    def _prune(self, now: float) -> None:
        for session in [key for key, expires in self._sessions.items() if expires <= now]:
            del self._sessions[session]
        for session in [key for key, (expires, _token) in self._guest_sessions.items() if expires <= now]:
            del self._guest_sessions[session]
