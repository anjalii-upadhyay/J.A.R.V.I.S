# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L18-27 class GatedOutput: A speaker output that holds playback until the test lets it go.
# L30-36 def wait_for
# L39-65 class FaceFollowsSpeechTests
# L68-110 class ServerFaceTests
# L113-137 class RecentTaskResultTests
# L140-161 class FailedRequestHistoryTests
# ==== END FILE MAP ====
"""D130: the face follows what is heard, and finished tasks' results reach the planner."""

import threading
import time
import unittest

from jarvis.voice.speech import Speaker


class GatedOutput:
    """A speaker output that holds playback until the test lets it go."""

    gate = threading.Event()

    def write(self, data):
        GatedOutput.gate.wait(5)

    def close(self):
        pass


def wait_for(check, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if check():
            return True
        time.sleep(0.01)
    return False


class FaceFollowsSpeechTests(unittest.TestCase):
    def setUp(self):
        GatedOutput.gate.clear()
        self.started = []
        self.speaker = Speaker(lambda text: b"\x00\x00" * 160, open_output=GatedOutput, lead_ms=0, tail_ms=0)
        self.speaker.on_stream_start = lambda stream: self.started.append(stream.face)

    def tearDown(self):
        GatedOutput.gate.set()
        self.speaker.close()

    def test_a_queued_reply_shows_its_face_only_when_it_plays(self):
        self.speaker.say("A long morning briefing.")
        self.speaker.say("Sorry, I couldn't do that.", face="sad")
        self.assertTrue(wait_for(lambda: self.started == [None]))
        time.sleep(0.1)
        self.assertEqual(self.started, [None])  # the sad reply is still waiting: no sad face yet
        GatedOutput.gate.set()
        self.assertTrue(wait_for(lambda: self.started == [None, "sad"]))

    def test_a_face_set_after_the_reply_started_shows_at_once(self):
        stream = self.speaker.begin()
        stream.add("Here's a joke for you.")
        stream.finish()
        self.assertTrue(wait_for(lambda: self.started == [None]))
        stream.set_face("laugh")
        self.assertEqual(self.started, [None, "laugh"])


class ServerFaceTests(unittest.TestCase):
    def test_server_face_changes_when_the_stream_starts(self):
        from jarvis.web.server import JarvisState

        class Stream:
            def __init__(self, face):
                self.face = face

        class HookSpeaker:
            generation = 0
            audio_count = 0
            on_stream_start = None

            def __init__(self):
                self.said = []

            def say(self, text, face=None):
                self.said.append((text, face))

            def is_busy(self):
                return False

            def stop(self):
                pass

            def close(self):
                pass

        speaker = HookSpeaker()
        state = JarvisState(speaker=speaker)
        try:
            self.assertIs(speaker.on_stream_start.__self__, state)
            state._say("Sorry, that failed.", face="sad")
            self.assertEqual(state.snapshot()["face"]["name"], "neutral")  # decided, not heard yet
            speaker.on_stream_start(Stream("sad"))
            self.assertEqual(state.snapshot()["face"]["name"], "sad")
            seq = state.snapshot()["face"]["seq"]
            speaker.on_stream_start(Stream(None))  # an alert with no look of its own
            self.assertEqual(state.snapshot()["face"], {"name": "neutral", "seq": seq + 1})
            speaker.on_stream_start(Stream(None))  # already neutral: no needless change
            self.assertEqual(state.snapshot()["face"]["seq"], seq + 1)
        finally:
            state.close()


class RecentTaskResultTests(unittest.TestCase):
    def test_a_finished_task_result_is_in_the_planner_context(self):
        from jarvis.core.taskplan import TaskPlan
        from jarvis.tools import tasks

        plan = TaskPlan.__new__(TaskPlan)
        plan.__dict__.update(id="t-d130", kind="task", status="done", target="Morning catch-up",
                             finished=time.time() - 60, report="Top priorities today: 1) Send birthday wishes.")
        with tasks._lock:
            saved = dict(tasks._tasks)
            tasks._tasks.clear()
            tasks._tasks["t-d130"] = plan
        try:
            text, tools = tasks._context()
            self.assertIn("Morning catch-up", text)
            self.assertIn("Top priorities today", text)
            self.assertIn("do not ask what to include", text)
            self.assertIn("task_status", tools)
            plan.finished = time.time() - (tasks.RECENT_RESULT_HOURS + 1) * 3600
            text, _ = tasks._context()
            self.assertNotIn("Top priorities today", text)
        finally:
            with tasks._lock:
                tasks._tasks.clear()
                tasks._tasks.update(saved)


class FailedRequestHistoryTests(unittest.TestCase):
    def test_a_failed_request_is_saved_in_the_history(self):
        import os
        from unittest import mock

        from jarvis.memory import store
        from jarvis.web.server import JarvisState

        class Broken:
            def plan(self, message):
                raise RuntimeError("Gemini proposed invalid arguments for open_app.")

        saved = []
        with mock.patch.dict(os.environ, {"JARVIS_MEMORY": "on"}),                 mock.patch.object(store, "save_turn", lambda role, text: saved.append((role, text)) or True):
            state = JarvisState(Broken())
            try:
                state.submit_message("Open my notes app")
            finally:
                state.close()
        self.assertEqual(saved[0], ("user", "Open my notes app"))
        self.assertEqual(saved[1][0], "assistant")
        self.assertIn("invalid arguments for open_app", saved[1][1])


if __name__ == "__main__":
    unittest.main()
