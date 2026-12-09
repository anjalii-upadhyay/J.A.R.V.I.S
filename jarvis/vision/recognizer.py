# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L101 --- Thresholds (all distances in normalized frame units unless "hand sizes"; times in seconds) ---
# L211 --- Data ---
# L215-222 class Hand: One hand in one frame: 21 (x, y, z) points in the owner's (mirrored) vi…
# L226-240 class HandFrame: Everything the recogniser needs from one camera frame.
#   L236-237 from_json
#   L239-240 to_json
# L244-251 class GestureEvent: A finished gesture. kind: stop tab_swipe throw desktop_swipe show_deskt…
# L254-259 def _num
# L262-286 def to_json: A HandFrame as a plain dict (one line of a recorded trace).
# L289-323 def from_json: A HandFrame from a dict made by to_json (tolerant: missing or odd field…
# L326 --- Smoothing and geometry ---
# L329-359 class OneEuroFilter: One Euro filter (Casiez et al. 2012) over a whole array at once: one in…
#   L332-337 __init__
#   L340-342 _alpha
#   L344-345 reset
#   L347-359 __call__
# L362-363 def _unit
# L366-367 def _ramp
# L370-372 def hand_size: Wrist to middle-finger knuckle, in the image plane (frame units).
# L375-376 def palm_center
# L379-394 def extension_scores: Per finger (thumb..pinky) how extended it looks from joint geometry alo…
# L397-422 def _sanitize: (21x3 float array, info) for a usable hand, or None (wrong shape, NaN,…
# L425 --- Per-hand tracking ---
# L428-506 class _Track: One hand followed over frames: its filter and the hysteresis states of…
#   L431-446 __init__
#   L448-495 update
#   L498-499 open4
#   L502-503 two
#   L505-506 certainty
# L510-513 class _Hold
# L517-537 class _Stroke
#   L523-537 summary
# L540 --- The recogniser ---
# L543-1056 class Recognizer: Turns a stream of HandFrames into deliberate GestureEvents.
#   L550-560 __init__
#   L564-577 reset: Forget everything (hands, holds, motions, cooldown).
#   L579-585 feed: One camera frame in, the gestures it completed out. Never raises.
#   L587-592 status: What the recogniser sees now, for the HUD (see docs/gestures.md).
#   L596-603 _reset_motion
#   L606-609 _blank_status
#   L611-686 _feed
#   L688-711 _update_tracks
#   L713-731 _choose_primary: The hand that drives gestures: the larger and more central one, with so…
#   L733-734 _primary_lost
#   L736-749 _classify
#   L751-760 _track_rearm
#   L764-777 _emit
#   L779-791 _speed_hand_sizes
#   L793-797 _vx
#   L799-821 _update_hold
#   L823-851 _update_strokes
#   L853-889 _end_stroke
#   L891-906 _exit_stroke: The hand left the frame (or the zone) in the middle of a stroke: judge…
#   L909-910 _stroke_hand
#   L912-936 _check_down: "Hand down" (D139): an open hand dropping fast and mostly straight down…
#   L938-960 _near_miss: One log line for a sideways stroke that almost counted, with the reason…
#   L962-975 _swipe_kind
#   L977-982 _check_pending
#   L984-990 _fire_swipe
#   L992-1015 _wave_chain: (swings in the current alternating chain, its open-hand share).
#   L1017-1023 _check_wave
#   L1027-1056 _finish_status
# L1063-1064 def t_since
# L1067-1070 def _is_throw: A pinch stroke (D143): pinched for most of it, or pinched as it starts…
# L1073-1079 def _stroke_kind: Which sideways gesture a stroke is, by the hand's pose over it (D139):…
# L1082-1086 def _hud_name
# ==== END FILE MAP ====
"""Hand-gesture recogniser (D127, docs/gestures.md part 1): hand points in, deliberate gesture events out.

Pure Python + numpy, no camera and no MediaPipe, so it is fast and testable. Once per camera frame the runtime calls
`Recognizer.feed(HandFrame)`; it returns the `GestureEvent`s that frame completed (usually none). `status()` says what
the recogniser is looking at, for the console's gesture panel.

How a gesture is judged deliberate:
- every point goes through a One Euro filter (smooth at rest, little lag when moving);
- finger extension comes from joint geometry scaled by hand size; MediaPipe's gesture label is only a supporting vote;
- every threshold has hysteresis (a value must cross further back to undo a state);
- the hand must be in the active zone, big enough, and the owner not typing;
- holds need a steady pose and a still hand for a set time; brief flickers (one bad frame) are forgiven;
- motions (swipe, wave) are cut into strokes at speed drops and direction reversals, then judged as a whole;
- after any event there is a cooldown, and the same held pose fires again only after the pose changes or the hand
  leaves.
Coordinates are MediaPipe's normalized image coordinates already mirrored to the owner's view: x grows to the owner's
right, y grows downward. Landmarks use MediaPipe's 21-point indexing.
"""

from __future__ import annotations

import logging
import math
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any

import numpy as np

log = logging.getLogger(__name__)

# --- Thresholds (all distances in normalized frame units unless "hand sizes"; times in seconds) ----------------------
# Smoothing
ONE_EURO_MIN_CUTOFF = 1.2  # Hz; cutoff at rest: lower = steadier points, more lag on slow moves
ONE_EURO_BETA = 8.0  # how fast the cutoff opens with speed (per frame-unit/s); higher = less lag on fast moves
ONE_EURO_D_CUTOFF = 1.0  # Hz; cutoff used to smooth the speed estimate itself
# Deliberate-gesture gates
ZONE_X = (0.03, 0.97)  # active zone, palm centre x range (D135: was 0.12-0.88; swipes ran past it)
ZONE_Y = (0.05, 0.95)  # active zone, palm centre y range
ZONE_MARGIN = 0.02  # zone hysteresis: enter 0.02 inside the box, leave 0.02 outside it
HAND_SIZE_ON = 0.08  # wrist to middle knuckle must exceed this to count as a hand near enough
HAND_SIZE_OFF = 0.072  # ... and drop below this to stop counting
COOLDOWN = 1.0  # no event at all for this long after any event
REARM_TIME = 0.2  # a different pose must last this long before the same held gesture can fire again
HAND_LOST_TIME = 0.3  # a hand unseen (or out of zone) this long has "left": tracks drop and gestures re-arm
MAX_FRAME_GAP = 0.5  # frames further apart than this break any motion in progress
# Finger extension (scores 0..1; 1 = straight and reaching away from the wrist)
FINGER_STRAIGHT_LO = 0.5  # cosine between knuckle->middle-joint and middle-joint->tip below which a finger is bent
FINGER_STRAIGHT_HI = 0.9  # ... and above which it is straight
FINGER_REACH_LO = 1.3  # tip-to-wrist / knuckle-to-wrist below this = curled
FINGER_REACH_HI = 1.8  # ... above this = fully reaching out
THUMB_REACH_LO = 0.9  # thumb tip-to-palm-centre / thumb knuckle-to-palm-centre below this = tucked
THUMB_REACH_HI = 1.2  # ... above this = clearly out
THUMB_STRAIGHT_LO = 0.6  # cosine at the thumb's IP joint below which the thumb is bent
THUMB_STRAIGHT_HI = 0.9  # ... above which it is straight
THUMB_REACH_WEIGHT = 0.7  # share of the thumb score from reach (the rest from straightness)
EXTENDED_ON = 0.62  # finger score to become "extended"
EXTENDED_OFF = 0.42  # finger score to stop being "extended"
LABEL_VOTE_WEIGHT = 0.18  # how far MediaPipe's gesture label (times its score) nudges each finger score
LABEL_MIN_SCORE = 0.5  # labels less sure than this get no vote
THUMB_VERTICAL_ON = 0.7  # thumb knuckle->tip pointing this vertically (cosine) = thumb up / down
THUMB_VERTICAL_OFF = 0.55  # ... and stays up / down until below this
# Holds
HOLD_TIMES = {"stop": 0.5, "yes": 0.5, "no": 0.5, "sleep": 0.5, "count": 0.7}  # steady time before firing
HOLD_MAX_SPEED = 0.8  # hand sizes per second; a faster palm is moving, not holding
HOLD_GRACE = 0.15  # a hold survives a flicker (other pose, speed spike, lost frame) this short
SPEED_WINDOW = 0.15  # palm speed for holds is measured over this window
MOUTH_NEAR_ON = 0.5  # index tip within this many face widths of the mouth = finger on lips
MOUTH_NEAR_OFF = 0.65  # ... and leaves that state beyond this
# Strokes (pieces of horizontal motion between stops and reversals)
VELOCITY_DT = 0.05  # horizontal palm speed is measured over at least this long
STROKE_START_SPEED = 0.4  # frame widths/s that starts a stroke
STROKE_END_SPEED = 0.2  # a stroke ends when slower than this or reversing
STROKE_BACKTRACK = 0.3  # a stroke's start is traced back at most this far to where the motion began
STROKE_BACKTRACK_MIN_SPEED = 0.08  # ... through steps at least this fast
# Swipes
SWIPE_MIN_DISTANCE = 0.18  # horizontal travel, frame widths (D142: was 0.25; the laptop sits close, little room)
SWIPE_MAX_DURATION = 0.7  # longer strokes are drifts, not swipes
SWIPE_MIN_SPEED = 0.45  # mean speed over the stroke, frame widths/s (D142: was 0.6; the wider view slows the numbers)
SWIPE_MIN_PEAK_SPEED = 0.7  # peak speed, frame widths/s (was 0.9)
SWIPE_MAX_SLOPE = 0.5  # vertical travel may be at most this share of the horizontal travel
SWIPE_MAX_WOBBLE = 0.6  # summed vertical path may be at most this share of the horizontal travel
SWIPE_CLEAN_START = 0.1  # the hand must have been tracked and deliberate this long before the stroke began
SWIPE_POSE_FRACTION = 0.6  # share of stroke frames that must show the pose (open hand / two fingers)
SWIPE_CONFIRM = 0.25  # wait this long after a swipe ends: a fast swing back means it was part of a wave
# D139 gestures: two fingers = tabs, pinch and throw = windows, four fingers = desktops, hand down = show desktop.
PINCH_ON = 0.35  # thumb tip to index tip, in hand sizes, to start a pinch
PINCH_OFF = 0.5  # ... and to end it
PINCH_REACH = 1.1  # ... with the index tip at least this many hand sizes from the wrist (a fist's thumb rests on
#   the curled index: 0.7; a pinch: about 1.3)
# D143: the owner's real throws took 0.7-1.0 s and the fingers opened on the way (the release), so a throw is judged
# by the pinch held as it starts, and may be slower than a swipe
THROW_MAX_DURATION = 1.1  # a pinch stroke may last this long
THROW_MIN_SPEED = 0.3  # ... mean frame widths/s
THROW_MIN_PEAK_SPEED = 0.55  # ... peak frame widths/s
THROW_LEAD = 0.3  # the pinch is measured from this long before the stroke through its first half
THROW_LEAD_FRACTION = 0.5  # ... and must show on at least this share of those frames
DOWN_MIN_DISTANCE = 0.16  # (D142: was 0.22) "hand down": the palm drops at least this share of the frame height
DOWN_MAX_DURATION = 0.6  # ... within this long
DOWN_MIN_SPEED = 0.75  # (D142: was 0.9) ... at least this fast on average (frame heights/s; 0.6 let a slow lowering through)
DOWN_MAX_SLANT = 0.6  # ... and moves sideways at most this share of the drop
DOWN_OPEN_FRACTION = 0.6  # ... with an open hand (four fingers out) for this share of the move
EXIT_MIN_DISTANCE = 0.12  # a stroke cut short by the hand leaving needs only this much travel (it was going further)
POSE_BEFORE = 0.3  # the hand's pose this long before a stroke also counts for it (fast motion blurs the fingers)
EXIT_EDGE = 0.15  # a stroke whose hand vanishes within this of the edge it was heading for has left the frame (D135)
# Waves
WAVE_WINDOW = 1.5  # all swings of a wave within this long
WAVE_REVERSALS = 2  # direction reversals needed (three swings)
WAVE_MIN_SWING = 0.5  # each swing at least this many hand sizes across
WAVE_MIN_PEAK_SPEED = 0.45  # each swing at least this fast at its peak, frame widths/s
WAVE_MAX_GAP = 0.35  # at most this pause between swings
WAVE_OPEN_FRACTION = 0.6  # share of swing frames that must show an open hand
WAVE_SIMILAR = 0.5  # a swing at least this share of a swipe's size, right next to it, makes it a wave piece
# Hands
PRIMARY_SWITCH_RATIO = 0.75  # keep the current driving hand unless it scores below this share of the best
CENTRALITY_WEIGHT = 0.5  # how much being off-centre lowers a hand's claim to drive gestures
TRACK_MATCH_DIST = 0.45  # a hand within this of a known hand's palm (frame units) is the same hand (D135: at 15 fps a fast
#   swipe moves over 0.25 between frames, and 0.25 split it into two hands)
MAX_COORD = 3.0  # points further outside the frame than this are garbage
# Console
DONE_SHOW_TIME = 0.8  # status() reports phase "done" this long after an event

# MediaPipe landmark indices
WRIST = 0
THUMB = (1, 2, 3, 4)  # CMC, MCP, IP, tip
FINGERS = ((5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20))  # index..pinky: MCP, PIP, DIP, tip
PALM = (0, 5, 9, 13, 17)
FINGER_NAMES = ("thumb", "index", "middle", "ring", "pinky")
LABELS = ("Open_Palm", "Closed_Fist", "Pointing_Up", "Thumb_Up", "Thumb_Down", "Victory", "ILoveYou")
LABEL_VOTES = {  # label -> vote per finger (thumb..pinky): +1 extended, -1 curled, 0 no opinion
    "Open_Palm": (1, 1, 1, 1, 1),
    "Closed_Fist": (-1, -1, -1, -1, -1),
    "Pointing_Up": (0, 1, -1, -1, -1),
    "Thumb_Up": (1, -1, -1, -1, -1),
    "Thumb_Down": (1, -1, -1, -1, -1),
    "Victory": (0, 1, 1, -1, -1),
    "ILoveYou": (1, 1, -1, -1, 1),
}
CHECK_HOLD, CHECK_SWIPE, CHECK_WAVE = "Held steady", "Distance and speed", "Swings counted"


# --- Data ------------------------------------------------------------------------------------------------------------


@dataclass
class Hand:
    """One hand in one frame: 21 (x, y, z) points in the owner's (mirrored) view, plus MediaPipe's opinions."""

    points: list = field(default_factory=list)
    handedness: str = "Right"
    score: float = 1.0
    label: str | None = None
    label_score: float = 0.0


@dataclass
class HandFrame:
    """Everything the recogniser needs from one camera frame."""

    t: float
    hands: list = field(default_factory=list)
    mouth: tuple | None = None
    face_width: float = 0.0
    typing: bool = False

    @classmethod
    def from_json(cls, data: dict) -> "HandFrame":
        return from_json(data)

    def to_json(self) -> dict:
        return to_json(self)


@dataclass
class GestureEvent:
    """A finished gesture. kind: stop tab_swipe throw desktop_swipe show_desktop yes no count wake sleep (D139);
    value: "left"/"right", 1-5 or None."""

    kind: str
    value: Any
    t: float
    confidence: float


def _num(value: Any, default: float = 0.0) -> float:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if math.isfinite(out) else default


def to_json(frame: HandFrame) -> dict:
    """A HandFrame as a plain dict (one line of a recorded trace)."""

    def r(v: Any) -> Any:
        try:
            return round(float(v), 5)
        except (TypeError, ValueError):
            return None

    return {
        "t": r(frame.t),
        "hands": [
            {
                "handedness": h.handedness,
                "score": r(h.score),
                "label": h.label,
                "label_score": r(h.label_score),
                "points": [[r(c) for c in p] for p in (h.points or [])],
            }
            for h in (frame.hands or [])
        ],
        "mouth": None if frame.mouth is None else [r(c) for c in frame.mouth],
        "face_width": r(frame.face_width),
        "typing": bool(frame.typing),
    }


def from_json(data: dict) -> HandFrame:
    """A HandFrame from a dict made by to_json (tolerant: missing or odd fields get safe defaults)."""
    data = data if isinstance(data, dict) else {}
    hands = []
    for h in data.get("hands") or []:
        if not isinstance(h, dict):
            continue
        points = []
        raw_points = h.get("points")
        for p in raw_points if isinstance(raw_points, (list, tuple)) else []:
            try:
                points.append(tuple(float("nan") if c is None else float(c) for c in p))
            except (TypeError, ValueError):
                points.append((float("nan"),) * 3)
        hands.append(
            Hand(
                points=points,
                handedness=str(h.get("handedness") or "Right"),
                score=_num(h.get("score"), 1.0),
                label=h.get("label") if isinstance(h.get("label"), str) else None,
                label_score=_num(h.get("label_score"), 0.0),
            )
        )
    mouth = data.get("mouth")
    try:
        mouth = (float(mouth[0]), float(mouth[1])) if mouth is not None else None
    except (TypeError, ValueError, IndexError):
        mouth = None
    return HandFrame(
        t=_num(data.get("t"), float("nan")),
        hands=hands,
        mouth=mouth,
        face_width=_num(data.get("face_width"), 0.0),
        typing=bool(data.get("typing")),
    )


# --- Smoothing and geometry ------------------------------------------------------------------------------------------


class OneEuroFilter:
    """One Euro filter (Casiez et al. 2012) over a whole array at once: one independent filter per element."""

    def __init__(self, min_cutoff: float = ONE_EURO_MIN_CUTOFF, beta: float = ONE_EURO_BETA,
                 d_cutoff: float = ONE_EURO_D_CUTOFF):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.x: np.ndarray | None = None
        self.dx: np.ndarray | None = None
        self.t: float | None = None

    @staticmethod
    def _alpha(dt: float, cutoff: np.ndarray | float) -> np.ndarray | float:
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def reset(self) -> None:
        self.x = self.dx = self.t = None

    def __call__(self, x: np.ndarray, t: float) -> np.ndarray:
        if self.x is None or self.t is None or self.x.shape != x.shape:
            self.x, self.dx, self.t = x.copy(), np.zeros_like(x), t
            return self.x.copy()
        dt = t - self.t
        if dt <= 0:
            dt = 1.0 / 30.0
        a_d = self._alpha(dt, self.d_cutoff)
        dx = a_d * (x - self.x) / dt + (1 - a_d) * self.dx
        a = self._alpha(dt, self.min_cutoff + self.beta * np.abs(dx))
        self.x = a * x + (1 - a) * self.x
        self.dx, self.t = dx, t
        return self.x.copy()


def _unit(v: np.ndarray) -> np.ndarray:
    return v / max(float(np.linalg.norm(v)), 1e-9)


def _ramp(value: float, lo: float, hi: float) -> float:
    return min(1.0, max(0.0, (value - lo) / (hi - lo)))


def hand_size(points: np.ndarray) -> float:
    """Wrist to middle-finger knuckle, in the image plane (frame units)."""
    return float(np.linalg.norm(points[9, :2] - points[WRIST, :2]))


def palm_center(points: np.ndarray) -> np.ndarray:
    return points[list(PALM)].mean(axis=0)


def extension_scores(points: np.ndarray) -> np.ndarray:
    """Per finger (thumb..pinky) how extended it looks from joint geometry alone, 0..1. Scale- and rotation-free."""
    out = np.zeros(5)
    wrist = points[WRIST]
    for i, (mcp, pip, _dip, tip) in enumerate(FINGERS, start=1):
        straight = float(np.dot(_unit(points[pip] - points[mcp]), _unit(points[tip] - points[pip])))
        reach = float(np.linalg.norm(points[tip] - wrist)) / max(float(np.linalg.norm(points[mcp] - wrist)), 1e-6)
        out[i] = 0.5 * _ramp(straight, FINGER_STRAIGHT_LO, FINGER_STRAIGHT_HI) + 0.5 * _ramp(
            reach, FINGER_REACH_LO, FINGER_REACH_HI)
    center = palm_center(points)
    _cmc, t_mcp, t_ip, t_tip = THUMB
    reach = float(np.linalg.norm(points[t_tip] - center)) / max(float(np.linalg.norm(points[t_mcp] - center)), 1e-6)
    straight = float(np.dot(_unit(points[t_ip] - points[t_mcp]), _unit(points[t_tip] - points[t_ip])))
    out[0] = THUMB_REACH_WEIGHT * _ramp(reach, THUMB_REACH_LO, THUMB_REACH_HI) + (1 - THUMB_REACH_WEIGHT) * _ramp(
        straight, THUMB_STRAIGHT_LO, THUMB_STRAIGHT_HI)
    return out


def _sanitize(hand: Any) -> tuple[np.ndarray, dict] | None:
    """(21x3 float array, info) for a usable hand, or None (wrong shape, NaN, absurd values)."""
    if isinstance(hand, dict):
        hand = from_json({"t": 0, "hands": [hand]}).hands[0] if hand else None
    if hand is None:
        return None
    try:
        pts = np.asarray([[float(c) for c in p] for p in (getattr(hand, "points", None) or [])], dtype=float)
    except (TypeError, ValueError):
        return None
    if pts.ndim != 2 or pts.shape[0] != 21 or pts.shape[1] not in (2, 3):
        return None
    if pts.shape[1] == 2:
        pts = np.hstack([pts, np.zeros((21, 1))])
    if not np.all(np.isfinite(pts)) or np.any(np.abs(pts[:, :2]) > MAX_COORD):
        return None
    if hand_size(pts) < 1e-4:
        return None
    label = getattr(hand, "label", None)
    info = {
        "handedness": str(getattr(hand, "handedness", None) or "Right"),
        "score": min(1.0, max(0.0, _num(getattr(hand, "score", 1.0), 1.0))),
        "label": label if label in LABEL_VOTES else None,
        "label_score": min(1.0, max(0.0, _num(getattr(hand, "label_score", 0.0), 0.0))),
    }
    return pts, info


# --- Per-hand tracking -----------------------------------------------------------------------------------------------


class _Track:
    """One hand followed over frames: its filter and the hysteresis states of its features."""

    def __init__(self, tid: int, filt: OneEuroFilter):
        self.id = tid
        self.filter = filt
        self.last_seen = -math.inf
        self.raw = np.zeros((21, 3))
        self.smooth = np.zeros((21, 3))
        self.info: dict = {}
        self.size = 0.0
        self.center = np.zeros(2)
        self.scores = np.zeros(5)
        self.ext = [False] * 5
        self.thumb_dir: str | None = None
        self.near_mouth = False
        self.in_zone = False
        self.big = False
        self.pinch = False

    def update(self, pts: np.ndarray, info: dict, t: float, frame: HandFrame) -> None:
        if t - self.last_seen > HAND_LOST_TIME:
            self.filter.reset()
            self.ext, self.thumb_dir, self.near_mouth, self.in_zone, self.big = [False] * 5, None, False, False, False
            self.pinch = False
        self.last_seen = t
        self.raw, self.info = pts, info
        self.smooth = self.filter(pts, t)
        p = self.smooth
        self.size = hand_size(p)
        self.center = palm_center(p)[:2]
        # finger extension: geometry, nudged by the label, then hysteresis
        scores = extension_scores(p)
        votes = LABEL_VOTES.get(info.get("label") or "")
        if votes and info.get("label_score", 0.0) >= LABEL_MIN_SCORE:
            scores = np.clip(scores + LABEL_VOTE_WEIGHT * info["label_score"] * np.asarray(votes, float), 0.0, 1.0)
        self.scores = scores
        self.ext = [(s >= EXTENDED_OFF) if was else (s >= EXTENDED_ON) for s, was in zip(scores, self.ext)]
        # pinch: thumb tip on index tip (D139)
        gap = float(np.linalg.norm(p[4, :2] - p[8, :2])) / max(self.size, 1e-6)
        reach = float(np.linalg.norm(p[8, :2] - p[0, :2])) / max(self.size, 1e-6)
        self.pinch = gap <= (PINCH_OFF if self.pinch else PINCH_ON) and reach >= PINCH_REACH
        # thumb direction (image y grows downward)
        v = p[THUMB[3], :2] - p[THUMB[1], :2]
        up = -float(v[1]) / max(float(np.linalg.norm(v)), 1e-9)
        if up >= THUMB_VERTICAL_ON or (self.thumb_dir == "up" and up >= THUMB_VERTICAL_OFF):
            self.thumb_dir = "up"
        elif up <= -THUMB_VERTICAL_ON or (self.thumb_dir == "down" and up <= -THUMB_VERTICAL_OFF):
            self.thumb_dir = "down"
        else:
            self.thumb_dir = None
        # index tip near the mouth
        near = False
        fw = _num(frame.face_width, 0.0)
        if frame.mouth is not None and fw > 0:
            try:
                mouth = np.asarray([float(frame.mouth[0]), float(frame.mouth[1])])
            except (TypeError, ValueError, IndexError):
                mouth = np.asarray([math.nan, math.nan])
            if np.all(np.isfinite(mouth)):
                d = float(np.linalg.norm(p[8, :2] - mouth)) / fw
                near = d <= (MOUTH_NEAR_OFF if self.near_mouth else MOUTH_NEAR_ON)
        self.near_mouth = near
        # gates
        m = -ZONE_MARGIN if self.in_zone else ZONE_MARGIN
        x, y = float(self.center[0]), float(self.center[1])
        self.in_zone = ZONE_X[0] + m <= x <= ZONE_X[1] - m and ZONE_Y[0] + m <= y <= ZONE_Y[1] - m
        self.big = self.size >= (HAND_SIZE_OFF if self.big else HAND_SIZE_ON)

    @property
    def open4(self) -> bool:
        return all(self.ext[1:])

    @property
    def two(self) -> bool:
        return self.ext[1] and self.ext[2] and not self.ext[3] and not self.ext[4]

    def certainty(self) -> float:
        return float(np.mean(np.abs(self.scores - 0.5) * 2))


@dataclass
class _Hold:
    pose: str
    start: float
    last: float


@dataclass
class _Stroke:
    dir: int
    samples: list  # (t, x, y, open4, two, pinch)
    peak: float = 0.0
    used: bool = False

    def summary(self, size: float) -> dict:
        s = self.samples
        xs = [p[1] * self.dir for p in s]
        k = int(np.argmax(xs))  # the stroke's far end
        seg = s[: k + 1] if k > 0 else s[:2]
        x0, y0, t0 = s[0][1], s[0][2], s[0][0]
        x1, y1, t1 = seg[-1][1], seg[-1][2], seg[-1][0]
        path_x = sum(abs(b[1] - a[1]) for a, b in zip(seg, seg[1:]))
        path_y = sum(abs(b[2] - a[2]) for a, b in zip(seg, seg[1:]))
        return {
            "dir": self.dir, "t0": t0, "t1": t1, "dx": x1 - x0, "dy": y1 - y0, "duration": max(t1 - t0, 1e-6),
            "path_x": path_x, "path_y": path_y, "peak": self.peak, "size": size,
            "open": float(np.mean([p[3] for p in s])), "two": float(np.mean([p[4] for p in s])),
            "pinch": float(np.mean([p[5] if len(p) > 5 else False for p in s])),
        }


# --- The recogniser --------------------------------------------------------------------------------------------------


class Recognizer:
    """Turns a stream of HandFrames into deliberate GestureEvents.

    counting: when True (the runtime sets it while Jarvis waits for "option N"), an open palm held means count 5 instead
    of stop. When False an open palm is stop and counts run 1-4.
    """

    def __init__(self, counting: bool = False, min_cutoff: float = ONE_EURO_MIN_CUTOFF, beta: float = ONE_EURO_BETA,
                 d_cutoff: float = ONE_EURO_D_CUTOFF):
        self.counting = counting
        self.stop_armed = True  # the runtime sets this: an open palm is "stop" only while Jarvis is talking (D139)
        # ... and this: thumbs and finger counts answer only an open question; otherwise they never fire, so a held
        # pinch read as "2 fingers" cannot spend the cooldown just before its throw (D140)
        self.answers_armed = True
        self.log_misses = False  # the runtime turns this on: near misses go to Jarvis's log (D140)
        self._last_miss_log = -math.inf
        self._filter_args = (min_cutoff, beta, d_cutoff)
        self.reset()

    # -- public --

    def reset(self) -> None:
        """Forget everything (hands, holds, motions, cooldown)."""
        self._tracks: list[_Track] = []
        self._next_id = 0
        self._primary: _Track | None = None
        self._last_t: float | None = None
        self._cooldown_until = -math.inf
        self._spent: str | None = None
        self._spent_change_since: float | None = None
        self._last_present: float | None = None
        self._valid_since: float | None = None
        self._done: tuple[str, str, float] | None = None
        self._reset_motion()
        self._status = self._blank_status()

    def feed(self, frame: Any) -> list[GestureEvent]:
        """One camera frame in, the gestures it completed out. Never raises."""
        try:
            return self._feed(frame)
        except Exception:  # odd input must never take the camera thread down
            log.exception("gesture recogniser: frame ignored")
            return []

    def status(self) -> dict:
        """What the recogniser sees now, for the HUD (see docs/gestures.md)."""
        out = dict(self._status)
        out["points"] = [list(p) for p in self._status["points"]]
        out["raw"] = [list(p) for p in self._status["raw"]]
        return out

    # -- frame handling --

    def _reset_motion(self) -> None:
        self._hold: _Hold | None = None
        self._hist: deque = deque()
        self._stroke: _Stroke | None = None
        self._swings: deque = deque()
        self._pending: dict | None = None
        self._waving = False  # a wave fired and the hand is still swinging: no second wake until it pauses
        self._last_swing_end = -math.inf

    @staticmethod
    def _blank_status() -> dict:
        return {"phase": "watching", "gesture": None, "progress": 0.0, "check": None, "hand": None, "points": [],
                "raw": [], "pose": None, "deliberate": False,
                "gates": {"zone": False, "size": False, "typing": False, "cooldown": False}}

    def _feed(self, frame: Any) -> list[GestureEvent]:
        if isinstance(frame, dict):
            frame = from_json(frame)
        if frame is None or not hasattr(frame, "t"):
            return []
        t = _num(getattr(frame, "t", None), math.nan)
        if not math.isfinite(t):
            return []
        if self._last_t is not None:
            if t < self._last_t - 1.0:  # the clock restarted: start over
                self.reset()
            elif t <= self._last_t:  # duplicate or out-of-order frame
                return []
            elif t - self._last_t > MAX_FRAME_GAP:
                self._reset_motion()
        self._last_t = t

        hands = []
        for h in list(getattr(frame, "hands", None) or [])[:4]:
            ok = _sanitize(h)
            if ok is not None:
                hands.append(ok)
        hands.sort(key=lambda h: -hand_size(h[0]))
        self._update_tracks(hands[:2], t, frame)
        tr = self._choose_primary(t)
        events: list[GestureEvent] = []
        typing = bool(getattr(frame, "typing", False))

        if tr is None:
            if self._primary_lost(t):
                self._exit_stroke(t, self._stroke_hand, events)  # a swipe that ran off the frame still counts
                self._check_down(t, self._stroke_hand, events)  # ... and so does a hand dropped out of view
                self._reset_motion()
                self._valid_since = None
            self._finish_status(t, None, typing, None)
            return events
        if tr.last_seen != t:  # tracking dropout of a frame or two: keep holds and motions as they are
            if self._stroke is not None and self._hist:  # ... unless a swipe just carried the hand off the edge
                x, d = self._hist[-1][1], self._stroke.dir
                if (d > 0 and x >= 1 - EXIT_EDGE) or (d < 0 and x <= EXIT_EDGE):
                    self._exit_stroke(t, tr, events)
            self._finish_status(t, tr, typing, None)
            return events

        self._last_hand = tr  # remembered for a stroke whose hand then leaves the frame (D135)
        present = tr.in_zone and tr.big
        pose = self._classify(tr)
        if present:
            if self._last_present is not None and t - self._last_present >= HAND_LOST_TIME:
                self._spent = None  # the hand left and came back
            self._last_present = t
            self._track_rearm(pose, t)
        elif self._last_present is not None and t - self._last_present >= HAND_LOST_TIME:
            self._spent = None

        if not present or typing:
            if not typing:
                self._exit_stroke(t, tr, events)  # a swipe that carried the palm out of the zone still counts
                self._check_down(t, tr, events)
            self._reset_motion()
            self._valid_since = None
            self._finish_status(t, tr, typing, pose)
            return events
        if self._valid_since is None:
            self._valid_since = t

        self._hist.append((t, float(tr.center[0]), float(tr.center[1]), tr.open4, tr.two, tr.size, tr.pinch))
        while self._hist and t - self._hist[0][0] > 2.0:
            self._hist.popleft()
        self._update_strokes(t, tr, pose, events)
        self._check_down(t, tr, events)
        self._check_wave(t, tr, pose, events)
        self._check_pending(t, tr, pose, events)
        self._update_hold(t, tr, pose, events)
        self._finish_status(t, tr, typing, pose)
        return events

    def _update_tracks(self, hands: list, t: float, frame: HandFrame) -> None:
        pairs = []
        for hi, (pts, _info) in enumerate(hands):
            c = palm_center(pts)[:2]
            for tr in self._tracks:
                d = float(np.linalg.norm(c - palm_center(tr.raw)[:2]))
                if d <= TRACK_MATCH_DIST:
                    pairs.append((d, hi, tr))
        pairs.sort(key=lambda p: p[0])
        used_h, used_t, assign = set(), set(), {}
        for _d, hi, tr in pairs:
            if hi in used_h or tr.id in used_t:
                continue
            used_h.add(hi)
            used_t.add(tr.id)
            assign[hi] = tr
        for hi, (pts, info) in enumerate(hands):
            tr = assign.get(hi)
            if tr is None:
                tr = _Track(self._next_id, OneEuroFilter(*self._filter_args))
                self._next_id += 1
                self._tracks.append(tr)
            tr.update(pts, info, t, frame)
        self._tracks = [tr for tr in self._tracks if t - tr.last_seen <= HAND_LOST_TIME][-4:]

    def _choose_primary(self, t: float) -> _Track | None:
        """The hand that drives gestures: the larger and more central one, with some stickiness."""
        def claim(tr: _Track) -> float:
            off = float(np.linalg.norm(tr.center - np.asarray([0.5, 0.5]))) / 0.5
            return tr.size * (1 - CENTRALITY_WEIGHT * min(1.0, off))

        visible = [tr for tr in self._tracks if tr.last_seen == t]
        cur = self._primary if self._primary in self._tracks else None
        if not visible:
            self._primary = cur
            return cur
        best = max(visible, key=claim)
        if cur is not None and cur.last_seen == t and claim(cur) >= PRIMARY_SWITCH_RATIO * claim(best):
            best = cur
        if best is not cur:
            self._reset_motion()
            self._valid_since = None
        self._primary = best
        return best

    def _primary_lost(self, t: float) -> bool:
        return self._primary is None or self._primary not in self._tracks

    def _classify(self, tr: _Track) -> str:
        th, ix, md, rg, pk = tr.ext
        if ix and not (md or rg or pk) and tr.near_mouth:
            return "sleep"
        if tr.pinch:
            return "pinch"  # D140: never a finger count (a held pinch was counted as 2 and blocked the throw)
        n = sum(tr.ext)
        if n == 5:
            return "count:5" if self.counting else ("stop" if self.stop_armed else "open")
        if th and not (ix or md or rg or pk):
            return {"up": "yes", "down": "no"}.get(tr.thumb_dir or "", "thumb")
        if n == 0:
            return "fist"
        return f"count:{n}"

    def _track_rearm(self, pose: str, t: float) -> None:
        if self._spent is None:
            return
        if pose != self._spent:
            if self._spent_change_since is None:
                self._spent_change_since = t
            elif t - self._spent_change_since >= REARM_TIME:
                self._spent, self._spent_change_since = None, None
        else:
            self._spent_change_since = None

    # -- events --

    def _emit(self, events: list, kind: str, value: Any, t: float, conf: float, pose: str, name: str,
              check: str) -> bool:
        if t < self._cooldown_until:
            return False
        events.append(GestureEvent(kind, value, round(t, 4), round(min(1.0, max(0.0, conf)), 3)))
        self._cooldown_until = t + COOLDOWN
        self._spent, self._spent_change_since = pose, None
        self._hold = None
        self._pending = None
        self._swings.clear()
        if self._stroke is not None:
            self._stroke.used = True
        self._done = (name, check, t + DONE_SHOW_TIME)
        return True

    def _speed_hand_sizes(self, t: float, tr: _Track) -> float:
        then = None
        for s in reversed(self._hist):
            if t - s[0] >= SPEED_WINDOW:
                then = s
                break
        if then is None:
            then = self._hist[0]
        dt = t - then[0]
        if dt <= 0:
            return 0.0
        d = math.hypot(self._hist[-1][1] - then[1], self._hist[-1][2] - then[2])
        return d / dt / max(tr.size, 1e-6)

    def _vx(self, t: float) -> float:
        for s in reversed(self._hist):
            if t - s[0] >= VELOCITY_DT:
                return (self._hist[-1][1] - s[1]) / (t - s[0])
        return 0.0

    def _update_hold(self, t: float, tr: _Track, pose: str, events: list) -> None:
        kind = pose.split(":")[0]
        holdable = kind in HOLD_TIMES and (self.answers_armed or kind not in {"yes", "no", "count"})
        still = self._speed_hand_sizes(t, tr) <= HOLD_MAX_SPEED
        busy = (self._stroke is not None and not self._stroke.used) or self._pending is not None
        h = self._hold
        if holdable and still and not busy:
            if h is not None and h.pose == pose:
                h.last = t
            elif h is None or t - h.last > HOLD_GRACE:
                h = _Hold(pose, t, t)
        elif h is not None and t - h.last > HOLD_GRACE:
            h = None
        self._hold = h
        if h is None or h.last != t or h.pose == self._spent:
            return
        need = HOLD_TIMES[h.pose.split(":")[0]]
        if t - h.start + 1e-9 < need:
            return
        hk = h.pose.split(":")[0]
        value = int(h.pose.split(":")[1]) if hk == "count" else None
        conf = tr.info.get("score", 1.0) * (0.6 + 0.4 * tr.certainty())
        self._emit(events, hk, value, t, conf, h.pose, _hud_name(h.pose), CHECK_HOLD)

    def _update_strokes(self, t: float, tr: _Track, pose: str, events: list) -> None:
        vx = self._vx(t)
        s = self._stroke
        last = self._hist[-1]
        sample = (last[0], last[1], last[2], last[3], last[4], last[6])
        if s is not None:
            if np.sign(vx) == s.dir and abs(vx) >= STROKE_END_SPEED:
                s.samples.append(sample)
                s.peak = max(s.peak, abs(vx))
                return
            self._end_stroke(t, tr, pose, events, clean=True)
        if abs(vx) >= STROKE_START_SPEED:
            d = 1 if vx > 0 else -1
            h = list(self._hist)
            i = len(h) - 1
            while i > 0 and t - h[i - 1][0] <= STROKE_BACKTRACK:
                step = (h[i][1] - h[i - 1][1]) * d / max(h[i][0] - h[i - 1][0], 1e-6)
                if step < STROKE_BACKTRACK_MIN_SPEED:
                    break
                i -= 1
            self._stroke = _Stroke(d, [(p[0], p[1], p[2], p[3], p[4], p[6]) for p in h[i:]], abs(vx))
            if self._waving:
                if self._stroke.samples[0][0] - self._last_swing_end <= WAVE_MAX_GAP:
                    self._stroke.used = True  # still the same wave
                else:
                    self._waving = False
            p = self._pending
            if p is not None and not p["blocked"] and d != p["swing"]["dir"] and t < p["deadline"]:
                p["blocked"] = True

    def _end_stroke(self, t: float, tr: _Track, pose: str, events: list, clean: bool) -> None:
        s = self._stroke
        self._stroke = None
        if s is None or len(s.samples) < 2:
            return
        sw = s.summary(tr.size)
        sw["used"] = s.used
        sw["clean_end"] = clean
        sw["exit"] = bool(getattr(self, "_exiting", False))
        before = [h for h in self._hist if sw["t0"] - POSE_BEFORE <= h[0] < sw["t0"]]
        if before:  # D135: at speed the fingers blur; how the hand looked just before the stroke counts too
            sw["open"] = max(sw["open"], float(np.mean([h[3] for h in before])))
            sw["two"] = max(sw["two"], float(np.mean([h[4] for h in before])))
            sw["pinch"] = max(sw["pinch"], float(np.mean([h[6] for h in before])))
        lead = [h for h in self._hist if sw["t0"] - THROW_LEAD <= h[0] <= sw["t0"] + 0.5 * sw["duration"]]
        sw["pinch_lead"] = float(np.mean([h[6] for h in lead])) if lead else 0.0  # D143: the pinch as the throw starts
        self._last_swing_end = sw["t1"]
        self._swings.append(sw)
        while self._swings and t - self._swings[0]["t1"] > WAVE_WINDOW + WAVE_MAX_GAP:
            self._swings.popleft()
        p = self._pending
        if p is not None and p["blocked"] and sw["dir"] != p["swing"]["dir"]:
            self._pending = None
            if abs(sw["dx"]) < WAVE_SIMILAR * abs(p["swing"]["dx"]):  # only a small bounce back: the swipe stands
                self._fire_swipe(t, tr, p, events)
        if s.used:
            return
        kind = self._swipe_kind(sw)
        if kind is None:
            self._near_miss(sw)
            return
        prev = list(self._swings)[-2] if len(self._swings) >= 2 else None
        if (prev is not None and prev["dir"] != sw["dir"] and sw["t0"] - prev["t1"] <= WAVE_MAX_GAP
                and abs(prev["dx"]) >= WAVE_SIMILAR * abs(sw["dx"])):
            return  # the back half of a swing pair: a wave in the making, not a swipe
        self._pending = {"swing": sw, "kind": kind, "deadline": t + SWIPE_CONFIRM, "blocked": False,
                         "score": tr.info.get("score", 1.0)}

    def _exit_stroke(self, t: float, tr: "_Track | None", events: list) -> None:
        """The hand left the frame (or the zone) in the middle of a stroke: judge the stroke as it stands, and fire a
        swipe at once (a hand that has left cannot swing back into a wave). D135."""
        if tr is None or self._stroke is None or self._stroke.used:
            return
        pose = self._classify(tr)
        self._exiting = True
        try:
            self._end_stroke(t, tr, pose, events, clean=True)
        finally:
            self._exiting = False
        p = self._pending
        if p is not None and not p["blocked"]:
            self._pending = None
            self._fire_swipe(t, tr, p, events, pose)
        self._stroke = None

    @property
    def _stroke_hand(self) -> "_Track | None":
        return getattr(self, "_last_hand", None)

    def _check_down(self, t: float, tr: "_Track | None", events: list) -> None:
        """"Hand down" (D139): an open hand dropping fast and mostly straight down, from a hand that was already
        tracked and deliberate. It may leave the bottom of the frame; it fires once."""
        if tr is None or len(self._hist) < 2 or t < self._cooldown_until:
            return
        last = self._hist[-1]
        window = [h for h in self._hist if last[0] - h[0] <= DOWN_MAX_DURATION]
        top = min(h[2] for h in window)
        start = [h for h in window if h[2] <= top + 0.02][-1]  # where the drop began: the last frame near the top
        dy, dt = last[2] - start[2], last[0] - start[0]
        if dy < DOWN_MIN_DISTANCE or dt <= 0 or dy / dt < DOWN_MIN_SPEED:
            return
        if abs(last[1] - start[1]) > DOWN_MAX_SLANT * dy or last[2] < max(h[2] for h in window) - 0.02:
            return  # sideways, or it already came back up
        if self._valid_since is None or start[0] - self._valid_since < SWIPE_CLEAN_START:
            return
        during = [h for h in window if h[0] >= start[0]]
        before = [h for h in self._hist if start[0] - POSE_BEFORE <= h[0] < start[0]]
        open_share = max(float(np.mean([h[3] for h in during])), float(np.mean([h[3] for h in before])) if before else 0.0)
        if open_share < DOWN_OPEN_FRACTION:
            return
        conf = tr.info.get("score", 1.0) * open_share
        if self._emit(events, "show_desktop", None, t, conf, "open", "Four-finger swipe down", CHECK_SWIPE):
            self._stroke = None
            self._pending = None

    def _near_miss(self, sw: dict) -> None:
        """One log line for a sideways stroke that almost counted, with the reason (D140), so missed gestures can be
        tuned from the owner's real moves. Numbers only; nothing about the picture."""
        if not self.log_misses or abs(sw["dx"]) < 0.12 or t_since(self._last_miss_log) < 0.5:
            return
        self._last_miss_log = time.monotonic()
        dx, dur = abs(sw["dx"]), sw["duration"]
        need = EXIT_MIN_DISTANCE if sw.get("exit") else SWIPE_MIN_DISTANCE
        if dx < need:
            why = f"too short ({dx:.2f} < {need})"
        elif dur > (THROW_MAX_DURATION if _is_throw(sw) else SWIPE_MAX_DURATION):
            why = f"too slow overall ({dur:.2f} s)"
        elif (dx / dur < (THROW_MIN_SPEED if _is_throw(sw) else SWIPE_MIN_SPEED)
              or sw["peak"] < (THROW_MIN_PEAK_SPEED if _is_throw(sw) else SWIPE_MIN_PEAK_SPEED)):
            why = f"too slow (mean {dx / dur:.2f}, peak {sw['peak']:.2f})"
        elif abs(sw["dy"]) > SWIPE_MAX_SLOPE * dx or sw["path_y"] > SWIPE_MAX_WOBBLE * dx:
            why = f"not level (dy {sw['dy']:.2f}, wobble {sw['path_y']:.2f})"
        elif not sw["clean_end"] or self._valid_since is None or sw["t0"] - self._valid_since < SWIPE_CLEAN_START:
            why = "hand not settled before the stroke"
        else:
            why = "pose unclear"
        print(f"Jarvis gestures: near miss {'right' if sw['dir'] > 0 else 'left'}: {why}; pinch {sw.get('pinch', 0):.2f} "
              f"(lead {sw.get('pinch_lead', 0):.2f}) two {sw['two']:.2f} open {sw['open']:.2f} (needs {SWIPE_POSE_FRACTION}), dx {dx:.2f}, {dur:.2f} s.")

    def _swipe_kind(self, sw: dict) -> str | None:
        dx = abs(sw["dx"])
        throw = _is_throw(sw)
        max_dur, min_speed, min_peak = ((THROW_MAX_DURATION, THROW_MIN_SPEED, THROW_MIN_PEAK_SPEED) if throw
                                        else (SWIPE_MAX_DURATION, SWIPE_MIN_SPEED, SWIPE_MIN_PEAK_SPEED))
        if dx < (EXIT_MIN_DISTANCE if sw.get("exit") else SWIPE_MIN_DISTANCE) or sw["duration"] > max_dur:
            return None
        if dx / sw["duration"] < min_speed or sw["peak"] < min_peak:
            return None
        if abs(sw["dy"]) > SWIPE_MAX_SLOPE * dx or sw["path_y"] > SWIPE_MAX_WOBBLE * dx:
            return None
        if not sw["clean_end"] or self._valid_since is None or sw["t0"] - self._valid_since < SWIPE_CLEAN_START:
            return None
        return "throw" if throw else _stroke_kind(sw)

    def _check_pending(self, t: float, tr: _Track, pose: str, events: list) -> None:
        p = self._pending
        if p is None or p["blocked"] or t < p["deadline"]:
            return
        self._pending = None
        self._fire_swipe(t, tr, p, events, pose)

    def _fire_swipe(self, t: float, tr: _Track, p: dict, events: list, pose: str | None = None) -> None:
        sw = p["swing"]
        value = "right" if sw["dir"] > 0 else "left"
        frac = sw[KIND_POSE[p["kind"]]]
        conf = p["score"] * frac * (0.7 + 0.3 * min(1.0, abs(sw["dx"]) / SWIPE_MIN_DISTANCE - 1.0))
        name = KIND_NAMES[p["kind"]] + " " + value
        self._emit(events, p["kind"], value, t, conf, pose or self._classify(tr), name, CHECK_SWIPE)

    def _wave_chain(self, t: float, tr: _Track) -> tuple[int, float]:
        """(swings in the current alternating chain, its open-hand share)."""
        swings = [sw for sw in self._swings if not sw.get("used")]
        if self._stroke is not None and not self._stroke.used and len(self._stroke.samples) >= 2:
            cur = self._stroke.summary(tr.size)
            cur["peak"] = self._stroke.peak
            swings.append(cur)
        good = []
        for sw in swings:
            ok = (abs(sw["dx"]) >= WAVE_MIN_SWING * max(sw["size"], 1e-6) and sw["peak"] >= WAVE_MIN_PEAK_SPEED
                  and sw["open"] >= WAVE_OPEN_FRACTION)
            good.append(ok)
        chain: list = []
        for sw, ok in zip(reversed(swings), reversed(good)):
            if not ok:
                break
            if chain:
                nxt = chain[-1]
                if sw["dir"] == nxt["dir"] or nxt["t0"] - sw["t1"] > WAVE_MAX_GAP or t - sw["t0"] > WAVE_WINDOW:
                    break
            chain.append(sw)
        if not chain:
            return 0, 0.0
        return len(chain), float(np.mean([sw["open"] for sw in chain]))

    def _check_wave(self, t: float, tr: _Track, pose: str, events: list) -> None:
        n, open_share = self._wave_chain(t, tr)
        if n - 1 >= WAVE_REVERSALS:
            conf = tr.info.get("score", 1.0) * open_share * min(1.0, 0.8 + 0.1 * (n - 1 - WAVE_REVERSALS))
            self._pending = None
            if self._emit(events, "wake", None, t, conf, pose, "Wave", CHECK_WAVE):
                self._waving = True

    # -- status --

    def _finish_status(self, t: float, tr: _Track | None, typing: bool, pose: str | None) -> None:
        st = self._blank_status()
        if tr is not None:
            st["hand"] = tr.info.get("handedness")
            st["points"] = [[round(float(x), 4), round(float(y), 4)] for x, y in tr.smooth[:, :2]]
            st["raw"] = [[round(float(x), 4), round(float(y), 4)] for x, y in tr.raw[:, :2]]
            st["pose"] = pose
            st["gates"] = {"zone": tr.in_zone, "size": tr.big, "typing": typing, "cooldown": t < self._cooldown_until}
            st["deliberate"] = bool(tr.in_zone and tr.big and not typing)
        if self._done is not None and t < self._done[2]:
            st.update(phase="done", gesture=self._done[0], check=self._done[1], progress=1.0)
        elif st["deliberate"]:
            n, _ = self._wave_chain(t, tr) if tr is not None else (0, 0.0)
            s = self._stroke
            if n >= 2:
                st.update(phase="checking", gesture="Wave", check=CHECK_WAVE,
                          progress=min(1.0, (n - 1) / WAVE_REVERSALS))
            elif self._pending is not None or (s is not None and not s.used):
                sw = self._pending["swing"] if self._pending is not None else s.summary(tr.size)
                kind = self._pending["kind"] if self._pending is not None else _stroke_kind(sw)
                side = "right" if sw["dir"] > 0 else "left"
                if kind is not None:
                    name = KIND_NAMES[kind] + " " + side
                    st.update(phase="checking", gesture=name, check=CHECK_SWIPE,
                              progress=round(min(1.0, abs(sw["dx"]) / SWIPE_MIN_DISTANCE), 3))
            elif self._hold is not None and self._hold.pose != self._spent:
                need = HOLD_TIMES[self._hold.pose.split(":")[0]]
                st.update(phase="checking", gesture=_hud_name(self._hold.pose), check=CHECK_HOLD,
                          progress=round(min(1.0, (t - self._hold.start) / need), 3))
        self._status = st


KIND_NAMES = {"tab_swipe": "Two-finger swipe", "throw": "Pinch and throw", "desktop_swipe": "Four-finger swipe"}
KIND_POSE = {"tab_swipe": "two", "throw": "pinch", "desktop_swipe": "open"}


def t_since(then: float) -> float:
    return time.monotonic() - then


def _is_throw(sw: dict) -> bool:
    """A pinch stroke (D143): pinched for most of it, or pinched as it starts (the fingers open on the release)."""
    return (sw.get("pinch", 0.0) >= SWIPE_POSE_FRACTION
            or sw.get("pinch_lead", 0.0) >= THROW_LEAD_FRACTION)


def _stroke_kind(sw: dict) -> str | None:
    """Which sideways gesture a stroke is, by the hand's pose over it (D139): a pinch wins, then two fingers, then
    four fingers out."""
    for kind in ("throw", "tab_swipe", "desktop_swipe"):
        if sw.get(KIND_POSE[kind], 0.0) >= SWIPE_POSE_FRACTION:
            return kind
    return None


def _hud_name(pose: str) -> str:
    if pose.startswith("count:"):
        n = pose.split(":")[1]
        return f"{n} finger" + ("" if n == "1" else "s")
    return {"stop": "Open palm", "yes": "Thumbs up", "no": "Thumbs down", "sleep": "Finger on lips"}.get(pose, pose)
