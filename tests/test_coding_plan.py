# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L34-41 class FakeBrain
# L49-168 class CodingPlanTests
# L171-217 class WiringTests
# ==== END FILE MAP ====
"""D113: the coding planner (Roadmap 3.5): questions, a saved plan, steps run one by one, stop and status."""

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from jarvis.actions.engine import ACTION_PROPERTIES, _validate_action
from jarvis.core.activity import action_level
from jarvis.core.taskplan import Step, TaskPlan, run_steps
from jarvis.core.tools import TOOLS
from jarvis.tools import agents, coding_plan
from tests.test_agents import plan as pending_plan

# A fake Claude Code: appends the prompt to STEPS.txt; a prompt containing FAIL fails, SLOW sleeps.
FAKE_CLAUDE = (
    "import sys, json, pathlib, time\n"
    "prompt = sys.stdin.read()\n"
    "if 'SLOW' in prompt: time.sleep(30)\n"
    "with open('STEPS.txt', 'a') as f: f.write(prompt + '\\n')\n"
    "bad = 'FAIL' in prompt\n"
    "print(json.dumps({'result': 'It broke.' if bad else 'Did: ' + prompt, 'is_error': bad, 'num_turns': 2}))\n"
)


class FakeBrain:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.prompts = []

    def ask_json(self, system, prompt, max_tokens=2500):
        self.prompts.append(prompt)
        return self.answers.pop(0)


PLAN = {"summary": "Two steps: a theme switch, then tests.",
        "steps": [{"title": "Theme switch", "prompt": "Add a dark theme toggle."},
                  {"title": "Tests", "prompt": "Add tests for the toggle."}]}


class CodingPlanTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.project = root / "Demo"
        self.project.mkdir()
        (self.project / "README.md").write_text("Demo app. Uses plain CSS.")
        (self.project / "app.py").write_text("print('hi')\n")
        self.script = root / "fake_claude.py"
        self.script.write_text(FAKE_CLAUDE)
        self.told, self.shown = [], []
        self.patches = [
            patch.dict(os.environ, {"JARVIS_HOME": str(root / "home")}),
            patch("jarvis.tools.coding._project", return_value=(self.project, "")),
            patch("jarvis.tools.coding.git_status", return_value="Demo is not a git repository."),
            patch.object(agents, "command", return_value=[sys.executable, str(self.script)]),
            patch.object(agents, "claude_path", return_value="claude"),
            patch.object(coding_plan, "announce", self.told.append),
            patch.object(coding_plan, "show", self.shown.append),
            patch.dict(coding_plan._plans, clear=True),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        agents._running.clear()
        self.folder.cleanup()

    def wait_for(self, plan, statuses=("done", "failed", "cancelled")):
        for _ in range(150):
            if plan.status in statuses and "demo" not in agents._running:
                return
            time.sleep(0.1)
        self.fail(f"plan still {plan.status}")

    def test_a_question_then_the_plan_is_saved_and_shown(self):
        brain = FakeBrain({"question": "Should it follow the system theme?"}, PLAN)
        with patch.object(coding_plan, "brain", brain):
            first = coding_plan.plan_coding_task("demo", "add dark mode")
            self.assertIn("Should it follow the system theme?", first)
            self.assertIn("README.md", brain.prompts[0])
            self.assertIn("Uses plain CSS", brain.prompts[0])
            again = coding_plan.plan_coding_task("demo", answer="yes, follow the system")
        self.assertIn("yes, follow the system", brain.prompts[1])
        self.assertIn("run_coding_plan", again)
        plan = coding_plan._find(project="demo")
        self.assertEqual(plan.status, "ready")
        self.assertTrue(Path(plan.file).is_file())
        self.assertEqual(Path(plan.file).parent, Path(os.environ["JARVIS_HOME"]) / "plans")
        self.assertIn("Add a dark theme toggle.", Path(plan.file).read_text(encoding="utf-8"))
        self.assertIn("Add tests for the toggle.", self.shown[0])  # the full plan is on screen
        self.assertIn(plan.id, again)

    def test_questions_stop_after_the_limit(self):
        answers = [{"question": f"Q{n}?"} for n in range(3)] + [{"question": "Q4?"}]
        brain = FakeBrain(*answers)
        with patch.object(coding_plan, "brain", brain):
            coding_plan.plan_coding_task("demo", "add dark mode")
            coding_plan.plan_coding_task("demo", answer="a")
            coding_plan.plan_coding_task("demo", answer="b")
            last = coding_plan.plan_coding_task("demo", answer="c")
        self.assertIn("No more questions", brain.prompts[-1])
        self.assertIn("didn't give a usable plan", last)

    def test_running_the_plan_runs_each_step_and_reports(self):
        with patch.object(coding_plan, "brain", FakeBrain(PLAN)):
            coding_plan.plan_coding_task("demo", "add dark mode")
        reply = coding_plan.run_coding_plan()
        self.assertIn("2 steps", reply)
        plan = coding_plan._find(project="demo")
        self.wait_for(plan)
        self.assertEqual(plan.status, "done")
        self.assertEqual((self.project / "STEPS.txt").read_text().splitlines(),
                         ["Add a dark theme toggle.", "Add tests for the toggle."])
        texts = [item["text"] for item in self.told]
        self.assertIn("Step 1 of 2 done in Demo", texts[0])
        self.assertIn("The plan in Demo is done", texts[-1])
        status = coding_plan.coding_plan_status("demo")
        self.assertIn("2 of 2 steps done", status)
        self.assertIn("Did: Add tests", status)
        self.assertIn("(done)", Path(plan.file).read_text(encoding="utf-8"))
        self.assertIn("no plan ready", coding_plan.run_coding_plan(plan.id).lower())  # it cannot run twice

    def test_a_failed_step_stops_the_plan(self):
        failing = {"summary": "s", "steps": [{"title": "One", "prompt": "FAIL here"}, {"title": "Two", "prompt": "never"}]}
        with patch.object(coding_plan, "brain", FakeBrain(failing)):
            coding_plan.plan_coding_task("demo", "x")
        coding_plan.run_coding_plan(project="demo")
        plan = coding_plan._find(project="demo")
        self.wait_for(plan)
        self.assertEqual(plan.status, "failed")
        self.assertEqual([s.status for s in plan.steps], ["failed", "skipped"])
        self.assertIn("Step 1 of 2 failed in Demo", self.told[-1]["text"])
        self.assertIn("stopped the plan", self.told[-1]["text"])

    def test_stop_the_plan_kills_the_running_step(self):
        slow = {"summary": "s", "steps": [{"title": "One", "prompt": "SLOW work"}, {"title": "Two", "prompt": "more"}]}
        with patch.object(coding_plan, "brain", FakeBrain(slow)):
            coding_plan.plan_coding_task("demo", "x")
        coding_plan.run_coding_plan()
        plan = coding_plan._find(project="demo")
        for _ in range(100):
            if plan.id in coding_plan._processes:
                break
            time.sleep(0.05)
        self.assertIn("Stopping the plan in Demo", coding_plan.stop_coding_plan())
        self.wait_for(plan)
        self.assertEqual(plan.status, "cancelled")
        self.assertEqual([s.status for s in plan.steps], ["cancelled", "cancelled"])
        self.assertFalse((self.project / "STEPS.txt").exists())

    def test_a_busy_project_and_no_plan_are_said(self):
        self.assertIn("no plan ready", coding_plan.run_coding_plan().lower())
        with patch.object(coding_plan, "brain", FakeBrain(PLAN)):
            coding_plan.plan_coding_task("demo", "x")
        agents._running.add("demo")
        self.assertIn("already working in Demo", coding_plan.run_coding_plan())
        self.assertEqual(coding_plan._find(project="demo").status, "ready")


class WiringTests(unittest.TestCase):
    def test_running_a_plan_always_asks_and_may_be_approved_by_voice(self):
        self.assertIn("run_coding_plan", ACTION_PROPERTIES)
        self.assertEqual(action_level("run_coding_plan"), 2)
        self.assertEqual(_validate_action({"name": "run_coding_plan", "arguments": {"plan_id": "Demo-1"}}, "r")["name"], "run_coding_plan")
        from jarvis.web.server import JarvisState
        from tests.test_voice_mode import FakeBrowserLoop, FakePlanner, FakeSpeaker

        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        self.assertTrue(state._voice_approvable(pending_plan("run_coding_plan")))

    def test_planning_status_and_stop_are_instant_tools(self):
        for name in ("plan_coding_task", "coding_plan_status", "stop_coding_plan"):
            self.assertEqual(TOOLS[name].level, 0)
        self.assertTrue(TOOLS["stop_coding_plan"].final)

    def test_ask_json_tries_the_next_model_and_reads_fenced_json(self):
        from jarvis.brain.planner import Planner

        class Broken:
            label = "broken"

            def complete(self, system, prompt, max_tokens):
                raise RuntimeError("429")

        class Good:
            label = "good"

            def complete(self, system, prompt, max_tokens):
                return '```json\n{"question": "Which page?"}\n```'

        self.assertEqual(Planner([Broken(), Good()]).ask_json("sys", "p"), {"question": "Which page?"})
        with self.assertRaises(RuntimeError):
            Planner([Broken()]).ask_json("sys", "p")

    def test_the_runner_stops_between_steps(self):
        plan = TaskPlan(id="p", kind="test", goal="g", target="t", steps=[Step("a", "a"), Step("b", "b")], status="ready")
        seen = []

        def do(step):
            seen.append(step.title)
            plan.cancel()
            return True

        run_steps(plan, do, lambda *_: None)
        self.assertEqual(seen, ["a"])
        self.assertEqual(plan.status, "cancelled")


if __name__ == "__main__":
    unittest.main()
