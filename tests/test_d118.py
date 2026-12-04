# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L17-31 class StrayTaskTests
# L34-42 class FakeStream
# L45-62 class GptOssToolCallTests
# L65-75 class TimeOfDayTests
# ==== END FILE MAP ====
"""D118: stray tasks from mishearings, gpt-oss's own tool calls, and the time of day."""

import unittest
from unittest.mock import patch

from jarvis.brain import planner
from jarvis.core import tools as tool_registry
from jarvis.tools import tasks


class StrayTaskTests(unittest.TestCase):
    def tearDown(self):
        tool_registry.current_message = ""

    def test_a_mishearing_does_not_start_a_task(self):
        tool_registry.current_message = "You are seeing overwriting."
        with patch.object(tasks, "_start") as start:
            reply = tasks.start_task(skill="project check", details="GEN AI MDM")
        self.assertFalse(start.called)
        self.assertIn("Not started", reply)

    def test_a_real_request_still_starts_one(self):
        for said in ("Run project check on JARVIS.", "Morning catch-up please", "Find three hotels as a task"):
            tool_registry.current_message = said
            self.assertTrue(tasks._asked_for("morning catch-up" if "Morning" in said else "project check"), said)


class FakeStream:
    def __init__(self, pieces):
        self.pieces = pieces

    def __iter__(self):
        from types import SimpleNamespace

        for piece in self.pieces:
            yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=piece))])


class GptOssToolCallTests(unittest.TestCase):
    def test_a_built_in_tool_call_is_retried_once_with_a_plain_instruction(self):
        calls = []

        class Completions:
            @staticmethod
            def create(**options):
                calls.append(options["messages"][-1]["content"])
                if len(calls) == 1:
                    raise RuntimeError("Tool choice is none, but model called a tool")
                return FakeStream(['{"reply": "Hi"}'])

        client = type("Client", (), {"chat": type("Chat", (), {"completions": Completions})})()
        provider = planner.OpenAICompatibleProvider("groq", "openai/gpt-oss-120b", "k", "u", client=client)
        got = []
        provider.stream([], "hello", got.append)
        self.assertEqual(got, ['{"reply": "Hi"}'])
        self.assertIn("Do not call any function", calls[1])


class TimeOfDayTests(unittest.TestCase):
    def test_the_part_of_the_day_is_said_in_words(self):
        from datetime import datetime

        class Late(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 12, 1, 23, 21)

        with patch("datetime.datetime", Late):
            self.assertIn("late at night", planner.system_instruction())


if __name__ == "__main__":
    unittest.main()
