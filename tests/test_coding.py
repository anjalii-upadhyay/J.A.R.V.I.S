# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L25-32 class SummaryTests
# L35-59 class RunTestsEndToEndTests
# L62-74 class SafetyTests
# L77-102 class PlannerFixTests: D106: a holding line with nothing behind it is retried; an action asked…
# L105-111 class ActionShapeTests
# ==== END FILE MAP ====
"""D106: coding status: git in plain words, running a project's tests in the background, and their results."""

import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from jarvis.actions.engine import ACTION_PROPERTIES
from jarvis.core.activity import action_level
from jarvis.tools import coding

PYTEST = "...F.\n=========== 1 failed, 4 passed in 0.31s ===========\nFAILED tests/test_x.py::test_total - assert 3 == 4\n"
UNITTEST_FAIL = "FAIL: test_total (tests.test_x.MathTests.test_total)\n----\nRan 5 tests in 0.002s\n\nFAILED (failures=1)\n"
UNITTEST_OK = "Ran 12 tests in 0.1s\n\nOK\n"


class SummaryTests(unittest.TestCase):
    def test_pytest_unittest_and_plain_exit_codes(self):
        self.assertEqual(coding.summarise(PYTEST, 1), ("1 failed, 4 passed", ["tests/test_x.py::test_total"]))
        self.assertEqual(coding.summarise(UNITTEST_FAIL, 1), ("5 tests, FAILED (failures=1)", ["test_total (tests.test_x.MathTests.test_total)"]))
        self.assertEqual(coding.summarise(UNITTEST_OK, 0), ("12 tests, OK", []))
        self.assertEqual(coding.summarise("whatever", 2), ("failed (exit code 2)", []))
        quiet = "\n".join(["F.", "FAILED tests/test_x.py::test_total - assert 3 == 4", "1 failed, 1 passed in 0.05s", ""])
        self.assertEqual(coding.summarise(quiet, 1), ("1 failed, 1 passed", ["tests/test_x.py::test_total"]))


class RunTestsEndToEndTests(unittest.TestCase):
    def test_a_small_project_is_run_announced_and_explained(self):
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder) / "Demo"
            (project / "tests").mkdir(parents=True)
            (project / "tests" / "__init__.py").write_text("")
            (project / "tests" / "test_math.py").write_text(
                "import unittest\n\nclass MathTests(unittest.TestCase):\n"
                "    def test_ok(self):\n        self.assertEqual(1 + 1, 2)\n\n"
                "    def test_total(self):\n        self.assertEqual(sum([1, 2]), 4)\n"
            )
            told = []
            with patch.object(coding, "_project", return_value=(project, "")), patch.object(coding, "announce", told.append):
                reply = coding.run_tests("demo")
                self.assertIn("I'll tell you when they finish", reply)
                for _ in range(200):
                    if told:
                        break
                    time.sleep(0.1)
                self.assertEqual(len(told), 1)
                self.assertEqual(told[0]["kind"], "tests")
                self.assertTrue(any(s in told[0]["text"] for s in ("1 failed, 1 passed", "2 tests, FAILED (failures=1)")), told[0]["text"])
                self.assertIn("test_total", told[0]["text"])
                explained = coding.test_results("")
            self.assertTrue("3 != 4" in explained or "assert 3 == 4" in explained, explained)


class SafetyTests(unittest.TestCase):
    def test_running_tests_is_an_action_that_always_asks(self):
        self.assertIn("run_tests", ACTION_PROPERTIES)
        self.assertEqual(action_level("run_tests"), 2)

    def test_this_project_comes_from_the_vs_code_window(self):
        from jarvis.tools import screen

        screen._last_window.clear()
        screen.note_foreground("app.py - CardiacDigitalTwin - Visual Studio Code", "Code.exe", now=1.0)
        with patch("jarvis.actions.laptop_tools._find_project", return_value=(Path("D:/CardiacDigitalTwin"), "")) as find:
            coding._project("this project")
        find.assert_called_once_with("CardiacDigitalTwin")


class PlannerFixTests(unittest.TestCase):
    """D106: a holding line with nothing behind it is retried; an action asked for as a tool goes for approval."""

    def test_an_action_asked_for_as_a_tool_becomes_a_plan(self):
        from jarvis.brain.planner import Planner
        from tests.test_planner_stream import FakeProvider

        raw = '{"reply": "Running them now.", "actions": [], "tools": [{"name": "run_tests", "arguments": {"project": "Demo"}}]}'
        result = Planner([FakeProvider("groq:fast", [raw])]).plan("run the tests in Demo")
        self.assertEqual([a["name"] for a in result["actions"]], ["run_tests"])
        self.assertNotIn("tools", result)

    def test_a_bare_holding_line_is_asked_again(self):
        from jarvis.brain.planner import Planner
        from tests.test_planner_stream import FakeProvider

        class Twice(FakeProvider):
            def stream(self, history, message, on_chunk):
                self.calls += 1
                on_chunk(self.chunks[min(self.calls - 1, len(self.chunks) - 1)])

        provider = Twice("groq:fast", ['{"reply": "One sec.", "actions": []}', '{"reply": "Nothing changed in Demo.", "actions": []}'])
        planner = Planner([provider])
        planner.run_tools = lambda tools: []
        self.assertEqual(planner.plan("what changed in Demo?")["reply"], "Nothing changed in Demo.")
        self.assertEqual(provider.calls, 2)


class ActionShapeTests(unittest.TestCase):
    def test_other_shapes_of_an_action_are_understood(self):
        from jarvis.brain.planner import _normal_action

        for shape in ({"action": "run_tests", "project": "Demo"}, {"tool": "run_tests", "arguments": {"project": "Demo"}},
                      {"run_tests": {"project": "Demo"}}, {"name": "run_tests", "arguments": {"project": "Demo"}}):
            self.assertEqual(_normal_action(shape), {"name": "run_tests", "arguments": {"project": "Demo"}})


if __name__ == "__main__":
    unittest.main()
