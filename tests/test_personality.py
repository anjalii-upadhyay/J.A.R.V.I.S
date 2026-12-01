"""D103: Jarvis reads the room instead of joking in every reply, and learns lessons about how to behave."""

import os
import tempfile
import unittest
from unittest.mock import patch

from jarvis.brain import planner
from jarvis.brain.planner import Planner
from tests.test_planner_stream import FakeProvider


class PersonaTests(unittest.TestCase):
    def test_no_rule_forces_a_quip_into_every_reply(self):
        text = (planner.SYSTEM_INSTRUCTION + planner.PERSONA_REMINDER).lower()
        self.assertNotIn("every reply carries", text)
        self.assertIn("harvey", text)  # the character the owner chose (D105)
        self.assertIn("serious conversations", text)
        self.assertIn("no jokes", text)
        self.assertIn("not every reply needs a joke", text)
        self.assertIn("when you cannot tell", text)

    def test_the_answer_after_tools_asks_for_the_right_tone_not_sass(self):
        source = open(planner.__file__, encoding="utf-8").read()
        self.assertNotIn("witty, sassy Jarvis voice", source)


class LessonTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        env = patch.dict(os.environ, {"JARVIS_HOME": home.name})
        env.start()
        self.addCleanup(env.stop)

    def test_a_lesson_comes_back_from_the_model_answer(self):
        raw = '{"reply": "Understood, no jokes while you code.", "actions": [], "learn": ["No jokes while the user is coding."]}'
        result = Planner([FakeProvider("groq:fast", [raw])]).plan("don't crack jokes when I'm coding")
        self.assertEqual(result["learn"], ["No jokes while the user is coding."])

    def test_lessons_are_in_every_request(self):
        with patch("jarvis.memory.store.lessons", return_value=["No jokes while the user is coding."]):
            self.assertIn("No jokes while the user is coding.", planner.system_instruction())

    def test_no_lessons_adds_nothing(self):
        with patch("jarvis.memory.store.lessons", return_value=[]):
            self.assertNotIn("Lessons the user taught", planner.system_instruction())


if __name__ == "__main__":
    unittest.main()
