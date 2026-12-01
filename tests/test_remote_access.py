# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L12-17 class Clock
# L20-107 class RemoteAccessTests
# ==== END FILE MAP ====
import os
import unittest
from unittest.mock import patch

from jarvis.web.remote_access import COOKIE_NAME, LockedOut, RemoteAccess


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class RemoteAccessTests(unittest.TestCase):
    def test_it_is_off_without_a_pin_or_with_a_short_one(self):
        for pin in (None, "", "12345"):
            access = RemoteAccess(pin)

            self.assertFalse(access.enabled)
            self.assertFalse(access.host_allowed("abc.ngrok-free.app"))

    def test_ngrok_addresses_are_allowed_by_default_when_a_pin_is_set(self):
        access = RemoteAccess("123456")

        self.assertTrue(access.enabled)
        self.assertTrue(access.host_allowed("quiet-fox-12.ngrok-free.app"))
        self.assertTrue(access.host_allowed("Quiet-Fox.ngrok-free.dev:443"))

    def test_wildcards_do_not_match_lookalike_or_bare_domains(self):
        access = RemoteAccess("123456")

        self.assertFalse(access.host_allowed("ngrok-free.app"))
        self.assertFalse(access.host_allowed("evilngrok-free.app"))
        self.assertFalse(access.host_allowed("ngrok-free.app.evil.com"))
        self.assertFalse(access.host_allowed("evil.com"))
        self.assertFalse(access.host_allowed("127.0.0.1:8765"))

    def test_extra_hosts_can_be_added(self):
        access = RemoteAccess("123456", ("laptop.tailnet.ts.net", "*.example.org"))

        self.assertTrue(access.host_allowed("laptop.tailnet.ts.net"))
        self.assertTrue(access.host_allowed("jarvis.example.org"))
        self.assertFalse(access.host_allowed("other.tailnet.ts.net"))

    def test_the_right_pin_gives_a_session_the_cookie_check_accepts(self):
        access = RemoteAccess("123456")

        session = access.login("123456")

        self.assertTrue(access.valid_session(f"theme=dark; {COOKIE_NAME}={session}"))
        self.assertFalse(access.valid_session(f"{COOKIE_NAME}=not-the-session"))
        self.assertFalse(access.valid_session(""))

    def test_a_wrong_pin_is_refused(self):
        access = RemoteAccess("123456")

        with self.assertRaises(PermissionError):
            access.login("654321")

    def test_too_many_wrong_pins_lock_everyone_out_for_a_while(self):
        clock = Clock()
        access = RemoteAccess("123456", clock=clock, max_failures=3, lockout_seconds=600)
        for _ in range(2):
            with self.assertRaises(PermissionError):
                access.login("000000")

        with self.assertRaises(LockedOut):
            access.login("000000")
        with self.assertRaises(LockedOut):
            access.login("123456")  # even the right PIN waits while locked

        clock.now += 601
        self.assertTrue(access.valid_session(f"{COOKIE_NAME}={access.login('123456')}"))

    def test_a_right_pin_resets_the_failure_count(self):
        access = RemoteAccess("123456", max_failures=3)
        for _ in range(2):
            with self.assertRaises(PermissionError):
                access.login("000000")
        access.login("123456")

        with self.assertRaises(PermissionError):
            access.login("000000")  # a fresh count, so this is only the first failure again

    def test_sessions_expire(self):
        clock = Clock()
        access = RemoteAccess("123456", clock=clock, session_seconds=60)
        session = access.login("123456")

        clock.now += 61

        self.assertFalse(access.valid_session(f"{COOKIE_NAME}={session}"))

    def test_settings_come_from_the_environment(self):
        env = {"JARVIS_REMOTE_PIN": "246810", "JARVIS_ALLOWED_HOSTS": "a.example.com, *.b.example.com"}
        with patch.dict(os.environ, env):
            access = RemoteAccess.from_env()

        self.assertTrue(access.enabled)
        self.assertTrue(access.host_allowed("a.example.com"))
        self.assertTrue(access.host_allowed("x.b.example.com"))


if __name__ == "__main__":
    unittest.main()
