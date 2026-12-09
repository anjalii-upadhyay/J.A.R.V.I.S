# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L28-37 def wav_reply
# L40-45 class Response
# L48-59 class FakePost: Answers per model, in order; records what was sent.
# L62-71 class Laptop
# L74-92 class GeminiTestCase
# L95-114 class StyleTests
# L117-177 class ChainTests
# L180-197 class OrpheusChainTests
# L200-229 class BuildVoiceTests
# L232-293 class SoundTests: D146: the laptop voice plays recorded laughs and sighs; Gemini's few da…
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
               "JARVIS_GEMINI_TTS_MODELS": "tts-a,tts-b", "JARVIS_MAKE_SOUNDS": "0",
               "JARVIS_SOUNDS_DIR": os.path.join(self.home.name, "sounds")}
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
                "JARVIS_GEMINI_TTS": "1", "JARVIS_MAKE_SOUNDS": "0", "JARVIS_GEMINI_EVERY_LINE": "0"}
        with patch.dict(os.environ, {**base, **env}):
            return speech.build_voice(), speech.expressive_voice_enabled()

    def test_chain_order(self):
        voice, expressive = self.build(GROQ_API_KEY="g", GEMINI_API_KEY="k")
        self.assertIsInstance(voice, speech.GroqVoice)
        self.assertIsInstance(voice.fallback, speech.GeminiVoice)
        self.assertIsInstance(voice.fallback.fallback, speech.KokoroVoice)
        self.assertTrue(expressive)
        self.assertTrue(voice.fallback.expressive_only)  # behind Orpheus, Gemini keeps its lines for laughs (D146)
        voice, _ = self.build(GROQ_API_KEY="g", GEMINI_API_KEY="k", JARVIS_GEMINI_EVERY_LINE="1")
        self.assertFalse(voice.fallback.expressive_only)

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


class SoundTests(GeminiTestCase):
    """D146: the laptop voice plays recorded laughs and sighs; Gemini's few daily lines are kept for them."""

    def clip(self, name="laugh-1", seconds=0.6, loud=8000):
        folder = os.environ["JARVIS_SOUNDS_DIR"]
        os.makedirs(folder, exist_ok=True)
        pcm = (np.sin(np.arange(int(24000 * seconds)) / 7) * loud).astype(np.int16).tobytes()
        with open(os.path.join(folder, f"{name}.pcm"), "wb") as file:
            file.write(pcm)
        return pcm

    def test_directions_map_to_recorded_sounds(self):
        self.assertEqual(speech.sound_of("[dark chuckle]"), "chuckle")
        self.assertEqual(speech.sound_of("[laughs]"), "laugh")
        self.assertEqual(speech.sound_of("[exasperated sigh]"), "sigh")
        self.assertEqual(speech.sound_of("[giggling]"), "chuckle")
        self.assertIsNone(speech.sound_of("[deadpan]"))
        self.assertTrue(speech.has_sound("Oh [laughs] that's rich."))
        self.assertFalse(speech.has_sound("[deadpan] Wonderful."))

    def test_the_laptop_voice_laughs_where_the_reply_does(self):
        clip = self.clip()
        laptop = Laptop()
        laptop.synthesize = lambda text: (laptop.said.append(text), np.full(4800, 3000, np.int16).tobytes())[1]
        pcm = speech.laptop_acted(laptop, "Oh [laughs] that's rich. [deadpan] Truly.")
        self.assertEqual(laptop.said, ["Oh", "that's rich.", "Truly."])
        self.assertGreater(len(pcm), 3 * 9600 + len(clip) - 100)  # the words and the laugh in between
        middle = np.frombuffer(pcm, dtype=np.int16)[4800 + 1680: 4800 + 1680 + 100]
        self.assertTrue(np.any(middle != 3000))  # the clip, not words, follows the first word

    def test_no_clip_yet_just_says_the_words(self):
        laptop = Laptop()
        self.assertEqual(speech.laptop_acted(laptop, "[laughs] Fine."), b"laptop")
        self.assertEqual(laptop.said, ["Fine."])

    def test_behind_orpheus_only_sound_lines_use_gemini(self):
        voice, laptop, post = self.voice({"tts-a": Response(200, wav_reply())})
        voice.expressive_only = True
        self.assertEqual(voice.synthesize("[deadpan] A plain line, said plainly."), b"laptop")
        self.assertEqual(post.calls, [])
        voice.synthesize("[laughs] Now that one is worth a laugh.")
        self.assertEqual(len(post.calls), 1)

    def test_a_refused_model_is_set_aside_and_the_next_tried(self):
        voice, laptop, post = self.voice({"tts-a": Response(400, text='{"error":{"message":"Speech metadata is not supported"}}'),
                                          "tts-b": Response(200, wav_reply())})
        pcm = voice.synthesize("Hello there, a sentence for the cloud.")
        self.assertGreater(len(pcm), 1000)
        self.assertEqual(laptop.said, [])
        self.assertIn("tts-a", voice._resting)

    def test_recording_keeps_only_clips_without_words(self):
        voice, _, post = self.voice({"tts-a": Response(200, wav_reply(seconds=0.8))})
        with patch.object(speech, "_no_words", return_value=True):
            saved = speech.make_sounds(voice)
        self.assertEqual(len(saved), len(speech.SOUND_CLIPS) * speech.SOUND_VARIANTS)
        self.assertEqual(post.calls[0]["input"][0]["content"][0]["text"], "<laugh>")
        self.assertIsNotNone(speech.sound_clip("laugh"))
        for name in os.listdir(os.environ["JARVIS_SOUNDS_DIR"]):
            os.remove(os.path.join(os.environ["JARVIS_SOUNDS_DIR"], name))
        with patch.object(speech, "_no_words", return_value=False), patch("builtins.print"):
            self.assertEqual(speech.make_sounds(voice), [])


if __name__ == "__main__":
    unittest.main()
