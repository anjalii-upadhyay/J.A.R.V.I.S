# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L27-36 def wav_reply
# L39-44 class Response
# L47-58 class FakePost: Answers per model, in order; records what was sent.
# L61-70 class Laptop
# L73-90 class GeminiTestCase
# L93-112 class StyleTests
# L115-175 class ChainTests
# L178-195 class OrpheusChainTests
# L198-224 class BuildVoiceTests
# ==== END FILE MAP ====
"""D119: Gemini's voice between Orpheus and the laptop voice, and Jarvis's [directions] as Gemini's style."""

import base64
import io
import os
import tempfile
import unittest
import wave
from unittest.mock import patch

import numpy as np

from jarvis.voice import speech


def wav_reply(seconds: float = 0.5, rate: int = 24000, loud: int = 3000):
    samples = (np.sin(np.arange(int(rate * seconds)) / 5) * loud).astype(np.int16)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(samples.tobytes())
    return {"steps": [{"type": "model_output", "content": [
        {"type": "audio", "mime_type": "audio/wav", "data": base64.b64encode(buffer.getvalue()).decode()}]}]}


class Response:
    def __init__(self, status, body=None, text=""):
        self.status_code, self._body, self.text = status, body or {}, text

    def json(self):
        return self._body


class FakePost:
    """Answers per model, in order; records what was sent."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, url, params=None, json=None, timeout=None):
        self.calls.append(json)
        answer = self.answers[json["model"]]
        if isinstance(answer, Exception):
            raise answer
        return answer


class Laptop:
    def __init__(self):
        self.said = []

    def load(self):
        pass

    def synthesize(self, text):
        self.said.append(text)
        return b"laptop"


class GeminiTestCase(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        env = {"JARVIS_HOME": self.home.name, "GEMINI_API_KEY": "test-key", "JARVIS_SPEECH_RATE": "1.0",
               "JARVIS_GEMINI_TTS_MODELS": "tts-a,tts-b"}
        self.env = patch.dict(os.environ, env)
        self.env.start()
        speech.use_laptop_voice(0)

    def tearDown(self):
        self.env.stop()
        self.home.cleanup()
        speech.use_laptop_voice(0)

    def voice(self, answers):
        laptop = Laptop()
        post = FakePost(answers)
        return speech.GeminiVoice(laptop, post=post), laptop, post


class StyleTests(unittest.TestCase):
    def test_no_direction_keeps_the_base_style(self):
        words, style = speech.gemini_style("Everything is fine.", "Calm.")
        self.assertEqual(words, "Everything is fine.")
        self.assertEqual(style, "Calm.")

    def test_directions_become_style_and_sounds_become_tags(self):
        words, style = speech.gemini_style("[deadpan] You broke it again. [dark chuckle] Impressive.", "Calm.")
        self.assertEqual(words, "You broke it again. <chuckle> Impressive.")
        self.assertEqual(style, "Calm. Delivery for this line: deadpan, then dark chuckle.")

    def test_never_a_bracket_in_the_words(self):
        for text in ("[warm] Hey there.", "Fine [exasperated sigh].", "Odd ] bracket [ here", "[whisper] secret"):
            words, _ = speech.gemini_style(text)
            self.assertNotIn("[", words)
            self.assertNotIn("]", words)
        self.assertEqual(speech.gemini_style("Fine [exasperated sigh].")[0], "Fine <sigh>.")
        self.assertEqual(speech.gemini_style("[whisper] secret")[0], "secret")  # a manner, not a sound: style only
        self.assertIn("giggling", speech.gemini_style("[giggling] Stop it.")[1])
        self.assertEqual(speech.gemini_style("[giggling] Stop it.")[0], "<giggle> Stop it.")


class ChainTests(GeminiTestCase):
    def test_first_model_speaks_with_style_and_voice(self):
        voice, laptop, post = self.voice({"tts-a": Response(200, wav_reply())})
        pcm = voice.synthesize("[warm] Good to see you again.")
        self.assertGreater(len(pcm), 1000)
        self.assertEqual(laptop.said, [])
        sent = post.calls[0]
        self.assertEqual(sent["generation_config"]["speech_config"][0]["voice"], "Charon")
        text = sent["input"][0]["content"][0]
        self.assertEqual(text["text"], "Good to see you again.")
        self.assertIn("warm", text["annotations"][0]["style"])

    def test_busy_or_spent_model_rests_and_the_next_is_tried(self):
        voice, laptop, post = self.voice({"tts-a": Response(429, text="quota exceeded"), "tts-b": Response(200, wav_reply())})
        voice.synthesize("A long enough sentence to skip nothing at all.")
        self.assertEqual([call["model"] for call in post.calls], ["tts-a", "tts-b"])
        self.assertEqual(laptop.said, [])
        voice.synthesize("Another sentence, different from the first one.")
        self.assertEqual(post.calls[-1]["model"], "tts-b")  # tts-a is resting

    def test_daily_quota_rests_an_hour(self):
        voice, _, _ = self.voice({"tts-a": Response(429, text="Quota exceeded for GenerateRequestsPerDay"), "tts-b": Response(503)})
        with patch.object(speech.time, "monotonic", return_value=1000.0):
            voice.synthesize("Something to say out loud here.")
        self.assertEqual(voice._resting["tts-a"], 4600.0)
        self.assertEqual(voice._resting["tts-b"], 1120.0)

    def test_all_models_failing_falls_back_to_the_laptop_without_brackets(self):
        voice, laptop, _ = self.voice({"tts-a": Response(503), "tts-b": OSError("offline")})
        self.assertEqual(voice.synthesize("[sarcastic] Oh, wonderful news."), b"laptop")
        self.assertEqual(laptop.said, ["Oh, wonderful news."])
        # both resting now: straight to the laptop, no request
        voice._post.calls.clear()
        voice.synthesize("[sarcastic] Oh, more wonderful news.")
        self.assertEqual(voice._post.calls, [])

    def test_a_refusal_goes_to_the_laptop(self):
        voice, laptop, _ = self.voice({"tts-a": Response(400, text="bad request")})
        self.assertEqual(voice.synthesize("Hello there, a new sentence."), b"laptop")

    def test_test_mode_never_calls_the_cloud(self):
        voice, laptop, post = self.voice({"tts-a": Response(200, wav_reply())})
        speech.use_laptop_voice(1)
        self.assertEqual(voice.synthesize("[warm] Hello there, a new sentence."), b"laptop")
        self.assertEqual(post.calls, [])
        self.assertEqual(laptop.said, ["Hello there, a new sentence."])

    def test_short_phrases_are_cached(self):
        voice, _, post = self.voice({"tts-a": Response(200, wav_reply())})
        first = voice.synthesize("One sec.")
        self.assertEqual(voice.synthesize("One sec."), first)
        self.assertEqual(len(post.calls), 1)

    def test_resampled_to_the_playback_rate_and_sped_up(self):
        voice, _, _ = self.voice({"tts-a": Response(200, wav_reply(seconds=1.0, rate=48000))})
        pcm, from_gemini = voice.synthesize_flagged("A sentence long enough to be sent to the cloud.")
        self.assertTrue(from_gemini)
        self.assertAlmostEqual(len(pcm) / 2 / speech.SAMPLE_RATE, 1.0, delta=0.05)
        with patch.dict(os.environ, {"JARVIS_SPEECH_RATE": "1.25"}):
            faster = voice.synthesize("A sentence long enough to be sent to the cloud.")
        self.assertLess(len(faster), len(pcm) * 0.9)


class OrpheusChainTests(GeminiTestCase):
    def test_orpheus_failing_hands_gemini_the_directions(self):
        gemini, laptop, post = self.voice({"tts-a": Response(200, wav_reply())})
        groq = speech.GroqVoice(gemini)
        groq._request = lambda text: (_ for _ in ()).throw(RuntimeError("429 rate limit"))
        with patch("builtins.print"):
            pcm = groq.synthesize("[dark chuckle] That went well, sir.")
        self.assertGreater(len(pcm), 1000)
        self.assertEqual(post.calls[0]["input"][0]["content"][0]["text"], "<chuckle> That went well, sir.")
        self.assertEqual(laptop.said, [])

    def test_test_mode_through_orpheus_stays_on_the_laptop(self):
        gemini, laptop, post = self.voice({"tts-a": Response(200, wav_reply())})
        groq = speech.GroqVoice(gemini)
        groq._request = lambda text: (_ for _ in ()).throw(AssertionError("Groq must not be called"))
        speech.use_laptop_voice(1)
        self.assertEqual(groq.synthesize("[warm] Hello there, a new sentence."), b"laptop")
        self.assertEqual(post.calls, [])


class BuildVoiceTests(unittest.TestCase):
    def build(self, **env):
        base = {"JARVIS_SPEAK": "1", "JARVIS_TTS": "auto", "GROQ_API_KEY": "", "GEMINI_API_KEY": "", "GOOGLE_API_KEY": "",
                "JARVIS_GEMINI_TTS": "1"}
        with patch.dict(os.environ, {**base, **env}):
            return speech.build_voice(), speech.expressive_voice_enabled()

    def test_chain_order(self):
        voice, expressive = self.build(GROQ_API_KEY="g", GEMINI_API_KEY="k")
        self.assertIsInstance(voice, speech.GroqVoice)
        self.assertIsInstance(voice.fallback, speech.GeminiVoice)
        self.assertIsInstance(voice.fallback.fallback, speech.KokoroVoice)
        self.assertTrue(expressive)

    def test_gemini_switched_off(self):
        voice, _ = self.build(GROQ_API_KEY="g", GEMINI_API_KEY="k", JARVIS_GEMINI_TTS="0")
        self.assertIsInstance(voice.fallback, speech.KokoroVoice)

    def test_only_gemini(self):
        voice, expressive = self.build(GEMINI_API_KEY="k")
        self.assertIsInstance(voice, speech.GeminiVoice)
        self.assertTrue(expressive)

    def test_local(self):
        voice, expressive = self.build(GROQ_API_KEY="g", GEMINI_API_KEY="k", JARVIS_TTS="local")
        self.assertIsInstance(voice, speech.KokoroVoice)
        self.assertFalse(expressive)


if __name__ == "__main__":
    unittest.main()
