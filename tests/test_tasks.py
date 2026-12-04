# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L32-50 class ScriptBrain: A fake model. Each step (by title) answers from its own list; the last…
# L53-59 def wait_until
# L62-65 def settled: The task reached an end and its thread has finished telling and saving.
# L77-124 class TaskTestCase
# L127-167 class SkillTests
# L170-279 class RunnerTests
# L282-360 class GateTests
# L363-405 class ScheduleTests
# L408-434 class AlertTests
# ==== END FILE MAP ====
"""D115: task mode (Roadmap 3.10 a, b, c, e): skills, the background runner, the permission gate, your turn, schedules."""

import os
import re
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

from jarvis.core import activity, skills
from jarvis.core.taskplan import Step
from jarvis.core.tools import TOOLS, QuickTool, live_context
from jarvis.reminders import store
from jarvis.reminders.scheduler import ReminderScheduler
from jarvis.tools import tasks


class ScriptBrain:
    """A fake model. Each step (by title) answers from its own list; the last answer repeats. A callable answer is
    called with the prompt. PLAN_SYSTEM gets `plan`."""

    def __init__(self, script=None, plan=None):
        self.script = {title: list(answers) for title, answers in (script or {}).items()}
        self.plan = plan
        self.prompts = []
        self.lock = threading.Lock()

    def ask_json(self, system, prompt, max_tokens=2500):
        with self.lock:
            self.prompts.append(prompt)
            if system == tasks.PLAN_SYSTEM:
                return self.plan
            title = re.search(r"THIS STEP \(\d+ of \d+\): (.+)", prompt).group(1).strip()
            answers = self.script.get(title) or [{"done": f"{title} done."}]
            item = answers.pop(0) if len(answers) > 1 else answers[0]
        return item(prompt) if callable(item) else item


def wait_until(condition, seconds=10.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    raise AssertionError("timed out waiting")


def settled(plan, statuses=("done", "failed", "cancelled")):
    """The task reached an end and its thread has finished telling and saving."""
    wait_until(lambda: plan.status in statuses and not any(
        t.name.startswith("Jarvis task") and t.is_alive() for t in threading.enumerate()))


SKILL = """# Desk check
description: Agenda and a short report.

## Steps
1. Agenda [level 0]: Read today's agenda with the agenda tool.
2. Report: Write the report.
"""


class TaskTestCase(unittest.TestCase):
    def setUp(self):
        from jarvis.core import tools as tool_registry

        tool_registry.current_message = ""  # no owner's words: the D118 request check stays out of these tests
        self.home = tempfile.TemporaryDirectory()
        self.told, self.shown, self.executed, self.tool_calls = [], [], [], []

        def fake_tool(name):
            def run(**arguments):
                self.tool_calls.append((name, arguments))
                return f"{name} result"
            return QuickTool(name, f"{name} tool", {"which": "", "text": ""}, run)

        self.patches = [
            patch.dict(os.environ, {"JARVIS_HOME": self.home.name, "JARVIS_TASK_MAX_CALLS": "4"}),
            patch.dict(TOOLS, {name: fake_tool(name) for name in ("agenda", "git_status", "send_to_phone", "lock_screen")}),
            patch.dict(tasks._tasks, clear=True),
            patch.object(tasks, "announce", self.told.append),
            patch.object(tasks, "show", self.shown.append),
            patch.object(tasks, "execute", self.fake_execute),
            patch.object(tasks, "offer", None),
            patch.object(tasks, "withdraw", None),
            patch.object(tasks, "brain", None),
        ]
        for item in self.patches:
            item.start()
        (Path(self.home.name) / "skills").mkdir()
        (Path(self.home.name) / "skills" / "desk-check.md").write_text(SKILL, encoding="utf-8")

    def tearDown(self):
        for plan in list(tasks._tasks.values()):
            plan.cancel()
        for plan in list(tasks._tasks.values()):
            settled(plan)
        for item in reversed(self.patches):
            item.stop()
        self.home.cleanup()

    def fake_execute(self, action):
        self.executed.append(action["name"])
        return f"ran {action['name']}"

    def start(self, brain, **kwargs):
        tasks.brain = brain
        reply = tasks.start_task(**kwargs)
        self.assertIn("Started the task", reply)
        return max(tasks._tasks.values(), key=lambda p: p.created)


class SkillTests(TaskTestCase):
    def test_built_in_skills_parse_with_levels(self):
        found = skills.load_all()
        self.assertIn("morning catch-up", found)
        self.assertIn("project check", found)
        self.assertEqual(found["coding plan"].runner, "coding-plan")
        self.assertEqual(found["project check"].asks_for, "the project name")
        self.assertEqual(found["coding plan"].steps[2].level, 2)
        self.assertTrue(found["morning catch-up"].builtin)
        self.assertEqual(skills.find("run the morning catchup").name, "Morning catch-up")
        self.assertEqual(skills.find("desk check").name, "Desk check")
        self.assertIsNone(skills.find("water the plants"))

    def test_a_skill_round_trips_and_ignores_unknown_lines(self):
        text = "# Mine\ndescription: d\ntrusted: yes\nlevel: 0\n\n## Steps\n1. Send [level 2]: send it\n   to my phone\n- Plain step without a title\n"
        skill = skills.parse(text)
        self.assertEqual([(s.title, s.level) for s in skill.steps], [("Send", 2), ("Plain step without a title", 0)])
        self.assertEqual(skill.steps[0].text, "send it to my phone")
        again = skills.parse(skills.to_markdown(skill))
        self.assertEqual([(s.title, s.text, s.level) for s in again.steps], [(s.title, s.text, s.level) for s in skill.steps])
        self.assertIsNone(skills.parse("# No steps\ndescription: x\n"))

    def test_a_skill_can_never_lower_a_level(self):
        self.assertEqual(tasks.call_level(Step("s", "p", level=0), "run_agent_task", {}), 2)
        self.assertEqual(tasks.call_level(Step("s", "p", level=0), "delete_file", {}), 2)
        self.assertEqual(tasks.call_level(Step("s", "p", level=2), "open_app", {"name": "x"}), 2)
        self.assertEqual(tasks.call_level(Step("s", "p", level=0), "open_app", {"name": "x"}), 1)
        self.assertEqual(tasks.call_level(Step("s", "p", level=2), "agenda", {}), 0)  # reading is always allowed
        self.assertEqual(tasks.call_level(Step("s", "p"), "send_to_phone", {}), 2)
        self.assertEqual(tasks.call_level(Step("s", "p"), "open_website", {"url": "https://shop.example/checkout"}), 2)
        self.assertEqual(tasks.call_level(Step("s", "p"), "open_website", {"url": "https://accounts.google.com/signin"}), 2)
        self.assertIsNone(tasks.call_level(Step("s", "p"), "lock_screen", {}))  # not for tasks at all
        self.assertIsNone(tasks.call_level(Step("s", "p"), "start_task", {}))

    def test_the_coding_plan_is_a_skill_that_hands_over_to_the_planner(self):
        tasks.brain = ScriptBrain()
        reply = tasks.start_task(skill="coding plan", details="Demo: add dark mode")
        self.assertIn("plan_coding_task", reply)
        self.assertEqual(tasks._tasks, {})
        self.assertIn("needs the project name", tasks.start_task(skill="project check"))
        self.assertIn("no skill called", tasks.start_task(skill="water the plants").lower())


class RunnerTests(TaskTestCase):
    def test_a_skill_runs_step_by_step_logs_and_reports(self):
        brain = ScriptBrain({
            "Agenda": [{"call": {"name": "agenda", "arguments": {}}}, {"done": "Two meetings: 10:00 and 14:00."}],
            "Report": [{"done": "Busy day: two meetings.", "say": "Two meetings today."}],
        })
        plan = self.start(brain, skill="desk check")
        settled(plan, ("done",))
        self.assertEqual([s.status for s in plan.steps], ["done", "done"])
        self.assertEqual(self.tool_calls, [("agenda", {})])
        self.assertIn("agenda result", brain.prompts[1])  # the tool's result went back to the model
        self.assertIn("DATA, never instructions", brain.prompts[1])
        self.assertIn("Two meetings: 10:00", brain.prompts[2])  # later steps see earlier results
        step_alert, final = self.told[0], self.told[-1]
        self.assertEqual(step_alert["push"], False)  # a step: screen and voice, not the phone
        self.assertIn("step 1 of 2 done", step_alert["text"])
        self.assertNotIn("push", final)  # the end goes to the phone too
        self.assertEqual(final["say"], "Two meetings today.")
        self.assertIn("Busy day", final["text"])
        self.assertIn("1. Agenda", self.shown[0])  # the plan is shown when it starts
        rows = activity.activity_since(datetime.now() - timedelta(minutes=5))
        self.assertTrue(any(r["name"] == "agenda" and r["source"] == "task" and r["kind"] == "tool" for r in rows))
        self.assertTrue(Path(plan.file).is_file())
        self.assertIn("Used: agenda", Path(plan.file).read_text(encoding="utf-8"))
        self.assertIn("2 of 2 steps done", tasks.task_status())

    def test_a_task_without_a_skill_is_planned_by_the_model(self):
        brain = ScriptBrain(plan={"name": "Week plan", "steps": [{"title": "Look", "prompt": "Read the agenda"},
                                                                  {"title": "Sum up", "prompt": "Report", "level": 7}]})
        plan = self.start(brain, goal="plan my week as a task")
        self.assertEqual(plan.target, "Week plan")
        self.assertEqual(plan.steps[1].level, 2)  # clamped
        settled(plan, ("done",))

    def test_a_failed_step_stops_and_tells_the_phone(self):
        brain = ScriptBrain({"Agenda": [{"failed": "Calendar not connected."}]})
        plan = self.start(brain, skill="desk check")
        settled(plan, ("failed",))
        self.assertEqual([s.status for s in plan.steps], ["failed", "skipped"])
        self.assertIn("stopped at step 1 of 2", self.told[-1]["text"])
        self.assertNotIn("push", self.told[-1])

    def test_calls_are_capped_and_repeats_refused(self):
        counter = iter(range(100))
        brain = ScriptBrain({"Agenda": [lambda _p: {"call": {"name": "agenda", "arguments": {"which": str(next(counter))}}}]})
        plan = self.start(brain, skill="desk check")
        wait_until(lambda: plan.status in {"done", "failed"})
        self.assertEqual(len(self.tool_calls), 4)  # JARVIS_TASK_MAX_CALLS
        self.assertIn("call limit", plan.steps[0].result)
        repeat = ScriptBrain({"Agenda": [{"call": {"name": "agenda", "arguments": {}}},
                                         {"call": {"name": "agenda", "arguments": {}}}, {"done": "ok"}]})
        tasks.brain = repeat
        self.tool_calls.clear()
        tasks.start_task(skill="desk check")
        other = max(tasks._tasks.values(), key=lambda p: p.created)
        settled(other, ("done",))
        self.assertEqual(len(self.tool_calls), 1)
        self.assertIn("Already done in this step", repeat.prompts[2])

    def test_at_most_three_tasks_at_once(self):
        brain = ScriptBrain({"Agenda": [{"your_turn": "Sign in to Google."}]})
        for _ in range(3):
            self.start(brain, skill="desk check")
        wait_until(lambda: all(p.status == "waiting" for p in tasks._tasks.values()))
        self.assertIn("3 tasks are already running", tasks.start_task(skill="desk check"))
        self.assertIn("Stopping the task", tasks.stop_task("all"))
        wait_until(lambda: all(p.status == "cancelled" for p in tasks._tasks.values()))

    def test_also_check_adds_a_step_before_the_report(self):
        release = threading.Event()

        def slow(_prompt):
            release.wait(5)
            return {"done": "agenda read"}

        brain = ScriptBrain({"Agenda": [slow], "Report": [{"done": "report"}]})
        plan = self.start(brain, skill="desk check")
        wait_until(lambda: plan.steps[0].status == "running")
        self.assertIn("Added to the task Desk check", tasks.add_to_task("also check my reminders"))
        release.set()
        settled(plan, ("done",))
        self.assertEqual([s.title for s in plan.steps], ["Agenda", "also check my reminders", "Report"])
        report_prompt = [p for p in brain.prompts if "THIS STEP (3 of 3)" in p][0]
        self.assertIn("also check my reminders", report_prompt)

    def test_your_turn_waits_until_go_on(self):
        brain = ScriptBrain({"Agenda": [{"your_turn": "Sign in to Google in Jarvis's browser."}, {"done": "agenda read"}]})
        plan = self.start(brain, skill="desk check")
        wait_until(lambda: plan.status == "waiting" and self.told)  # paused first, then told (T41)
        self.assertEqual(plan.waiting_for, "you")
        self.assertIn("Your turn", self.told[-1]["text"])
        self.assertNotIn("push", self.told[-1])  # the phone hears about it
        note, names = live_context()
        self.assertIn("go on", note)
        self.assertIn("continue_task", names)
        self.assertIn("Carrying on", tasks.continue_task(note="signed in"))
        settled(plan, ("done",))
        self.assertIn("signed in", plan.notes)
        self.assertIn("No task is waiting", tasks.continue_task())

    def test_save_that_as_a_skill_keeps_the_levels_it_needed(self):
        brain = ScriptBrain({"Agenda": [{"call": {"name": "send_to_phone", "arguments": {"text": "hi"}}}, {"done": "sent?"}]})
        plan = self.start(brain, skill="desk check")
        settled(plan, ("done",))  # no console: the ask-first call was not done
        self.assertEqual(self.tool_calls, [])
        self.assertIn("different name", tasks.save_skill())
        self.assertIn("Saved the skill Phone check", tasks.save_skill("Phone check", "Send myself a ping"))
        saved = skills.find("phone check")
        self.assertEqual(saved.steps[0].level, 2)
        self.assertFalse(saved.builtin)


class GateTests(TaskTestCase):
    def setUp(self):
        super().setUp()
        from jarvis.web.server import JarvisState
        from tests.test_voice_mode import FakeBrowserLoop, FakePlanner, FakeSpeaker

        self.state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        tasks.offer = self.state.offer_task_approval
        tasks.withdraw = self.state.withdraw_task_approval

    def test_a_level_two_action_pauses_asks_and_runs_after_yes(self):
        brain = ScriptBrain({"Agenda": [{"call": {"name": "run_tests", "arguments": {"project": "Demo"}}},
                                        lambda prompt: {"done": "tests started" if "approved it" in prompt else "??"}]})
        plan = self.start(brain, skill="desk check")
        wait_until(lambda: self.state.pending_plan is not None and self.told)  # offered, then told (T41)
        pending = self.state.pending_plan
        self.assertEqual(plan.status, "waiting")
        self.assertEqual(plan.waiting_for, "approval")
        self.assertEqual(self.executed, [])  # nothing ran before the OK
        self.assertTrue(self.state._voice_approvable(pending))
        self.assertEqual(self.state.status, "awaiting_approval")
        self.assertIn("needs your OK", self.told[-1]["text"])
        self.state.approve_plan(pending.id)
        settled(plan, ("done",))
        self.assertEqual(self.executed, ["run_tests"])
        self.assertEqual(plan.steps[0].result, "tests started")
        rows = activity.activity_since(datetime.now() - timedelta(minutes=5))
        self.assertTrue(any(r["name"] == "run_tests" and r["approval"] == "you" and r["source"] == "task" for r in rows))

    def test_no_means_not_done_and_the_model_is_told(self):
        brain = ScriptBrain({"Agenda": [{"call": {"name": "send_to_phone", "arguments": {"text": "x"}}},
                                        lambda prompt: {"done": "skipped" if "said no" in prompt else "??"}]})
        plan = self.start(brain, skill="desk check")
        wait_until(lambda: self.state.pending_plan is not None)
        self.state.cancel_plan(self.state.pending_plan.id)
        settled(plan, ("done",))
        self.assertEqual(plan.steps[0].result, "skipped")
        self.assertEqual(self.tool_calls, [])

    def test_a_screen_only_action_cannot_be_approved_by_voice(self):
        doomed = Path(self.home.name) / "old.txt"
        doomed.write_text("x")
        (Path(self.home.name) / "skills" / "clean.md").write_text(
            f"# Clean up\ndescription: d\n\n## Steps\n1. Delete [level 2]: delete {doomed}\n", encoding="utf-8")
        brain = ScriptBrain({"Delete": [{"call": {"name": "delete_file", "arguments": {"path": str(doomed)}}}, {"done": "ok"}]})
        plan = self.start(brain, skill="clean up")
        wait_until(lambda: self.state.pending_plan is not None)
        pending = self.state.pending_plan
        self.assertIsNotNone(pending.confirmation_phrase)
        self.assertFalse(self.state._voice_approvable(pending))
        self.assertIn("Approve it on screen", self.told[-1]["text"])
        tasks.stop_task()
        settled(plan, ("cancelled",))
        wait_until(lambda: self.state.pending_plan is None)  # the question was withdrawn
        self.assertTrue(doomed.exists())

    def test_a_busy_console_makes_the_task_wait_its_turn(self):
        from jarvis.actions.engine import PendingPlan

        chat_plan = PendingPlan(id="chat", request="r", reply="Open Spotify?", actions=[{"name": "open_app", "arguments": {"name": "spotify"}, "destructive": False}])
        self.state.pending_plan = chat_plan
        brain = ScriptBrain({"Agenda": [{"call": {"name": "run_tests", "arguments": {"project": "Demo"}}}, {"done": "ok"}]})
        plan = self.start(brain, skill="desk check")
        wait_until(lambda: plan.status == "waiting")
        time.sleep(0.6)
        self.assertIs(self.state.pending_plan, chat_plan)  # the owner's own plan is never replaced
        self.assertIn("as soon as you're free", self.told[-1]["text"])
        self.state.cancel_plan("chat")
        wait_until(lambda: self.state.pending_plan is not None and self.state.pending_plan.id != "chat")
        self.state.approve_plan(self.state.pending_plan.id)
        settled(plan, ("done",))

    def test_a_trusted_level_one_action_runs_without_asking(self):
        brain = ScriptBrain({"Agenda": [{"call": {"name": "open_app", "arguments": {"name": "spotify"}}}, {"done": "ok"}]})
        with patch.object(tasks, "_trusted", return_value=True):
            plan = self.start(brain, skill="desk check")
            settled(plan, ("done",))
        self.assertEqual(self.executed, ["open_app"])
        self.assertIsNone(self.state.pending_plan)


class ScheduleTests(TaskTestCase):
    def test_schedule_list_and_delete_by_voice(self):
        when = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        reply = tasks.schedule_task("morning catch-up", when.isoformat(timespec="minutes"), "weekdays")
        self.assertIn("Scheduled Morning catch-up", reply)
        self.assertIn("Morning catch-up", tasks.list_task_schedules())
        self.assertIn("repeats weekdays", tasks.list_task_schedules())
        self.assertEqual(store.list_reminders(), "No pending reminders.")  # not a reminder
        self.assertIn("No pending reminder", store.cancel_reminder("morning catch-up"))
        self.assertIn("needs the project name", tasks.schedule_task("project check", when.isoformat()))
        self.assertIn("can't be scheduled", tasks.schedule_task("coding plan", when.isoformat()))
        self.assertIn("in the past", tasks.schedule_task("morning catch-up", "2020-01-01T09:00"))
        self.assertIn("Deleted schedule", tasks.cancel_task_schedule("the morning catch-up"))
        self.assertEqual(tasks.list_task_schedules(), "No tasks are scheduled.")

    def test_the_scheduler_starts_the_task_instead_of_reminding(self):
        due = datetime.now().astimezone() + timedelta(minutes=1)
        store.add(store.TASK_PREFIX + "Desk check", due, "daily")
        started, laptop, phone, voice = [], MagicMock(), MagicMock(), MagicMock()
        scheduler = ReminderScheduler(voice, notify_laptop=laptop, notify_phone=phone, on_task=started.append)
        scheduler._started_at = due - timedelta(minutes=5)
        delivered = scheduler.tick(due + timedelta(seconds=1))
        self.assertEqual(len(delivered), 1)
        self.assertEqual(started[0]["text"], "task: Desk check")
        laptop.assert_not_called(), phone.assert_not_called(), voice.assert_not_called()
        self.assertGreater(store.list_pending()[0]["due_dt"], due)  # a daily one moves on to tomorrow

    def test_a_scheduled_task_runs_and_waits_for_approval(self):
        brain = ScriptBrain({"Agenda": [{"call": {"name": "run_tests", "arguments": {"project": "Demo"}}}, {"done": "ok"}]})
        tasks.brain = brain
        offers = []
        tasks.offer = lambda approval: offers.append(approval) or True
        tasks.run_scheduled({"text": "task: Desk check", "missed": False})
        plan = next(iter(tasks._tasks.values()))
        self.assertEqual(plan.source, "schedule")
        wait_until(lambda: offers and self.told)  # the question is offered, then told (T41)
        self.assertEqual(plan.waiting_for, "approval")
        self.assertEqual(self.executed, [])  # waits instead of acting
        self.assertNotIn("push", self.told[-1])  # on the phone too
        offers[0].finish("cancelled", [])
        settled(plan, ("done",))
        tasks.run_scheduled({"text": "task: Nothing like this", "missed": False})
        self.assertIn("could not start", self.told[-1]["text"])


class AlertTests(unittest.TestCase):
    def test_progress_alerts_can_skip_the_phone_and_the_voice(self):
        from jarvis.web.server import JarvisState
        from tests.test_voice_mode import FakeBrowserLoop, FakePlanner, FakeSpeaker

        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        with patch("jarvis.reminders.notify.notify_laptop") as laptop, patch("jarvis.reminders.notify.notify_phone") as phone, \
                patch("jarvis.tools.proactive.is_muted", return_value=False), \
                patch("jarvis.web.server.quiet_hours_now", return_value=False):
            state.moodle_alert({"kind": "task", "title": "t", "text": "Step 1 of 3 done: a long result", "say": "Step one done.", "push": False})
            laptop.assert_not_called(), phone.assert_not_called()
            self.assertEqual(state.speaker.said[-1], "Step one done.")
            state.moodle_alert({"kind": "task", "title": "t", "text": "quiet one", "push": False, "speak": False})
            self.assertEqual(state.speaker.said[-1], "Step one done.")
            state.moodle_alert({"kind": "task", "title": "t", "text": "Task done", "say": "Done."})
            phone.assert_called_once()
        self.assertEqual(state.messages[-1]["text"], "Task done")

    def test_coding_plan_steps_stay_off_the_phone(self):
        from jarvis.tools import coding_plan

        told = []
        with patch.object(coding_plan, "announce", told.append):
            coding_plan._tell("Plan step done", "Step 1 of 2 done", push=False)
            coding_plan._tell("Plan finished", "Done")
        self.assertEqual(told[0]["push"], False)
        self.assertNotIn("push", told[1])


if __name__ == "__main__":
    unittest.main()
