# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L28-37 class FakeBrain
# L40-46 def wait_for
# L49-64 class PlaybackWordsTests
# L67-85 class LessonCodeTests
# L88-212 class CourseFlowTests
# L215-226 class DrawnLessonsTests: D167: drawn 2D lessons for any topic, written while the outline is on s…
# L229-272 class WritingAheadTests
# L275-310 class SideBySideTests: Live 2026-12-10: lesson two only started after lesson one (6 minutes wi…
# L313-353 class ConfusionCarryOverTests: D168: what was unclear in one lesson is cleared up before the next one.
# L356-390 class AskingForLearningModeTests: Live 2026-12-10: "teach me topic 6 ... / no, teach me using learning mo…
# L393-413 class PlanningHandsOverACourseTests
# ==== END FILE MAP ====
"""Teaching mode (D160): playback words, lesson code checks, the course flow, and Planning mode handing a course over."""

import tempfile
import time
import threading
import unittest
from pathlib import Path
from unittest import mock

from jarvis.tools import planning, teaching

EXAMPLE = teaching.EXAMPLE.read_text(encoding="utf-8")


class FakeBrain:
    providers: list = []

    def __init__(self, answer=None):
        self.answer = answer or {"answer": "A rack is a frame that holds many servers.", "park": False}
        self.asked = []

    def ask_json(self, system, prompt, max_tokens=400):
        self.asked.append(prompt)
        return dict(self.answer)


def wait_for(check, limit=5.0):
    began = time.monotonic()
    while time.monotonic() - began < limit:
        if check():
            return True
        time.sleep(0.02)
    return False


class PlaybackWordsTests(unittest.TestCase):
    def test_moves(self):
        cases = {
            "pause": {"kind": "pause"}, "hold on": {"kind": "pause"}, "Jarvis, carry on": {"kind": "play"},
            "resume": {"kind": "play"}, "go back 20 seconds": {"kind": "seek", "by": -20},
            "rewind": {"kind": "seek", "by": -10}, "skip ahead thirty seconds": {"kind": "seek", "by": 30},
            "forward": {"kind": "seek", "by": 10}, "start over": {"kind": "restart"},
        }
        for words, expected in cases.items():
            with self.subTest(words=words):
                self.assertEqual(teaching.playback_command(words), expected)

    def test_questions_are_not_commands(self):
        for words in ["why did it go back to the switch?", "what is a rack", "how does the disk keep data when the power stops working"]:
            with self.subTest(words=words):
                self.assertIsNone(teaching.playback_command(words))


class LessonCodeTests(unittest.TestCase):
    def test_extract_from_fenced_answer(self):
        code = teaching.extract_code("Here you go:\n```js\n" + EXAMPLE + "\n```\nEnjoy.")
        self.assertTrue(code.startswith("const LESSON"))
        self.assertNotIn("Enjoy", code)

    def test_example_passes(self):
        self.assertEqual(teaching.check_code(EXAMPLE), "")

    def test_reaching_outside_the_stage_is_refused(self):
        bad = EXAMPLE.replace("k.setScreen('blank');", "k.setScreen('blank'); fetch('http://x');")
        self.assertIn("fetch", teaching.check_code(bad))

    def test_words_inside_strings_are_fine(self):
        ok = EXAMPLE.replace("'your laptop'", "'fetch the page'")
        self.assertEqual(teaching.check_code(ok), "")

    def test_not_a_lesson(self):
        self.assertTrue(teaching.check_code("console.log('hi')"))


class CourseFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patches = [
            mock.patch.object(teaching, "COURSES", Path(self.tmp.name)),
            mock.patch.object(teaching, "brain", FakeBrain()),
            mock.patch.object(teaching, "_ask_code", lambda system, prompt: "```js\n" + EXAMPLE + "\n```"),
            mock.patch.object(teaching, "speak", None),
            mock.patch.object(teaching, "is_speaking", None),
            mock.patch.object(teaching, "stop_speech", None),
        ]
        for p in self.patches:
            p.start()
        teaching._course = teaching._offer = None
        teaching._prewritten.clear(); teaching._prewriting.clear()

    def tearDown(self):
        for thread in threading.enumerate():  # a lesson still being written saves into the temporary folder
            if thread.name.startswith("Jarvis lesson") and thread is not threading.current_thread():
                thread.join(timeout=10)
        teaching._course = teaching._offer = None
        teaching._prewritten.clear(); teaching._prewriting.clear()
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def begin(self):
        lessons = [{"title": "A server and what is inside", "module": 0, "what": "open a server", "terms": "CPU, RAM"},
                   {"title": "How data travels", "module": 0}, {"title": "HTTPS", "module": 1}]
        self.assertEqual(teaching.begin("How websites stay safe", "teach me how websites stay safe", ["BASICS", "SECURITY"], lessons, "b"), "")
        self.assertTrue(wait_for(lambda: teaching.snapshot()["status"] == "playing"))

    def test_first_lesson_is_written_and_the_next_prefetched(self):
        self.begin()
        snap = teaching.snapshot()
        self.assertTrue(snap["lesson"]["ready"])
        self.assertIn("const LESSON", teaching.lesson_code(0))
        self.assertTrue(wait_for(lambda: teaching._course.lessons[1]["status"] == "ready"))
        self.assertTrue(list(Path(self.tmp.name).glob("*.json")))

    def test_playback_words_become_commands(self):
        self.begin()
        teaching.talk("pause")
        self.assertEqual(teaching.snapshot()["cmd"]["kind"], "pause")
        self.assertEqual(teaching.snapshot()["status"], "paused")
        teaching.talk("go back 20 seconds")
        snap = teaching.snapshot()
        self.assertEqual((snap["cmd"]["kind"], snap["cmd"]["by"]), ("seek", -20))
        self.assertEqual(snap["status"], "playing")

    def test_a_question_is_answered_and_the_lesson_carries_on(self):
        self.begin()
        teaching.talk("what is a rack?")
        self.assertTrue(wait_for(lambda: teaching.snapshot()["cmd"]["kind"] == "play"))
        snap = teaching.snapshot()
        self.assertEqual(snap["status"], "playing")
        self.assertIn("rack", snap["caption"]["text"])
        self.assertEqual(snap["parked"], [])

    def test_a_later_question_is_parked(self):
        self.begin()
        teaching.brain.answer = {"answer": "Short version: they guess passwords. More in module 2.", "park": True, "module": 2}
        teaching.talk("how do hackers get in?")
        self.assertTrue(wait_for(lambda: teaching.snapshot()["parked"]))
        self.assertEqual(teaching.snapshot()["parked"][0]["module"], 2)

    def test_end_check_in_quiz_and_next_lesson(self):
        self.begin()
        teaching.ended()
        self.assertEqual(teaching.snapshot()["status"], "settled")
        teaching.talk("yes")
        self.assertEqual(teaching.snapshot()["cmd"]["kind"], "quiz")
        teaching.finish_lesson(2, 2)
        snap = teaching.snapshot()
        self.assertEqual(snap["cur"], 1)
        self.assertEqual(snap["lessons"][0]["status"], "done")
        self.assertEqual(snap["lessons"][0]["score"], [2, 2])

    def test_not_quite_replays_simpler(self):
        self.begin()
        teaching.set_level("p")
        teaching.ended()
        teaching.talk("not quite")
        self.assertTrue(wait_for(lambda: teaching.snapshot()["cmd"]["kind"] == "restart"))
        self.assertEqual(teaching.snapshot()["level"], "i")

    def test_stage_error_rewrites_the_lesson(self):
        self.begin()
        teaching.stage_error("beat 3: k.router is undefined")
        self.assertTrue(wait_for(lambda: teaching.snapshot()["status"] == "playing"))
        self.assertEqual(teaching._course.lessons[0]["attempts"], 2)

    def test_closing_saves_and_carry_on_reopens(self):
        self.begin()
        teaching.ended()
        teaching.finish_lesson(1, 2)
        teaching.close()
        self.assertIsNone(teaching.snapshot())
        with mock.patch.object(teaching.tool_registry, "current_message", "carry on with my course"):
            said = teaching.teach_me("")
        self.assertIn("lesson 2", said)
        self.assertIn("learning mode?", said)  # it asks before the lesson takes the screen (D166)
        self.assertIsNone(teaching.snapshot())
        self.assertIsNone(teaching.offer_reply("what's the weather"))  # something else: the question lapses
        with mock.patch.object(teaching.tool_registry, "current_message", "carry on with my course"):
            teaching.teach_me("")
        self.assertIn("learning mode", teaching.offer_reply("no, just tell me"))
        self.assertIsNone(teaching.snapshot())
        with mock.patch.object(teaching.tool_registry, "current_message", "carry on with my course"):
            teaching.teach_me("")
        self.assertIn("lesson 2", teaching.offer_reply("yes please"))
        self.assertEqual(teaching.snapshot()["cur"], 1)

    def test_saying_learning_mode_opens_without_asking(self):
        self.begin()
        teaching.close()
        with mock.patch.object(teaching.tool_registry, "current_message", "learning mode"):
            said = teaching.teach_me("")
        self.assertNotIn("?", said)
        self.assertIsNotNone(teaching.snapshot())

    def test_back_to_console_by_voice(self):
        self.begin()
        teaching.talk("back to the console")
        self.assertIsNone(teaching.snapshot())


class DrawnLessonsTests(unittest.TestCase):
    """D167: drawn 2D lessons for any topic, written while the outline is on screen and ahead through the course."""

    def test_the_writer_gets_the_2d_guide_and_example(self):
        system = teaching._system()
        self.assertIn("view: '2d'", system)
        self.assertIn("S.chart", system)
        self.assertIn("ONE CONCRETE SCENARIO IN EVERY LESSON", system)  # D169
        self.assertIn(teaching.EXAMPLE_2D.read_text(encoding="utf-8")[:200], system)

    def test_the_2d_example_passes_the_check_even_with_arrows_and_symbols(self):
        self.assertEqual(teaching.check_code(teaching.EXAMPLE_2D.read_text(encoding="utf-8")), "")


class WritingAheadTests(CourseFlowTests.__bases__[0]):
    LESSONS = [{"title": "What a neuron does", "module": 0, "what": "weights and a sum"}, {"title": "Layers", "module": 0, "what": "stacked neurons"},
               {"title": "Training", "module": 1, "what": "loss and backprop"}]

    def setUp(self):
        CourseFlowTests.setUp(self)
        self.calls = []
        lesson = "```js\n" + EXAMPLE + "\n```"
        self.patches.append(mock.patch.object(teaching, "_ask_code", lambda system, prompt: (self.calls.append(prompt), lesson)[1]))
        self.patches[-1].start()

    def tearDown(self):
        CourseFlowTests.tearDown(self)

    def test_lessons_written_during_planning_play_as_soon_as_the_course_starts(self):
        teaching.prewrite("Neural networks", "teach me neural networks", ["BASICS", "TRAINING"], self.LESSONS, "b")
        self.assertTrue(wait_for(lambda: len(teaching._prewritten) == teaching.PREWRITE_AHEAD))
        written = len(self.calls)
        self.assertEqual(teaching.begin("Neural networks", "teach me neural networks", ["BASICS", "TRAINING"], self.LESSONS, "b"), "")
        self.assertEqual(teaching.snapshot()["status"], "playing")  # no waiting for lesson one
        time.sleep(0.2)
        self.assertEqual(len(self.calls), written)  # lessons one and two are written; three waits (D168)
        teaching.finish_lesson(2, 2)
        self.assertTrue(wait_for(lambda: teaching._course.lessons[2]["status"] == "ready"))
        self.assertEqual(len(self.calls) - written, 1)

    def test_a_lesson_changed_after_planning_is_written_again(self):
        teaching.prewrite("Neural networks", "goal", ["BASICS"], self.LESSONS, "b")
        self.assertTrue(wait_for(lambda: len(teaching._prewritten) == teaching.PREWRITE_AHEAD))
        changed = [{**self.LESSONS[0], "what": "weights, a sum and an activation"}, *self.LESSONS[1:]]
        written = len(self.calls)
        teaching.begin("Neural networks", "goal", ["BASICS"], changed, "b")
        self.assertTrue(wait_for(lambda: teaching._course.lessons[0]["status"] == "ready"))
        time.sleep(0.2)
        self.assertEqual(len(self.calls) - written, 1)  # only the changed lesson one

    def test_only_the_next_lesson_is_written_ahead(self):
        teaching.begin("Neural networks", "goal", ["BASICS"], self.LESSONS, "b")
        self.assertTrue(wait_for(lambda: teaching._course.lessons[1]["status"] == "ready"))
        time.sleep(0.2)
        self.assertEqual(teaching._course.lessons[2]["status"], "todo")
        teaching.finish_lesson(2, 2)  # lesson two plays, lesson three is written meanwhile
        self.assertTrue(wait_for(lambda: teaching._course.lessons[2]["status"] == "ready"))
        self.assertEqual(len(self.calls), 3)


class SideBySideTests(CourseFlowTests.__bases__[0]):
    """Live 2026-12-10: lesson two only started after lesson one (6 minutes with Gemini busy), so I waited after lesson one."""
    LESSONS = WritingAheadTests.LESSONS
    setUp = CourseFlowTests.setUp
    tearDown = CourseFlowTests.tearDown

    def slow_writer(self):
        self.started = []
        lesson = "```js\n" + EXAMPLE + "\n```"

        def write(system, prompt):
            self.started.append(time.monotonic())
            time.sleep(0.5)
            return lesson
        return mock.patch.object(teaching, "_ask_code", write)

    def test_planning_writes_the_first_two_lessons_at_once(self):
        with self.slow_writer():
            teaching.prewrite("Neural networks", "goal", ["BASICS"], self.LESSONS, "b")
            self.assertTrue(wait_for(lambda: len(self.started) == 2, 0.4))
            self.assertTrue(wait_for(lambda: len(teaching._prewritten) == 2))

    def test_a_course_with_nothing_written_writes_the_lesson_and_the_next_at_once(self):
        with self.slow_writer():
            teaching.begin("Neural networks", "goal", ["BASICS"], self.LESSONS, "b")
            self.assertTrue(wait_for(lambda: len(self.started) == 2, 0.4))
            self.assertTrue(wait_for(lambda: teaching._course.lessons[1]["status"] == "ready"))
            self.assertEqual(teaching._course.lessons[2]["status"], "todo")


    def test_a_lesson_finished_by_planning_after_the_course_began_moves_the_writing_on(self):
        with self.slow_writer():
            teaching.prewrite("Neural networks", "goal", ["BASICS"], self.LESSONS, "b")
            teaching.begin("Neural networks", "goal", ["BASICS"], self.LESSONS, "b")
            teaching.finish_lesson(None)  # skipped on to lesson two while it is still being written: lesson three is due
            self.assertTrue(wait_for(lambda: teaching._course.lessons[2]["status"] == "ready"))


class ConfusionCarryOverTests(CourseFlowTests.__bases__[0]):
    """D168: what was unclear in one lesson is cleared up before the next one."""
    LESSONS = WritingAheadTests.LESSONS
    setUp = WritingAheadTests.setUp
    tearDown = WritingAheadTests.tearDown

    def test_unclear_points_get_a_spoken_recap_before_the_next_lesson(self):
        teaching.brain.answer = {"answer": "A weight says how much an input matters.", "park": False, "say": "Picture a volume knob on each input."}
        teaching.begin("Neural networks", "goal", ["BASICS"], self.LESSONS, "b")
        self.assertTrue(wait_for(lambda: teaching._course.lessons[1]["status"] == "ready"))
        teaching.talk("what is a weight?")
        self.assertTrue(wait_for(lambda: teaching.snapshot()["status"] == "playing"))
        teaching.ended()
        teaching.finish_lesson(1, 2, ["What does the sum add up?"])
        points = teaching._course.lessons[0]["confusions"]
        self.assertTrue(any("weight" in p for p in points) and any("sum" in p for p in points))
        self.assertTrue(wait_for(lambda: teaching.snapshot()["status"] == "playing"))
        self.assertIn("Unclear points", teaching.brain.asked[-1])
        self.assertEqual(teaching.snapshot()["cur"], 1)

    def test_a_lesson_written_after_the_confusion_opens_with_it(self):
        teaching.begin("Neural networks", "goal", ["BASICS"], self.LESSONS, "b")
        self.assertTrue(wait_for(lambda: teaching._course.lessons[1]["status"] == "ready"))
        teaching._confused(teaching._course.lessons[1], "asked: why stack layers at all?")
        teaching.finish_lesson(2, 2)
        self.assertTrue(wait_for(lambda: teaching._course.lessons[2]["status"] == "ready"))
        self.assertIn("why stack layers", self.calls[-1])
        asked = len(teaching.brain.asked)
        teaching.finish_lesson(2, 2)
        self.assertEqual(teaching.snapshot()["status"], "playing")  # already covered inside lesson three: no recap
        self.assertEqual(len(teaching.brain.asked), asked)

    def test_talking_over_the_recap_starts_the_lesson(self):
        teaching.begin("Neural networks", "goal", ["BASICS"], self.LESSONS, "b")
        self.assertTrue(wait_for(lambda: teaching._course.lessons[1]["status"] == "ready"))
        with mock.patch.object(teaching, "_recap", lambda *a: None):
            teaching.replay()
            teaching.finish_lesson(0, 2)
            self.assertEqual(teaching.snapshot()["status"], "recap")
            teaching.talk("okay")
        self.assertEqual(teaching.snapshot()["status"], "playing")


class AskingForLearningModeTests(CourseFlowTests.__bases__[0]):
    """Live 2026-12-10: "teach me topic 6 ... / no, teach me using learning mode" got "Let's dive in" and nothing opened."""
    setUp = CourseFlowTests.setUp
    tearDown = CourseFlowTests.tearDown
    begin = CourseFlowTests.begin

    def test_topic_numbers(self):
        self.assertEqual(teaching._lesson_number("Jarvis teach me topic 6 from this plan"), 6)
        self.assertEqual(teaching._lesson_number("start lesson six"), 6)
        self.assertEqual(teaching._lesson_number("teach me using learning mode"), 0)

    def test_naming_learning_mode_opens_the_course_at_the_topic_asked_before(self):
        self.begin()
        teaching.close()
        with mock.patch.object(teaching.tool_registry, "recent_owner_messages", ("teach me topic 3 from my web plan", "yes try now")):
            said = teaching.offer_reply("no teach me using learning mode")
        self.assertIn("lesson 3", said)
        self.assertEqual(teaching.snapshot()["cur"], 2)

    def test_questions_and_refusals_about_learning_mode_go_to_the_model(self):
        self.begin()
        teaching.close()
        with mock.patch.object(teaching.tool_registry, "recent_owner_messages", ()):
            self.assertIsNone(teaching.offer_reply("what is learning mode?"))
            self.assertIsNone(teaching.offer_reply("don't use learning mode, just tell me"))
        self.assertIsNone(teaching.snapshot())

    def test_teach_me_jumps_to_a_lesson_number(self):
        self.begin()
        teaching.close()
        with mock.patch.object(teaching.tool_registry, "current_message", "carry on with my course, lesson 3"):
            said = teaching.teach_me("", 3)
        self.assertIn("lesson 3", said)
        self.assertIn("lesson 3", teaching.offer_reply("yes"))
        self.assertEqual(teaching.snapshot()["cur"], 2)


class PlanningHandsOverACourseTests(unittest.TestCase):
    def test_confirmed_course_goes_to_the_teacher(self):
        d = planning.Draft("websites", "teach me websites", kind="course")
        d.title, d.phases, d.level, d.finished, d.status = "How websites work", ["BASICS"], "i", True, "ready"
        d.points = [{"id": 1, "ph": 0, "icon": "search", "text": "A server inside", "lv": 0, "est": 240, "tools": [],
                     "what": "open a server", "out": "new terms: CPU, RAM", "rev": 0}]
        with mock.patch.object(planning, "_draft", d), mock.patch.object(teaching, "begin", return_value="") as begin:
            self.assertEqual(planning.confirm(), "")
            self.assertIsNone(planning._draft)
        title, goal, modules, lessons, level = begin.call_args.args
        self.assertEqual((title, modules, level), ("How websites work", ["BASICS"], "i"))
        self.assertEqual(lessons[0]["title"], "A server inside")

    def test_course_snapshot_says_what_it_is(self):
        d = planning.Draft("websites", "", kind="course")
        with mock.patch.object(planning, "_draft", d):
            self.assertEqual(planning.snapshot()["kind"], "course")

    def test_course_uses_its_own_instructions(self):
        d = planning.Draft("websites", "", kind="course")
        self.assertIn("Course topic", planning._prompt(d, None))


if __name__ == "__main__":
    unittest.main()
