# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L37-38 def kinds
# L41-43 def swipe: Still for 0.3 s, a fast eased stroke, then the hand relaxes.
# L46-105 class HoldTests
# L108-152 class NoEventTests
# L155-208 class MotionTests
# L211-249 class TimingTests
# L252-264 class TwoHandTests
# L267-316 class StatusTests
# L319-376 class JsonAndRobustnessTests
# L379-408 class RecordedTraceTests: Replays tests/data/gestures/*.jsonl when someone has recorded them (too…
# L415-450 class D139GestureTests: The owner's scheme (D139): two fingers = tabs, pinch and throw = window…
# L453-469 class D140PinchHoldTests: The owner held the pinch before throwing: it was read as "2 fingers", f…
# L472-492 class D142CloseUpTests: The laptop sits close, so the hand fills more of the frame and moves a…
# L495-528 class D143ThrowTests: The owner's real throws took 0.7-1.0 s and the fingers opened on the wa…
# ==== END FILE MAP ====
"""The hand-gesture recogniser (D127, docs/gestures.md part 1) on synthetic 30 fps landmark sequences."""

import json
import math
import unittest
from pathlib import Path

import numpy as np

from jarvis.vision import recognizer as R
from jarvis.vision.recognizer import GestureEvent, Hand, HandFrame, Recognizer, from_json, to_json

try:
    from tests.gesture_synth import Seq, make_hand, run
except ImportError:  # discovered with tests/ as the top level
    from gesture_synth import Seq, make_hand, run

DATA = Path(__file__).resolve().parent / "data" / "gestures"


def kinds(events):
    return [(e.kind, e.value) for e in events]


def swipe(seq, pose="open", start=(0.3, 0.5), end=(0.72, 0.5), seconds=0.3, after="relaxed", **kw):
    """Still for 0.3 s, a fast eased stroke, then the hand relaxes."""
    return seq.hold(pose, 0.3, at=start, **kw).move(pose, seconds, start, end, **kw).hold(after, 0.8, at=end, **kw)


class HoldTests(unittest.TestCase):
    def check_once(self, seq, expected, recognizer=None):
        events = run(recognizer or Recognizer(), seq.frames)
        self.assertEqual(kinds(events), [expected])
        self.assertTrue(0.0 < events[0].confidence <= 1.0)
        return events[0]

    def test_open_palm_is_stop(self):
        ev = self.check_once(Seq().hold("open", 1.5), ("stop", None))
        self.assertAlmostEqual(ev.t - 100.0, R.HOLD_TIMES["stop"], delta=0.1)

    def test_thumbs(self):
        self.check_once(Seq().hold("thumb_up", 1.2), ("yes", None))
        self.check_once(Seq().hold("thumb_down", 1.2), ("no", None))

    def test_thumb_sideways_is_nothing(self):
        self.assertEqual(run(Recognizer(), Seq().hold("thumb_side", 1.5).frames), [])

    def test_counts(self):
        for pose, n in (("one", 1), ("two", 2), ("three", 3), ("three_thumb", 3), ("four", 4)):
            with self.subTest(pose=pose):
                ev = self.check_once(Seq().hold(pose, 1.5), ("count", n))
                self.assertAlmostEqual(ev.t - 100.0, R.HOLD_TIMES["count"], delta=0.1)

    def test_count_five_when_counting(self):
        self.check_once(Seq().hold("five", 1.5), ("count", 5), Recognizer(counting=True))

    def test_count_needs_a_stable_count(self):
        # fingers going up one by one, 0.3 s each: never stable for 0.7 s until the last
        seq = Seq().hold("one", 0.3).hold("two", 0.3).hold("three", 0.3).hold("four", 1.0)
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("count", 4)])

    def test_sleep_finger_on_lips(self):
        mouth = {"mouth": (0.5, 0.42), "face_width": 0.18}
        seq = Seq(**mouth).hold("pointing", 1.2, at=(0.5, 0.44), anchor="index_tip")
        self.check_once(seq, ("sleep", None))
        # the same finger far from the mouth is a count of one
        seq = Seq(**mouth).hold("pointing", 1.2, at=(0.75, 0.6))
        self.check_once(seq, ("count", 1))
        # no face seen: no sleep
        seq = Seq().hold("pointing", 1.2, at=(0.5, 0.44), anchor="index_tip")
        self.check_once(seq, ("count", 1))

    def test_rotated_scaled_left_hands(self):
        rng = np.random.default_rng(7)
        for i in range(6):
            kw = dict(roll=float(rng.uniform(-25, 25)), yaw=float(rng.uniform(-25, 25)),
                      pitch=float(rng.uniform(-20, 20)), size=float(rng.uniform(0.1, 0.22)),
                      handedness="Left" if i % 2 else "Right")
            with self.subTest(**kw):
                at = (float(rng.uniform(0.3, 0.7)), float(rng.uniform(0.35, 0.65)))
                self.check_once(Seq(seed=i).hold("open", 1.2, at=at, **kw), ("stop", None))
                self.check_once(Seq(seed=i).hold("three", 1.2, at=at, **kw), ("count", 3))

    def test_label_is_only_a_vote(self):
        # MediaPipe says Open_Palm, but the geometry is a clear fist: no stop
        seq = Seq().hold("fist", 1.5, label="Open_Palm", label_score=0.9)
        self.assertEqual(run(Recognizer(), seq.frames), [])
        # agreeing label on a clean pose changes nothing
        self.check_once(Seq().hold("open", 1.2, label="Open_Palm", label_score=0.95), ("stop", None))


class NoEventTests(unittest.TestCase):
    def assertQuiet(self, seq, recognizer=None):
        self.assertEqual(kinds(run(recognizer or Recognizer(), seq.frames)), [])

    def test_resting_hand(self):
        self.assertQuiet(Seq().hold("relaxed", 3.0))
        self.assertQuiet(Seq().hold("fist", 3.0))

    def test_typing(self):
        self.assertQuiet(Seq(typing=True).hold("open", 2.0))
        self.assertQuiet(swipe(Seq(typing=True)))
        self.assertQuiet(Seq(typing=True).wave(1.4))

    def test_outside_zone(self):
        self.assertQuiet(Seq().hold("open", 2.0, at=(0.01, 0.5)))
        self.assertQuiet(Seq().hold("open", 2.0, at=(0.5, 0.98)))
        self.assertQuiet(swipe(Seq(), start=(0.975, 0.5), end=(0.995, 0.5)))

    def test_too_small(self):
        self.assertQuiet(Seq(size=0.06).hold("open", 2.0))
        self.assertQuiet(swipe(Seq(size=0.06)))

    def test_slow_drift(self):
        self.assertQuiet(Seq().move("open", 2.0, (0.3, 0.5), (0.7, 0.5), ease=False))
        self.assertQuiet(Seq().move("victory", 2.0, (0.7, 0.5), (0.3, 0.5), ease=False))

    def test_half_hearted_and_bad_swipes(self):
        self.assertQuiet(swipe(Seq(), end=(0.45, 0.5)))  # too short
        self.assertQuiet(swipe(Seq(), seconds=0.9, ease=False))  # too slow
        self.assertQuiet(swipe(Seq(), start=(0.3, 0.3), end=(0.62, 0.7)))  # diagonal
        self.assertQuiet(swipe(Seq(), pose="fist"))  # wrong pose
        self.assertQuiet(swipe(Seq(), pose="relaxed"))

    def test_single_swing_is_not_a_wave(self):
        seq = Seq().hold("relaxed", 0.3).wave(0.5, amplitude=0.08).hold("relaxed", 1.0)
        self.assertQuiet(seq)

    def test_palm_flash(self):
        seq = Seq().hold("relaxed", 0.6).hold("open", 0.2).hold("relaxed", 1.5)
        self.assertQuiet(seq)

    def test_hand_entering_mid_motion_is_not_a_swipe(self):
        # comes in from outside the zone already moving: no clean start
        seq = Seq().move("open", 0.35, (0.0, 0.5), (0.5, 0.5)).hold("relaxed", 0.8, at=(0.5, 0.5))
        self.assertQuiet(seq)


class MotionTests(unittest.TestCase):
    def test_swipes_in_owner_view(self):
        events = run(Recognizer(), swipe(Seq()).frames)
        self.assertEqual(kinds(events), [("desktop_swipe", "right")])
        events = run(Recognizer(), swipe(Seq(), start=(0.72, 0.5), end=(0.3, 0.5)).frames)
        self.assertEqual(kinds(events), [("desktop_swipe", "left")])

    def test_window_swipe(self):
        events = run(Recognizer(), swipe(Seq(), pose="victory").frames)
        self.assertEqual(kinds(events), [("tab_swipe", "right")])
        events = run(Recognizer(), swipe(Seq(), pose="victory", start=(0.75, 0.5), end=(0.35, 0.5)).frames)
        self.assertEqual(kinds(events), [("tab_swipe", "left")])

    def test_swipe_off_the_edge_of_the_frame_counts(self):
        """D135: in a real swipe the hand often leaves the camera before it stops."""
        seq = Seq().hold("open", 0.3, at=(0.45, 0.5)).move("open", 0.25, (0.45, 0.5), (0.92, 0.5), ease=False).gap(0.8)
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("desktop_swipe", "right")])
        seq = Seq().hold("open", 0.3, at=(0.55, 0.5)).move("open", 0.25, (0.55, 0.5), (0.08, 0.5), ease=False).gap(0.8)
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("desktop_swipe", "left")])

    def test_swipe_that_loses_tracking_midway_counts(self):
        seq = Seq().hold("open", 0.3, at=(0.3, 0.5)).move("open", 0.25, (0.3, 0.5), (0.65, 0.5), ease=False).gap(0.8)
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("desktop_swipe", "right")])

    def test_slow_drift_off_the_edge_is_nothing(self):
        seq = Seq().hold("open", 0.3, at=(0.5, 0.5)).move("open", 2.0, (0.5, 0.5), (0.95, 0.5), ease=False).gap(0.8)
        self.assertEqual(run(Recognizer(), seq.frames), [])

    def test_swipe_then_held_palm_does_not_stop(self):
        seq = swipe(Seq(), after="open").hold("open", 2.0, at=(0.72, 0.5))
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("desktop_swipe", "right")])

    def test_swipe_with_small_bounce_back(self):
        seq = (Seq().hold("open", 0.3, at=(0.3, 0.5)).move("open", 0.3, (0.3, 0.5), (0.72, 0.5))
               .move("open", 0.12, (0.72, 0.5), (0.68, 0.5)).hold("open", 0.8, at=(0.68, 0.5)))
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("desktop_swipe", "right")])

    def test_wave_wakes(self):
        seq = Seq().hold("relaxed", 0.3).wave(1.3, amplitude=0.08).hold("relaxed", 1.0)
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("wake", None)])

    def test_long_wave_wakes_once_and_rearms_after_a_pause(self):
        seq = Seq().hold("relaxed", 0.3).wave(3.0, amplitude=0.1, hz=2.4).hold("relaxed", 0.8)
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("wake", None)])
        seq.wave(1.3, amplitude=0.1).hold("relaxed", 0.5)
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("wake", None), ("wake", None)])

    def test_big_wave_is_not_a_swipe(self):
        seq = Seq().hold("open", 0.3, at=(0.5, 0.45)).wave(1.3, amplitude=0.16, hz=1.6).hold("relaxed", 1.0)
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("wake", None)])

    def test_slow_sway_is_not_a_wave(self):
        seq = Seq().hold("relaxed", 0.3).wave(3.0, amplitude=0.15, hz=0.4).hold("relaxed", 0.5)
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [])


class TimingTests(unittest.TestCase):
    def test_held_gesture_fires_once(self):
        self.assertEqual(kinds(run(Recognizer(), Seq().hold("open", 4.0).frames)), [("stop", None)])

    def test_rearm_after_pose_change_and_cooldown(self):
        seq = Seq().hold("open", 0.7).hold("fist", 0.3).hold("open", 1.5)
        events = run(Recognizer(), seq.frames)
        self.assertEqual(kinds(events), [("stop", None), ("stop", None)])
        self.assertGreaterEqual(events[1].t - events[0].t, R.COOLDOWN - 1e-6)

    def test_flicker_does_not_rearm(self):
        seq = Seq().hold("open", 0.7).hold("fist", 0.07).hold("open", 1.5)
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("stop", None)])

    def test_rearm_after_hand_leaves(self):
        seq = Seq().hold("thumb_up", 0.7).gap(0.6).hold("thumb_up", 1.2)
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("yes", None), ("yes", None)])

    def test_cooldown_blocks_quick_followups(self):
        # stop, then a swipe 0.3 s later: inside the cooldown, dropped
        seq = Seq().hold("open", 0.6, at=(0.3, 0.5)).move("open", 0.3, (0.3, 0.5), (0.72, 0.5))
        seq.hold("relaxed", 1.0, at=(0.72, 0.5))
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("stop", None)])

    def test_jitter_and_flicker_do_not_break_holds(self):
        def label(u, rng):  # MediaPipe's label wobbles
            return (("Open_Palm", 0.9) if rng.random() < 0.6 else (None, 0.0)) if rng.random() < 0.9 else (
                "Closed_Fist", 0.6)

        seq = Seq(seed=3, noise=0.005).hold("open", 0.25, label=label)
        seq.hold("four", 1 / 30, label=label)  # the thumb drops for one frame
        seq.hold("open", 0.15, label=label).gap(1 / 30).hold("open", 0.6, label=label)  # and one lost frame
        events = run(Recognizer(), seq.frames)
        self.assertEqual(kinds(events), [("stop", None)])
        self.assertLess(events[0].t - 100.0, 0.75)

    def test_count_holds_through_jitter(self):
        events = run(Recognizer(), Seq(seed=5, noise=0.005).hold("three", 1.5).frames)
        self.assertEqual(kinds(events), [("count", 3)])


class TwoHandTests(unittest.TestCase):
    def test_bigger_central_hand_drives(self):
        seq = Seq().hold("open", 1.2, at=(0.5, 0.5), size=0.17,
                         second={"pose": "thumb_up", "at": (0.2, 0.6), "size": 0.1, "handedness": "Left"})
        r = Recognizer()
        events = run(r, seq.frames)
        self.assertEqual(kinds(events), [("stop", None)])
        self.assertEqual(r.status()["hand"], "Right")

    def test_count_uses_one_hand(self):
        seq = Seq().hold("two", 1.5, at=(0.55, 0.5), size=0.17,
                         second={"pose": "two", "at": (0.25, 0.5), "size": 0.15, "handedness": "Left"})
        self.assertEqual(kinds(run(Recognizer(), seq.frames)), [("count", 2)])


class StatusTests(unittest.TestCase):
    def test_hold_progress_and_phases(self):
        r = Recognizer()
        self.assertEqual(r.status()["phase"], "watching")
        seq = Seq().gap(0.2).hold("open", 1.2)
        phases, progress = [], []
        for f in seq.frames:
            ev = r.feed(f)
            st = r.status()
            phases.append(st["phase"])
            if st["phase"] == "checking":
                progress.append(st["progress"])
                self.assertEqual(st["check"], "Held steady")
                self.assertEqual(st["gesture"], "Open palm")
            if ev:
                self.assertEqual(st["phase"], "done")
        order = [p for i, p in enumerate(phases) if i == 0 or phases[i - 1] != p]
        self.assertEqual(order[:3], ["watching", "checking", "done"])
        self.assertGreater(len(progress), 5)
        self.assertEqual(progress, sorted(progress))
        self.assertLessEqual(progress[-1], 1.0)
        st = r.status()
        self.assertEqual(len(st["points"]), 21)
        self.assertEqual(len(st["raw"]), 21)
        self.assertEqual(st["hand"], "Right")

    def test_swipe_and_wave_checks(self):
        r = Recognizer()
        checks = set()
        for f in swipe(Seq()).frames:
            r.feed(f)
            checks.add(r.status()["check"])
        self.assertIn("Distance and speed", checks)
        r = Recognizer()
        checks = set()
        for f in Seq().hold("relaxed", 0.3).wave(1.3).frames:
            r.feed(f)
            checks.add(r.status()["check"])
        self.assertIn("Swings counted", checks)

    def test_smoothing_reduces_jitter(self):
        r = Recognizer()
        raw_err, smooth_err = [], []
        truth = np.asarray(make_hand("open").points)[:, :2]
        for f in Seq(noise=0.006, seed=2).hold("open", 1.0).frames[10:]:
            r.feed(f)
            st = r.status()
            raw_err.append(np.abs(np.asarray(st["raw"]) - truth).mean())
            smooth_err.append(np.abs(np.asarray(st["points"]) - truth).mean())
        self.assertLess(np.mean(smooth_err), 0.6 * np.mean(raw_err))


class JsonAndRobustnessTests(unittest.TestCase):
    def test_round_trip(self):
        f = Seq(mouth=(0.5, 0.4), face_width=0.2, typing=True).hold(
            "victory", 1 / 30, label="Victory", label_score=0.8).frames[0]
        back = from_json(json.loads(json.dumps(to_json(f))))
        self.assertAlmostEqual(back.t, f.t, places=4)
        self.assertEqual(back.mouth, (0.5, 0.4))
        self.assertEqual(back.face_width, 0.2)
        self.assertTrue(back.typing)
        self.assertEqual(back.hands[0].label, "Victory")
        self.assertEqual(back.hands[0].handedness, "Right")
        self.assertEqual(len(back.hands[0].points), 21)
        np.testing.assert_allclose(back.hands[0].points, f.hands[0].points, atol=1e-4)
        self.assertEqual(HandFrame.from_json(f.to_json()).t, back.t)
        # a recognizer fed the JSON gives the same answer as one fed the frames
        seq = Seq().hold("open", 1.0)
        self.assertEqual(kinds(run(Recognizer(), [to_json(x) for x in seq.frames])), [("stop", None)])

    def test_bad_input_never_raises(self):
        r = Recognizer()
        good = make_hand("open")
        nan = Hand(points=[(math.nan, 0.5, 0.0)] * 21)
        bad_inputs = [
            None, {}, {"t": "soon"}, {"t": 1.0, "hands": "lots"}, {"t": 2.0, "hands": [None, 5, {"points": 3}]},
            HandFrame(t=math.nan), HandFrame(t=3.0, hands=[nan]), HandFrame(t=4.0, hands=[Hand(points=[])]),
            HandFrame(t=5.0, hands=[Hand(points=[(0.5, 0.5)] * 21)]),  # all points on top of each other
            HandFrame(t=6.0, hands=[Hand(points=good.points[:5])]),
            HandFrame(t=7.0, hands=[Hand(points=[[p[0], p[1]] for p in good.points])]),  # 2-D points are fine
            HandFrame(t=8.0, hands=[good, good, good, good, good]),
            HandFrame(t=7.5, hands=[good]),  # backwards in time
            HandFrame(t=9.0, hands=[Hand(points=[(1e9, 0.5, 0.0)] * 21)]),
            HandFrame(t=10.0, hands=[good], mouth=("x", None), face_width=float("nan")),
            HandFrame(t=11.0, hands=[Hand(points=good.points, score=None, label=7, label_score="high")]),
            HandFrame(t=12.0, hands=[]), "frame", 42,
        ]
        for f in bad_inputs:
            out = r.feed(f)
            self.assertIsInstance(out, list)
            self.assertIsInstance(r.status(), dict)
        r.reset()
        self.assertEqual(r.status()["phase"], "watching")
        self.assertEqual(r.status()["points"], [])

    def test_flat_depth_still_works(self):
        # MediaPipe's z is weak; with depth squashed to a third the poses must still read right
        def squash(seq):
            for f in seq.frames:
                for h in f.hands:
                    h.points = [(x, y, z / 3) for x, y, z in h.points]
            return seq
        self.assertEqual(kinds(run(Recognizer(), squash(Seq().hold("open", 1.0)).frames)), [("stop", None)])
        self.assertEqual(kinds(run(Recognizer(), squash(Seq().hold("fist", 1.5)).frames)), [])
        self.assertEqual(kinds(run(Recognizer(), squash(Seq().hold("three", 1.2)).frames)), [("count", 3)])

    def test_event_type(self):
        ev = run(Recognizer(), Seq().hold("open", 1.0).frames)[0]
        self.assertIsInstance(ev, GestureEvent)
        self.assertEqual(set(vars(ev)), {"kind", "value", "t", "confidence"})


class RecordedTraceTests(unittest.TestCase):
    """Replays tests/data/gestures/*.jsonl when someone has recorded them (tools/record_gestures.py).

    A file may start with a header line {"expect": [["tab_swipe", "right"], ...]}; otherwise the file name's first word
    (before "-" or ".") names the one expected kind, and "none" or "idle" means no events.
    """

    def test_replay(self):
        files = sorted(DATA.glob("*.jsonl")) if DATA.is_dir() else []
        if not files:
            self.skipTest("no recorded gesture traces yet")
        for path in files:
            with self.subTest(trace=path.name):
                lines = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
                expect = None
                if lines and "expect" in lines[0]:
                    expect = [tuple(e) if isinstance(e, list) else (e, None) for e in lines.pop(0)["expect"]]
                r = Recognizer()
                events = run(r, [from_json(x) for x in lines])
                if expect is not None:
                    self.assertEqual([k for k, _ in kinds(events)], [k for k, _ in expect])
                    for (k, v), (ek, ev) in zip(kinds(events), expect):
                        if ev is not None:
                            self.assertEqual(v, ev)
                    continue
                word = path.stem.split("-")[0].split(".")[0].lower()
                if word in ("none", "idle"):
                    self.assertEqual(kinds(events), [])
                elif word in ("stop", "tab_swipe", "throw", "desktop_swipe", "show_desktop", "yes", "no", "count", "wake", "sleep"):
                    self.assertEqual([k for k, _ in kinds(events)], [word])


if __name__ == "__main__":
    unittest.main()


class D139GestureTests(unittest.TestCase):
    """The owner's scheme (D139): two fingers = tabs, pinch and throw = windows, four fingers = desktops, hand down =
    show desktop, open palm = stop only while Jarvis talks. All at the camera's 15 fps."""

    def side(self, pose, x0, x1, exit_=True):
        seq = Seq(fps=15).hold(pose, 0.4, at=(x0, 0.5)).move(pose, 0.25, (x0, 0.5), (x1, 0.5))
        return (seq.gap(0.8) if exit_ else seq.hold("relaxed", 0.8, at=(x1, 0.5))).frames

    def down(self, pose="open", seconds=0.3, end=(0.52, 0.98)):
        return Seq(fps=15).hold(pose, 0.4, at=(0.5, 0.35)).move(pose, seconds, (0.5, 0.35), end).gap(0.8).frames

    def test_two_fingers_pinch_and_four_fingers(self):
        self.assertEqual(kinds(run(Recognizer(), self.side("victory", 0.3, 0.8, False))), [("tab_swipe", "right")])
        self.assertEqual(kinds(run(Recognizer(), self.side("pinch", 0.7, 0.03))), [("throw", "left")])
        self.assertEqual(kinds(run(Recognizer(), self.side("four", 0.3, 0.97))), [("desktop_swipe", "right")])

    def test_a_fist_is_not_a_pinch(self):
        self.assertEqual(run(Recognizer(), self.side("fist", 0.3, 0.8, False)), [])

    def test_hand_down_shows_the_desktop_even_off_the_frame(self):
        self.assertEqual(kinds(run(Recognizer(), self.down())), [("show_desktop", None)])
        self.assertEqual(kinds(run(Recognizer(), self.down(end=(0.5, 0.75)))), [("show_desktop", None)])

    def test_hands_lowered_casually_do_nothing(self):
        quiet = Recognizer()
        quiet.stop_armed = False
        self.assertEqual(run(quiet, self.down(seconds=1.5)), [])  # slow
        self.assertEqual(run(Recognizer(), self.down(pose="relaxed")), [])  # fingers not out
        self.assertEqual(run(Recognizer(), self.down(pose="fist")), [])
        self.assertEqual(run(Recognizer(), self.down(end=(0.95, 0.6))), [])  # diagonal

    def test_open_palm_is_stop_only_when_armed(self):
        self.assertEqual(kinds(run(Recognizer(), Seq(fps=15).hold("open", 1.5).frames)), [("stop", None)])
        quiet = Recognizer()
        quiet.stop_armed = False
        self.assertEqual(run(quiet, Seq(fps=15).hold("open", 1.5).frames), [])


class D140PinchHoldTests(unittest.TestCase):
    """The owner held the pinch before throwing: it was read as "2 fingers", fired a count (26 times) and its cooldown
    swallowed the throw."""

    def test_a_long_held_pinch_still_throws(self):
        for armed in (False, True):
            r = Recognizer()
            r.answers_armed, r.stop_armed = armed, False
            seq = Seq(fps=15).hold("pinch", 2.0, at=(0.3, 0.5)).move("pinch", 0.25, (0.3, 0.5), (0.97, 0.5)).gap(0.8)
            self.assertEqual(kinds(run(r, seq.frames)), [("throw", "right")], armed)

    def test_counts_and_thumbs_only_answer_an_open_question(self):
        quiet = Recognizer()
        quiet.answers_armed = False
        self.assertEqual(run(quiet, Seq(fps=15).hold("two", 1.5).frames), [])
        self.assertEqual(run(quiet, Seq(fps=15).hold("thumb_up", 1.5).frames), [])
        self.assertEqual(kinds(run(Recognizer(), Seq(fps=15).hold("two", 1.5).frames)), [("count", 2)])


class D142CloseUpTests(unittest.TestCase):
    """The laptop sits close, so the hand fills more of the frame and moves a shorter share of it (D142)."""

    def test_short_close_up_swipes_count(self):
        for pose, kind in (("victory", "tab_swipe"), ("four", "desktop_swipe"), ("pinch", "throw")):
            r = Recognizer()
            r.stop_armed = r.answers_armed = False
            seq = Seq(fps=15, size=0.3).hold(pose, 0.4, at=(0.45, 0.5)).move(pose, 0.25, (0.45, 0.5), (0.65, 0.5))
            self.assertEqual(kinds(run(r, seq.hold("relaxed", 0.8, at=(0.65, 0.5)).frames)), [(kind, "right")], pose)

    def test_a_short_quick_drop_shows_the_desktop(self):
        r = Recognizer()
        r.stop_armed = r.answers_armed = False
        seq = Seq(fps=15, size=0.3).hold("open", 0.5, at=(0.5, 0.35)).move("open", 0.25, (0.5, 0.35), (0.51, 0.57))
        self.assertEqual(kinds(run(r, seq.hold("open", 0.6, at=(0.51, 0.57)).frames)), [("show_desktop", None)])

    def test_small_fidgets_still_do_nothing(self):
        r = Recognizer()
        r.stop_armed = r.answers_armed = False
        seq = Seq(fps=15, size=0.3).hold("four", 0.4, at=(0.5, 0.5)).move("four", 0.25, (0.5, 0.5), (0.6, 0.5))
        self.assertEqual(run(r, seq.hold("four", 0.8, at=(0.6, 0.5)).frames), [])


class D143ThrowTests(unittest.TestCase):
    """The owner's real throws took 0.7-1.0 s and the fingers opened on the way (the release); none counted (D143)."""

    def throw(self, seconds, pinched_share, end_out=False):
        s = Seq(fps=15, size=0.25).hold("pinch", 0.5, at=(0.3, 0.5))
        x1 = 0.97 if end_out else 0.75
        xm = 0.3 + (x1 - 0.3) * pinched_share
        s = s.move("pinch", seconds * pinched_share, (0.3, 0.5), (xm, 0.5), ease=False)
        s = s.move("open", seconds * (1 - pinched_share), (xm, 0.5), (x1, 0.5), ease=False)
        return (s.gap(0.8) if end_out else s.hold("relaxed", 0.8, at=(x1, 0.5))).frames

    def quiet(self):
        r = Recognizer()
        r.stop_armed = r.answers_armed = False
        return r

    def test_a_slow_throw_that_opens_on_release_counts(self):
        for seconds in (0.5, 0.85):
            for share in (0.3, 0.5, 0.7):
                for out in (False, True):
                    self.assertEqual(kinds(run(self.quiet(), self.throw(seconds, share, out))), [("throw", "right")],
                                     (seconds, share, out))

    def test_slow_drifts_without_a_pinch_do_nothing(self):
        for pose in ("open", "four", "relaxed", "fist"):
            s = Seq(fps=15).hold(pose, 0.4, at=(0.3, 0.5)).move(pose, 0.9, (0.3, 0.5), (0.7, 0.5))
            self.assertEqual(run(self.quiet(), s.hold(pose, 0.6, at=(0.7, 0.5)).frames), [], pose)

    def test_a_pinch_let_go_before_moving_is_not_a_throw(self):
        s = Seq(fps=15).hold("pinch", 0.5, at=(0.3, 0.5)).hold("open", 0.6, at=(0.3, 0.5))
        s = s.move("open", 0.9, (0.3, 0.5), (0.7, 0.5)).hold("open", 0.6, at=(0.7, 0.5))
        self.assertEqual(run(self.quiet(), s.frames), [])
        s = Seq(fps=15).hold("pinch", 0.4, at=(0.3, 0.5)).move("pinch", 2.0, (0.3, 0.5), (0.7, 0.5))
        self.assertEqual(run(self.quiet(), s.hold("pinch", 0.6, at=(0.7, 0.5)).frames), [])  # a 2 s drift
