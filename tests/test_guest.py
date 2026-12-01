# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L24-27 class FakeError
# L30-51 class FakeLLM: Scripted chat completions: each entry is a dict (answered as JSON) or a…
# L54-62 class FakeHTTP
# L65-76 class FakeVoice
# L79-84 class Clock
# L87-92 def brain
# L95-159 class ChatTests
# L162-189 class LimitTests
# L192-216 class VoiceTests
# L219-222 class ValidateTests
# ==== END FILE MAP ====
"""Guest mode: chat, safe tools, page actions, limits and voices. No network: every client is a fake."""

import json
import struct
import unittest
from types import SimpleNamespace

from jarvis.web import guest
from jarvis.web.guest import GuestBrain


class FakeError(Exception):
    def __init__(self, status):
        super().__init__(f"status {status}")
        self.status_code = status


class FakeLLM:
    """Scripted chat completions: each entry is a dict (answered as JSON) or an exception to raise."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        self.audio = SimpleNamespace(transcriptions=SimpleNamespace(create=self._transcribe))
        self.transcript = "hello there"

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        message = SimpleNamespace(content=json.dumps(answer))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    def _transcribe(self, **kwargs):
        if isinstance(self.transcript, Exception):
            raise self.transcript
        return SimpleNamespace(text=self.transcript)


class FakeHTTP:
    def __init__(self, text="", status=200, fail=False):
        self.text, self.status, self.fail, self.urls = text, status, fail, []

    def get(self, url, **kwargs):
        self.urls.append(url)
        if self.fail:
            raise ConnectionError("offline")
        return SimpleNamespace(text=self.text, status_code=self.status)


class FakeVoice:
    def __init__(self, fail=False):
        self.fail, self.texts = fail, []

    def _request(self, text):
        return self.synthesize(text)

    def synthesize(self, text):
        self.texts.append(text)
        if self.fail:
            raise RuntimeError("busy")
        return b"\x01\x00" * 10


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def brain(answers, **kwargs):
    llm = FakeLLM(answers)
    kwargs.setdefault("http", FakeHTTP('"videoId":"abcDEF12345","thumbnail":{},"title":{"runs":[{"text":"Lofi \\u0026 chill"}]}'))
    kwargs.setdefault("troy", FakeVoice())
    kwargs.setdefault("kokoro", FakeVoice())
    return GuestBrain(client=llm, **kwargs), llm


class ChatTests(unittest.TestCase):
    def test_reply_and_actions_parsed(self):
        b, llm = brain([{"reply": "[deadpan] Opening Maps. Try not to get lost.", "tools": [],
                         "actions": [{"type": "open_url", "url": "https://www.google.com/maps", "label": "Maps"},
                                     {"type": "player", "command": "pause"}]}])
        result = b.chat("s1", "open google maps")
        self.assertEqual(result["reply"], "Opening Maps. Try not to get lost.")
        self.assertIn("[deadpan]", result["spoken"])
        self.assertEqual([a["type"] for a in result["actions"]], ["open_url", "player"])
        call = llm.calls[0]
        self.assertEqual(call["model"], "qwen/qwen3.8-27b")
        self.assertEqual(call["response_format"], {"type": "json_object"})
        self.assertEqual(call["extra_body"], {"reasoning_effort": "none"})
        self.assertIn("friend of your owner Anjali", call["messages"][0]["content"])

    def test_tool_round_trip(self):
        seen = {}

        def weather(place=""):
            seen["place"] = place
            return "Mumbai: 31 C, humid"

        b, llm = brain([{"reply": "One sec.", "tools": [{"name": "weather", "arguments": {"place": "Mumbai"}}],
                         "actions": []},
                        {"reply": "31 and sticky. Bring a towel.", "tools": [], "actions": []}],
                       tools={"weather": weather})
        result = b.chat("s1", "weather in Mumbai")
        self.assertEqual(seen["place"], "Mumbai")
        self.assertEqual(result["reply"], "31 and sticky. Bring a towel.")
        self.assertIn("Mumbai: 31 C", llm.calls[1]["messages"][-1]["content"])

    def test_invalid_actions_dropped(self):
        b, _ = brain([{"reply": "Nice try.", "actions": [
            {"type": "open_url", "url": "javascript:alert(1)"}, {"type": "open_url", "url": "file:///C:/secrets"},
            {"type": "run_shell", "command": "dir"}, {"type": "player", "command": "explode"}, "junk",
            {"type": "open_url", "url": "https://mail.google.com"}]}])
        result = b.chat("s1", "hack")
        self.assertEqual(result["actions"], [{"type": "open_url", "url": "https://mail.google.com",
                                              "label": "mail.google.com"}])

    def test_youtube_resolved_and_fallback(self):
        b, _ = brain([{"reply": "Lofi it is.", "actions": [{"type": "youtube", "query": "lofi beats"}]}])
        action = b.chat("s1", "play lofi beats")["actions"][0]
        self.assertEqual(action, {"type": "youtube", "video_id": "abcDEF12345", "title": "Lofi & chill"})
        b, _ = brain([{"reply": "Lofi it is.", "actions": [{"type": "youtube", "query": "lofi beats"}]}],
                     http=FakeHTTP(fail=True))
        action = b.chat("s1", "play lofi beats")["actions"][0]
        self.assertEqual(action["type"], "open_url")
        self.assertEqual(action["url"], "https://www.youtube.com/results?search_query=lofi+beats")

    def test_next_model_on_429(self):
        b, llm = brain([FakeError(429), {"reply": "Here.", "actions": []}])
        self.assertEqual(b.chat("s1", "hi")["reply"], "Here.")
        self.assertEqual(llm.calls[1]["model"], "openai/gpt-oss-120b")
        self.assertEqual(llm.calls[1]["extra_body"], {"reasoning_effort": "low"})

    def test_history_isolated(self):
        b, llm = brain([{"reply": "Hi Sam."}, {"reply": "Hi Priya."}, {"reply": "Still Sam."}])
        b.chat("a", "I'm Sam")
        b.chat("b", "I'm Priya")
        b.chat("a", "who am I")
        contents = [m["content"] for m in llm.calls[2]["messages"]]
        self.assertIn("I'm Sam", contents)
        self.assertNotIn("I'm Priya", contents)
        self.assertEqual(len(llm.calls[1]["messages"]), 2)  # system + this message only


class LimitTests(unittest.TestCase):
    def test_session_hourly_limit(self):
        clock = Clock()
        b, llm = brain([{"reply": "ok"}] * 31, clock=clock)
        for _ in range(30):
            b.chat("s", "hi")
        result = b.chat("s", "hi")
        self.assertEqual(len(llm.calls), 30)
        self.assertIn("hourly limit", result["reply"])
        clock.now += 3601
        self.assertEqual(b.chat("s", "hi")["reply"], "ok")

    def test_global_daily_limit(self):
        b, llm = brain([{"reply": "ok"}] * 5)
        b.daily_limit = 2
        b.chat("a", "hi")
        b.chat("b", "hi")
        result = b.chat("c", "hi")
        self.assertEqual(len(llm.calls), 2)
        self.assertIn("tomorrow", result["reply"])

    def test_idle_session_dropped(self):
        clock = Clock()
        b, llm = brain([{"reply": "one"}, {"reply": "two"}], clock=clock)
        b.chat("s", "remember me")
        clock.now += 2 * 3600 + 1
        b.chat("s", "again")
        self.assertEqual(len(llm.calls[1]["messages"]), 2)


class VoiceTests(unittest.TestCase):
    def test_troy_budget_then_kokoro(self):
        troy, kokoro = FakeVoice(), FakeVoice()
        b, _ = brain([], troy=troy, kokoro=kokoro)
        b.clip_limit = 2
        long_text = "[warm] " + "This is a sentence. " * 20
        names = [b.speak(long_text)[1] for _ in range(3)]
        self.assertEqual(names, ["troy", "troy", "kokoro"])
        self.assertTrue(all(len(t) <= 200 for t in troy.texts))
        self.assertNotIn("[warm]", kokoro.texts[0])
        audio, _ = b.speak("hi")
        self.assertEqual(audio[:4], b"RIFF")
        self.assertEqual(struct.unpack("<I", audio[24:28])[0], 24000)

    def test_troy_failure_falls_back(self):
        b, _ = brain([], troy=FakeVoice(fail=True))
        self.assertEqual(b.speak("[sigh] fine.")[1], "kokoro")

    def test_transcribe(self):
        b, llm = brain([])
        self.assertEqual(b.transcribe(b"x" * 100, "audio/webm;codecs=opus"), "hello there")
        llm.transcript = RuntimeError("offline")
        self.assertEqual(b.transcribe(b"x" * 100, "audio/webm"), "")
        self.assertEqual(b.transcribe(b"x" * (3 * 1024 * 1024), "audio/wav"), "")
        self.assertEqual(b.transcribe(b"x", "video/x-unknown"), "")


class ValidateTests(unittest.TestCase):
    def test_weather_never_uses_owner_home(self):
        self.assertIn("ask which town", guest._guest_weather(""))
        self.assertIn("ask which town", guest._guest_weather("home"))


if __name__ == "__main__":
    unittest.main()
