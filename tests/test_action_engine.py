# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L25-34 class FakePlanner
# L37-39 class FakeBrowserLoop
# L42-190 class ActionSafetyTests
# ==== END FILE MAP ====
import threading
import time
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

from jarvis.actions.engine import (
    PendingPlan,
    _calculate,
    _validate_action,
    confirmation_for,
    execute_action,
    validate_confirmation,
)
from jarvis.web.server import JarvisState


class FakePlanner:
    def __init__(self, actions):
        self.actions = actions
        self.results = []

    def plan(self, _message):
        return {"reply": "Here is the proposed plan.", "actions": self.actions}

    def add_action_results(self, results):
        self.results.extend(results)


class FakeBrowserLoop:
    def close(self):
        pass


class ActionSafetyTests(unittest.TestCase):
    def test_calculator_supports_arithmetic_without_executing_code(self):
        self.assertEqual(_calculate("2 + 3 * 4"), "14")
        with self.assertRaises(ValueError):
            _calculate("__import__('os').remove('file')")

    def test_calculator_reports_undefined_expressions(self):
        with self.assertRaisesRegex(ValueError, "undefined"):
            _calculate("1 / 0")

    def test_delete_requires_explicit_request_for_exact_absolute_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "notes.txt"
            target.write_text("test", encoding="utf-8")
            request = f"Delete this file: {target}"
            action = _validate_action(
                {"name": "delete_file", "arguments": {"path": str(target)}},
                request,
            )
            phrase = confirmation_for([action])

            self.assertEqual(phrase, f"DELETE {target.resolve()}")
            with self.assertRaisesRegex(RuntimeError, "exactly match"):
                validate_confirmation(
                    PendingPlan("plan", request, "Delete?", [action], confirmation_phrase=phrase),
                    "yes",
                )
            validate_confirmation(
                PendingPlan("plan", request, "Delete?", [action], confirmation_phrase=phrase),
                phrase,
            )

    def test_delete_cannot_be_proposed_for_unmentioned_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "notes.txt"
            target.touch()
            with self.assertRaisesRegex(RuntimeError, "exact file path"):
                _validate_action(
                    {"name": "delete_file", "arguments": {"path": str(target)}},
                    "Delete the temporary note.",
                )

    def test_delete_requires_exact_unnegated_request_target(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "notes.txt"
            target.write_text("target", encoding="utf-8")
            similarly_named = Path(str(target) + ".bak")
            similarly_named.write_text("backup", encoding="utf-8")
            action = {"name": "delete_file", "arguments": {"path": str(target)}}

            with self.assertRaisesRegex(RuntimeError, "exact file path"):
                _validate_action(action, f"Delete this file: {similarly_named}")
            with self.assertRaisesRegex(RuntimeError, "direct delete request"):
                _validate_action(action, f"Do not delete this file: {target}")

    def test_long_claude_prompt_is_rejected_without_writing_a_file(self):
        prompt = "a" * 2000
        with self.assertRaisesRegex(RuntimeError, "won't write it to a project file"):
            _validate_action(
                {"name": "prefill_claude_code", "arguments": {"prompt": prompt}},
                "Send this prompt to Claude Code.",
            )

    def test_choosing_the_browser_is_an_action_run_in_the_browser_loop(self):
        action = _validate_action({"name": "set_browser", "arguments": {"browser": "chrome"}}, "Use Chrome")
        loop = SimpleNamespace(run=lambda a: f"ran {a['name']} {a['arguments']['browser']}")

        self.assertFalse(action["destructive"])
        self.assertEqual(execute_action(action, loop), "ran set_browser chrome")
        with self.assertRaises(RuntimeError):
            _validate_action({"name": "set_browser", "arguments": {}}, "Use a browser")

    def test_non_destructive_plan_waits_for_ui_approval(self):
        action = {"name": "calculator", "arguments": {"expression": "2 + 2"}, "destructive": False}
        state = JarvisState(FakePlanner([action]), FakeBrowserLoop())

        pending = state.submit_message("Calculate 2 + 2.")
        plan_id = pending["pending_plan"]["id"]
        with patch("jarvis.web.server.execute_action", return_value="2 + 2 = 4") as execute:
            self.assertEqual(execute.call_count, 0)
            completed = state.approve_plan(plan_id)

        execute.assert_called_once()
        self.assertIsNone(completed["pending_plan"])
        self.assertEqual(completed["last_plan"]["status"], "completed")

    def test_approved_calculator_action_returns_result(self):
        action = {"name": "calculator", "arguments": {"expression": "2 + 2"}, "destructive": False}
        state = JarvisState(FakePlanner([action]), FakeBrowserLoop())
        pending = state.submit_message("Calculate 2 + 2.")

        completed = state.approve_plan(pending["pending_plan"]["id"])

        self.assertEqual(completed["last_plan"]["status"], "completed")
        self.assertEqual(completed["last_plan"]["results"], ["2 + 2 = 4"])

    def test_microphone_reports_local_transcription_separately(self):
        state = JarvisState(FakePlanner([]), FakeBrowserLoop())
        transcription_started = threading.Event()
        finish_transcription = threading.Event()

        def fake_transcription(_stop_event, on_transcribing):
            on_transcribing()
            transcription_started.set()
            finish_transcription.wait(timeout=2)
            return ""

        with patch("jarvis.web.server.transcribe_microphone", side_effect=fake_transcription):
            state.start_microphone()
            self.assertTrue(transcription_started.wait(timeout=1))
            self.assertEqual(state.snapshot()["status"], "transcribing")
            # Voice mode can be stopped at any moment, even while audio is being transcribed.
            state.cancel_microphone()
            finish_transcription.set()

        deadline = time.monotonic() + 2
        while state.snapshot()["voice_mode"] and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertFalse(state.snapshot()["voice_mode"])
        self.assertEqual(state.snapshot()["status"], "online")

    def test_destructive_plan_rejects_approval_without_exact_text(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "notes.txt"
            target.touch()
            request = f"Delete {target}"
            action = _validate_action(
                {"name": "delete_file", "arguments": {"path": str(target)}},
                request,
            )
            state = JarvisState(FakePlanner([action]), FakeBrowserLoop())
            pending = state.submit_message(request)

            with patch("jarvis.web.server.execute_action") as execute:
                with self.assertRaisesRegex(RuntimeError, "exact typed confirmation"):
                    state.approve_plan(pending["pending_plan"]["id"])
                execute.assert_not_called()

    def test_cancelled_plan_never_runs(self):
        action = {"name": "calculator", "arguments": {"expression": "3 * 3"}, "destructive": False}
        state = JarvisState(FakePlanner([action]), FakeBrowserLoop())
        pending = state.submit_message("Calculate 3 times 3.")

        with patch("jarvis.web.server.execute_action") as execute:
            cancelled = state.cancel_plan(pending["pending_plan"]["id"])

        execute.assert_not_called()
        self.assertIsNone(cancelled["pending_plan"])
        self.assertEqual(cancelled["last_plan"]["status"], "cancelled")


if __name__ == "__main__":
    unittest.main()
