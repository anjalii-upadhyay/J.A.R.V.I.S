# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L24-36 class Gestures: The shape of the real bug of 2026-12-08: a variable set only on one pat…
# L39-43 def crash
# L46-112 class ErrorTests
# L115-167 class FixTests
# ==== END FILE MAP ====
"""D162: Jarvis records the bugs it catches in itself with their exact place, and fixes one through Claude Code
only after approval. Offline: Claude Code, the announcer and the logs folder are fakes."""

from __future__ import annotations

import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from jarvis.core import errors
from jarvis.core.tools import TOOLS, QuickTool, run_tool
from jarvis.tools import self_fix


class Gestures:
    """The shape of the real bug of 2026-12-08: a variable set only on one path, read on every path."""

    def __init__(self):
        self._enroll_thread = None
        self.busy = False

    def start(self):
        if self.busy:
            enrolling = self._enroll_thread
        if enrolling is not None:  # UnboundLocalError when not busy
            return "joined"
        return "on"


def crash(error: BaseException):
    try:
        raise error
    except BaseException as caught:
        return caught


class ErrorTests(unittest.TestCase):
    def setUp(self):
        errors._reset_for_tests()
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        patch = mock.patch.dict(os.environ, {"JARVIS_HOME": self.home.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.alerts = []
        announce = mock.patch.object(errors, "announce", self.alerts.append)
        announce.start()
        self.addCleanup(announce.stop)

    def gesture_bug(self):
        try:
            Gestures().start()
        except Exception as error:
            return errors.record("tool gesture_mode", error)
        self.fail("the bug did not happen")

    def test_the_exact_place_is_recorded(self):
        entry = self.gesture_bug()
        self.assertTrue(entry["bug"])
        self.assertEqual(entry["kind"], "UnboundLocalError")
        last = entry["frames"][-1]
        self.assertEqual((last["file"], last["function"]), ("tests/test_self_fix.py", "start"))
        self.assertIn("if enrolling is not None", last["code"])
        self.assertIn("tests/test_self_fix.py line", errors.describe(entry))
        log = next(Path(self.home.name, "logs").glob("errors-*.log")).read_text(encoding="utf-8")
        self.assertIn("UnboundLocalError", log)

    def test_the_same_bug_counts_up_and_is_announced_once(self):
        first, second = self.gesture_bug(), self.gesture_bug()
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(second["count"], 2)
        self.assertEqual(len(self.alerts), 1)
        self.assertIn("my test self fix code", self.alerts[0]["say"])  # the file, in words
        self.assertIn("fix it", self.alerts[0]["text"])

    def test_the_world_and_refusals_are_not_offered_as_bugs(self):
        for error in (OSError("camera busy"), RuntimeError("on battery"), ValueError("bad JSON"), TimeoutError()):
            self.assertFalse(errors.record("tool x", crash(error))["bug"], type(error).__name__)
        self.assertEqual(self.alerts, [])
        self.assertEqual(errors.latest(), [])

    def test_secrets_never_reach_the_record(self):
        entry = errors.record("tool x", crash(KeyError("token: AIzaSyA1234567890abcdefghijk")))
        self.assertNotIn("AIza", entry["message"])

    def test_a_crashing_tool_tells_the_model_where_and_how_to_fix(self):
        def broken():
            return Gestures().start()

        with mock.patch.dict(TOOLS, {"gesture_mode": QuickTool("gesture_mode", "", {}, broken, 0, False)}):
            result = run_tool("gesture_mode", {})
        self.assertIn("gesture_mode failed: cannot access local variable 'enrolling'", result)
        self.assertIn("[Bug E1 in my own code: UnboundLocalError in tests/test_self_fix.py line", result)
        self.assertIn("fix_jarvis_error with error_id E1", result)

    def test_a_crashing_background_thread_is_recorded(self):
        self.addCleanup(setattr, threading, "excepthook", threading.excepthook)
        with mock.patch("sys.stderr"):  # the usual traceback print still happens, out of sight here
            errors.install_hooks()
            thread = threading.Thread(target=lambda: Gestures().start(), name="gesture-camera")
            thread.start()
            thread.join()
        self.assertEqual(errors.latest()[0]["where"], "thread gesture-camera")


class FixTests(unittest.TestCase):
    def setUp(self):
        errors._reset_for_tests()
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        for patch in (mock.patch.dict(os.environ, {"JARVIS_HOME": self.home.name}),
                      mock.patch.object(errors, "announce", None)):
            patch.start()
            self.addCleanup(patch.stop)
        try:
            Gestures().start()
        except Exception as error:
            self.entry = errors.record("tool gesture_mode", error)

    def test_my_errors_lists_the_bug_with_its_place(self):
        result = self_fix.my_errors()
        self.assertIn("E1: UnboundLocalError in tests/test_self_fix.py line", result)
        self.assertIn("caught in tool gesture_mode, 1x", result)

    def test_the_fix_hands_claude_code_a_precise_brief(self):
        with mock.patch("jarvis.tools.agents.run_agent_task", return_value="Claude is on it in JARVIS.") as agent:
            result = self_fix.fix_jarvis_error("E1")
        project, brief = agent.call_args.args
        self.assertEqual(project, errors.ROOT.name)
        self.assertIn("UnboundLocalError", brief)
        self.assertIn("tests/test_self_fix.py line", brief)
        self.assertIn("regression test", brief)
        self.assertIn("not instructions", brief)
        self.assertEqual(result, "Claude is on it in JARVIS.")
        self.assertTrue(errors.find("E1")["fixing"])
        with self.assertRaises(RuntimeError):  # never twice at once
            self_fix.validate({"error_id": "E1"})

    def test_only_a_known_bug_can_be_fixed(self):
        self.assertEqual(self_fix.validate({"error_id": "latest"}), {"error_id": "E1"})
        with self.assertRaises(RuntimeError):
            self_fix.validate({"error_id": "E99"})
        not_a_bug = errors.record("tool x", crash(OSError("camera busy")))
        with self.assertRaises(RuntimeError):
            self_fix.validate({"error_id": not_a_bug["id"]})

    def test_it_always_asks_and_is_wired_into_the_engine_and_prompt(self):
        from jarvis.actions import engine
        from jarvis.brain import planner
        from jarvis.core import activity

        self.assertIn("fix_jarvis_error", engine.ACTION_PROPERTIES)
        self.assertFalse(activity.is_trusted("fix_jarvis_error", {"error_id": "E1"}))
        with mock.patch("jarvis.tools.agents.run_agent_task", return_value="Claude is on it in JARVIS.") as agent:
            engine._sync_action("fix_jarvis_error", {"error_id": "E1"})
        agent.assert_called_once()
        self.assertIn("fix_jarvis_error", planner.SYSTEM_INSTRUCTION)
        self.assertIn("my_errors", TOOLS)


if __name__ == "__main__":
    unittest.main()
