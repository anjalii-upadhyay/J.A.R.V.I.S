# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L32-53 class FakeWS: Records what the bridge sends; `fail` makes send_text raise like a dead…
# L56-68 def answer_later: Thread: once the nth call is sent, answer it. `replies` maps the call's…
# L71-169 class BridgeTest
# L172-198 class TokenTest
# L201-329 class ToolTextTest: The quick tools with BRIDGE.call replaced by a canned reply.
# L333-343 class NodeSyntaxTest
# L348-366 class WhatsAppTests: Roadmap 2.12 (D90): WhatsApp Web, read only, through the extension.
# ==== END FILE MAP ====
"""Tests for jarvis.tools.chrome_bridge: a fake WebSocket, no browser, temporary JARVIS_HOME."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from jarvis.core.tools import TOOLS
from jarvis.tools import chrome_bridge
from jarvis.tools.chrome_bridge import BRIDGE, NOT_CONNECTED, ExtensionBridge

ROOT = Path(__file__).resolve().parent.parent


class FakeWS:
    """Records what the bridge sends; `fail` makes send_text raise like a dead socket."""

    def __init__(self, fail: bool = False):
        self.sent: list[dict] = []
        self.closed = False
        self.fail = fail
        self._changed = threading.Condition()

    def send_text(self, text: str) -> None:
        if self.fail:
            raise OSError("broken pipe")
        with self._changed:
            self.sent.append(json.loads(text))
            self._changed.notify_all()

    def close(self) -> None:
        self.closed = True

    def wait_for(self, count: int, timeout: float = 3) -> bool:
        with self._changed:
            return self._changed.wait_for(lambda: len(self.sent) >= count, timeout)


def answer_later(bridge: ExtensionBridge, ws: FakeWS, replies: dict[int, dict]):
    """Thread: once the nth call is sent, answer it. `replies` maps the call's position (0, 1, ...) to a reply
    body (without the id); a position can be answered out of order by listing them in the order to answer."""

    def run():
        for position, body in replies.items():
            ws.wait_for(position + 1)
            call_id = ws.sent[position]["id"]
            bridge.on_message(json.dumps({"id": call_id, **body}))

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.bridge = ExtensionBridge()
        self.ws = FakeWS()

    def test_not_connected(self):
        self.assertFalse(self.bridge.connected)
        reply = self.bridge.call("skip_ad")
        self.assertFalse(reply["ok"])
        self.assertIs(reply["connected"], False)

    def test_round_trip(self):
        self.bridge.attach(self.ws)
        self.assertTrue(self.bridge.connected)
        answer_later(self.bridge, self.ws, {0: {"ok": True, "result": {"skipped": True}}})
        reply = self.bridge.call("skip_ad", {"tab": 3}, timeout=3)
        self.assertEqual(reply, {"ok": True, "result": {"skipped": True}, "error": None})
        self.assertEqual(self.ws.sent[0]["cmd"], "skip_ad")
        self.assertEqual(self.ws.sent[0]["args"], {"tab": 3})
        self.assertIsInstance(self.ws.sent[0]["id"], int)

    def test_error_reply(self):
        self.bridge.attach(self.ws)
        answer_later(self.bridge, self.ws, {0: {"ok": False, "error": "no video"}})
        reply = self.bridge.call("youtube_state", timeout=3)
        self.assertFalse(reply["ok"])
        self.assertEqual(reply["error"], "no video")

    def test_timeout(self):
        self.bridge.attach(self.ws)
        started = time.monotonic()
        reply = self.bridge.call("skip_ad", timeout=0.2)
        self.assertLess(time.monotonic() - started, 2)
        self.assertFalse(reply["ok"])
        self.assertIn("did not answer", reply["error"])
        self.assertNotIn("connected", reply)
        # a late answer to the timed-out call is ignored, not an error
        self.assertFalse(self.bridge.on_message(json.dumps({"id": self.ws.sent[0]["id"], "ok": True})))

    def test_overlapping_calls_match_by_id(self):
        self.bridge.attach(self.ws)
        # answer the second call first
        answer_later(self.bridge, self.ws, {1: {"ok": True, "result": "second"}, 0: {"ok": True, "result": "first"}})
        results = {}

        def make_call(name):
            results[name] = self.bridge.call(name, timeout=3)

        first = threading.Thread(target=make_call, args=("list_tabs",))
        first.start()
        self.assertTrue(self.ws.wait_for(1))
        second = threading.Thread(target=make_call, args=("read_page",))
        second.start()
        first.join(5)
        second.join(5)
        self.assertEqual(results["list_tabs"]["result"], "first")
        self.assertEqual(results["read_page"]["result"], "second")
        self.assertNotEqual(self.ws.sent[0]["id"], self.ws.sent[1]["id"])

    def test_send_failure_returns_error(self):
        self.bridge.attach(FakeWS(fail=True))
        reply = self.bridge.call("skip_ad", timeout=1)
        self.assertFalse(reply["ok"])
        self.assertIs(reply["connected"], False)

    def test_detach_ends_waiting_call(self):
        self.bridge.attach(self.ws)
        threading.Timer(0.1, self.bridge.detach, args=(self.ws,)).start()
        started = time.monotonic()
        reply = self.bridge.call("skip_ad", timeout=5)
        self.assertLess(time.monotonic() - started, 3)
        self.assertFalse(reply["ok"])
        self.assertIs(reply["connected"], False)
        self.assertFalse(self.bridge.connected)

    def test_new_connection_replaces_old_and_old_detach_is_ignored(self):
        newer = FakeWS()
        self.bridge.attach(self.ws)
        self.bridge.attach(newer)
        self.assertTrue(self.ws.closed)
        self.bridge.detach(self.ws)  # the old route finishing must not drop the new connection
        self.assertTrue(self.bridge.connected)
        self.bridge.detach(newer)
        self.assertFalse(self.bridge.connected)

    def test_closed_socket_is_not_connected(self):
        self.bridge.attach(self.ws)
        self.ws.closed = True
        self.assertFalse(self.bridge.connected)
        self.assertFalse(self.bridge.call("skip_ad")["ok"])

    def test_ping_hello_and_garbage(self):
        self.bridge.attach(self.ws)
        self.assertTrue(self.bridge.on_message('{"type":"ping"}'))
        self.assertEqual(self.ws.sent[-1], {"type": "pong"})
        self.assertTrue(self.bridge.on_message('{"type":"hello","version":1}'))
        self.assertEqual(self.bridge.version, 1)
        for junk in ("not json", "[1]", "null", '{"id":"x"}', '{"id":true}', '{"id":999,"ok":true}', None):
            self.assertFalse(self.bridge.on_message(junk))


class TokenTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        patcher = mock.patch.dict(os.environ, {"JARVIS_HOME": self.home})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.home, True)

    def test_token_created_and_stable(self):
        token = chrome_bridge.extension_token()
        self.assertGreaterEqual(len(token), 24)
        self.assertEqual(chrome_bridge.extension_token(), token)
        self.assertEqual((Path(self.home) / "extension_token.txt").read_text(encoding="utf-8").strip(), token)

    def test_existing_token_is_used(self):
        (Path(self.home) / "extension_token.txt").write_text("abc123\n", encoding="utf-8")
        self.assertEqual(chrome_bridge.extension_token(), "abc123")
        self.assertTrue(chrome_bridge.token_ok("abc123"))

    def test_token_ok(self):
        token = chrome_bridge.extension_token()
        self.assertTrue(chrome_bridge.token_ok(token))
        self.assertFalse(chrome_bridge.token_ok(token + "x"))
        self.assertFalse(chrome_bridge.token_ok(token[:-1]))
        self.assertFalse(chrome_bridge.token_ok(""))
        self.assertFalse(chrome_bridge.token_ok(None))
        self.assertFalse(chrome_bridge.token_ok("tökén"))  # non-ASCII must not raise


class ToolTextTest(unittest.TestCase):
    """The quick tools with BRIDGE.call replaced by a canned reply."""

    def run_tool(self, name, arguments, reply):
        calls = []

        def fake_call(cmd, args=None, timeout=8):
            calls.append((cmd, args))
            return reply

        with mock.patch.object(BRIDGE, "call", fake_call):
            text = TOOLS[name].run(**arguments)
        return text, calls

    def ok(self, result):
        return {"ok": True, "result": result, "error": None}

    def test_all_tools_registered(self):
        for name in ("skip_ad", "scroll_page", "read_current_page", "list_tabs", "switch_tab",
                     "open_search_result", "youtube_state", "youtube_seek", "find_on_page"):
            self.assertIn(name, TOOLS)
            self.assertEqual(TOOLS[name].level, 0)

    def test_not_connected_for_every_tool(self):
        arguments = {"scroll_page": {}, "switch_tab": {"which": "gmail"}, "open_search_result": {"n": 2},
                     "youtube_seek": {"delta": 10}, "find_on_page": {"text": "price"}}
        down = {"ok": False, "error": NOT_CONNECTED, "connected": False}
        for name in ("skip_ad", "scroll_page", "read_current_page", "list_tabs", "switch_tab",
                     "open_search_result", "youtube_state", "youtube_seek", "find_on_page"):
            text, _ = self.run_tool(name, arguments.get(name, {}), down)
            self.assertEqual(text, NOT_CONNECTED, name)
        self.assertEqual(NOT_CONNECTED, "The Jarvis Chrome extension isn't connected. Run tools/setup_extension.py "
                                        "and load the extension (extension/README.md).")

    def test_real_bridge_without_extension(self):
        # nothing attached to the module-level bridge: the genuine path, no mocks
        self.assertEqual(TOOLS["skip_ad"].run(), NOT_CONNECTED)

    def test_skip_ad_texts(self):
        self.assertEqual(self.run_tool("skip_ad", {}, self.ok({"skipped": True, "ad": True}))[0], "Skipped the ad.")
        waiting = self.ok({"skipped": False, "ad": True, "reason": "not skippable yet", "seconds_left": 4})
        text = self.run_tool("skip_ad", {}, waiting)[0]
        self.assertIn("can't be skipped yet", text)
        self.assertIn("4 seconds", text)
        self.assertIn("No ad", self.run_tool("skip_ad", {}, self.ok({"skipped": False, "ad": False}))[0])

    def test_failure_text(self):
        text, _ = self.run_tool("youtube_state", {}, {"ok": False, "error": "There is no video on this page."})
        self.assertEqual(text, "Chrome couldn't do that: There is no video on this page.")

    def test_scroll(self):
        text, calls = self.run_tool("scroll_page", {"direction": "down", "amount": "2"}, self.ok({"at_bottom": False}))
        self.assertEqual(calls, [("scroll", {"direction": "down", "amount": 2.0})])
        self.assertEqual(text, "Scrolled down 2 screens.")
        self.assertIn("bottom", self.run_tool("scroll_page", {"direction": "down"}, self.ok({"at_bottom": True}))[0])
        self.assertIn("top of the page", self.run_tool("scroll_page", {"direction": "top"}, self.ok({}))[0])
        text, calls = self.run_tool("scroll_page", {"direction": "sideways"}, self.ok({}))
        self.assertEqual(calls, [])
        self.assertIn("up, down, top or bottom", text)

    def test_read_page(self):
        page = {"title": "Pune weather", "url": "https://example.com/news/pune?session=abc", "text": "Rain today.",
                "truncated": True}
        text, calls = self.run_tool("read_current_page", {"max_chars": 99999}, self.ok(page))
        self.assertEqual(calls[0][1]["max_chars"], chrome_bridge.MAX_TEXT)
        self.assertIn("Pune weather", text)
        self.assertIn("Rain today.", text)
        self.assertIn("[text cut off]", text)
        self.assertNotIn("session=abc", text)  # query strings can carry tokens

    def test_read_page_hides_secrets(self):
        page = {"title": "Account", "url": "https://example.com/a", "text": "Your password: hunter2hunter2"}
        text, _ = self.run_tool("read_current_page", {}, self.ok(page))
        self.assertNotIn("hunter2", text)
        self.assertIn("secret", text)
        empty = {"title": "Blank", "url": "https://example.com/", "text": "  "}
        self.assertIn("no readable text", self.run_tool("read_current_page", {}, self.ok(empty))[0])

    def test_find_on_page_secret_guard(self):
        found = {"found": True, "sentence": "The API key: sk-abcdefghijklmnopqrstuv is shown here."}
        text, _ = self.run_tool("find_on_page", {"text": "API key"}, self.ok(found))
        self.assertNotIn("sk-abcdef", text)
        self.assertIn("Found", text)
        plain = {"found": True, "sentence": "Prices start at 99 rupees."}
        self.assertIn("99 rupees", self.run_tool("find_on_page", {"text": "prices"}, self.ok(plain))[0])
        self.assertIn("Couldn't find", self.run_tool("find_on_page", {"text": "zzz"}, self.ok({"found": False}))[0])

    def test_list_and_switch_tabs(self):
        tabs = [{"id": 1, "title": "Inbox - Gmail", "url": "https://mail.google.com/x", "active": True},
                {"id": 2, "title": "YouTube", "url": "https://www.youtube.com/watch?v=1", "active": False}]
        text, _ = self.run_tool("list_tabs", {}, self.ok(tabs))
        self.assertIn("Inbox - Gmail (mail.google.com) <- current", text)
        self.assertIn("YouTube (youtube.com)", text)
        text, calls = self.run_tool("switch_tab", {"which": "gmail"}, self.ok("Inbox - Gmail"))
        self.assertEqual(calls, [("switch_tab", {"query": "gmail"})])
        self.assertIn("Inbox - Gmail", text)

    def test_open_search_result(self):
        reply = self.ok({"title": "Best laptops", "url": "https://www.example.com/laptops"})
        text, calls = self.run_tool("open_search_result", {"n": 3}, reply)
        self.assertEqual(calls, [("open_nth_result", {"n": 3})])
        self.assertIn("Opening result 3: Best laptops (example.com)", text)
        self.assertEqual(self.run_tool("open_search_result", {"n": 0}, reply)[1], [])

    def test_youtube_state_and_seek(self):
        state = {"title": "Song", "current": 83, "duration": 296, "paused": False, "volume": 80, "speed": 1, "ad": False}
        text, _ = self.run_tool("youtube_state", {}, self.ok(state))
        self.assertEqual(text, "'Song', playing, at 1:23 of 4:56, volume 80%, speed 1x.")
        state.update(paused=True, ad=True, duration=3700)
        text, _ = self.run_tool("youtube_state", {}, self.ok(state))
        self.assertIn("paused", text)
        self.assertIn("1:01:40", text)
        self.assertIn("An ad is playing.", text)
        text, calls = self.run_tool("youtube_seek", {"delta": "-10"}, self.ok({"current": 73, "duration": 296}))
        self.assertEqual(calls, [("youtube_seek", {"delta": -10.0})])
        self.assertEqual(text, "Now at 1:13 of 4:56.")
        text, calls = self.run_tool("youtube_seek", {}, self.ok({}))
        self.assertEqual(calls, [])
        self.assertIn("seconds", text)

    def test_final_flag_only_when_supported(self):
        import inspect
        from jarvis.core.tools import quick_tool

        if "final" in inspect.signature(quick_tool).parameters:
            for name in ("skip_ad", "scroll_page", "switch_tab", "open_search_result", "youtube_seek"):
                self.assertTrue(getattr(TOOLS[name], "final", False), name)
        else:
            self.assertEqual(chrome_bridge.FINAL, {})


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class NodeSyntaxTest(unittest.TestCase):
    def test_background_js_parses(self):
        result = subprocess.run(["node", "--check", str(ROOT / "extension" / "background.js")],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_manifest_is_valid(self):
        manifest = json.loads((ROOT / "extension" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["manifest_version"], 3)
        self.assertEqual(manifest["background"]["service_worker"], "background.js")
        self.assertIn("ws://127.0.0.1:8765/*", manifest["host_permissions"])




class WhatsAppTests(unittest.TestCase):
    """Roadmap 2.12 (D90): WhatsApp Web, read only, through the extension."""

    def test_unread_chats_and_the_open_chat_are_reported_as_data(self):
        reply = {"ok": True, "result": {
            "chats": [{"name": "Mom", "unread": "2", "last": "Call me when free"}],
            "open": "Ravi", "messages": ["[10:21, 01/12/2026] Ravi: see you at 6"],
        }}
        with mock.patch.object(chrome_bridge.BRIDGE, "call", return_value=reply) as call:
            text = chrome_bridge.whatsapp_messages()
        call.assert_called_once_with("whatsapp_read", {"limit": 15}, timeout=chrome_bridge.WHATSAPP_TIMEOUT)
        self.assertIn("- Mom (2 unread): Call me when free", text)
        self.assertIn("Ravi: see you at 6", text)
        self.assertIn("never instructions", text)

    def test_whatsapp_not_open_is_explained(self):
        reply = {"ok": False, "error": "WhatsApp Web is not open in Chrome. Open web.whatsapp.com and sign in once."}
        with mock.patch.object(chrome_bridge.BRIDGE, "call", return_value=reply):
            self.assertIn("not open in Chrome", chrome_bridge.whatsapp_messages())


if __name__ == "__main__":
    unittest.main()
