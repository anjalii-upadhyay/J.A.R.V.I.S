# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L45-46 def event
# L49-51 def frame
# L54-72 class FakeRecognizer: Returns the events it is told to; its status carries 21 points.
# L75-84 class FakeCamera
# L87-96 class FakeEngine
# L99-141 class GestureTestCase
# L144-220 class ActionTests
# L223-279 class AnswerTests
# L282-414 class ModeTests
# L420-431 class FakeFaceModels: YuNet + SFace stand-ins: the "picture" is a list of (box, who) pairs.
# L434-449 class RecordingRecognizer: Keeps the frames it was fed; its points are those of the first hand in…
# L452-613 class OwnerGateTests: Only the owner's hand (D129): the gate in the runtime, face learning, f…
# L616-638 class FakeSocket: Collects what serve_websocket sends; the connection ends when `done` is…
# L641-666 class SocketTests
# L669-699 class ApiTests
# L706-733 class ConsoleInFrontTests: D138: the owner watches Jarvis's console while swiping; the swipe must…
# ==== END FILE MAP ====
"""Hand gestures, the runtime and server wiring (D127, docs/gestures.md part 2).

Everything Windows or camera related is a fake: no camera is opened, MediaPipe is never called, no key is pressed.
"""

import json
import os
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from jarvis.actions.engine import PendingPlan
from jarvis.core import activity
from jarvis.core import tools as tool_registry
from jarvis.vision import faceprint, gestures
from jarvis.vision.gestures import CameraError, GestureRuntime
from jarvis.web.server import JarvisState, serve_websocket
from tests.test_phone_voice import FakeBrowserLoop, FakePlanner, FakeSpeaker, WebTestCase, wait_until

SNAPSHOT_KEYS = {"on", "reason", "fps", "latency_ms", "app", "phase", "gesture", "progress", "check", "hand", "sure", "log",
                 "owner", "face"}


def event(kind, value=None):
    return SimpleNamespace(kind=kind, value=value, t=0.0, confidence=1.0)


def frame(score=0.93):
    hand = SimpleNamespace(handedness="Right", score=score, points=[(0.5, 0.5, 0.0)] * 21, label=None, label_score=0.0)
    return SimpleNamespace(t=time.monotonic(), hands=[hand], mouth=None, face_width=0.0, typing=False)


class FakeRecognizer:
    """Returns the events it is told to; its status carries 21 points."""

    def __init__(self):
        self.events = []
        self.fed = 0

    def feed(self, _frame):
        self.fed += 1
        out, self.events = self.events, []
        return out

    def status(self):
        points = [[0.5, 0.5]] * 21
        return {"phase": "checking", "gesture": "Open palm", "progress": 0.43, "check": "Held steady",
                "hand": "Right", "points": points, "raw": points}

    def reset(self):
        pass


class FakeCamera:
    def __init__(self):
        self.released = threading.Event()

    def read(self):
        time.sleep(0.005)
        return True, object()

    def release(self):
        self.released.set()


class FakeEngine:
    def __init__(self, runtime):
        self.runtime = runtime
        self.closed = False

    def submit(self, image, captured):
        pass

    def close(self):
        self.closed = True


class GestureTestCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"JARVIS_HOME": self.temp.name})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.temp.cleanup)
        self.speaker = FakeSpeaker()
        self.state = JarvisState(FakePlanner(), FakeBrowserLoop(), self.speaker)
        self.keys = []
        self.app = "chrome.exe"
        self.battery = False  # plugged in
        self.cameras = []
        self.recognizer = FakeRecognizer()
        self.runtime = self.make_runtime()
        self.state.gestures = self.runtime
        self.addCleanup(self.runtime.stop)

    def make_runtime(self, camera=None):
        def open_camera():
            if camera is not None:
                return camera()
            made = FakeCamera()
            self.cameras.append(made)
            return made

        return GestureRuntime(
            self.state, recognizer_factory=lambda: self.recognizer, camera=open_camera, engine_factory=FakeEngine,
            keys=self.keys.append, foreground=lambda: self.app[:-4] if self.app.endswith(".exe") else self.app,
            battery=lambda: self.battery, last_input=lambda: None, tick=lambda: 0, background=False,
            face_models=FakeFaceModels, mirror=lambda image: image)

    def turn_on(self):
        self.runtime.start(wait=2.0)
        self.assertTrue(self.runtime.on)

    def gesture(self, kind, value=None):
        self.recognizer.events = [event(kind, value)]
        self.runtime.process(frame())

    def logged(self):
        return [row for row in activity.activity_since(__import__("datetime").datetime(2000, 1, 1))
                if row["source"] == "gesture"]


class ActionTests(GestureTestCase):
    def test_two_finger_swipe_changes_tabs(self):
        self.turn_on()
        self.gesture("tab_swipe", "right")
        self.gesture("tab_swipe", "left")
        self.assertEqual(self.keys, [("ctrl", "tab"), ("ctrl", "shift", "tab")])
        shown = self.runtime.snapshot()
        self.assertEqual(shown["app"], "Chrome")
        self.assertEqual(shown["log"][0]["text"], "Two-finger swipe right → Next tab · Chrome")
        self.assertRegex(shown["log"][0]["at"], r"^\d\d:\d\d:\d\d$")

    def test_four_finger_swipe_switches_windows(self):  # D141
        self.turn_on()
        self.gesture("desktop_swipe", "right")
        self.gesture("desktop_swipe", "left")
        self.assertEqual(self.keys, [("alt", "tab"), ("alt", "shift", "tab")])
        self.assertEqual(self.runtime.snapshot()["log"][0]["text"], "Four-finger swipe right → Next window")

    def test_pinch_and_throw_switches_desktops(self):  # D141
        self.turn_on()
        self.gesture("throw", "right")
        self.gesture("throw", "left")
        self.assertEqual(self.keys, [("ctrl", "win", "right"), ("ctrl", "win", "left")])
        self.assertEqual(self.runtime.snapshot()["log"][0]["text"], "Pinch and throw right → Next desktop")

    def test_hand_down_shows_the_desktop(self):
        self.turn_on()
        self.gesture("show_desktop")
        self.assertEqual(self.keys, [("win", "d")])
        self.assertIn("gesture_show_desktop", [row["name"] for row in self.logged()])

    def test_open_palm_stops_only_while_jarvis_talks(self):
        from jarvis.vision.recognizer import Recognizer

        self.recognizer = Recognizer()  # the runtime's factory hands out self.recognizer
        self.turn_on()
        self.runtime.process(frame())
        self.assertFalse(self.recognizer.stop_armed)  # quiet: a raised palm does nothing
        with patch.object(self.speaker, "is_busy", return_value=True, create=True):
            self.runtime.process(frame())
            self.assertTrue(self.recognizer.stop_armed)

    def test_every_action_is_in_the_activity_log(self):
        self.turn_on()
        self.gesture("tab_swipe", "right")
        names = [row["name"] for row in self.logged()]
        self.assertIn("gesture_mode", names)
        self.assertIn("gesture_next_tab", names)

    def test_stop_is_the_same_as_a_spoken_stop(self):
        self.turn_on()
        busy = patch.object(self.speaker, "is_busy", return_value=True, create=True)
        busy.start()
        self.addCleanup(busy.stop)
        self.state.messages.append({"speaker": "Jarvis", "text": "Here is a long story about"})
        before = self.speaker.generation
        self.gesture("stop")
        self.assertEqual(self.speaker.generation, before + 1)
        self.assertEqual(self.state._cut_reply, "Here is a long story about")

    def test_wake_and_sleep(self):
        self.turn_on()
        self.state.voice_mode, self.state.wake_word, self.state.asleep = True, True, False
        self.gesture("sleep")
        self.assertTrue(self.state.asleep)
        self.gesture("wake")
        self.assertFalse(self.state.asleep)

    def test_sleep_without_voice_mode_is_logged_not_raised(self):
        self.turn_on()
        self.gesture("sleep")
        self.assertIn("not done", self.logged()[-1]["result"])

    def test_nothing_happens_while_off(self):
        self.recognizer.events = [event("tab_swipe", "right")]
        self.assertEqual(self.runtime.process(frame()), [])
        self.assertEqual(self.keys, [])


class AnswerTests(GestureTestCase):
    def setUp(self):
        super().setUp()
        self.sent = []
        self.state.submit_message = lambda text, speaker="You", **_: self.sent.append((text, speaker))
        self.turn_on()

    def test_no_question_open_means_no_answer(self):
        self.state.messages.append({"speaker": "Jarvis", "text": "Done."})
        self.gesture("yes")
        self.gesture("count", 2)
        self.assertEqual(self.sent, [])

    def test_owner_spoke_since_the_question(self):
        self.state.messages += [{"speaker": "Jarvis", "text": "Want the news?"}, {"speaker": "You", "text": "hmm"}]
        self.gesture("yes")
        self.assertEqual(self.sent, [])

    def test_yes_and_no_answer_a_question(self):
        self.state.messages.append({"speaker": "Jarvis", "text": "Shall I play some music?"})
        self.gesture("yes")
        self.state.messages.append({"speaker": "Jarvis", "text": "Shall I play some music?"})
        self.gesture("no")
        self.assertEqual(self.sent, [("yes", "You (gesture)"), ("no", "You (gesture)")])

    def test_count_needs_options(self):
        self.state.messages.append({"speaker": "Jarvis", "text": "Shall I play some music?"})
        self.gesture("count", 2)
        self.assertEqual(self.sent, [])
        self.state.messages.append({"speaker": "Jarvis", "text": "I found three:\n1. Dune\n2. Arrival\n3. Contact"})
        self.gesture("count", 2)
        self.assertEqual(self.sent, [("option 2", "You (gesture)")])

    def plan(self, name, phrase=None):
        self.state.pending_plan = PendingPlan(id="p1", request="r", reply="Send it?",
                                              actions=[{"name": name, "arguments": {}}], confirmation_phrase=phrase)

    def test_level_one_plan_can_be_approved(self):
        self.plan("open_app")
        self.gesture("yes")
        self.assertEqual(self.sent, [("yes", "You (gesture)")])

    def test_level_two_plan_is_never_approved_by_gesture(self):
        for name in ("whatsapp_reply", "run_tests", "install_skill", "delete_file"):
            self.sent.clear()
            self.speaker.said.clear()
            self.plan(name)
            self.gesture("yes")
            self.gesture("count", 1)
            self.assertEqual(self.sent, [], name)
            self.assertEqual(self.speaker.said, [gestures.LEVEL2_LINE])  # a count is no answer to a plan
        self.assertEqual([row["approval"] for row in self.logged() if row["name"] == "gesture_yes"], ["refused"] * 4)

    def test_thumbs_down_still_cancels_a_level_two_plan(self):
        self.plan("whatsapp_reply")
        self.gesture("no")
        self.assertEqual(self.sent, [("no", "You (gesture)")])


class ModeTests(GestureTestCase):
    def test_state_shape(self):
        shown = self.state.snapshot()["gestures"]
        self.assertEqual(set(shown), SNAPSHOT_KEYS)
        self.assertFalse(shown["on"])
        self.turn_on()
        self.runtime.process(frame(0.934))
        shown = self.state.snapshot()["gestures"]
        self.assertEqual(set(shown), SNAPSHOT_KEYS)
        self.assertTrue(shown["on"])
        self.assertEqual((shown["phase"], shown["gesture"], shown["check"], shown["hand"]),
                         ("checking", "Open palm", "Held steady", "Right"))
        self.assertEqual(shown["progress"], 0.4)
        self.assertEqual(shown["sure"], 0.93)
        self.assertEqual(shown["owner"], "not learned")
        self.assertEqual(shown["face"], {"enrolled": False, "training": None})
        json.dumps(shown)

    def test_start_and_stop_are_idempotent_and_release_the_camera(self):
        self.turn_on()
        self.assertEqual(self.runtime.start(), "Gesture mode is already on.")
        self.assertEqual(len(self.cameras), 1)
        self.assertEqual(self.runtime.stop(), "Gesture mode is off.")
        self.assertTrue(self.cameras[0].released.wait(2))
        self.assertEqual(self.runtime.stop(), "Gesture mode was already off.")
        self.turn_on()
        self.assertEqual(len(self.cameras), 2)

    def test_camera_errors_become_a_reason(self):
        for reason in ("camera busy", "no camera"):
            def fail(reason=reason):
                raise CameraError(reason)

            runtime = self.make_runtime(camera=fail)
            self.assertIn(reason, runtime.start(wait=2.0))
            self.assertFalse(runtime.on)
            self.assertEqual(runtime.snapshot()["reason"], reason)

    def test_camera_that_stops_giving_pictures_is_busy(self):
        class Dead(FakeCamera):
            def read(self):
                return False, None

        dead = Dead()
        runtime = self.make_runtime(camera=lambda: dead)
        runtime.start(wait=2.0)
        self.assertTrue(wait_until(lambda: not runtime.on, 4))
        self.assertEqual(runtime.reason, "camera busy")
        self.assertTrue(dead.released.wait(2))

    def test_unplugging_turns_it_off_with_one_line(self):
        self.turn_on()
        self.battery = True
        self.runtime.check_battery(force=True)
        self.assertFalse(self.runtime.on)
        self.assertEqual(self.runtime.reason, "battery")
        self.runtime.check_battery(force=True)
        self.assertEqual(self.speaker.said, [gestures.BATTERY_LINE])

    def test_turning_it_on_while_on_battery_is_refused(self):
        self.battery = True
        self.assertEqual(self.runtime.start(wait=0), gestures.PLUG_IN_LINE)
        self.assertFalse(self.runtime.on)
        self.assertEqual(self.runtime.reason, "battery")
        self.assertIn("charger", self.runtime.learn_face())
        self.assertIsNone(self.runtime._enroll_thread)
        self.battery = False  # plugged in: allowed, and unplugging later turns it off
        self.runtime.start(wait=0)
        self.assertTrue(self.runtime.on)
        self.battery = True
        self.runtime.check_battery(force=True)
        self.assertFalse(self.runtime.on)

    def test_the_load_is_light(self):
        self.assertLessEqual(gestures.FPS, 15)

    def test_quick_tools(self):
        gestures.runtime = self.runtime
        with patch.object(tool_registry, "current_message", "gesture mode on"):
            self.assertIn("on", tool_registry.run_tool("gesture_mode", {"on": "on"}))
        self.assertTrue(self.runtime.on)
        self.assertIn("is on", tool_registry.run_tool("gesture_mode_status", {}))
        self.assertEqual(tool_registry.run_tool("gesture_mode", {"on": "off"}), "Gesture mode is off.")
        self.assertEqual(tool_registry.run_tool("gesture_mode_status", {}), "Gesture mode is off.")
        with patch.object(tool_registry, "current_message", "what's the weather"):
            self.assertIn("Not done", tool_registry.run_tool("gesture_mode", {"on": "on"}))
        self.assertFalse(self.runtime.on)
        # D136: a follow-up without the word still counts when the owner's previous message asked for it.
        with patch.object(tool_registry, "current_message", "No, it's not on. Switch it on."), \
                patch.object(tool_registry, "recent_owner_messages", ("Switch on gesture mode",)):
            self.assertNotIn("Not done", tool_registry.run_tool("gesture_mode", {"on": "on"}))
        self.assertTrue(self.runtime.on)
        self.runtime.stop()
        with patch.object(tool_registry, "current_message", "No, it's not on. Switch it on."), \
                patch.object(tool_registry, "recent_owner_messages", ("what's the weather",)):
            self.assertIn("Not done", tool_registry.run_tool("gesture_mode", {"on": "on"}))

    def test_own_key_presses_are_not_typing(self):
        clock = [10_000]
        last = [None]
        runtime = GestureRuntime(self.state, recognizer_factory=FakeRecognizer, keys=lambda keys: None,
                                 last_input=lambda: last[0], tick=lambda: clock[0], background=False)
        self.assertFalse(runtime.typing())
        last[0] = 9_700
        self.assertTrue(runtime.typing())
        runtime._press(("alt", "tab"))
        last[0] = 10_050  # the input Windows saw was Jarvis's Alt+Tab
        clock[0] = 10_100
        self.assertFalse(runtime.typing())
        last[0] = 10_600  # the owner typed after the grace window
        clock[0] = 10_700
        self.assertTrue(runtime.typing())

    def test_pick_camera_prefers_the_hp_camera(self):
        self.assertEqual(gestures.pick_camera(["Sharing Camera", "HP True Vision FHD Camera"], ""), 1)
        self.assertEqual(gestures.pick_camera(["Sharing Camera", "USB Cam"], ""), 1)
        self.assertIsNone(gestures.pick_camera(["Sharing Camera"], ""))
        self.assertEqual(gestures.pick_camera(["a", "b"], "1"), 1)

    def test_models_are_downloaded_once(self):
        fetched = []

        def download(url, path):
            fetched.append(url)
            path.write_bytes(b"model")

        gestures.ensure_models(download)
        gestures.ensure_models(download)
        self.assertEqual(len(fetched), 3)  # hands, face (mouth), pose (whose hand, D129)
        self.assertTrue(all(url.startswith("https://storage.googleapis.com/mediapipe-models/") for url in fetched))
        gestures.ensure_models(download, urls=faceprint.MODEL_URLS)
        self.assertEqual(len(fetched), 5)
        self.assertTrue(all("opencv_zoo" in url for url in fetched[3:]))


from tests.test_faceprint import GUEST_BOX, OWNER, OWNER_BOX, centre, hand, owner_print, pose, view  # noqa: E402


class FakeFaceModels:
    """YuNet + SFace stand-ins: the "picture" is a list of (box, who) pairs."""

    def detect(self, image):
        faces = image if isinstance(image, list) else [(OWNER_BOX, "owner")]
        return [faceprint.Face(box, 0.95, (box[0] + box[2] / 2, box[1] + box[3] * 0.8), who) for box, who in faces]

    def embed(self, image, face):
        return view() if face.row == "owner" else view(faceprint._unit(-OWNER))

    def sharpness(self, image, face):
        return 90.0


class RecordingRecognizer(FakeRecognizer):
    """Keeps the frames it was fed; its points are those of the first hand in the last one."""

    def __init__(self):
        super().__init__()
        self.frames = []

    def feed(self, frame):
        self.frames.append(frame)
        return super().feed(frame)

    def status(self):
        hands = self.frames[-1].hands if self.frames else []
        points = [[p[0], p[1]] for p in hands[0].points] if hands else []
        return {"phase": "watching", "gesture": None, "progress": 0, "check": None,
                "hand": hands[0].handedness if hands else None, "points": points, "raw": points}


class OwnerGateTests(GestureTestCase):
    """Only the owner's hand (D129): the gate in the runtime, face learning, forgetting, state."""

    def setUp(self):
        super().setUp()
        self.recognizer = RecordingRecognizer()
        fast = patch.multiple(faceprint, START_DELAY=0.0, SETTLE=0.0, SHOT_GAP=0.0)
        fast.start()
        self.addCleanup(fast.stop)

    def enrolled(self):
        self.runtime.face_print = owner_print()

    def hands_frame(self, t, hands):
        return SimpleNamespace(t=t, hands=hands, mouth=None, face_width=0.0, typing=False)

    def test_not_learned_lets_every_hand_through_unless_strict(self):
        self.turn_on()
        self.runtime.process(self.hands_frame(time.monotonic(), [hand((0.3, 0.6)), hand((0.8, 0.6))]))
        self.assertEqual(len(self.recognizer.frames[-1].hands), 2)
        self.assertEqual(self.runtime.snapshot()["owner"], "not learned")
        with patch.dict(os.environ, {"JARVIS_GESTURES_OWNER_ONLY": "strict"}):
            self.runtime.process(self.hands_frame(time.monotonic(), [hand((0.3, 0.6))]))
            self.assertEqual(self.recognizer.frames[-1].hands, [])
            self.assertEqual(self.runtime.snapshot()["owner"], "not learned")

    def test_learned_owner_hand_only_and_its_points_only(self):
        self.enrolled()
        self.turn_on()
        self.assertEqual(self.runtime.snapshot()["owner"], "no face")
        t = time.monotonic()
        mine, theirs = hand((0.30, 0.65)), hand((0.85, 0.65))
        self.runtime.process(self.hands_frame(t, [mine, theirs]))
        self.assertEqual(self.recognizer.frames[-1].hands, [])  # owner not confirmed yet: no gestures
        self.runtime.look([(OWNER_BOX, "owner"), (GUEST_BOX, "guest")], t)
        self.runtime.owner.poses(t + 0.01, [pose(centre(GUEST_BOX), right=(0.85, 0.65)),
                                            pose(centre(OWNER_BOX), right=(0.30, 0.65), left=(0.5, 0.95))])
        self.runtime.process(self.hands_frame(t + 0.01, [mine, theirs]))
        self.assertEqual(self.recognizer.frames[-1].hands, [mine])
        self.assertEqual(self.runtime.snapshot()["owner"], "you")
        _seq, message = self.runtime.hand_message()
        self.assertEqual(message["points"][0], [0.30, 0.65])  # the console gets the owner's hand only
        # D135: the face is checked only at the start. Once confirmed, every hand is followed and face checks stop.
        self.assertFalse(self.runtime.gating())
        self.assertEqual(self.runtime.face_every(), 0)
        self.runtime.process(self.hands_frame(t + 0.04, [theirs]))
        self.assertEqual(self.recognizer.frames[-1].hands, [theirs])
        self.assertEqual(self.runtime.snapshot()["owner"], "you")
        self.runtime.stop()
        self.turn_on()  # a new gesture session checks the face again
        self.assertTrue(self.runtime.gating())

    def test_real_swipes_after_the_face_check_change_tabs(self):
        """D135 end to end: the real recogniser at the camera's 15 fps, the owner's face confirmed once, then fast
        swipes that cross the face and run off the frame press Ctrl+Tab / Ctrl+Shift+Tab in Chrome."""
        import dataclasses

        from jarvis.vision.recognizer import Recognizer
        from tests.gesture_synth import Seq

        self.recognizer = Recognizer()
        self.enrolled()
        self.turn_on()
        t0 = time.monotonic()
        self.runtime.look([(OWNER_BOX, "owner")], t0)
        self.runtime.process(self.hands_frame(t0 + 0.01, []))
        self.assertEqual(self.runtime.snapshot()["owner"], "you")
        self.assertFalse(self.runtime.gating())
        # D139: tabs are the two-finger swipe now.
        right = Seq(fps=15, t0=t0 + 0.1).hold("victory", 0.4, at=(0.25, 0.5)).move("victory", 0.2, (0.25, 0.5), (0.97, 0.5))
        right.gap(1.2)
        left = Seq(fps=15, t0=t0 + 2.2).hold("victory", 0.4, at=(0.75, 0.5)).move("victory", 0.25, (0.75, 0.5), (0.03, 0.5))
        left.gap(1.2)
        for f in right.frames + left.frames:
            self.runtime.process(dataclasses.replace(f) if dataclasses.is_dataclass(f) else f)
        self.assertEqual(self.keys, [("ctrl", "tab"), ("ctrl", "shift", "tab")])

    def test_gate_off(self):
        self.enrolled()
        self.turn_on()
        with patch.dict(os.environ, {"JARVIS_GESTURES_OWNER_ONLY": "off"}):
            self.runtime.process(self.hands_frame(time.monotonic(), [hand((0.8, 0.6))]))
            self.assertEqual(len(self.recognizer.frames[-1].hands), 1)
            self.assertIsNone(self.runtime.snapshot()["owner"])

    def test_learn_face_with_gesture_mode_off_uses_its_own_camera(self):
        reply = self.runtime.learn_face()
        self.assertIn("never a picture", reply)
        self.assertEqual(self.runtime.learn_face(), "I'm already learning your face. Follow my prompts.")
        training = self.runtime.snapshot()["face"]["training"]
        self.assertEqual(training["of"], len(faceprint.STEPS))
        self.assertTrue(wait_until(lambda: self.runtime.snapshot()["face"]["enrolled"], 10))
        self.assertIsNone(self.runtime.snapshot()["face"]["training"])
        self.assertFalse(self.runtime.on)
        self.assertTrue(self.cameras[0].released.wait(2))  # opened only for this, closed after
        self.assertEqual(self.speaker.said[-1], gestures.FACE_DONE_LINE)
        self.assertIn(faceprint.STEPS[0][1], self.speaker.said)
        saved = json.loads(faceprint.print_path().read_text(encoding="utf-8"))
        self.assertEqual(len(saved["bank"]), len(faceprint.STEPS) * faceprint.SHOTS_PER_STEP)
        self.assertIsNone(self.runtime.snapshot()["owner"])  # off, and learned: no chip
        self.assertIn("learn_face", [row["name"] for row in self.logged()])

    def test_learn_face_while_on_uses_gesture_modes_frames(self):
        self.turn_on()
        self.runtime.learn_face()
        self.assertEqual(self.runtime.face_every(), gestures.ENROLL_EVERY)
        for _ in range(200):
            if self.runtime.face_print is not None:
                break
            self.runtime.look([(OWNER_BOX, "owner")])
        self.assertIsNotNone(self.runtime.face_print)
        self.assertEqual(len(self.cameras), 1)  # no second camera
        self.assertTrue(self.runtime.on)
        self.assertEqual(self.runtime.face_every(), gestures.FACE_ID_EVERY)

    def test_turning_gesture_mode_on_takes_the_camera_over(self):
        with patch.object(faceprint, "START_DELAY", 60.0):  # the enrolment waits; gesture mode comes on meanwhile
            self.runtime.learn_face()
            self.assertTrue(wait_until(lambda: len(self.cameras) == 1, 2))
            self.turn_on()
            self.assertTrue(self.cameras[0].released.wait(2))
            self.assertEqual(len(self.cameras), 2)
            self.assertIsNotNone(self.runtime.enroller)
            self.runtime.stop()
            self.assertIsNone(self.runtime.enroller)  # gesture mode's camera fed it: it stops too
            self.assertIn("stopped learning", self.speaker.said[-1])

    def test_a_guest_in_the_picture_is_not_learned(self):
        self.turn_on()
        self.runtime.learn_face()
        for _ in range(100):
            self.runtime.look([(OWNER_BOX, "owner"), (GUEST_BOX, "guest")])
        self.assertEqual(self.runtime.enroller.embeddings, [])
        self.assertEqual(self.runtime.enroller.last_problem, "two faces")

    def test_forget_my_face_and_quick_tools(self):
        gestures.runtime = self.runtime
        faceprint.save_face_print(owner_print())
        self.enrolled()
        with patch.object(tool_registry, "current_message", "what's the weather"):
            self.assertIn("Not done", tool_registry.run_tool("learn_my_face", {}))
            self.assertIn("Not done", tool_registry.run_tool("forget_my_face", {}))
        with patch.object(tool_registry, "current_message", "forget my face"):
            self.assertIn("deleted your face print", tool_registry.run_tool("forget_my_face", {}))
        self.assertFalse(faceprint.print_path().exists())
        self.assertIsNone(self.runtime.face_print)
        self.assertEqual(self.runtime.snapshot()["owner"], "not learned")
        with patch.object(tool_registry, "current_message", "forget my face"):
            self.assertEqual(tool_registry.run_tool("forget_my_face", {}), "I didn't have your face saved.")
        with patch.object(faceprint, "START_DELAY", 60.0), patch.object(tool_registry, "current_message", "learn my face"):
            self.assertIn("learn your face", tool_registry.run_tool("learn_my_face", {}))
            self.assertTrue(self.runtime.cancel_face_learning())

    def test_camera_busy_while_learning(self):
        def fail():
            raise CameraError("camera busy")

        runtime = self.make_runtime(camera=fail)
        runtime.learn_face()
        self.assertTrue(wait_until(lambda: runtime.enroller is None and self.speaker.said, 2))
        self.assertIn("another app has the camera", self.speaker.said[-1])
        self.assertIsNone(runtime.face_print)


class FakeSocket:
    """Collects what serve_websocket sends; the connection ends when `done` is set."""

    def __init__(self):
        self.closed = False
        self.sent = []
        self.done = threading.Event()

    def send_text(self, text):
        self.sent.append((time.monotonic(), json.loads(text)))

    def send_binary(self, data):
        pass

    def send_ping(self):
        pass

    def receive(self):
        self.done.wait(5)
        return None

    def close(self):
        self.closed = True


class SocketTests(GestureTestCase):
    def stream(self, seconds, on=True):
        if on:
            self.turn_on()
        ws = FakeSocket()
        thread = threading.Thread(target=serve_websocket, args=(self.state, ws), daemon=True)
        thread.start()
        end = time.monotonic() + seconds
        while time.monotonic() < end:  # far more frames than 15 a second
            self.runtime.process(frame())
            time.sleep(0.004)
        ws.done.set()
        thread.join(2)
        return [(at, message) for at, message in ws.sent if message["type"] == "hand"]

    def test_hand_messages_are_rate_limited(self):
        hands = self.stream(1.2)
        self.assertGreater(len(hands), 5)
        self.assertLessEqual(len(hands), 15 * 1.2 + 1)
        gaps = [b[0] - a[0] for a, b in zip(hands, hands[1:])]
        self.assertGreaterEqual(min(gaps), 1 / 15 - 0.005)
        self.assertEqual(len(hands[0][1]["points"]), 21)
        self.assertEqual(set(hands[0][1]), {"type", "points", "raw"})

    def test_no_hand_messages_while_off(self):
        self.assertEqual(self.stream(0.3, on=False), [])


class ApiTests(WebTestCase):
    def setUp(self):
        super().setUp()
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"JARVIS_HOME": self.temp.name})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.temp.cleanup)
        self.state.gestures = GestureRuntime(
            self.state, recognizer_factory=FakeRecognizer, camera=FakeCamera, engine_factory=FakeEngine,
            keys=lambda keys: None, battery=lambda: True, last_input=lambda: None, background=False)
        self.addCleanup(self.state.gestures.stop)

    def post(self, body):
        status, _, data = self.call("POST", "/api/gestures", headers=self.local_headers(), json_body=body)
        return status, json.loads(data)

    def test_on_and_off_return_the_snapshot(self):
        self.state.gestures._battery = lambda: False  # plugged in (on battery it is refused, D131)
        status, data = self.post({"on": True})
        self.assertEqual(status, 200)
        self.assertTrue(data["gestures"]["on"])
        self.assertIn("messages", data)
        status, data = self.post({"on": False})
        self.assertEqual(status, 200)
        self.assertFalse(data["gestures"]["on"])

    def test_bad_body(self):
        status, data = self.post({"on": "yes"})
        self.assertEqual(status, 409)
        self.assertFalse(data["state"]["gestures"]["on"])


if __name__ == "__main__":
    unittest.main()


class ConsoleInFrontTests(unittest.TestCase):
    """D138: the owner watches Jarvis's console while swiping; the swipe must reach the window behind it."""

    def test_the_console_in_front_hands_the_swipe_to_the_window_behind(self):
        from jarvis.tools import screen

        brought = []
        with patch.object(screen, "_foreground", lambda: ("J.A.R.V.I.S // Command Console", "chrome.exe", 11)), \
                patch.object(gestures, "_window_behind", lambda handle: (22, "Code.exe")), \
                patch.object(gestures, "_bring_forward", brought.append):
            self.assertEqual(gestures.gesture_target_app(), "Code")
        self.assertEqual(brought, [22])

    def test_any_other_window_in_front_is_used_as_it_is(self):
        from jarvis.tools import screen

        brought = []
        with patch.object(screen, "_foreground", lambda: ("Inbox - Gmail - Google Chrome", "chrome.exe", 11)), \
                patch.object(gestures, "_bring_forward", brought.append):
            self.assertEqual(gestures.gesture_target_app(), "chrome")
        self.assertEqual(brought, [])

    def test_the_console_title_is_never_the_owners_working_window(self):
        from jarvis.tools import screen

        screen._last_window.clear()
        screen.note_foreground("J.A.R.V.I.S // Command Console", "chrome.exe", 1)
        self.assertEqual(screen.working_window(), "")
