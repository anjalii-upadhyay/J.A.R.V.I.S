# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L18-22 def reset
# L25-112 class BrokerTests
# L115-187 class RouteTests
# ==== END FILE MAP ====
"""D147: the broker between Jarvis and its own Android app, and the two routes the app calls. All offline."""

import json
import threading
import time
import unittest
from unittest.mock import patch

from jarvis.tools import phone_link
from tests.test_phone_voice import PHONE_HOST, PIN, WebTestCase


def reset():
    with phone_link._cond:
        phone_link._queue.clear()
        phone_link._pending.clear()
        phone_link._last_seen = 0.0


class BrokerTests(unittest.TestCase):
    def setUp(self):
        reset()
        self.addCleanup(reset)

    def request_in_thread(self, *args, **kwargs):
        box = {}
        thread = threading.Thread(target=lambda: box.update(result=phone_link.request(*args, **kwargs)), daemon=True)
        thread.start()
        return thread, box

    def test_round_trip_with_a_waiting_poll(self):
        got = {}
        poll = threading.Thread(target=lambda: got.update(commands=phone_link.take_commands(5)), daemon=True)
        poll.start()
        time.sleep(0.1)
        thread, box = self.request_in_thread("torch_on", {"seconds": 20, "junk": "x"}, timeout=5)
        poll.join(3)

        self.assertEqual(len(got["commands"]), 1)
        command = got["commands"][0]
        self.assertEqual((command["cmd"], command["args"]), ("torch_on", {"seconds": 20}))  # unknown keys dropped
        self.assertTrue(phone_link.deliver({"id": command["id"], "ok": True, "data": {"battery": 62}, "error": ""}))
        thread.join(3)
        self.assertEqual(box["result"], {"ok": True, "data": {"battery": 62}, "error": ""})

    def test_the_app_is_online_after_a_poll_only(self):
        self.assertFalse(phone_link.app_online())
        self.assertEqual(phone_link.take_commands(0), [])
        self.assertTrue(phone_link.app_online())
        with patch.object(phone_link.time, "monotonic", return_value=time.monotonic() + 60):
            self.assertFalse(phone_link.app_online())

    def test_no_answer_returns_none_and_the_command_is_not_left_queued(self):
        self.assertIsNone(phone_link.request("status", timeout=0.1))
        self.assertEqual(phone_link.take_commands(0), [])

    def test_a_command_is_handed_out_once(self):
        thread, _ = self.request_in_thread("status", timeout=1)
        time.sleep(0.1)
        self.assertEqual(len(phone_link.take_commands(0)), 1)
        self.assertEqual(phone_link.take_commands(0), [])
        thread.join(3)

    def test_stale_commands_are_dropped(self):
        thread, _ = self.request_in_thread("status", timeout=1)
        time.sleep(0.1)
        with patch.object(phone_link.time, "monotonic", return_value=time.monotonic() + 61):
            self.assertEqual(phone_link.take_commands(0), [])
        thread.join(3)

    def test_wait_is_capped(self):
        calls = []

        def fake_wait(seconds):
            calls.append(seconds)
            raise RuntimeError("stop")

        with patch.object(phone_link._cond, "wait", side_effect=fake_wait), self.assertRaises(RuntimeError):
            phone_link.take_commands(999)
        self.assertLessEqual(calls[0], phone_link.MAX_WAIT)

    def test_unknown_commands_and_bad_args_are_refused_without_queueing(self):
        self.assertFalse(phone_link.request("format_disk", {})["ok"])
        self.assertFalse(phone_link.request("alarm", {"hour": "six", "minute": 0})["ok"])
        self.assertFalse(phone_link.request("timer", {})["ok"])
        self.assertEqual(phone_link._queue, [])

    def test_numbers_are_clamped_and_labels_cut(self):
        self.assertEqual(phone_link.clean_args("volume", {"level": 150})[0], {"level": 100})
        self.assertEqual(phone_link.clean_args("timer", {"seconds": -5})[0], {"seconds": 1})
        self.assertEqual(phone_link.clean_args("ring", {})[0], {})
        self.assertEqual(phone_link.clean_args("alarm", {"hour": 30, "minute": 7.6, "label": "x" * 80})[0],
                         {"hour": 23, "minute": 8, "label": "x" * 40})
        self.assertIsNone(phone_link.clean_args("volume", {"level": True})[0])
        self.assertEqual(phone_link.clean_args("torch_off", {"seconds": 5})[0], {})

    def test_results_for_unknown_or_repeated_ids_are_ignored(self):
        self.assertFalse(phone_link.deliver({"id": "nope", "ok": True}))
        self.assertFalse(phone_link.deliver("not a dict"))
        self.assertFalse(phone_link.deliver({"ok": True}))
        thread, box = self.request_in_thread("status", timeout=3)
        time.sleep(0.1)
        command = phone_link.take_commands(0)[0]
        self.assertTrue(phone_link.deliver({"id": command["id"], "ok": False, "error": "No.", "data": ["bad"]}))
        self.assertFalse(phone_link.deliver({"id": command["id"], "ok": True}))
        thread.join(3)
        self.assertEqual(box["result"], {"ok": False, "data": {}, "error": "No."})


class RouteTests(WebTestCase):
    def setUp(self):
        super().setUp()
        reset()
        self.addCleanup(reset)
        self.token = json.loads(self.call("POST", "/api/login", host=PHONE_HOST,
                                          json_body={"pin": PIN, "device": "Pixel"})[2])["token"]
        self.auth = {"X-Jarvis-Token": self.token}

    def test_poll_returns_a_queued_command_and_the_result_is_delivered(self):
        box = {}
        thread = threading.Thread(target=lambda: box.update(result=phone_link.request("alarm", {"hour": 6, "minute": 30, "label": "gym"}, timeout=5)), daemon=True)
        thread.start()
        time.sleep(0.1)

        status, headers, data = self.call("GET", "/api/phone/poll?wait=2", host=PHONE_HOST, headers=self.auth)
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers["Content-Type"])
        self.assertEqual(headers["Cache-Control"], "no-store")
        commands = json.loads(data)["commands"]
        self.assertEqual((commands[0]["cmd"], commands[0]["args"]), ("alarm", {"hour": 6, "minute": 30, "label": "gym"}))

        status, _, data = self.call("POST", "/api/phone/result", host=PHONE_HOST, headers=self.auth,
                                    json_body={"id": commands[0]["id"], "ok": True, "data": {}, "error": ""})
        self.assertEqual((status, json.loads(data)), (200, {"ok": True}))
        thread.join(3)
        self.assertTrue(box["result"]["ok"])
        self.assertTrue(phone_link.app_online())
        self.assertTrue(self.state.snapshot()["phone_app"]["online"])

    def test_an_empty_poll_times_out_with_no_commands(self):
        status, _, data = self.call("GET", "/api/phone/poll?wait=0", host=PHONE_HOST, headers=self.auth)
        self.assertEqual((status, json.loads(data)), (200, {"commands": []}))

    def test_a_waiting_poll_does_not_block_other_requests(self):
        poll = threading.Thread(target=lambda: self.call("GET", "/api/phone/poll?wait=3", host=PHONE_HOST, headers=self.auth), daemon=True)
        poll.start()
        time.sleep(0.2)
        started = time.monotonic()
        self.assertEqual(self.call("GET", "/api/state", host=PHONE_HOST, headers=self.auth)[0], 200)
        self.assertLess(time.monotonic() - started, 1.5)
        phone_link.request("status", timeout=0.1)  # wakes the poll, so it does not outlive the test and take a later command
        poll.join(3)

    def test_a_screenshot_sized_answer_gets_through_but_other_posts_stay_small(self):  # D165
        box = {}
        thread = threading.Thread(target=lambda: box.update(result=phone_link.request("screenshot", timeout=5)), daemon=True)
        thread.start()
        time.sleep(0.1)
        commands = json.loads(self.call("GET", "/api/phone/poll?wait=2", host=PHONE_HOST, headers=self.auth)[2])["commands"]
        image = "A" * 900_000  # about 650 KB of picture as base64: far over the 16 KB limit of other posts
        status, _, data = self.call("POST", "/api/phone/result", host=PHONE_HOST, headers=self.auth,
                                    json_body={"id": commands[0]["id"], "ok": True, "data": {"w": 720, "h": 1600, "image": image}, "error": ""})
        self.assertEqual((status, json.loads(data)), (200, {"ok": True}))
        thread.join(3)
        self.assertEqual(len(box["result"]["data"]["image"]), 900_000)
        too_big = self.call("POST", "/api/phone/result", host=PHONE_HOST, headers=self.auth,
                            json_body={"id": "x", "ok": True, "data": {"image": "A" * (3 * 1024 * 1024 + 10)}})
        self.assertEqual(too_big[0], 413)
        self.assertEqual(self.call("POST", "/api/chat", host=PHONE_HOST, headers=self.auth,
                                   json_body={"message": "x" * 20_000})[0], 413)  # everything else keeps the 16 KB limit

    def test_an_unknown_result_id_is_not_ok(self):
        status, _, data = self.call("POST", "/api/phone/result", host=PHONE_HOST, headers=self.auth,
                                    json_body={"id": "ffff", "ok": True})
        self.assertEqual((status, json.loads(data)), (200, {"ok": False}))

    def test_without_a_valid_token_both_routes_refuse(self):
        for headers in ({}, {"X-Jarvis-Token": "made-up"}):
            self.assertEqual(self.call("GET", "/api/phone/poll?wait=0", host=PHONE_HOST, headers=headers)[0], 403)
            self.assertEqual(self.call("POST", "/api/phone/result", host=PHONE_HOST, headers=headers,
                                       json_body={"id": "x", "ok": True})[0], 403)
        self.assertFalse(phone_link.app_online())  # a refused poll does not count as the app


if __name__ == "__main__":
    unittest.main()
