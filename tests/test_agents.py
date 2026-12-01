# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L29-60 class AgentRunTests
# L63-65 def plan
# L68-92 class VoiceApprovalTests
# ==== END FILE MAP ====
"""D107: handing a coding task to Claude Code, and approving plans by voice."""

import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from jarvis.actions.engine import ACTION_PROPERTIES, PendingPlan
from jarvis.core.activity import action_level
from jarvis.tools import agents
from jarvis.web.server import JarvisState
from tests.test_voice_mode import FakeBrowserLoop, FakePlanner, FakeSpeaker

FAKE_CLAUDE = (
    "import sys, json, pathlib\n"
    "prompt = sys.stdin.read()\n"
    "pathlib.Path('NOTES.md').write_text('done: ' + prompt)\n"
    "print(json.dumps({'result': 'Added NOTES.md with the summary. All good.', 'is_error': False, 'num_turns': 3}))\n"
)


class AgentRunTests(unittest.TestCase):
    def test_the_prompt_goes_in_on_stdin_and_the_result_is_announced_and_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder) / "Demo"
            project.mkdir()
            script = Path(folder) / "fake_claude.py"
            script.write_text(FAKE_CLAUDE)
            told = []
            with patch.object(agents, "command", return_value=[sys.executable, str(script)]), \
                 patch.object(agents, "claude_path", return_value="claude"), \
                 patch("jarvis.tools.coding._project", return_value=(project, "")), \
                 patch.object(agents, "announce", told.append):
                reply = agents.run_agent_task("demo", 'Write "notes" & | don\'t break')
                self.assertIn("Claude is on it in Demo", reply)
                for _ in range(100):
                    if told:
                        break
                    time.sleep(0.1)
                self.assertEqual((project / "NOTES.md").read_text(), 'done: Write "notes" & | don\'t break')
                self.assertEqual(told[0]["kind"], "agent")
                self.assertIn("Claude finished in Demo", told[0]["text"])
                self.assertIn("Added NOTES.md", told[0]["text"])
                self.assertIn("Added NOTES.md with the summary", agents.agent_report("demo"))

    def test_no_task_and_no_claude_are_said(self):
        self.assertIn("What should Claude do", agents.run_agent_task("demo", ""))
        with patch("jarvis.tools.coding._project", return_value=(Path("."), "")), patch.object(agents, "claude_path", return_value=None):
            self.assertIn("not installed", agents.run_agent_task("demo", "fix it"))

    def test_handing_work_to_an_agent_always_asks(self):
        self.assertIn("run_agent_task", ACTION_PROPERTIES)
        self.assertEqual(action_level("run_agent_task"), 2)


def plan(*names, phrase=None):
    actions = [{"name": name, "arguments": {"project": "Demo", "prompt": "add tests"}} for name in names]
    return PendingPlan(id="p1", request="r", reply="Shall I send it?", actions=actions, confirmation_phrase=phrase)


class VoiceApprovalTests(unittest.TestCase):
    def state_with(self, pending, decision):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        state.pending_plan = pending
        state.planner.decide = lambda question: decision
        return state

    def test_yes_approves_no_cancels_and_anything_else_keeps_it_waiting(self):
        for decision, expected in (("approve", "approve_plan"), ("cancel", "cancel_plan")):
            state = self.state_with(plan("run_agent_task"), decision)
            with patch.object(state, "approve_plan", return_value={}) as approve, patch.object(state, "cancel_plan", return_value={}) as cancel:
                state.submit_message("yes, send it" if decision == "approve" else "no, leave it")
            self.assertEqual((approve.called, cancel.called), (expected == "approve_plan", expected == "cancel_plan"))
        state = self.state_with(plan("run_agent_task"), "other")
        state.submit_message("what time is it?")
        self.assertIsNotNone(state.pending_plan)
        self.assertIn("still waiting", state.messages[-1]["text"])

    def test_deleting_and_wifi_off_still_need_the_screen(self):
        state = self.state_with(plan("wifi_off"), "approve")
        self.assertFalse(state._voice_approvable(state.pending_plan))
        self.assertFalse(state._voice_approvable(plan("open_path", phrase="DELETE x")))
        self.assertTrue(state._voice_approvable(plan("run_agent_task")))
        with self.assertRaises(RuntimeError):
            state.submit_message("yes")


if __name__ == "__main__":
    unittest.main()
