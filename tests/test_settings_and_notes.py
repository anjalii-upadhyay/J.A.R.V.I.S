# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L21-27 class Isolated
# L30-46 class BrightnessTests
# L49-59 class DoNotDisturbTests
# L62-66 class WifiTests
# L69-92 class NotesTests
# L95-121 class DoItAnswerTests: D100: a status question gets the real answer, and a refused setting is…
# ==== END FILE MAP ====
"""D100 system settings and D101 notes and to-dos."""

import os
import tempfile
import unittest
from unittest.mock import patch

from jarvis.actions.engine import ACTION_PROPERTIES
from jarvis.core.activity import action_level
from jarvis.tools import notes, system_settings


class Isolated(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        env = patch.dict(os.environ, {"JARVIS_HOME": home.name})
        env.start()
        self.addCleanup(env.stop)


class BrightnessTests(unittest.TestCase):
    def run_with(self, now, level):
        with patch.object(system_settings, "current_brightness", return_value=now), \
             patch.object(system_settings, "_set_brightness") as setter:
            text = system_settings.brightness(level)
        return text, (setter.call_args.args[0] if setter.called else None)

    def test_levels_words_and_limits(self):
        self.assertEqual(self.run_with(50, "70")[1], 70)
        self.assertEqual(self.run_with(50, "up")[1], 70)
        self.assertEqual(self.run_with(10, "down")[1], 5)  # never fully black
        self.assertEqual(self.run_with(50, "max")[1], 100)
        self.assertEqual(self.run_with(50, "set it to 150 percent")[1], 100)

    def test_no_brightness_control_is_said(self):
        with patch.object(system_settings, "current_brightness", return_value=None):
            self.assertIn("couldn't reach", system_settings.brightness("50"))


class DoNotDisturbTests(Isolated):
    def test_on_mutes_jarvis_and_off_resumes(self):
        from jarvis.tools import proactive

        with patch.object(system_settings, "_set_notifications") as switch:
            system_settings.do_not_disturb("on")
            switch.assert_called_with(False)
            self.assertTrue(proactive.is_muted())
            system_settings.do_not_disturb("off")
            switch.assert_called_with(True)
            self.assertFalse(proactive.is_muted())


class WifiTests(unittest.TestCase):
    def test_turning_wifi_off_is_an_action_that_always_asks(self):
        self.assertIn("approval", system_settings.wifi("off"))
        self.assertIn("wifi_off", ACTION_PROPERTIES)
        self.assertEqual(action_level("wifi_off"), 2)


class NotesTests(Isolated):
    def test_todos_by_priority_and_done_by_words_or_number(self):
        notes.add_todo("buy a new charger", "low")
        notes.add_todo("submit IA Activity 2", "high")
        notes.add_todo("call the TPO office")
        listed = notes.list_todos()
        self.assertLess(listed.index("IA Activity 2"), listed.index("TPO office"))
        self.assertLess(listed.index("TPO office"), listed.index("charger"))
        self.assertEqual(notes.complete_todo("the IA activity"), "Done: submit IA Activity 2.")
        self.assertNotIn("IA Activity 2", notes.list_todos())
        self.assertIn("IA Activity 2", notes.list_todos("done"))
        self.assertIn("Done: call the TPO office", notes.complete_todo("3"))

    def test_notes_are_kept_searched_and_deleted_one_at_a_time(self):
        notes.add_note("the lab is in room 204")
        notes.add_note("Ravi's birthday is on the 9th")
        self.assertIn("room 204", notes.read_notes("lab"))
        self.assertNotIn("Ravi", notes.read_notes("lab"))
        self.assertIn("Deleted", notes.delete_note("birthday"))
        self.assertNotIn("Ravi", notes.read_notes())

    def test_unknown_items_are_said(self):
        self.assertIn("couldn't find", notes.complete_todo("nothing like this"))
        self.assertEqual(notes.list_todos(), "Your to-do list is empty.")


class DoItAnswerTests(unittest.TestCase):
    """D100: a status question gets the real answer, and a refused setting is not reported as done."""

    def plan(self, first_reply, tool, result):
        from jarvis.brain.planner import Planner
        from tests.test_planner_stream import FakeProvider

        class TwoAnswers(FakeProvider):
            def stream(self, history, message, on_chunk):
                self.calls += 1
                on_chunk(self.chunks[min(self.calls - 1, len(self.chunks) - 1)])

        first = '{"reply": "%s", "actions": [], "tools": [{"name": "%s", "arguments": {}}]}' % (first_reply, tool)
        provider = TwoAnswers("groq:fast", [first, '{"reply": "The real answer.", "actions": []}'])
        planner = Planner([provider])
        planner.run_tools = lambda tools: [result]
        return planner.plan("x")["reply"], provider.calls

    def test_a_holding_line_is_followed_by_the_answer(self):
        self.assertEqual(self.plan("One sec, checking.", "bluetooth", "Bluetooth is on."), ("The real answer.", 2))

    def test_a_refused_setting_is_not_reported_as_done(self):
        refused = "Turning Wi-Fi off needs your approval (it would cut me off): propose the wifi_off action."
        self.assertEqual(self.plan("Wi-Fi off.", "wifi", refused), ("The real answer.", 2))

    def test_a_finished_do_it_needs_no_second_call(self):
        self.assertEqual(self.plan("Ninety percent, done.", "brightness", "Brightness set to 90%."), ("Ninety percent, done.", 1))


if __name__ == "__main__":
    unittest.main()
