"""The recogniser's vocabulary hint (D81): the owner's own repeated words, never a one-off guess, never a secret."""

import os
import unittest
from unittest.mock import patch

from jarvis.core import activity
from jarvis.voice import vocabulary


class VocabularyTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"JARVIS_VOCAB_HINT": "on"})  # tests default to off
        env.start()
        self.addCleanup(env.stop)
        vocabulary._cache = (0.0, "")
        self.addCleanup(lambda: setattr(vocabulary, "_cache", (0.0, "")))
        with patch("jarvis.memory.store.all_memories", return_value=[]):
            self.memory = patch("jarvis.voice.vocabulary._from_memory", return_value=[])
            self.memory.start()
        self.addCleanup(self.memory.stop)

    def log(self, name, target, times, approval="you"):
        for _ in range(times):
            activity.log_activity("test", "action", name, target, approval)

    def test_the_owners_name_and_the_assistant_are_always_there(self):
        self.assertTrue(vocabulary.hint().startswith("Jarvis, Anjali"))

    def test_a_site_opened_twice_is_learned(self):
        self.log("open_chrome_profile", "rudraksham.in", 2)
        self.assertIn("rudraksham.in", vocabulary.hint())

    def test_a_one_off_target_is_not_learned_it_could_be_a_wrong_guess(self):
        self.log("open_chrome_profile", "drakshim.in", 1)
        self.assertNotIn("drakshim", vocabulary.hint().lower())

    def test_refused_plans_do_not_count(self):
        self.log("open_chrome_profile", "refused-site.com", 3, approval="refused")
        self.assertNotIn("refused-site", vocabulary.hint())

    def test_it_stays_short_and_can_be_turned_off(self):
        for number in range(40):
            self.log("open_app", f"someapplicationname{number}", 2)
        self.assertLessEqual(len(vocabulary.hint()), vocabulary.MAX_CHARS)
        with patch.dict(os.environ, {"JARVIS_VOCAB_HINT": "off"}):
            self.assertEqual(vocabulary.hint(), "")


if __name__ == "__main__":
    unittest.main()
