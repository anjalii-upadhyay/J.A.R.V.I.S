import unittest

from jarvis.voice.bot import is_negative_checkin_response


class VoiceSessionTests(unittest.TestCase):
    def test_recognizes_clear_no_responses(self):
        for response in ("No.", "No, thanks!", "That's all", "No, I'm good."):
            with self.subTest(response=response):
                self.assertTrue(is_negative_checkin_response(response))

    def test_does_not_treat_uncertainty_or_new_work_as_no(self):
        for response in ("I don't know", "No, could you open VS Code?", "Yes"):
            with self.subTest(response=response):
                self.assertFalse(is_negative_checkin_response(response))


if __name__ == "__main__":
    unittest.main()
