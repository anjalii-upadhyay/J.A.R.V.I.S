# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L42-44 def view: One embedding of a person: their direction plus some pose and light noi…
# L47-48 def owner_print
# L55-57 def face
# L60-65 def hand
# L68-80 def pose: 33 pose points. `right` / `left` are the owner's own wrists; in the mir…
# L83-84 def frame
# L87-88 def centre
# L91-105 class ShotQualityTests
# L108-177 class FacePrintTests
# L180-185 class Clock
# L188-269 class EnrollerTests
# L272-403 class OwnerTests: Owner (face OWNER_BOX, wrists under it) and a guest (GUEST_BOX) in fram…
# L406-419 class RealModelTests
# L426-507 class CameraMeasuredOwnershipTests: Cases measured on the owner's camera, 2026-12-08 (D129 fix).
# ==== END FILE MAP ====
"""The face print and whose hand it is (D129, docs/gestures.md "Only the owner's hand").

No camera and no models: faces, embeddings and poses are made-up numbers. One optional test loads the two real OpenCV
models on a blank picture when they are already downloaded (skipped otherwise).
"""

import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from jarvis.vision import faceprint
from jarvis.vision.faceprint import Face, FaceEnroller, FacePrint, build_face_print, shot_problem
from jarvis.vision.owner import OWNER_HOLD, OwnerTracker

RNG = np.random.default_rng(7)
OWNER = faceprint._unit(RNG.normal(size=128))
GUEST = faceprint._unit(RNG.normal(size=128))


def view(base=OWNER, spread=0.6, rng=RNG):
    """One embedding of a person: their direction plus some pose and light noise."""
    return faceprint._unit(base + spread * faceprint._unit(rng.normal(size=128)))


def owner_print(spread=0.6, count=24):
    return build_face_print([view(spread=spread) for _ in range(count)], ["straight"] * count)


OWNER_BOX = (0.40, 0.10, 0.20, 0.26)
GUEST_BOX = (0.75, 0.12, 0.18, 0.24)


def face(box=OWNER_BOX, score=0.95, mouth=None):
    x, y, w, h = box
    return Face(box, score, mouth or (x + w / 2, y + h * 0.8))


def hand(wrist, side="Right", score=0.95, size=0.1):
    x, y = wrist
    points = [(x, y, 0.0)] * 21
    points = list(points)
    points[9] = (x, y - size, 0.0)
    return SimpleNamespace(points=points, handedness=side, score=score, label=None, label_score=0.0)


def pose(nose, right=None, left=None, visibility=0.9):
    """33 pose points. `right` / `left` are the owner's own wrists; in the mirrored frame the pose model calls the
    owner's right wrist 15 (see owner.MIRRORED_SIDES)."""
    points = [(0.0, 0.0, 0.0)] * 33
    nx, ny = nose
    points[0] = (nx, ny, 0.99)
    points[2] = (nx - 0.03, ny - 0.03, 0.99)
    points[5] = (nx + 0.03, ny - 0.03, 0.99)
    if right is not None:
        points[15] = (right[0], right[1], visibility)
    if left is not None:
        points[16] = (left[0], left[1], visibility)
    return points


def frame(t, hands, mouth=None):
    return SimpleNamespace(t=t, hands=hands, mouth=mouth, face_width=0.2 if mouth else 0.0, typing=False)


def centre(box):
    return box[0] + box[2] / 2, box[1] + box[3] / 2


class ShotQualityTests(unittest.TestCase):
    def test_one_big_sharp_face_is_good(self):
        self.assertIsNone(shot_problem([face()], 80.0))

    def test_two_faces_are_rejected(self):
        self.assertEqual(shot_problem([face(), face(GUEST_BOX, 0.7)], 80.0), "two faces")

    def test_an_unsure_second_face_is_ignored(self):
        self.assertIsNone(shot_problem([face(), face(GUEST_BOX, 0.4)], 80.0))

    def test_too_small_blurry_and_missing(self):
        self.assertEqual(shot_problem([face((0.45, 0.2, 0.08, 0.1))], 80.0), "too small")
        self.assertEqual(shot_problem([face()], 10.0), "blurry")
        self.assertEqual(shot_problem([], 80.0), "no face")
        self.assertEqual(shot_problem([face(score=0.65)], 80.0), "no face")


class FacePrintTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"JARVIS_HOME": self.temp.name})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.temp.cleanup)

    def test_owner_matches_guest_does_not(self):
        fp = owner_print()
        for _ in range(20):
            self.assertTrue(fp.is_owner(view()))
            self.assertFalse(fp.is_owner(view(GUEST)))
            self.assertFalse(fp.is_owner(faceprint._unit(RNG.normal(size=128))))

    def test_score_is_the_better_of_centroid_and_nearest_two(self):
        turned = faceprint._unit(RNG.normal(size=128))  # a view unlike the average
        bank = [view(spread=0.3) for _ in range(6)] + [turned, faceprint._unit(turned + 0.05 * OWNER)]
        fp = FacePrint(faceprint._unit(np.mean(bank, axis=0)), bank)
        centroid_score = faceprint.similarity(fp.centroid, turned)
        self.assertGreater(fp.score(turned), centroid_score + 0.2)
        self.assertAlmostEqual(fp.score(turned), np.mean(sorted(np.stack(bank) @ turned)[-2:]), places=5)
        straight = view(spread=0.3)
        self.assertGreaterEqual(fp.score(straight), faceprint.similarity(fp.centroid, straight) - 1e-6)

    def test_calibration_starts_at_sface_bar_and_never_goes_under_the_floor(self):
        tight = owner_print(spread=0.3)
        self.assertEqual(tight.threshold, faceprint.DEFAULT_THRESHOLD)
        rng = np.random.default_rng(3)
        loose = build_face_print([view(spread=1.6, rng=rng) for _ in range(24)])
        self.assertLess(loose.threshold, faceprint.DEFAULT_THRESHOLD)
        self.assertGreaterEqual(loose.threshold, faceprint.FLOOR)
        self.assertAlmostEqual(loose.threshold, max(faceprint.FLOOR, loose.calibration["owner_low"] - 0.05), places=3)
        very_loose = owner_print(spread=3.0)
        self.assertEqual(very_loose.threshold, faceprint.FLOOR)
        self.assertEqual(very_loose.calibration["shots"], 24)
        with self.assertRaises(ValueError):
            build_face_print([view()] * 3)

    def test_threshold_env_cannot_go_under_the_floor(self):
        fp = owner_print()
        with patch.dict(os.environ, {"JARVIS_FACE_THRESHOLD": "0.1"}):
            self.assertEqual(fp.bar(), faceprint.FLOOR)
        with patch.dict(os.environ, {"JARVIS_FACE_THRESHOLD": "0.5"}):
            self.assertEqual(fp.bar(), 0.5)

    def test_save_load_forget_keeps_only_numbers(self):
        fp = owner_print()
        path = faceprint.save_face_print(fp)
        self.assertEqual(path, Path(self.temp.name) / "faceprint.json")
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(set(data), {"version", "model", "note", "centroid", "bank", "steps", "threshold",
                                     "calibration", "created"})
        self.assertEqual(len(data["bank"]), 24)
        loaded = faceprint.load_face_print()
        probe = view()
        self.assertAlmostEqual(loaded.score(probe), fp.score(probe), places=3)
        self.assertEqual(loaded.threshold, round(fp.threshold, 3))
        self.assertTrue(faceprint.forget_face())
        self.assertFalse(path.exists())
        self.assertIsNone(faceprint.load_face_print())
        self.assertFalse(faceprint.forget_face())

    def test_unreadable_print_is_ignored(self):
        path = faceprint.print_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{not json", encoding="utf-8")
        self.assertIsNone(faceprint.load_face_print())
        path.write_text(json.dumps({"centroid": [0.1] * 12}), encoding="utf-8")
        self.assertIsNone(faceprint.load_face_print())


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class EnrollerTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.said = []
        self.sharp = 80.0
        self.person = OWNER
        self.enroller = FaceEnroller(lambda image, f: view(self.person), lambda image, f: self.sharp, self.said.append,
                                     clock=self.clock)

    def run_for(self, seconds, faces, step=0.1):
        end = self.clock.now + seconds
        while self.clock.now < end and not self.enroller.done:
            self.clock.now += step
            self.enroller.feed(None, faces)

    def test_walks_through_every_pose_and_builds_a_print(self):
        self.assertEqual(self.enroller.status()["prompt"], "Getting ready...")
        self.run_for(0.5, [face()])
        self.assertEqual(self.said, [])  # Jarvis's own reply comes first
        self.run_for(2.0, [face()])
        self.assertEqual(self.said[0], faceprint.STEPS[0][1])
        self.assertEqual(self.enroller.status()["step"], 1)
        self.run_for(60, [face()])
        self.assertTrue(self.enroller.done)
        self.assertEqual(self.said, [line for _key, line in faceprint.STEPS])
        self.assertEqual(len(self.enroller.embeddings), len(faceprint.STEPS) * faceprint.SHOTS_PER_STEP)
        self.assertEqual(self.enroller.result.steps[:3], ["straight"] * 3)
        self.assertEqual(self.enroller.result.steps[-1], "glasses")
        self.assertTrue(self.enroller.result.is_owner(view()))
        self.assertIsNone(self.enroller.status())

    def test_bad_frames_are_not_kept_and_get_a_hint(self):
        self.run_for(2.5, [face()])  # first prompt said
        self.run_for(5, [face(), face(GUEST_BOX, 0.9)])
        self.assertEqual(self.enroller.embeddings, [])
        self.assertIn(faceprint.HINTS["two faces"], self.said)
        self.run_for(5, [face((0.45, 0.2, 0.06, 0.08))])
        self.assertEqual(self.enroller.embeddings, [])
        self.assertIn(faceprint.HINTS["too small"], self.said)
        self.sharp = 5.0
        self.run_for(1.5, [face()])
        self.assertEqual(self.enroller.last_problem, "blurry")

    def test_someone_else_mid_way_is_not_kept(self):
        self.run_for(10, [face()])
        kept = len(self.enroller.embeddings)
        self.assertGreaterEqual(kept, 3)
        self.person = GUEST
        self.run_for(3, [face()])
        self.assertEqual(len(self.enroller.embeddings), kept)
        self.assertEqual(self.enroller.last_problem, "someone else")

    def test_a_step_with_no_good_shot_is_skipped_and_too_few_saves_nothing(self):
        self.run_for(200, [])
        self.assertTrue(self.enroller.done)
        self.assertIsNone(self.enroller.result)
        self.assertEqual(self.enroller.error, "not enough good views")
        self.assertEqual(len(self.enroller.skipped), len(faceprint.STEPS))

    def test_waits_while_jarvis_is_talking(self):
        talking = [True]
        enroller = FaceEnroller(lambda image, f: view(), None, self.said.append, busy=lambda: talking[0],
                                clock=self.clock)
        for _ in range(50):
            self.clock.now += 0.1
            enroller.feed(None, [face()])
        self.assertEqual(self.said, [])
        talking[0] = False
        for _ in range(3):
            self.clock.now += 0.1
            enroller.feed(None, [face()])
        self.assertEqual(self.said, [faceprint.STEPS[0][1]])
        talking[0] = True  # the prompt is being spoken: no shots yet
        for _ in range(20):
            self.clock.now += 0.1
            enroller.feed(None, [face()])
        self.assertEqual(enroller.embeddings, [])
        talking[0] = False
        for _ in range(12):
            self.clock.now += 0.1
            enroller.feed(None, [face()])
        self.assertGreaterEqual(len(enroller.embeddings), 1)


class OwnerTests(unittest.TestCase):
    """Owner (face OWNER_BOX, wrists under it) and a guest (GUEST_BOX) in frame."""

    def setUp(self):
        self.tracker = OwnerTracker()
        self.checked = []
        self.t = 10.0

    def identify(self, f):
        self.checked.append(f.box)
        return 0.7 if f.box[0] < 0.6 else 0.05  # the owner sits left of the guest

    def see_faces(self, faces=None):
        faces = [face(), face(GUEST_BOX)] if faces is None else faces
        self.tracker.faces(self.t, faces, self.identify, 0.363)

    def step(self, hands, poses=None, faces=None, dt=1 / 30):
        """One frame: faces (when given), the hands, then the poses of the same frame."""
        self.t += dt
        if faces is not None:
            self.see_faces(faces)
        flags = self.tracker.hands(self.t, hands)
        if poses is not None:
            self.tracker.poses(self.t, poses)
            flags = self.tracker.hands(self.t + 0.001, hands)
        return flags

    def both_poses(self, owner_right=(0.30, 0.65), guest_right=(0.85, 0.65), owner_left=(0.50, 0.95)):
        return [pose(centre(GUEST_BOX), right=guest_right), pose(centre(OWNER_BOX), right=owner_right, left=owner_left)]

    def test_owner_and_guest_in_frame(self):
        self.see_faces()
        self.assertTrue(self.tracker.owner_seen(self.t))
        mine, theirs = hand((0.30, 0.65)), hand((0.85, 0.65))
        self.assertEqual(self.step([mine, theirs], self.both_poses()), [True, False])
        for _ in range(5):  # between pose frames, the hands are followed
            self.assertEqual(self.step([mine, theirs]), [True, False])

    def test_pose_that_arrives_before_its_hands(self):
        self.see_faces()
        self.t += 1 / 30
        self.tracker.poses(self.t, self.both_poses())
        self.assertEqual(self.tracker.hands(self.t, [hand((0.30, 0.65)), hand((0.85, 0.65))]), [True, False])

    def test_hands_crossing_are_sorted_out_by_the_next_pose(self):
        self.see_faces()
        self.step([hand((0.30, 0.65)), hand((0.80, 0.65))], self.both_poses(guest_right=(0.80, 0.65)))
        a, b = 0.30, 0.80
        for _ in range(10):  # the owner's hand moves right, the guest's left, through each other
            a, b = a + 0.05, b - 0.05
            self.step([hand((a, 0.65)), hand((b, 0.65))])
        self.assertAlmostEqual(a, 0.80)
        flags = self.step([hand((a, 0.65)), hand((b, 0.65))],
                          self.both_poses(owner_right=(a, 0.65), guest_right=(b, 0.65)))
        self.assertEqual(flags, [True, False])

    def test_owner_face_lost_then_regained(self):
        self.see_faces()
        mine = hand((0.30, 0.65))
        self.assertEqual(self.step([mine], self.both_poses()), [True])
        for _ in range(int(OWNER_HOLD * 30) + 5):  # the owner turns away / walks off: no face for over a second
            flags = self.step([mine], faces=[face(GUEST_BOX)] if _ % 6 == 0 else None)
        self.assertEqual(flags, [False])
        self.assertFalse(self.tracker.owner_seen(self.t))
        gated, owner = self.tracker.gate(frame(self.t + 0.01, [mine]), enrolled=True)
        self.assertEqual((gated.hands, owner), ([], "no face"))
        # face back: the hand near the owner's face (nearer it than the guest's) is the owner's again at once
        self.assertEqual(self.step([mine], faces=[face(), face(GUEST_BOX)]), [True])
        self.assertEqual(self.step([mine], self.both_poses()), [True])

    def test_handedness_disagreement(self):
        self.see_faces()
        sure_left = hand((0.30, 0.65), side="Left", score=0.95)  # where the owner's RIGHT wrist is
        self.assertEqual(self.step([sure_left], self.both_poses()), [False])
        gated, owner = self.tracker.gate(frame(self.t + 0.002, [sure_left]), enrolled=True)
        self.assertEqual((gated.hands, owner), ([], "not you"))
        unsure = hand((0.30, 0.65), side="Left", score=0.5)
        tracker = self.tracker = OwnerTracker()
        self.see_faces()
        self.assertEqual(self.step([unsure], self.both_poses()), [True])
        self.assertIs(tracker, self.tracker)

    def test_a_hidden_owner_wrist_leaves_it_to_the_faces(self):
        self.see_faces()
        other = hand((0.55, 0.80))  # far from the one visible owner wrist: might be the hidden one
        # no pose judgement; nearer the owner's face than the guest's, so the face rule takes it as the owner's
        self.assertEqual(self.step([other], [pose(centre(OWNER_BOX), right=(0.30, 0.65))]), [True])
        self.assertFalse(self.tracker.judged_other(self.t))
        both = [pose(centre(OWNER_BOX), right=(0.30, 0.65), left=(0.70, 0.65))]
        self.step([other], both)
        self.assertTrue(self.tracker.judged_other(self.t))

    def test_face_is_followed_between_checks(self):
        self.see_faces()
        self.checked.clear()
        self.t += 0.2
        moved = (0.41, 0.11, 0.20, 0.26)
        self.see_faces([face(moved), face(GUEST_BOX)])
        self.assertEqual(self.checked, [])  # followed by overlap, no face print check needed yet
        self.assertEqual(self.tracker.face_box, moved)
        self.t += 0.3
        self.see_faces([face(moved), face(GUEST_BOX)])
        self.assertEqual(self.checked, [moved])  # checked again (and the guest's face is not even looked at)

    def test_someone_else_in_the_owners_place_is_dropped_at_once(self):
        self.see_faces([face()])
        self.t += 0.5
        self.tracker.faces(self.t, [face()], lambda f: 0.05, 0.363)
        self.assertFalse(self.tracker.owner_seen(self.t))

    def test_mouth_only_from_the_owner(self):
        self.see_faces()
        self.step([hand((0.30, 0.65))], self.both_poses())
        guest_mouth = (centre(GUEST_BOX)[0], GUEST_BOX[1] + 0.2)
        owner_mouth = (centre(OWNER_BOX)[0], OWNER_BOX[1] + 0.2)
        self.assertIsNone(self.tracker.gate(frame(self.t, [], guest_mouth), enrolled=True)[0].mouth)
        self.assertEqual(self.tracker.gate(frame(self.t, [], owner_mouth), enrolled=True)[0].mouth, owner_mouth)

    def test_gate_modes(self):
        hands = [hand((0.30, 0.65)), hand((0.85, 0.65))]
        out, owner = self.tracker.gate(frame(self.t, hands, (0.5, 0.3)), enrolled=False)
        self.assertEqual((len(out.hands), out.mouth, owner), (2, (0.5, 0.3), "not learned"))
        out, owner = self.tracker.gate(frame(self.t, hands, (0.5, 0.3)), enrolled=False, strict=True)
        self.assertEqual((out.hands, out.mouth, owner), ([], None, "not learned"))
        out, owner = self.tracker.gate(frame(self.t, hands), enrolled=True)
        self.assertEqual((out.hands, owner), ([], "no face"))  # enrolled, owner not seen: nothing fires
        self.see_faces()
        self.step(hands, self.both_poses())
        out, owner = self.tracker.gate(frame(self.t + 0.003, hands), enrolled=True)
        self.assertEqual((len(out.hands), out.hands[0].points[0][:2], owner), (1, (0.30, 0.65), "you"))
        out, owner = self.tracker.gate(frame(self.t + 0.004, [hands[1]]), enrolled=True)
        self.assertEqual((out.hands, owner), ([], "not you"))


class RealModelTests(unittest.TestCase):
    def test_models_load_and_run_on_a_blank_picture(self):
        folder = Path.home() / ".jarvis" / "models"
        paths = {name: folder / name for name in faceprint.MODEL_URLS}
        if not all(path.exists() for path in paths.values()):
            self.skipTest("the face models are not downloaded")
        models = faceprint.FaceModels(paths)
        blank = np.zeros((480, 640, 3), dtype=np.uint8)
        self.assertEqual(models.detect(blank), [])
        row = np.array([200, 100, 150, 150, 240, 160, 310, 160, 275, 195, 250, 225, 300, 225, 0.9], np.float32)
        embedding = models.embed(blank, Face((0.3, 0.2, 0.23, 0.31), 0.9, None, row))
        self.assertEqual(embedding.shape, (128,))
        self.assertAlmostEqual(float(np.linalg.norm(embedding)), 1.0, places=4)
        self.assertGreaterEqual(models.sharpness(blank, Face((0.3, 0.2, 0.23, 0.31))), 0.0)


if __name__ == "__main__":
    unittest.main()


class CameraMeasuredOwnershipTests(unittest.TestCase):
    """Cases measured on the owner's camera, 2026-12-08 (D129 fix)."""

    def _tracker_with_owner(self, t, faces):
        from jarvis.vision.faceprint import Face
        from jarvis.vision.owner import OwnerTracker

        tracker = OwnerTracker()
        boxes = [Face(box=b, score=0.9) if "score" in Face.__dataclass_fields__ else Face(box=b) for b in faces]
        tracker.faces(t, boxes, lambda face: 0.9 if face.box == faces[0] else 0.0, 0.363)
        return tracker

    def _hand(self, wrist, side="Right"):
        from jarvis.vision.recognizer import Hand

        x, y = wrist
        points = [(x, y, 0.0)] + [(x, y - 0.12, 0.0)] * 20  # wrist, then a knuckle 0.12 above (hand size 0.12)
        return Hand(points=points, handedness=side, score=0.97)

    def test_a_raised_hand_near_the_face_is_the_owners_without_a_pose_wrist(self):
        tracker = self._tracker_with_owner(1.0, [(0.38, 0.15, 0.24, 0.32)])
        self.assertEqual(tracker.hands(1.02, [self._hand((0.64, 0.65))]), [True])

    def test_a_hand_nearer_another_face_is_not_the_owners(self):
        tracker = self._tracker_with_owner(1.0, [(0.10, 0.20, 0.2, 0.27), (0.70, 0.20, 0.2, 0.27)])
        self.assertEqual(tracker.hands(1.02, [self._hand((0.80, 0.70))]), [False])

    def test_the_pose_wrist_about_one_hand_size_away_counts(self):
        tracker = self._tracker_with_owner(1.0, [(0.38, 0.15, 0.24, 0.32)])
        hand = self._hand((0.64, 0.65), side="Right")
        tracker.hands(1.02, [hand])
        pose = [(0.5, 0.3, 1.0)] * 33
        pose[0], pose[2], pose[5] = (0.5, 0.3, 1.0), (0.47, 0.27, 1.0), (0.53, 0.27, 1.0)
        pose[15] = (0.73, 0.71, 0.83)  # 0.85 hand sizes away, as measured; landmark 15 = the owner's right
        pose[16] = (0.04, 1.48, 0.03)
        tracker.poses(1.02, [pose])
        self.assertEqual(tracker.hands(1.05, [hand]), [True])

    def test_mediapipe_labels_are_swapped_back_to_the_real_hand(self):
        from jarvis.vision.gestures import _true_side

        self.assertEqual(_true_side("Left"), "Right")
        self.assertEqual(_true_side("Right"), "Left")

    def _swipe_hand(self, x, y=0.28):
        """An open hand (size about 0.12) centred at (x, y): wide enough to cover a face it passes over."""
        from jarvis.vision.recognizer import Hand

        points = [(x, y + 0.08, 0.0)] + [(x + dx, y - 0.06, 0.0) for dx in (-0.08, -0.04, 0.0, 0.04, 0.08)] * 4
        return Hand(points=points, handedness="Right", score=0.97)

    def test_a_swipe_across_the_face_keeps_the_owner(self):
        """D134: the owner's hand in front of the face makes the face print score low; that is not someone else."""
        box = (0.38, 0.15, 0.24, 0.32)
        tracker = self._tracker_with_owner(1.0, [box])
        t, x = 1.0, 0.15
        results = []
        while x <= 0.85:  # about 0.6 s across the frame, through the face
            t += 1 / 15
            results += tracker.hands(t, [self._swipe_hand(x)])
            if 0.35 <= x <= 0.65:  # the face check lands while the hand covers the face, and scores it badly
                tracker.faces(t, [Face(box=box, score=0.9)], lambda face: 0.05, 0.363)
            x += 0.05
        self.assertTrue(all(results), results)
        self.assertTrue(tracker.owner_seen(t))

    def test_a_low_score_without_the_owners_hand_in_front_is_still_someone_else(self):
        box = (0.38, 0.15, 0.24, 0.32)
        tracker = self._tracker_with_owner(1.0, [box])
        tracker.faces(1.5, [Face(box=box, score=0.9)], lambda face: 0.05, 0.363)
        self.assertFalse(tracker.owner_seen(1.5))

    def test_cover_never_lasts_past_the_hold(self):
        from jarvis.vision.owner import COVER_HOLD

        box = (0.38, 0.15, 0.24, 0.32)
        tracker = self._tracker_with_owner(1.0, [box])
        t = 1.0
        while t < 1.0 + COVER_HOLD + 0.5:  # a hand parked over the face: the owner drops after COVER_HOLD
            t += 0.1
            tracker.hands(t, [self._swipe_hand(0.5)])
        self.assertFalse(tracker.owner_seen(t))
