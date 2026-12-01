# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L23-24 def fake_phonemize
# L27-46 class PronunciationTests
# L49-52 class FakeSegment
# L55-57 class FakeWhisper
# L60-78 class GroqTranscriptionTests
# L85-98 class AlmostJsonReplyTests: Live (22:12): a reply with a double quote inside ("a stray "jarvis" fro…
# ==== END FILE MAP ====
"""Names said properly (pronunciations) and Groq transcription with its local fallback."""

import os
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np

from jarvis.voice import microphone
from jarvis.voice.speech import pronounce


def fake_phonemize(text):
    return f"<{text.strip()}>"


class PronunciationTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"JARVIS_HOME": self.home.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.home.cleanup()

    def test_anjali_is_said_un_juh_lee(self):
        self.assertEqual(pronounce("Hi Anjali, welcome.", fake_phonemize), "<Hi> ˈʌndʒəli <, welcome.>")

    def test_ordinary_sentences_are_left_to_the_voice(self):
        self.assertIsNone(pronounce("Opening YouTube now.", fake_phonemize))

    def test_your_own_respellings_are_used(self):
        with open(os.path.join(self.home.name, "pronunciations.json"), "w", encoding="utf-8") as file:
            file.write('{"Nachiket": "Nuh-chee-ket"}')
        self.assertEqual(pronounce("Call Nachiket.", fake_phonemize), "<Call> <Nuh-chee-ket> <.>")


class FakeSegment:
    def __init__(self, text):
        self.text = text
        self.words = []


class FakeWhisper:
    def transcribe(self, samples, **options):
        return [FakeSegment("heard locally")], None


class GroqTranscriptionTests(unittest.TestCase):
    frames = [np.full(1024, 3000, dtype=np.int16).tobytes()] * 20

    def test_groq_is_used_when_switched_on(self):
        with patch.dict(os.environ, {"JARVIS_STT": "groq"}), patch.object(
            microphone, "_transcribe_with_groq", return_value=microphone.Heard("heard by Groq")
        ), patch.object(microphone, "_whisper_model", side_effect=AssertionError("local model not needed")):
            heard = microphone._transcribe_frames(self.frames, threading.Event(), None)
        self.assertEqual(heard, "heard by Groq")

    def test_the_local_model_takes_over_when_groq_fails(self):
        with patch.dict(os.environ, {"JARVIS_STT": "groq"}), patch.object(
            microphone, "_transcribe_with_groq", return_value=None
        ), patch.object(microphone, "_whisper_model", return_value=FakeWhisper()):
            heard = microphone._transcribe_frames(self.frames, threading.Event(), None)
        self.assertEqual(heard, "heard locally")

    def test_tests_never_reach_groq(self):
        self.assertFalse(microphone._cloud_stt_enabled())


if __name__ == "__main__":
    unittest.main()


class AlmostJsonReplyTests(unittest.TestCase):
    """Live (22:12): a reply with a double quote inside ("a stray "jarvis" from the couch") was shown as raw JSON."""

    def test_a_quote_inside_the_reply_is_tolerated(self):
        from jarvis.brain.planner import parse_plan_text

        plan = parse_plan_text('{"reply": "Guarding against a stray "jarvis" from the couch.", "actions": []}')
        self.assertEqual(plan, {"reply": 'Guarding against a stray "jarvis" from the couch.', "actions": []})

    def test_actions_survive_a_quote_inside_the_reply(self):
        from jarvis.brain.planner import parse_plan_text

        plan = parse_plan_text('{"reply": "Opening "YouTube".", "actions": [{"name": "calculator", "arguments": {"expression": "2+2"}}]}')
        self.assertEqual(plan["actions"], [{"name": "calculator", "arguments": {"expression": "2+2"}}])
