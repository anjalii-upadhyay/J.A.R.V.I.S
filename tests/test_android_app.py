# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L35-95 class DeviceLoginTests
# L98-131 class DeviceStoreTests
# L134-165 class DeviceToolTests
# L168-199 class LinkNotificationTests
# L202-242 class AppDownloadTests
# L245-277 class SendAppLinkTests
# L280-363 class AppVoiceTests: The app's voice page ("android-...") uses the browser voice path like t…
# ==== END FILE MAP ====
"""Roadmap 3.14 / D125: what the Jarvis Android app needs from the server.

Device tokens from the PIN login, the "Open in app" button on the link notification, the APK download, and the app's
voice page taking over from the laptop. Nothing here sends a real notification or opens a real microphone.
"""

import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote

from jarvis.core import tools as tool_registry
from jarvis.web import devices, tunnel
from jarvis.web.devices import DeviceStore
from jarvis.web.remote_access import LockedOut, RemoteAccess
from jarvis.web.server import JarvisState
from tests.test_phone_voice import PHONE_HOST, PIN, FakeBrowserLoop, FakePlanner, FakeSpeaker, WebTestCase, wait_until

ORIGIN = {"Origin": f"https://{PHONE_HOST}"}


class DeviceLoginTests(WebTestCase):
    def device_login(self, pin=PIN, name="Pixel 8"):
        return self.call("POST", "/api/login", host=PHONE_HOST, json_body={"pin": pin, "device": name})

    def test_a_device_login_returns_a_token_and_no_cookie(self):
        status, headers, data = self.device_login()

        self.assertEqual(status, 200)
        answer = json.loads(data)
        self.assertEqual(answer["role"], "owner")
        self.assertEqual(answer["device"]["name"], "Pixel 8")
        self.assertGreater(len(answer["token"]), 30)
        self.assertNotIn("Set-Cookie", headers)

    def test_the_device_token_alone_opens_the_api_without_a_session_cookie(self):
        token = json.loads(self.device_login()[2])["token"]

        status, _, data = self.call("GET", "/api/state", host=PHONE_HOST, headers={"X-Jarvis-Token": token})
        self.assertEqual(status, 200)
        self.assertIn("voice_page", json.loads(data))
        status, _, _ = self.call("POST", "/api/chat", host=PHONE_HOST, headers={"X-Jarvis-Token": token},
                                 json_body={"message": "Hello"})
        self.assertEqual(status, 200)
        status, _, _ = self.call("GET", "/api/state", host=PHONE_HOST, headers={"X-Jarvis-Token": "made-up"})
        self.assertEqual(status, 403)

    def test_the_device_token_opens_the_live_socket(self):
        token = json.loads(self.device_login()[2])["token"]

        # Without an upgrade the socket answers 400 once authorised, 403 when not.
        status, _, _ = self.call("GET", f"/api/ws?t={token}", host=PHONE_HOST)
        self.assertEqual(status, 400)
        status, _, _ = self.call("GET", "/api/ws?t=wrong", host=PHONE_HOST)
        self.assertEqual(status, 403)

    def test_a_wrong_pin_is_still_refused_and_counts_towards_the_lockout(self):
        statuses = [self.device_login(pin="000000")[0] for _ in range(5)]

        self.assertEqual(statuses[:4], [401] * 4)
        self.assertEqual(statuses[4], 429)
        self.assertEqual(self.device_login()[0], 429)  # locked out for the right PIN too
        self.assertEqual(self.call("POST", "/api/login", host=PHONE_HOST, json_body={"pin": PIN})[0], 429)

    def test_the_browser_login_is_unchanged(self):
        status, headers, data = self.call("POST", "/api/login", host=PHONE_HOST, json_body={"pin": PIN})

        self.assertEqual(status, 200)
        self.assertIn("Set-Cookie", headers)
        self.assertNotIn("token", json.loads(data))

    def test_a_bad_device_name_or_a_login_on_the_laptop_is_refused(self):
        self.assertEqual(self.device_login(name="")[0], 400)
        self.assertEqual(self.device_login(name="x" * 65)[0], 400)
        self.assertEqual(self.call("POST", "/api/login", json_body={"pin": PIN, "device": "Pixel"})[0], 400)

    def test_a_revoked_token_stops_working(self):
        token = json.loads(self.device_login()[2])["token"]
        self.server.access.devices.revoke("pixel")

        status, _, _ = self.call("GET", "/api/state", host=PHONE_HOST, headers={"X-Jarvis-Token": token})
        self.assertEqual(status, 403)


class DeviceStoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "devices.json"

    def test_tokens_survive_a_restart_and_only_their_hash_is_stored(self):
        token, device = DeviceStore(self.path).add("Pixel 8")

        self.assertNotIn(token, self.path.read_text(encoding="utf-8"))
        again = DeviceStore(self.path)  # as after a restart
        self.assertEqual(again.check(token)["id"], device["id"])
        self.assertIsNone(again.check("not-a-token"))
        self.assertNotIn("hash", again.list()[0])

    def test_a_revoke_through_another_store_on_the_same_file_is_seen(self):
        server_store = DeviceStore(self.path)
        token, _ = server_store.add("Pixel 8")
        server_store.add("Old tablet")

        self.assertEqual([d["name"] for d in DeviceStore(self.path).revoke("pixel")], ["Pixel 8"])
        self.assertIsNone(server_store.check(token))
        self.assertEqual([d["name"] for d in server_store.list()], ["Old tablet"])
        self.assertEqual(len(DeviceStore(self.path).revoke("all")), 1)

    def test_remote_access_signs_devices_in_with_the_owner_pin_only(self):
        access = RemoteAccess(PIN, guest_pin="135791", devices=DeviceStore(self.path), max_failures=2)
        token, _ = access.login_device(PIN, "Pixel")
        self.assertTrue(access.device_ok(token))
        with self.assertRaises(PermissionError):
            access.login_device("135791", "Friend")  # the guest PIN never signs a device in
        with self.assertRaises(LockedOut):
            access.login_device("000000", "Thief")
        self.assertFalse(RemoteAccess("", devices=DeviceStore(self.path)).device_ok(token))  # remote access off


class DeviceToolTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ, {"JARVIS_HOME": folder.name})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(setattr, tool_registry, "current_message", "")

    def test_listing_and_signing_out_devices(self):
        self.assertIn("No devices", devices.signed_in_devices())
        token, _ = devices.default_store().add("Pixel 8 (Jarvis app)")
        self.assertIn("Pixel 8", devices.signed_in_devices())

        tool_registry.current_message = "sign out the Jarvis app"
        self.assertIn("Signed out: Pixel 8", devices.sign_out_device())
        self.assertIsNone(devices.default_store().check(token))

    def test_signing_out_asks_which_when_several_and_needs_the_owner_to_ask(self):
        devices.default_store().add("Pixel 8")
        devices.default_store().add("Tablet")
        tool_registry.current_message = "what's the weather"
        self.assertIn("Not done", devices.sign_out_device("all"))
        tool_registry.current_message = "log out my devices"
        self.assertIn("Which one", devices.sign_out_device())
        self.assertIn("Tablet", devices.sign_out_device("tablet"))
        self.assertEqual(len(devices.default_store().list()), 1)

    def test_the_tools_are_registered(self):
        for name in ("signed_in_devices", "sign_out_device", "send_app_link", "phone_link"):
            self.assertIn(name, tool_registry.TOOLS)
            self.assertEqual(tool_registry.TOOLS[name].level, 0)


class LinkNotificationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ, {"JARVIS_HOME": folder.name, "JARVIS_REMOTE_PIN": "123456", "NTFY_SERVER": "https://ntfy.test"})
        env.start()
        self.addCleanup(env.stop)
        tunnel._state.update(url="", sent="", process=None)

    def test_the_link_notification_has_an_open_in_app_button(self):
        posted = []

        class Answer:
            status_code = 200

        with patch("jarvis.reminders.notify.httpx.post", side_effect=lambda *a, **k: posted.append((a, k)) or Answer()):
            self.assertTrue(tunnel.send_link("https://abc-12.ngrok-free.app"))

        headers = posted[0][1]["headers"]
        self.assertEqual(headers["Click"], "https://abc-12.ngrok-free.app")  # tapping still opens the browser
        self.assertEqual(
            headers["Actions"],
            "view, Open in app, jarvisapp://connect?url=https%3A%2F%2Fabc-12.ngrok-free.app, clear=true",
        )
        link = headers["Actions"].split(", ")[2]
        self.assertEqual(unquote(link.split("url=", 1)[1]), "https://abc-12.ngrok-free.app")

    def test_buttons_with_separators_in_the_link_are_left_out(self):
        from jarvis.reminders.notify import actions_header

        self.assertEqual(actions_header([{"label": "A", "url": "https://x/a,b"}]), "")
        self.assertEqual(actions_header([{"label": "Go; now", "url": "https://x/"}]), "view, Go  now, https://x/")


class AppDownloadTests(WebTestCase):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.apk = Path(folder.name) / "app-debug.apk"
        env = patch.dict(os.environ, {"JARVIS_APK": str(self.apk)})
        env.start()
        self.addCleanup(env.stop)

    def test_the_built_app_is_served_to_a_device_token(self):
        self.apk.write_bytes(b"PK\x03\x04 fake apk")
        token = json.loads(self.call("POST", "/api/login", host=PHONE_HOST,
                                     json_body={"pin": PIN, "device": "Pixel"})[2])["token"]

        status, headers, body = self.call("GET", f"/api/app/download?t={token}", host=PHONE_HOST)

        self.assertEqual(status, 200)
        self.assertEqual(body, b"PK\x03\x04 fake apk")
        self.assertEqual(headers["Content-Type"], "application/vnd.android.package-archive")
        self.assertIn('filename="jarvis.apk"', headers["Content-Disposition"])
        status, _, _ = self.call("GET", "/api/app/download", host=PHONE_HOST, headers={"X-Jarvis-Token": token})
        self.assertEqual(status, 200)

    def test_a_download_token_opens_the_download_only(self):
        self.apk.write_bytes(b"apk")
        token = devices.mint_download_token()

        self.assertEqual(self.call("GET", f"/api/app/download?t={token}", host=PHONE_HOST)[0], 200)
        self.assertEqual(self.call("GET", "/api/state", host=PHONE_HOST, headers={"X-Jarvis-Token": token})[0], 403)
        self.assertEqual(self.call("GET", f"/api/ws?t={token}", host=PHONE_HOST)[0], 403)
        expired = devices.mint_download_token(seconds=-1)
        self.assertEqual(self.call("GET", f"/api/app/download?t={expired}", host=PHONE_HOST)[0], 403)

    def test_no_build_answers_404_and_no_token_403(self):
        status, _, body = self.call("GET", "/api/app/download", headers=self.local_headers())
        self.assertEqual(status, 404)
        self.assertIn(b"not built yet", body)
        self.apk.write_bytes(b"apk")
        self.assertEqual(self.call("GET", "/api/app/download", host=PHONE_HOST)[0], 403)
        self.assertEqual(self.call("GET", f"/api/app/download?t={self.state.token}", host=PHONE_HOST)[0], 403)


class SendAppLinkTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.apk = Path(folder.name) / "app-debug.apk"
        env = patch.dict(os.environ, {"JARVIS_HOME": folder.name, "JARVIS_REMOTE_PIN": "123456",
                                      "JARVIS_APK": str(self.apk)})
        env.start()
        self.addCleanup(env.stop)
        self.sent = []
        sender = patch("jarvis.reminders.notify.notify_phone_message",
                       side_effect=lambda title, text, click=None, **_: self.sent.append(click) or True)
        sender.start()
        self.addCleanup(sender.stop)

    def test_the_link_carries_a_download_token_never_the_pin(self):
        self.apk.write_bytes(b"apk")
        with patch.object(tunnel, "current_url", return_value="https://abc.ngrok-free.app"):
            answer = tunnel.send_app_link()

        self.assertIn("sent the download link", answer)
        link = self.sent[0]
        self.assertTrue(link.startswith("https://abc.ngrok-free.app/api/app/download?t="))
        self.assertNotIn("123456", link)
        token = link.split("t=", 1)[1]
        self.assertTrue(devices.download_token_ok(token))
        self.assertIsNone(devices.default_store().check(token))  # not a device token

    def test_no_build_or_no_remote_access_sends_nothing(self):
        self.assertIn("not built yet", tunnel.send_app_link())
        with patch.dict(os.environ, {"JARVIS_REMOTE_PIN": ""}):
            self.assertIn("Phone access is off", tunnel.send_app_link())
        self.assertEqual(self.sent, [])


class AppVoiceTests(unittest.TestCase):
    """The app's voice page ("android-...") uses the browser voice path like the phone page does."""

    def make_state(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        state.wake_word = True
        return state

    def fake_transcribe(self, stop_event, on_transcribing, frame_queue=None, **_options):
        stop_event.wait(timeout=5)
        return ""

    def test_the_app_takes_voice_over_from_the_laptop_and_gives_it_back(self):
        state = self.make_state()
        with patch("jarvis.web.server.transcribe_microphone", side_effect=self.fake_transcribe), \
             patch.dict(os.environ, {"JARVIS_BARGE_IN": "off"}):
            state.start_microphone("server", asleep=True)
            snap = state.start_microphone("browser", asleep=False, page="android-abc123")

            self.assertEqual((snap["voice_source"], snap["voice_page"], snap["asleep"]), ("browser", "android-abc123", False))
            self.assertEqual(state.browser_audio(bytes(4096), "android-abc123"), {"listening": True})
            self.assertEqual(state.browser_audio(bytes(4096), "some-web-page"), {"listening": False})

            state.cancel_microphone()  # the app goes back to listening on the phone
            self.assertTrue(wait_until(lambda: state.snapshot()["voice_source"] == "server"
                                       and state.snapshot()["voice_mode"], timeout=5))
            self.assertTrue(state.snapshot()["asleep"])  # the laptop listens for its name again
            state.close()
            self.assertTrue(wait_until(lambda: not state.snapshot()["voice_mode"], timeout=5))

    def test_a_web_page_still_cannot_take_over_the_laptop(self):
        state = self.make_state()
        with patch("jarvis.web.server.transcribe_microphone", side_effect=self.fake_transcribe):
            state.start_microphone("server", asleep=True)
            with self.assertRaisesRegex(RuntimeError, "already on"):
                state.start_microphone("browser", page="some-web-page")
            self.assertEqual(state.snapshot()["voice_source"], "server")
            state.close()
            self.assertTrue(wait_until(lambda: not state.snapshot()["voice_mode"], timeout=5))

    def test_the_app_takes_over_from_the_phone_web_page_and_then_wakes(self):
        state = self.make_state()
        state.microphone_event = threading.Event()
        state.voice_mode, state.voice_source, state.voice_page, state.status = True, "browser", "web-page", "listening"
        state.asleep = True

        snap = state.start_microphone("browser", asleep=False, page="android-abc123")
        self.assertEqual(snap["voice_page"], "android-abc123")
        self.assertTrue(snap["asleep"])  # the app then calls /api/microphone/wake, as the contract says
        with patch.object(state, "_duck"):
            self.assertFalse(state.wake()["asleep"])

    def test_the_websocket_hello_takes_an_app_page_id(self):
        from jarvis.web.server import serve_websocket

        state = self.make_state()
        state.voice_mode, state.voice_source, state.voice_page, state.status = True, "browser", "android-abc123", "listening"
        received = []

        class FakeSocket:
            closed = False

            def __init__(self):
                self.incoming = [(1, json.dumps({"type": "hello", "voice": "browser", "page": "android-abc123"})),
                                 (2, bytes(4096))]

            def receive(self):
                return self.incoming.pop(0) if self.incoming else None

            def send_text(self, _text):
                pass

            def send_binary(self, _data):
                pass

            def send_ping(self):
                pass

            def close(self):
                self.closed = True

        with patch.object(state, "browser_audio", side_effect=lambda data, page: received.append(page)):
            serve_websocket(state, FakeSocket())
        self.assertEqual(received, ["android-abc123"])


if __name__ == "__main__":
    unittest.main()
