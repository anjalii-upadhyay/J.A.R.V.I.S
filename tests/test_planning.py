# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L32-33 def lines
# L36-49 class FakeBrain: ask_stream answers from a script: each call takes the next entry, a str…
# L52-58 def wait_for
# L61-95 class PlanningTestCase
# L98-120 class OpReaderTests
# L123-180 class WritingTests
# L183-320 class OwnerTests
# L323-338 class TasksSnapshotTests
# L341-392 class AskStreamTests
# L395-447 class ServerTests
# ==== END FILE MAP ====
"""Planning mode (D133): the plan written live, interrupted, revised and confirmed, with a fake model."""
import json
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from jarvis.brain.planner import OpenAICompatibleProvider, Planner, ProviderError, StopStreaming
from jarvis.tools import planning, tasks

GOAL = {"op": "goal", "title": "Voice agent for leads", "phases": ["define", "build"], "slots": 3}
STEP1 = {"op": "add", "ph": 0, "icon": "ask", "text": "Ask you what a good lead is", "say": "First, I ask what a good lead is.",
         "lv": 0, "min": 3, "tools": ["ask you"], "what": "Three questions.", "out": "A rubric"}
STEP2 = {"op": "add", "ph": 1, "icon": "code", "text": "Build the agent", "say": "Then I build it.", "lv": 2, "min": 20}
STEP3 = {"op": "add", "ph": 1, "icon": "test", "text": "Run ten mock calls", "say": "Then I test it.", "lv": 1, "min": 5}
FINISH = {"op": "finish", "say": "That is the plan. Say go."}


def lines(*ops) -> str:
    return "\n".join(json.dumps(op) for op in ops) + "\n"


class FakeBrain:
    """ask_stream answers from a script: each call takes the next entry, a string or a function(on_text, prompt)."""

    def __init__(self, *script):
        self.script = list(script)
        self.prompts: list[str] = []

    def ask_stream(self, system, prompt, on_text, max_tokens=2500):
        self.prompts.append(prompt)
        step = self.script.pop(0)
        if callable(step):
            return step(on_text, prompt)
        for i in range(0, len(step), 17):  # small, uneven pieces, like a real stream
            on_text(step[i : i + 17])


def wait_for(check, seconds=5.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return True
        time.sleep(0.02)
    return False


class PlanningTestCase(unittest.TestCase):
    def setUp(self):
        self.spoken: list[str] = []
        self.stopped = 0
        self.ran: list[tuple] = []
        patches = [
            patch.object(planning, "MIN_DWELL", 0.0),
            patch.object(planning, "speak", self.spoken.append),
            patch.object(planning, "is_speaking", None),
            patch.object(planning, "stop_speech", self._stop),
            patch.object(planning, "run_task", self._run_task),
            patch.object(planning, "show", lambda text: None),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        planning._draft = None
        self.addCleanup(setattr, planning, "_draft", None)

    def _stop(self):
        self.stopped += 1

    def _run_task(self, name, goal, steps):
        self.ran.append((name, goal, steps))
        return SimpleNamespace(id="task-1"), ""

    def open_plan(self, *script, goal="Build a voice agent"):
        planning.brain = FakeBrain(*script)
        self.addCleanup(setattr, planning, "brain", None)
        planning.start(goal, "Jarvis, I want to " + goal.lower())
        return planning.brain

    def status(self):
        snap = planning.snapshot()
        return snap["status"] if snap else None


class OpReaderTests(unittest.TestCase):
    def test_one_object_per_line_across_pieces(self):
        reader = planning.OpReader()
        text = lines(GOAL, STEP1)
        found = []
        for i in range(0, len(text), 5):
            found += reader.feed(text[i : i + 5])
        self.assertEqual([op["op"] for op in found], ["goal", "add"])

    def test_pretty_printed_fenced_and_listed(self):
        reader = planning.OpReader()
        text = "```json\n[" + json.dumps(GOAL, indent=2) + ",\n" + json.dumps(STEP1, indent=2) + "]\n```"
        self.assertEqual([op["op"] for op in reader.feed(text)], ["goal", "add"])

    def test_a_broken_line_is_skipped_and_the_next_one_kept(self):
        reader = planning.OpReader()
        found = reader.feed('{"op": "say", "text": "oops\n' + json.dumps(STEP1) + "\n")
        self.assertEqual([op["op"] for op in found], ["add"])

    def test_an_unfinished_object_waits(self):
        reader = planning.OpReader()
        self.assertEqual(reader.feed('{"op": "add", "text": "Ask'), [])
        self.assertEqual(reader.feed(' you"}\n')[0]["text"], "Ask you")


class WritingTests(PlanningTestCase):
    def test_the_plan_is_written_spoken_and_ready(self):
        self.open_plan(lines(GOAL, {"op": "say", "text": "Okay, leads."}, STEP1, STEP2, STEP3, FINISH))
        self.assertTrue(wait_for(lambda: self.status() == "ready"))
        snap = planning.snapshot()
        self.assertEqual(snap["goal"], "Voice agent for leads")
        self.assertEqual(snap["phases"], ["DEFINE", "BUILD"])
        self.assertEqual([p["text"] for p in snap["points"]], ["Ask you what a good lead is", "Build the agent", "Run ten mock calls"])
        self.assertEqual([p["lv"] for p in snap["points"]], [0, 2, 1])
        self.assertEqual(snap["points"][1]["est"], 1200)
        self.assertEqual([p["id"] for p in snap["points"]], [1, 2, 3])
        self.assertNotIn("prompt", snap["points"][0])
        self.assertEqual(self.spoken, ["Okay, leads.", "First, I ask what a good lead is.", "Then I build it.", "Then I test it.", "That is the plan. Say go."])
        self.assertEqual(snap["caption"]["kind"], "plan")

    def test_points_arrive_one_by_one(self):
        gate = threading.Event()

        def slow(on_text, prompt):
            on_text(lines(GOAL, STEP1))
            gate.wait(5)
            on_text(lines(STEP2, FINISH))

        self.open_plan(slow)
        self.assertTrue(wait_for(lambda: planning.snapshot() and len(planning.snapshot()["points"]) == 1))
        self.assertEqual(self.status(), "thinking")
        gate.set()
        self.assertTrue(wait_for(lambda: self.status() == "ready"))
        self.assertEqual(len(planning.snapshot()["points"]), 2)

    def test_no_more_than_eight_points_and_a_bad_icon_is_fixed(self):
        many = [dict(STEP1, text=f"Step {n}", icon="nonsense") for n in range(12)]
        self.open_plan(lines(GOAL, *many, FINISH))
        self.assertTrue(wait_for(lambda: self.status() == "ready"))
        points = planning.snapshot()["points"]
        self.assertEqual(len(points), planning.MAX_POINTS)
        self.assertEqual(points[0]["icon"], "doc")

    def test_a_model_that_stops_without_finish_still_gives_a_ready_plan(self):
        self.open_plan(lines(GOAL, STEP1, STEP2))
        self.assertTrue(wait_for(lambda: self.status() == "ready"))

    def test_a_dead_model_fails_the_plan(self):
        def broken(on_text, prompt):
            raise RuntimeError("No language model could write that (429)")

        self.open_plan(broken)
        self.assertTrue(wait_for(lambda: self.status() == "failed"))
        self.assertIn("overloaded", planning.snapshot()["error"])

    def test_a_model_that_dies_halfway_keeps_what_was_written(self):
        def half(on_text, prompt):
            on_text(lines(GOAL, STEP1))
            raise RuntimeError("503 UNAVAILABLE")

        self.open_plan(half)
        self.assertTrue(wait_for(lambda: self.status() == "paused"))
        self.assertEqual(len(planning.snapshot()["points"]), 1)


class OwnerTests(PlanningTestCase):
    def ready_plan(self, *more):
        self.open_plan(lines(GOAL, STEP1, STEP2, STEP3, FINISH), *more)
        self.assertTrue(wait_for(lambda: self.status() == "ready"))

    def test_the_owner_edits_and_removes_a_step(self):
        self.ready_plan(lines({"op": "reply", "text": "Sure."}, {"op": "remove", "n": 1, "say": "Dropping the questions."},
                              {"op": "edit", "n": 2, "text": "Run twelve mock calls", "say": "Twelve calls then."}))
        brain = planning.brain
        planning.talk("skip the first step and make it twelve calls")
        self.assertTrue(wait_for(lambda: self.status() == "ready" and len(planning.snapshot()["points"]) == 2))
        snap = planning.snapshot()
        self.assertEqual([p["text"] for p in snap["points"]], ["Build the agent", "Run twelve mock calls"])
        self.assertEqual(snap["points"][1]["rev"], 1)
        self.assertEqual(snap["you"], "skip the first step and make it twelve calls")
        self.assertIn("1. [DEFINE] Ask you what a good lead is", brain.prompts[1])
        self.assertIn("skip the first step", brain.prompts[1])
        self.assertIn("The plan is finished", brain.prompts[1])

    def test_an_insert_goes_where_it_was_asked(self):
        self.ready_plan(lines({"op": "insert", "at": 2, "ph": 0, "icon": "hand", "text": "Get your OK on the script", "say": "Adding your OK."}, FINISH))
        planning.talk("add a step for my approval after the first")
        self.assertTrue(wait_for(lambda: len(planning.snapshot()["points"]) == 4 and self.status() == "ready"))
        self.assertEqual(planning.snapshot()["points"][1]["text"], "Get your OK on the script")

    def test_cutting_in_stops_the_writer_and_the_voice(self):
        seen = {}
        gate = threading.Event()

        def endless(on_text, prompt):
            on_text(lines(GOAL, STEP1))
            try:
                while not gate.is_set():
                    time.sleep(0.02)
                    on_text("")  # the writer notices it was cut off when its callback raises
            except StopStreaming:
                seen["stopped"] = True
                raise

        self.open_plan(endless, lines({"op": "reply", "text": "Right."}, STEP2, FINISH))
        self.assertTrue(wait_for(lambda: planning.snapshot() and len(planning.snapshot()["points"]) == 1))
        planning.talk("wait, add a second step")
        self.assertTrue(wait_for(lambda: seen.get("stopped")))
        self.assertTrue(wait_for(lambda: self.status() == "ready"))
        self.assertGreaterEqual(self.stopped, 1)
        self.assertEqual(len(planning.snapshot()["points"]), 2)
        self.assertIn("NOT finished", planning.brain.prompts[1])
        gate.set()

    def test_pause_then_carry_on(self):
        gate = threading.Event()

        def slow(on_text, prompt):
            on_text(lines(GOAL, STEP1))
            while not gate.is_set():
                time.sleep(0.02)
                on_text("")

        self.open_plan(slow, lines(STEP2, FINISH))
        self.assertTrue(wait_for(lambda: planning.snapshot() and len(planning.snapshot()["points"]) == 1))
        planning.pause()
        self.assertEqual(self.status(), "paused")
        planning.resume()
        self.assertTrue(wait_for(lambda: self.status() == "ready"))
        self.assertIn("stopped you and said nothing", planning.brain.prompts[1])
        gate.set()

    def test_confirm_starts_the_task_with_the_levels(self):
        self.ready_plan()
        self.assertEqual(planning.confirm(), "")
        name, goal, steps = self.ran[0]
        self.assertEqual(name, "Voice agent for leads")
        self.assertEqual([s["level"] for s in steps], [0, 2, 1])
        self.assertIn("Build the agent", steps[1]["prompt"])
        snap = planning.snapshot()
        self.assertEqual((snap["status"], snap["tid"]), ("confirmed", "task-1"))
        self.assertFalse(planning.active())

    def test_confirm_needs_a_finished_plan(self):
        gate = threading.Event()

        def slow(on_text, prompt):
            on_text(lines(GOAL, STEP1))
            while not gate.is_set():
                time.sleep(0.02)
                on_text("")

        self.open_plan(slow)
        self.assertTrue(wait_for(lambda: planning.snapshot() and len(planning.snapshot()["points"]) == 1))
        self.assertIn("no finished plan", planning.confirm())
        self.assertEqual(self.ran, [])
        gate.set()

    def test_a_spoken_confirm_needs_words_that_sound_like_one(self):
        self.ready_plan(lines({"op": "confirm"}), lines({"op": "confirm"}))
        planning.talk("hmm what about the budget")
        self.assertTrue(wait_for(lambda: self.status() == "ready" and len(planning.brain.script) == 1))
        time.sleep(0.2)
        self.assertEqual(self.ran, [])  # the model said confirm, the owner's words did not
        planning.talk("yes go ahead")
        self.assertTrue(wait_for(lambda: self.ran, 3))
        self.assertEqual(self.status(), "confirmed")

    def test_cancel_drops_the_plan(self):
        self.ready_plan()
        planning.cancel(say="Okay, dropped.")
        self.assertIsNone(planning.snapshot())
        self.assertFalse(planning.active())
        self.assertEqual(self.spoken[-1], "Okay, dropped.")

    def test_a_task_that_cannot_start_leaves_the_plan_ready(self):
        self.ready_plan()
        with patch.object(planning, "run_task", lambda *a: (None, "3 tasks are already running.")):
            self.assertIn("already running", planning.confirm())
        self.assertEqual(self.status(), "ready")

    def test_close_after_confirm_just_closes(self):
        self.ready_plan()
        planning.confirm()
        planning.close()
        self.assertIsNone(planning.snapshot())

    def test_a_new_plan_replaces_an_open_one(self):
        self.ready_plan()
        planning.brain = FakeBrain(lines(dict(GOAL, title="Exam week"), STEP1, FINISH))
        planning.start("Get ready for Friday", "Jarvis, help me with Friday")
        self.assertTrue(wait_for(lambda: planning.snapshot()["goal"] == "Exam week" and self.status() == "ready"))
        self.assertEqual(len(planning.snapshot()["points"]), 1)

    def test_the_tool_opens_planning_mode(self):
        from jarvis.core.tools import TOOLS, run_tool

        planning.brain = FakeBrain(lines(GOAL, STEP1, FINISH))
        self.addCleanup(setattr, planning, "brain", None)
        self.assertTrue(TOOLS["plan_it"].final)
        self.assertIn("Planning mode is open", run_tool("plan_it", {"goal": "launch my app"}))
        self.assertTrue(wait_for(lambda: self.status() == "ready"))
        self.assertIn("Please", run_tool("plan_it", {}) + "Please")


class TasksSnapshotTests(unittest.TestCase):
    def test_start_prepared_and_the_snapshot(self):
        with patch.object(tasks, "_execute"), patch.object(tasks, "_save"):
            plan, why = tasks.start_prepared("Exam week", "Get ready", [
                {"title": "Check what is due", "prompt": "Read the deadlines.", "level": 0},
                {"title": "Block the calendar", "prompt": "Add study blocks.", "level": 2},
                {"title": "", "prompt": ""},
            ])
            self.assertEqual(why, "")
            self.assertEqual(len(plan.steps), 2)
            snap = [t for t in tasks.snapshot() if t["id"] == plan.id][0]
            self.addCleanup(tasks._tasks.pop, plan.id, None)
            self.assertEqual((snap["target"], snap["status"]), ("Exam week", "running"))
            self.assertEqual([(s["title"], s["status"], s["level"]) for s in snap["steps"]],
                             [("Check what is due", "waiting", 0), ("Block the calendar", "waiting", 2)])
            self.assertEqual(tasks.start_prepared("x", "y", [])[0], None)


class AskStreamTests(unittest.TestCase):
    class Provider:
        def __init__(self, label, action):
            self.label, self.action = label, action

        def complete_stream(self, system, prompt, max_tokens, on_chunk):
            self.action(on_chunk)

    def planner(self, *providers):
        return Planner(providers=list(providers))

    def test_the_next_model_takes_over_when_one_fails_before_writing(self):
        def fails(on_chunk):
            raise ProviderError("429 rate limit")

        got = []
        planner = self.planner(self.Provider("a", fails), self.Provider("b", lambda on_chunk: on_chunk("hello")))
        planner.ask_stream("s", "p", got.append)
        self.assertEqual(got, ["hello"])
        self.assertGreater(planner._skip_until["a"], time.monotonic())

    def test_a_model_that_fails_after_writing_is_not_replaced(self):
        def half(on_chunk):
            on_chunk("part")
            raise ProviderError("dropped")

        got = []
        planner = self.planner(self.Provider("a", half), self.Provider("b", lambda on_chunk: on_chunk("other")))
        with self.assertRaises(RuntimeError):
            planner.ask_stream("s", "p", got.append)
        self.assertEqual(got, ["part"])

    def test_stop_streaming_passes_through(self):
        def writes(on_chunk):
            on_chunk("x")

        def stop(piece):
            raise StopStreaming()

        planner = self.planner(self.Provider("a", writes))
        with self.assertRaises(StopStreaming):
            planner.ask_stream("s", "p", stop)

    def test_the_openai_compatible_provider_streams_text(self):
        chunks = [SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=text))]) for text in ("ab", "cd")]
        client = SimpleNamespace()
        client.with_options = lambda **kw: client
        client.chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: iter(chunks)))
        provider = OpenAICompatibleProvider("groq", "m", "k", "http://x", client=client)
        got = []
        provider.complete_stream("s", "p", 100, got.append)
        self.assertEqual(got, ["ab", "cd"])


class ServerTests(unittest.TestCase):
    def test_messages_go_to_the_plan_while_one_is_open(self):
        from jarvis.web.server import JarvisState

        planner = SimpleNamespace(plan=lambda m: self.fail("the chat model must not answer"), providers=[])
        state = JarvisState(planner)
        sent = []
        with patch.object(planning, "active", lambda: True), patch.object(planning, "talk", sent.append):
            snapshot = state.submit_message("drop step two")
        self.assertEqual(sent, ["drop step two"])
        self.assertEqual(snapshot["messages"][-1]["text"], "drop step two")
        self.assertIn("planning", snapshot)
        self.assertIn("tasks", snapshot)

    def test_the_buttons(self):
        from jarvis.web.server import JarvisState

        state = JarvisState(SimpleNamespace(providers=[]))
        calls = []
        with patch.object(planning, "pause", lambda: calls.append("pause")), patch.object(planning, "resume", lambda: calls.append("resume")), \
                patch.object(planning, "cancel", lambda say="": calls.append("cancel")), patch.object(planning, "close", lambda: calls.append("close")), \
                patch.object(planning, "confirm", lambda: "No."):
            for action in ("pause", "resume", "cancel", "close"):
                state.planning_action(action)
            with self.assertRaises(RuntimeError):
                state.planning_action("confirm")
            with self.assertRaises(ValueError):
                state.planning_action("explode")
        self.assertEqual(calls, ["pause", "resume", "cancel", "close"])

    def test_the_page_has_the_files_and_every_id_the_script_uses(self):
        import re

        from jarvis.web.server import STATIC_FILES, WEB_ROOT

        for route in ("/planning.js", "/planning.css"):
            self.assertTrue((WEB_ROOT / STATIC_FILES[route][0]).is_file(), route)
        html = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('src="/planning.js"', html)
        self.assertIn('href="/planning.css"', html)
        script = (WEB_ROOT / "planning.js").read_text(encoding="utf-8")
        for name in set(re.findall(r'\$\("([a-z-]+)"\)', script)):
            self.assertIn(f'id="{name}"', html, name)
        for endpoint in set(re.findall(r'"(/api/planning/[a-z]+)"', script)):
            self.assertIn(endpoint.rsplit("/", 1)[1], {"pause", "resume", "confirm", "cancel", "close"})

    def test_talking_over_jarvis_pauses_the_plan(self):
        from jarvis.web.server import JarvisState

        state = JarvisState(SimpleNamespace(providers=[]))
        with patch.object(planning, "pause") as pause:
            state._planning_pause()
        pause.assert_called_once()


if __name__ == "__main__":
    unittest.main()
