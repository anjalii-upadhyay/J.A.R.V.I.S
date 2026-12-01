# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L21-30 class PlainPathTests
# L33-45 class ForSpeechTests
# L48-63 class AlertSpeechTests
# L66-78 class PhoneAlertTests: D110: the phone gets the short human version, with an icon for the kind…
# ==== END FILE MAP ====
"""D109: files, paths and reports are spoken like a person: "app dot py in the backend", never drive letters."""

import unittest
from unittest.mock import patch

from jarvis.brain import planner
from jarvis.brain.planner import Planner, plain_paths
from jarvis.web.server import JarvisState
from tests.test_planner_stream import FakeProvider
from tests.test_voice_mode import FakeBrowserLoop, FakePlanner, FakeSpeaker

B = chr(92)


class PlainPathTests(unittest.TestCase):
    def test_paths_become_spoken_file_names(self):
        windows = "Created `hello.txt` (`D:" + B + "jarvis-agent-sandbox" + B + "hello.txt`)."
        self.assertEqual(plain_paths(windows), "Created hello dot txt (hello dot txt).")
        self.assertEqual(plain_paths("Changed jarvis/tools/moodle_watch.py"), "Changed moodle watch dot py")
        self.assertEqual(plain_paths("Opened C:" + B + "Users" + B + "anjal" + B + "Downloads."), "Opened Downloads.")

    def test_ordinary_words_and_numbers_are_left_alone(self):
        for text in ("It is 3:45 and/or later.", "Version 2.5 is out, e.g. today.", "Score 98.6 percent."):
            self.assertEqual(plain_paths(text), text)


class ForSpeechTests(unittest.TestCase):
    def test_a_report_is_rewritten_by_the_model(self):
        provider = FakeProvider("groq:fast", ['{"reply": "Done, I added hello dot txt to the sandbox project."}'])
        spoken = Planner([provider]).for_speech("Created `hello.txt` in D:" + B + "jarvis-agent-sandbox")
        self.assertEqual(spoken, "Done, I added hello dot txt to the sandbox project.")

    def test_without_a_model_the_paths_are_still_cut_down(self):
        down = FakeProvider("groq:fast", error=planner.ProviderError("busy"))
        self.assertEqual(Planner([down]).for_speech("See D:" + B + "x" + B + "app.py now"), "See app dot py now")

    def test_the_rules_are_in_the_instructions(self):
        self.assertIn("app dot py", planner.SYSTEM_INSTRUCTION)
        self.assertIn("at most three files", planner.SYSTEM_INSTRUCTION.replace("Name at most three", "at most three"))


class AlertSpeechTests(unittest.TestCase):
    def test_agent_reports_are_spoken_short_and_shown_in_full(self):
        speaker = FakeSpeaker()
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), speaker)
        state.planner.for_speech = lambda text: "Claude added hello dot txt to the sandbox."
        full = "Claude finished. Created `hello.txt` in D:" + B + "jarvis-agent-sandbox" + B + "hello.txt"
        with patch("jarvis.reminders.notify.notify_laptop"), patch("jarvis.reminders.notify.notify_phone"), \
             patch.dict("os.environ", {"JARVIS_QUIET_HOURS": "0-0"}), patch("jarvis.tools.proactive.is_muted", return_value=False):
            state.moodle_alert({"kind": "agent", "title": "Claude finished", "text": full})
        self.assertEqual(state.messages[-1]["text"], full)  # the screen keeps everything
        self.assertIn("Claude added hello dot txt to the sandbox.", speaker.said)

    def test_plain_alerts_are_spoken_as_they_are(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        state.planner.for_speech = lambda text: self.fail("no rewrite needed")
        self.assertEqual(state._spoken_alert({"kind": "meeting", "text": "Standup starts in 10 minutes."}), "Standup starts in 10 minutes.")


class PhoneAlertTests(unittest.TestCase):
    """D110: the phone gets the short human version, with an icon for the kind of alert."""

    def test_the_phone_gets_the_short_version_and_the_right_icon(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        state.planner.for_speech = lambda text: "Claude added hello dot txt."
        with patch("jarvis.reminders.notify.notify_laptop") as laptop, patch("jarvis.reminders.notify.notify_phone") as phone,              patch("jarvis.tools.proactive.is_muted", return_value=False):
            state.moodle_alert({"kind": "agent", "title": "Claude finished", "text": "Created `hello.txt` in D:" + B + "x" + B + "hello.txt"})
            state.moodle_alert({"kind": "overdue", "title": "Overdue", "text": "IA Activity 2 is overdue."})
        self.assertEqual(phone.call_args_list[0].args[1], "Claude added hello dot txt.")
        self.assertEqual(phone.call_args_list[0].kwargs["icon"], "robot")
        self.assertEqual(phone.call_args_list[1].kwargs["icon"], "warning")
        self.assertEqual(laptop.call_args_list[0].args[1], "Claude added hello dot txt.")


if __name__ == "__main__":
    unittest.main()
