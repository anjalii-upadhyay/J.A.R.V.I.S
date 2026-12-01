# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L24-26 def tone
# L29-31 def pitch
# L34-49 class SpeedUpTests
# L52-69 class ReadAloudTests
# L74-83 class ReadScreenAlwaysLooksTests
# L86-92 class LeakedThinkingTests: D97: a reasoning model's leaked "</think>" must not reach the screen or…
# L95-111 class TestModeVoiceTests: D102: test mode speaks with the laptop voice, so no Groq clips are used.
# ==== END FILE MAP ====
"""D95: faster speech without a higher pitch, and reading text aloud instead of summarising it."""

import os
import unittest
from unittest.mock import patch

import numpy as np

from jarvis.brain.planner import READ_ALOUD, Planner
from jarvis.voice import speech
import jarvis.tools.screen  # noqa: F401  (registers look_at_screen, as the server does)
from tests.test_planner_stream import FakeProvider


def tone(seconds=2.0, hz=220.0):
    t = np.arange(int(speech.SAMPLE_RATE * seconds)) / speech.SAMPLE_RATE
    return (8000 * np.sin(2 * np.pi * hz * t)).astype(np.int16).tobytes()


def pitch(pcm):
    samples = np.frombuffer(pcm, np.int16).astype(float)
    return np.argmax(np.abs(np.fft.rfft(samples))) * speech.SAMPLE_RATE / len(samples)


class SpeedUpTests(unittest.TestCase):
    def test_faster_but_the_same_pitch(self):
        original = tone()
        faster = speech.speed_up(original, 1.25)
        self.assertAlmostEqual(len(original) / len(faster), 1.25, delta=0.03)
        self.assertAlmostEqual(pitch(faster), 220.0, delta=3.0)

    def test_normal_speed_and_tiny_clips_are_untouched(self):
        self.assertEqual(speech.speed_up(tone(), 1.0), tone())
        self.assertEqual(speech.speed_up(b"\x00\x01" * 10, 1.3), b"\x00\x01" * 10)

    def test_the_rate_is_set_and_kept_in_a_sensible_range(self):
        with patch.dict(os.environ, {"JARVIS_SPEECH_RATE": "3"}):
            self.assertEqual(speech.speech_rate(), 1.6)
        with patch.dict(os.environ, {"JARVIS_SPEECH_RATE": "oops"}):
            self.assertEqual(speech.speech_rate(), 1.2)


class ReadAloudTests(unittest.TestCase):
    def test_reading_requests_are_recognised(self):
        for text in ("can you read my screen out loud?", "read this page to me", "read what I copied", "read my latest email"):
            self.assertTrue(READ_ALOUD.search(text), text)
        for text in ("what am I reading?", "summarise my screen", "I read that already"):
            self.assertFalse(READ_ALOUD.search(text), text)

    def test_the_screen_tool_transcribes_and_the_answer_reads_the_words(self):
        first = FakeProvider("groq:fast", ['{"reply": "One sec.", "actions": [], "tools": [{"name": "look_at_screen", "arguments": {"question": "describe"}}]}'])
        prompts = []
        stream = first.stream
        first.stream = lambda history, message, on_chunk: (prompts.append(message), stream(history, message, on_chunk))
        planner = Planner([first])
        ran = []
        planner.run_tools = lambda tools: (ran.extend(tools), ["Hello world, this is the page."])[1]
        planner.plan("can you read my screen out loud?")
        self.assertIn("word for word", ran[0]["arguments"]["question"])
        self.assertIn("Do not summarise", prompts[-1])




class ReadScreenAlwaysLooksTests(unittest.TestCase):
    def test_read_my_screen_looks_again_without_asking_the_model_first(self):
        provider = FakeProvider("groq:fast", ['{"reply": "Line one of the page.", "actions": []}'])
        planner = Planner([provider])
        ran = []
        planner.run_tools = lambda tools: (ran.extend(tools), ["Line one of the page."])[1]
        reply = planner.plan("read my screen")["reply"]
        self.assertEqual([tool["name"] for tool in ran], ["look_at_screen"])
        self.assertEqual(provider.calls, 1)  # only the answer, no first "which tool?" call
        self.assertEqual(reply, "Line one of the page.")


class LeakedThinkingTests(unittest.TestCase):
    """D97: a reasoning model's leaked "</think>" must not reach the screen or the history."""

    def test_only_the_part_after_the_closing_tag_is_kept(self):
        for raw in ('{"reply": "draft answer </think> Final answer.", "actions": []}',
                    '{"reply": "<think>hmm</think>Final answer.", "actions": []}'):
            self.assertEqual(Planner([FakeProvider("groq:fast", [raw])]).plan("hi")["reply"], "Final answer.")


class TestModeVoiceTests(unittest.TestCase):
    """D102: test mode speaks with the laptop voice, so no Groq clips are used."""

    def test_the_laptop_voice_is_used_while_test_mode_is_on(self):
        class Laptop:
            def synthesize(self, text):
                return b"laptop"

        voice = speech.GroqVoice(Laptop())
        voice._request = lambda text: (_ for _ in ()).throw(AssertionError("Groq must not be called"))
        voice._cache_file = lambda text: type("Missing", (), {"exists": lambda self: False})()
        speech.use_laptop_voice(1)
        try:
            self.assertEqual(voice.synthesize("Hello there, a new sentence."), b"laptop")
        finally:
            speech.use_laptop_voice(0)
        self.assertFalse(speech.laptop_voice_forced())


if __name__ == "__main__":
    unittest.main()
