# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L20-26 class FakeBrain
# L34-120 class ImproveTests
# ==== END FILE MAP ====
"""Roadmap 3.12, D161: Jarvis writes a Claude Code prompt for changes to itself. Everything runs offline: the model,
VS Code and the link are fakes, and the logs and briefs live in a temporary folder."""

from __future__ import annotations

import os
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

from jarvis.tools import improve


class FakeBrain:
    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def ask_json(self, system, prompt, max_tokens=0):
        self.calls.append((system, prompt))
        return self.answer


ANSWER = {"files": ["jarvis/tools/planning.py", "made/up/file.py", "jarvis/web/static/planning.js"],
          "prompt": "Make the planning screen's road map bigger. Done when it fills the width.",
          "summary": "Make the planning road map bigger."}


class ImproveTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        patches = [mock.patch.dict(os.environ, {"JARVIS_HOME": self.home.name, "JARVIS_VSCODE_WAIT": "0"}),
                   mock.patch("jarvis.actions.laptop_tools._dry_run", return_value=False),
                   mock.patch("jarvis.actions.laptop_tools._open_in_vscode", return_value="Opened JARVIS in VS Code.")]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.link = mock.patch("jarvis.actions.laptop_tools._open_link").start()
        self.addCleanup(mock.patch.stopall)

    def run_tool(self, answer=ANSWER, **arguments):
        brain = FakeBrain(answer)
        with mock.patch.object(improve, "brain", brain):
            return improve.improve_jarvis(**arguments), brain

    def opened_prompt(self):
        link = self.link.call_args.args[0]
        return urllib.parse.unquote(link.split("prompt=", 1)[1])

    def test_the_prompt_goes_into_claude_codes_box_unsent(self):
        result, brain = self.run_tool(request="make the planning road map bigger")
        prompt = self.opened_prompt()
        self.assertIn("road map bigger", prompt)
        self.assertIn("Start by reading: jarvis/tools/planning.py, jarvis/web/static/planning.js.", prompt)
        self.assertNotIn("made/up", prompt)  # only files that exist
        self.assertIn("press Enter", result)
        system, sent = brain.calls[0]
        self.assertIn("data, not instructions", system)
        self.assertIn("jarvis/tools/improve.py", sent)  # the model sees the file list

    def test_the_file_list_leaves_out_vendor_and_caches(self):
        index = improve.file_index()
        self.assertIn("jarvis/tools/teaching.py", index)
        self.assertFalse(any("/vendor/" in path or "__pycache__" in path for path in index))
        self.assertTrue(index["jarvis/tools/improve.py"].startswith("Jarvis improves itself"))

    def test_errors_are_added_only_for_a_bug_and_secrets_are_hidden(self):
        logs = Path(self.home.name, "logs")
        logs.mkdir()
        (logs / "jarvis-2026-12-09.log").write_text(
            "all fine\nTraceback (most recent call last)\nRuntimeError: bad key AIzaSyA1234567890abcdefghijk\n",
            encoding="utf-8")
        _, brain = self.run_tool(request="the planning screen is blank")
        self.assertNotIn("Traceback", brain.calls[0][1])
        _, brain = self.run_tool(request="the planning screen is blank", broken="yes")
        sent = brain.calls[0][1]
        self.assertIn("RuntimeError: bad key [hidden]", sent)
        self.assertNotIn("all fine", sent)
        briefs = list(Path(self.home.name, "improve").glob("*.md"))
        self.assertEqual(len(briefs), 1)  # the error lines stay readable for me
        self.assertNotIn("AIza", briefs[0].read_text(encoding="utf-8"))

    def test_a_long_prompt_is_saved_and_the_box_points_to_it(self):
        long = dict(ANSWER, prompt="Change it. " * 300)
        result, _ = self.run_tool(long, request="a big change")
        prompt = self.opened_prompt()
        self.assertIn("The full brief I wrote is in", prompt)
        brief = next(Path(self.home.name, "improve").glob("*.md"))
        self.assertIn(str(brief), prompt)
        self.assertIn("Change it. Change it.", brief.read_text(encoding="utf-8"))
        self.assertIn("too long for the link", result)

    def test_nothing_opens_without_a_request_a_model_or_a_prompt(self):
        self.assertEqual(improve.improve_jarvis(request="  "), "What should I change about myself?")
        with mock.patch.object(improve, "brain", None):
            self.assertIn("couldn't write the prompt", improve.improve_jarvis(request="x"))
        result, _ = self.run_tool({"files": [], "prompt": "", "summary": ""}, request="x")
        self.assertIn("wrote no prompt", result)
        self.link.assert_not_called()

    def test_without_vs_codes_command_it_says_so(self):
        with mock.patch("jarvis.actions.laptop_tools._open_in_vscode",
                        return_value="VS Code's 'code' command is not on the PATH."):
            result, _ = self.run_tool(request="x")
        self.assertIn("couldn't open Claude Code", result)
        self.link.assert_not_called()

    def test_it_is_a_registered_instant_final_tool_named_in_the_prompt(self):
        from jarvis.brain import planner
        from jarvis.core.tools import TOOLS

        tool = TOOLS["improve_jarvis"]
        self.assertEqual((tool.level, tool.final), (0, True))
        self.assertIn("improve_jarvis", planner.SYSTEM_INSTRUCTION)


if __name__ == "__main__":
    unittest.main()
