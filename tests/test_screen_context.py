# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L18-37 class WorkingWindowTests
# L40-58 class PlannerScreenTests
# L63-92 class CoveredWindowTests: D96: when Jarvis's own window is in front, the owner's window is pictur…
# L97-115 class VisionFallbackTests: D97: an overloaded vision model (503) hands over to the next one, and r…
# ==== END FILE MAP ====
"""Roadmap 2.2 (D88): the window the owner is working in goes with each message, and look_at_screen is always offered."""

import unittest
import unittest.mock
from unittest.mock import patch

from jarvis.brain.planner import Planner
from jarvis.tools import screen
from tests.test_planner_stream import FakeProvider


class WorkingWindowTests(unittest.TestCase):
    def setUp(self):
        screen._last_window.clear()

    def test_the_owners_window_is_remembered_but_not_jarvis_itself(self):
        screen.note_foreground("main.py - JARVIS - Visual Studio Code", "Code.exe", now=100.0)
        screen.note_foreground("JARVIS // Desktop Assistant", "chrome.exe", now=101.0)
        screen.note_foreground("", "explorer.exe", now=102.0)
        screen.note_foreground("Program Manager", "explorer.exe", now=103.0)
        self.assertEqual(screen._last_window["title"], "main.py - JARVIS - Visual Studio Code")

    def test_an_old_window_is_not_mentioned(self):
        with patch.object(screen.time, "monotonic", return_value=1000.0):
            screen.note_foreground("Udemy - Google Chrome", "chrome.exe")
            self.assertIn("Udemy - Google Chrome", screen.working_window())
        with patch.object(screen.time, "monotonic", return_value=1700.0):
            self.assertEqual(screen.working_window(), "")

    def test_nothing_seen_gives_nothing(self):
        self.assertEqual(screen.working_window(), "")


class PlannerScreenTests(unittest.TestCase):
    def test_the_window_goes_with_the_message_and_look_at_screen_is_offered(self):
        provider = FakeProvider("groq:fast", ['{"reply": "On it.", "actions": []}'])
        prompts = []
        original = provider.stream
        provider.stream = lambda history, message, on_chunk: (prompts.append(message), original(history, message, on_chunk))
        planner = Planner([provider])
        planner.screen_for = lambda: 'The window the owner is working in: "Error - Code" (Code.exe).'
        seen = {}
        with patch("jarvis.core.tools.select_tools", side_effect=lambda message, also=(): seen.setdefault("also", also) and None):
            planner.plan("explain this error")
        self.assertIn("look_at_screen", seen["also"])
        self.assertIn('"Error - Code"', prompts[0])
        self.assertEqual(planner.history[-2]["text"], "explain this error")  # the window title is not kept in history

    def test_a_broken_screen_hook_never_stops_an_answer(self):
        planner = Planner([FakeProvider("groq:fast", ['{"reply": "Hi.", "actions": []}'])])
        planner.screen_for = lambda: 1 / 0
        self.assertEqual(planner.plan("hello")["reply"], "Hi.")




class CoveredWindowTests(unittest.TestCase):
    """D96: when Jarvis's own window is in front, the owner's window is pictured, not Jarvis."""

    def test_the_working_window_is_pictured_when_jarvis_is_in_front(self):
        screen._last_window.clear()
        screen.note_foreground("Gemini Apps Help - Google Chrome", "chrome.exe", handle=42, now=1.0)
        response = unittest.mock.MagicMock(status_code=200)
        response.json.return_value = {"candidates": [{"content": {"parts": [{"text": "You can create a task"}]}}]}
        with patch.dict("os.environ", {"GEMINI_API_KEY": "k"}), \
             patch.object(screen, "_active_window_title", return_value="JARVIS // Desktop Assistant"), \
             patch.object(screen, "_window_jpeg", return_value=b"jpeg") as window, \
             patch.object(screen, "_screenshot_jpeg") as whole, \
             patch.object(screen.httpx, "post", return_value=response) as post:
            self.assertEqual(screen.look_at_screen("read it word for word"), "You can create a task")
        window.assert_called_once_with(42)
        whole.assert_not_called()
        self.assertIn("Gemini Apps Help", post.call_args.kwargs["json"]["contents"][0]["parts"][0]["text"])

    def test_a_failed_window_picture_falls_back_to_the_whole_screen(self):
        screen._last_window.clear()
        screen.note_foreground("Docs - Google Chrome", "chrome.exe", handle=7, now=1.0)
        response = unittest.mock.MagicMock(status_code=200)
        response.json.return_value = {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}
        with patch.dict("os.environ", {"GEMINI_API_KEY": "k"}), \
             patch.object(screen, "_active_window_title", return_value="JARVIS // Desktop Assistant"), \
             patch.object(screen, "_window_jpeg", return_value=None), \
             patch.object(screen, "_screenshot_jpeg", return_value=b"jpeg") as whole, \
             patch.object(screen.httpx, "post", return_value=response):
            screen.look_at_screen("read my screen")
        whole.assert_called_once()




class VisionFallbackTests(unittest.TestCase):
    """D97: an overloaded vision model (503) hands over to the next one, and rests for a while."""

    def test_the_next_model_answers_when_one_is_busy(self):
        screen._resting.clear()
        busy = unittest.mock.MagicMock(status_code=503)
        fine = unittest.mock.MagicMock(status_code=200)
        fine.json.return_value = {"candidates": [{"content": {"parts": [{"text": "Hello"}]}}]}
        with patch.dict("os.environ", {"GEMINI_API_KEY": "k", "JARVIS_VISION_MODELS": "a,b"}),              patch.object(screen, "_screenshot_jpeg", return_value=b"jpeg"),              patch.object(screen, "_active_window_title", return_value="Docs"),              patch.object(screen.httpx, "post", side_effect=[busy, fine]) as post:
            self.assertEqual(screen.look_at_screen("what is this"), "Hello")
        self.assertIn("/a:", post.call_args_list[0].args[0])
        self.assertIn("/b:", post.call_args_list[1].args[0])
        self.assertIn("a", screen._resting)

    def test_all_busy_says_so_plainly(self):
        screen._resting.clear()
        busy = unittest.mock.MagicMock(status_code=503)
        with patch.dict("os.environ", {"GEMINI_API_KEY": "k", "JARVIS_VISION_MODELS": "a"}),              patch.object(screen, "_screenshot_jpeg", return_value=b"jpeg"),              patch.object(screen, "_active_window_title", return_value="Docs"),              patch.object(screen.httpx, "post", return_value=busy), patch("builtins.print"):
            self.assertIn("all busy", screen.look_at_screen("what is this"))


if __name__ == "__main__":
    unittest.main()
