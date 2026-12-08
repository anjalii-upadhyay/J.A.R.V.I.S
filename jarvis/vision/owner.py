# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L82-89 class _HandTrack
# L92-98 def hand_size: Wrist to middle-finger knuckle, as the recogniser measures it.
# L101-102 def _dist
# L105-111 def _hand_box
# L114-122 def _covers: Does the hand box overlap at least COVER_SHARE of the face box?
# L125-371 class OwnerTracker
#   L126-131 __init__
#   L133-147 reset
# L149 --- the owner's face ---
#   L151-157 owner_seen
#   L159-162 covered: Is the owner's own hand in front of the owner's face (or was it a momen…
#   L164-199 faces: Faces found at time t. `identify(face)` is the face print score (costly…
#   L201-208 _set_face
#   L210-213 mouth_ok: Is this mouth on the owner's (confirmed) face?
# L215 --- the owner's body ---
#   L217-254 poses: Pose results for the frame taken at t: each pose 33 (x, y, visibility).…
#   L256-272 _judge
# L275 --- hands ---
#   L277-318 hands: One hand frame: follow each hand from the last frame, and say which are…
#   L320-338 _by_face: Whose hand, from faces alone (when no pose wrist judged it): the owner'…
#   L340-344 judged_other: Is a hand in view judged NOT the owner's (recently)?
# L346 --- the gate ---
#   L348-371 gate: (the frame with only the owner's hands and mouth, "you" | "not you" | "…
# L374-380 def _with
# ==== END FILE MAP ====
"""Whose hand is it? Only the owner's hands may drive gestures (D129, docs/gestures.md "Only the owner's hand").

A face can be recognised, a hand cannot. So the owner is found by face (the face print, faceprint.py), the owner's
body by pose (the pose whose nose and eyes sit inside the owner's face box), and a hand is the owner's when its wrist
is where the owner's pose has a wrist. Face and pose run at a few frames a second; in between, the owner's face box
is followed by overlap (IoU) and each hand by its nearest wrist, so identity carries over to the 30 fps hand frames.
Anything not confirmed for OWNER_HOLD seconds is dropped.

Pure Python + numpy: the runtime feeds it faces, poses and hand frames; the tests feed it numbers. All coordinates
are 0..1 in the mirrored (owner's) view. Thread-safe: faces, poses and hands arrive on different threads.
"""

from __future__ import annotations

import copy
import math
import threading
from collections import deque
from dataclasses import dataclass
from typing import Callable

from jarvis.vision.faceprint import Face, inside, iou

FACE_IOU = 0.3  # a face overlapping the owner's last box this much is the owner's face, followed
RECONFIRM = 0.4  # a followed face is checked against the face print again this often (s)
OWNER_HOLD = 1.0  # the owner (face, and each hand's judgement) is dropped after this long unconfirmed (s)
CLEARLY_OTHER = 0.2  # a followed face scoring this low against the face print is someone else at once
# ... unless the owner's own hand is in front of it (a swipe across the face, D134): then it is "covered", and the
# owner is kept, unconfirmed, for up to COVER_HOLD after the last confirmation.
COVER_SHARE = 0.15  # an owner's hand box overlapping this share of the face box covers the face
COVER_GRACE = 0.6  # the face counts as covered for this long after the hand last overlapped it (s)
COVER_HOLD = 2.5  # the owner is kept through a covered face at most this long after the last confirmation (s)
FACE_PAD = 0.25  # nose and eyes may sit this far (share of the box) outside the face box
WRIST_HAND_SIZES = 1.2  # a hand's wrist within this many hand sizes of the owner's pose wrist is the owner's
# (measured 2026-12-08 on the owner's camera: 0.76-1.02 when the pose saw the wrist; 0.6 rejected the owner)
NEAR_FACE_WIDTHS = 3.5  # without a pose wrist: a hand this close to the owner's face (in face widths), and closer
#   to it than to any other face, is the owner's (raised wrists are often invisible to the pose model)
WRIST_MIN_VISIBILITY = 0.3  # a pose wrist less visible than this is not used
SIDE_MIN_SCORE = 0.6  # a hand's handedness this sure must agree with the pose wrist's side
HAND_TRACK_DIST = 0.2  # a hand within this (frame units) of a hand in the last frame is the same hand
HAND_TRACK_GAP = 0.3  # ... if that was at most this long ago (s)
POSE_MATCH_DT = 0.05  # a pose result belongs to the hand frame taken within this of it (s)
HISTORY = 1.0  # hand frames are kept this long for pose results that arrive late (s)
MIN_HAND_SIZE = 0.03

# Pose landmarks (MediaPipe's 33-point body model).
NOSE, LEFT_EYE, RIGHT_EYE = 0, 2, 5
# The pose model names wrists by the body it sees. Frames are mirrored before they go in, so its "left wrist" (15) is
# the owner's right. Checked on camera 2026-12-08: landmark 15 sat on the owner's raised right hand.
# JARVIS_POSE_SIDES=plain swaps it back.
MIRRORED_SIDES = {15: "Right", 16: "Left"}
PLAIN_SIDES = {15: "Left", 16: "Right"}


@dataclass
class _HandTrack:
    id: int
    wrist: tuple
    side: str | None
    t: float
    owner: bool | None = None  # None: not judged yet
    judged_at: float = -1e9
    box: tuple | None = None  # (x, y, w, h) around the hand's points


def hand_size(points) -> float:
    """Wrist to middle-finger knuckle, as the recogniser measures it."""
    try:
        (x0, y0), (x9, y9) = points[0][:2], points[9][:2]
        return max(MIN_HAND_SIZE, math.hypot(x9 - x0, y9 - y0))
    except (IndexError, TypeError):
        return MIN_HAND_SIZE


def _dist(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _hand_box(points) -> tuple | None:
    try:
        xs = [float(p[0]) for p in points]
        ys = [float(p[1]) for p in points]
    except (IndexError, TypeError, ValueError):
        return None
    return (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))


def _covers(hand_box, face_box) -> bool:
    """Does the hand box overlap at least COVER_SHARE of the face box?"""
    if hand_box is None or face_box is None:
        return False
    hx, hy, hw, hh = hand_box
    fx, fy, fw, fh = face_box[:4]
    w = min(hx + hw, fx + fw) - max(hx, fx)
    h = min(hy + hh, fy + fh) - max(hy, fy)
    return w > 0 and h > 0 and w * h >= COVER_SHARE * max(fw * fh, 1e-6)


class OwnerTracker:
    def __init__(self, sides: dict[int, str] | None = None):
        import os

        self.sides = sides or (PLAIN_SIDES if os.getenv("JARVIS_POSE_SIDES", "").lower() == "plain" else MIRRORED_SIDES)
        self.lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with getattr(self, "lock", threading.RLock()):
            self.face_box: tuple | None = None
            self.face_seen_at = -1e9
            self.face_confirmed_at = -1e9
            self.face_score: float | None = None
            self.wrists: dict[str, tuple] = {}  # the owner's pose wrists, by side
            self.wrists_at = -1e9
            self.tracks: list[_HandTrack] = []
            self.history: deque = deque()  # (t, [(track id, wrist, side, side score, size)])
            self._pending_pose: tuple | None = None
            self._next_id = 1
            self.all_faces: list[tuple] = []  # every face box in the last face check (owner's and others')
            self.all_faces_at = -1e9
            self.covered_at = -1e9  # last time one of the owner's hands was in front of the owner's face

    # --- the owner's face ---------------------------------------------------------------------------------------

    def owner_seen(self, t: float) -> bool:
        with self.lock:
            if self.face_box is None:
                return False
            if t - self.face_confirmed_at <= OWNER_HOLD and t - self.face_seen_at <= OWNER_HOLD:
                return True
            return self.covered(t) and t - self.face_confirmed_at <= COVER_HOLD

    def covered(self, t: float) -> bool:
        """Is the owner's own hand in front of the owner's face (or was it a moment ago)?"""
        with self.lock:
            return t - self.covered_at <= COVER_GRACE

    def faces(self, t: float, faces: list[Face], identify: Callable[[Face], float], threshold: float) -> None:
        """Faces found at time t. `identify(face)` is the face print score (costly: called only when needed, and
        never under the lock, so hand frames are not held up)."""
        with self.lock:
            box, seen, confirmed = self.face_box, self.face_seen_at, self.face_confirmed_at
            self.all_faces, self.all_faces_at = [tuple(f.box) for f in faces], t
        followed = None
        if box is not None and t - seen <= OWNER_HOLD and faces:
            best = max(faces, key=lambda f: iou(f.box, box))
            if iou(best.box, box) >= FACE_IOU:
                followed = best
        if followed is not None:
            if t - confirmed < RECONFIRM:
                self._set_face(followed, t, confirmed=False)
                return
            score = identify(followed)
            if score >= threshold:
                self._set_face(followed, t, confirmed=True, score=score)
                return
            if score > CLEARLY_OTHER or self.covered(t):
                # turned away, or the owner's hand is in front of the face: follow, unconfirmed
                self._set_face(followed, t, confirmed=False, score=score)
                return
            with self.lock:
                self.face_box, self.face_score = None, score  # someone else stepped into the owner's place
        found, found_score = None, None
        for face in sorted((f for f in faces if f is not followed), key=lambda f: -f.box[2]):
            score = identify(face)
            if score >= threshold and (found_score is None or score > found_score):
                found, found_score = face, score
        if found is not None:
            self._set_face(found, t, confirmed=True, score=found_score)
            return
        with self.lock:
            if self.face_box is not None and t - self.face_seen_at > OWNER_HOLD and not self.covered(t):
                self.face_box = None

    def _set_face(self, face: Face, t: float, *, confirmed: bool, score: float | None = None) -> None:
        with self.lock:
            self.face_box = tuple(face.box)
            self.face_seen_at = t
            if confirmed:
                self.face_confirmed_at = t
            if score is not None:
                self.face_score = score

    def mouth_ok(self, mouth, t: float) -> bool:
        """Is this mouth on the owner's (confirmed) face?"""
        with self.lock:
            return self.owner_seen(t) and inside(mouth, self.face_box, 0.1)

    # --- the owner's body -----------------------------------------------------------------------------------------

    def poses(self, t: float, poses: list) -> None:
        """Pose results for the frame taken at t: each pose 33 (x, y, visibility). The owner's pose is the one whose
        nose and eyes are inside the owner's face box; its wrists judge the hands of that same frame."""
        with self.lock:
            if not self.owner_seen(t):
                self.wrists = {}
                return
            box = self.face_box
            centre = (box[0] + box[2] / 2, box[1] + box[3] / 2)
            best, best_key = None, None
            for pose in poses or []:
                try:
                    head = [pose[i] for i in (NOSE, LEFT_EYE, RIGHT_EYE)]
                except (IndexError, TypeError):
                    continue
                hits = sum(inside(p, box, FACE_PAD) for p in head)
                if hits < 2:
                    continue
                key = (hits, -_dist(head[0], centre))
                if best_key is None or key > best_key:
                    best, best_key = pose, key
            if best is None:
                return
            wrists = {}
            for index, side in self.sides.items():
                try:
                    x, y, visibility = best[index][:3]
                except (IndexError, TypeError, ValueError):
                    continue
                if visibility is None or visibility >= WRIST_MIN_VISIBILITY:
                    wrists[side] = (float(x), float(y))
            self.wrists, self.wrists_at = wrists, t
            entry = min(self.history, key=lambda e: abs(e[0] - t), default=None)
            if entry is not None and abs(entry[0] - t) <= POSE_MATCH_DT:
                self._judge(entry, wrists, t)
                self._pending_pose = None
            else:
                self._pending_pose = (t, wrists)  # the hands of that frame have not arrived yet

    def _judge(self, entry, wrists: dict, t: float) -> None:
        if not wrists:
            return
        tracks = {track.id: track for track in self.tracks}
        for track_id, wrist, side, side_score, size in entry[1]:
            track = tracks.get(track_id)
            if track is None:
                continue
            near_side, distance = min(((s, _dist(wrist, w)) for s, w in wrists.items()), key=lambda item: item[1])
            close = distance <= WRIST_HAND_SIZES * size
            agrees = side is None or side_score < SIDE_MIN_SCORE or side == near_side
            if close and agrees:
                track.owner, track.judged_at = True, t
            elif close and not agrees:
                track.owner, track.judged_at = False, t  # the owner's wrist is there, but it is the wrong hand
            elif len(wrists) == len(self.sides):
                track.owner, track.judged_at = False, t  # both owner wrists seen, and this hand is at neither
            # else: one owner wrist hidden; this hand may be that one: no judgement

    # --- hands ----------------------------------------------------------------------------------------------------

    def hands(self, t: float, hands: list) -> list[bool]:
        """One hand frame: follow each hand from the last frame, and say which are the owner's."""
        with self.lock:
            self.tracks = [track for track in self.tracks if t - track.t <= HAND_TRACK_GAP]
            free = list(self.tracks)
            chosen: list[_HandTrack] = []
            entry = []
            for hand in hands:
                points = getattr(hand, "points", None) or []
                if len(points) < 10:
                    chosen.append(None)
                    continue
                wrist = (float(points[0][0]), float(points[0][1]))
                side = getattr(hand, "handedness", None)
                track = min(free, key=lambda tr: _dist(tr.wrist, wrist), default=None)
                if track is None or _dist(track.wrist, wrist) > HAND_TRACK_DIST:
                    track = _HandTrack(self._next_id, wrist, side, t)
                    self._next_id += 1
                    self.tracks.append(track)
                else:
                    free.remove(track)
                track.wrist, track.side, track.t = wrist, side, t
                track.box = _hand_box(points)
                if track.owner is None or t - track.judged_at > OWNER_HOLD:
                    verdict = self._by_face(wrist, t)  # no fresh pose judgement: decide from the faces
                    if verdict is not None:
                        track.owner, track.judged_at = verdict, t
                chosen.append(track)
                entry.append((track.id, wrist, side, float(getattr(hand, "score", 1.0) or 0.0), hand_size(points)))
            self.history.append((t, entry))
            while self.history and t - self.history[0][0] > HISTORY:
                self.history.popleft()
            if self._pending_pose is not None and abs(self._pending_pose[0] - t) <= POSE_MATCH_DT:
                self._judge((t, entry), self._pending_pose[1], self._pending_pose[0])
                self._pending_pose = None
            if self.face_box is not None and any(
                    track is not None and track.owner and t - track.judged_at <= OWNER_HOLD
                    and _covers(track.box, self.face_box) for track in chosen):
                self.covered_at = t
            seen = self.owner_seen(t)
            return [bool(seen and track is not None and track.owner and t - track.judged_at <= OWNER_HOLD)
                    for track in chosen]

    def _by_face(self, wrist, t: float) -> bool | None:
        """Whose hand, from faces alone (when no pose wrist judged it): the owner's if it is near the owner's face
        and nearer to it than to any other face; not the owner's if another face is nearer; else no judgement."""
        if not self.owner_seen(t):
            return None
        bx, by, bw, bh = self.face_box
        own = _dist(wrist, (bx + bw / 2, by + bh / 2)) / max(bw, 1e-3)
        others = []
        if t - self.all_faces_at <= OWNER_HOLD:
            for box in self.all_faces:
                if iou(box, self.face_box) >= FACE_IOU:
                    continue
                x, y, w, h = box
                others.append(_dist(wrist, (x + w / 2, y + h / 2)) / max(w, 1e-3))
        if others and min(others) < own:
            return False
        if own <= NEAR_FACE_WIDTHS:
            return True
        return None

    def judged_other(self, t: float) -> bool:
        """Is a hand in view judged NOT the owner's (recently)?"""
        with self.lock:
            return any(track.owner is False and t - track.t <= HAND_TRACK_GAP and t - track.judged_at <= OWNER_HOLD
                       for track in self.tracks)

    # --- the gate ---------------------------------------------------------------------------------------------

    def gate(self, frame, *, enrolled: bool, strict: bool = False):
        """(the frame with only the owner's hands and mouth, "you" | "not you" | "no face" | "not learned").

        Without a face print every hand passes (unless strict). With one, a hand passes only when it is the owner's,
        and the mouth (finger on lips) only when it is on the owner's face."""
        hands = list(getattr(frame, "hands", None) or [])
        if not enrolled:
            if not strict:
                return frame, "not learned"
            return _with(frame, [], None), "not learned"
        t = float(frame.t)
        flags = self.hands(t, hands)
        kept = [hand for hand, ok in zip(hands, flags) if ok]
        seen = self.owner_seen(t)
        mouth = getattr(frame, "mouth", None)
        if mouth is not None and not self.mouth_ok(mouth, t):
            mouth = None
        if hands and not kept and self.judged_other(t):
            owner = "not you"
        elif seen:
            owner = "you"
        else:
            owner = "no face"
        return _with(frame, kept, mouth), owner


def _with(frame, hands: list, mouth):
    out = copy.copy(frame)
    out.hands = hands
    out.mouth = mouth
    if mouth is None and hasattr(out, "face_width"):
        out.face_width = 0.0
    return out
