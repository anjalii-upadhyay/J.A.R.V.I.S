"""Short units are said in full (D128): the morning briefing's '32 h behind on DSA' was read aloud as '32 H'."""
import unittest

from jarvis.voice.speech import speakable


class SpokenUnitTests(unittest.TestCase):
    def test_the_briefing_line_from_the_log(self):
        line = ("You're 32 h behind on DSA, 15 h on RHYS build, 14.5 h on CS fundamentals and 1 h on Aptitude. "
                "Wind 2 km/h.")
        self.assertEqual(speakable(line), "You're 32 hours behind on DSA, 15 hours on RHYS build, 14.5 hours on CS "
                                          "fundamentals and 1 hour on Aptitude. Wind 2 kilometres per hour.")

    def test_hours_and_minutes_together(self):
        self.assertEqual(speakable("about 2 h 15 min left"), "about 2 hours 15 minutes left")
        self.assertEqual(speakable("rest for 1 min, then 10min more"), "rest for 1 minute, then 10 minutes more")

    def test_words_and_times_are_left_alone(self):
        for text in ("Workout at 8:00 pm.", "The H-bomb film.", "Ask him how.", "Mint tea at 5.", "Version 2.h5 file"):
            self.assertEqual(speakable(text), text)


if __name__ == "__main__":
    unittest.main()
