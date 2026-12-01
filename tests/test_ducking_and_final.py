# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L19-27 class FakeProcess
# L30-34 class FakeSession
# L37-85 class DuckingTests
# L88-96 class FakeProvider
# L99-152 class DoItToolTests
# ==== END FILE MAP ====
"""Volume ducking (D79) and do-it tools that skip the second model call. Nothing real: pycaw is faked."""

import json
import unittest
from unittest.mock import MagicMock, patch

from jarvis.brain.planner import Planner
from jarvis.core.tools import TOOLS, quick_tool
from jarvis.tools import ducking


class FakeProcess:
    def __init__(self, pid, name, cmdline=()):
        self.pid, self._name, self._cmd = pid, name, list(cmdline)

    def name(self):
        return self._name

    def cmdline(self):
        return self._cmd


class FakeSession:
    def __init__(self, process, volume=1.0):
        self.Process = process
        self.SimpleAudioVolume = MagicMock()
        self.SimpleAudioVolume.GetMasterVolume.return_value = volume


class DuckingTests(unittest.TestCase):
    def setUp(self):
        ducking._original.clear()
        self.chrome = FakeSession(FakeProcess(10, "chrome.exe", ["chrome.exe"]), 0.8)
        self.jarvis_window = FakeSession(FakeProcess(11, "chrome.exe", ["chrome.exe", "--user-data-dir=C:/x/chrome-console"]))
        self.fx = FakeSession(FakeProcess(12, "FxSound.exe"))
        self.sessions = [self.chrome, self.jarvis_window, self.fx]
        patcher = patch.object(ducking, "_sessions", side_effect=self._pairs)
        patcher.start()
        self.addCleanup(patcher.stop)
        env = patch.dict("os.environ", {"JARVIS_DUCKING": "on"})  # tests default to off; these use fake sessions only
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(ducking.restore)

    def _pairs(self):
        for session in self.sessions:
            name = session.Process.name().lower()
            if name in ducking.SKIP_PROCESSES or ducking._is_jarvis_window(session.Process):
                continue
            yield session, session.Process

    def test_other_apps_go_down_and_come_back_exactly(self):
        ducking.duck()
        self.chrome.SimpleAudioVolume.SetMasterVolume.assert_called_with(0.8 * ducking.DUCK_FACTOR, None)
        ducking.restore()
        self.chrome.SimpleAudioVolume.SetMasterVolume.assert_called_with(0.8, None)

    def test_jarvis_own_window_and_audio_drivers_are_left_alone(self):
        ducking.duck()
        self.jarvis_window.SimpleAudioVolume.SetMasterVolume.assert_not_called()
        self.fx.SimpleAudioVolume.SetMasterVolume.assert_not_called()

    def test_ducking_twice_remembers_the_first_volume(self):
        ducking.duck()
        self.chrome.SimpleAudioVolume.GetMasterVolume.return_value = 0.2  # already ducked
        ducking.duck()
        ducking.restore()
        self.chrome.SimpleAudioVolume.SetMasterVolume.assert_called_with(0.8, None)

    def test_it_can_be_turned_off(self):
        with patch.dict("os.environ", {"JARVIS_DUCKING": "off"}):
            ducking.duck()
        self.chrome.SimpleAudioVolume.SetMasterVolume.assert_not_called()

    def test_a_failure_never_raises(self):
        with patch.object(ducking, "_sessions", side_effect=RuntimeError("no audio")):
            ducking.duck()
            ducking.restore()


class FakeProvider:
    label = "fake:model"

    def __init__(self, answers):
        self.answers, self.calls = list(answers), 0

    def stream(self, history, message, on_chunk):
        self.calls += 1
        on_chunk(self.answers.pop(0))


class DoItToolTests(unittest.TestCase):
    def setUp(self):
        self.ran = []

        @quick_tool("test_pause", "test do-it tool", final=True)
        def test_pause() -> str:
            self.ran.append("pause")
            return "Paused."

        @quick_tool("test_lookup", "test lookup tool")
        def test_lookup() -> str:
            return "42"

        self.addCleanup(TOOLS.pop, "test_pause", None)
        self.addCleanup(TOOLS.pop, "test_lookup", None)

    def make(self, answers, results=None):
        provider = FakeProvider(answers)
        planner = Planner([provider])
        planner.run_tools = lambda tools: results if results is not None else [f"- {t['name']}: ok" for t in tools]
        return planner, provider

    def test_a_working_do_it_tool_needs_no_second_model_call(self):
        planner, provider = self.make([json.dumps({"reply": "Paused. Peace at last.", "actions": [], "tools": [{"name": "test_pause"}]})])

        result = planner.plan("pause")

        self.assertEqual(result["reply"], "Paused. Peace at last.")
        self.assertEqual(provider.calls, 1)

    def test_a_failed_do_it_tool_gets_a_second_call_to_explain(self):
        first = json.dumps({"reply": "Paused.", "actions": [], "tools": [{"name": "test_pause"}]})
        second = json.dumps({"reply": "Actually nothing is playing.", "actions": []})
        planner, provider = self.make([first, second], results=["- test_pause: Nothing is playing."])

        result = planner.plan("pause")

        self.assertEqual(result["reply"], "Actually nothing is playing.")
        self.assertEqual(provider.calls, 2)

    def test_a_lookup_tool_still_gets_its_second_call(self):
        first = json.dumps({"reply": "One sec.", "actions": [], "tools": [{"name": "test_lookup"}]})
        second = json.dumps({"reply": "It's 42.", "actions": []})
        planner, provider = self.make([first, second])

        self.assertEqual(planner.plan("answer?")["reply"], "It's 42.")
        self.assertEqual(provider.calls, 2)

    def test_the_real_do_it_tools_are_marked(self):
        import jarvis.tools.desktop  # noqa: F401

        for name in ("media", "volume", "snap_window", "focus_window", "minimize_window", "maximize_window", "youtube_key"):
            self.assertTrue(TOOLS[name].final, name)
        self.assertFalse(TOOLS["find_files"].final)


if __name__ == "__main__":
    unittest.main()
