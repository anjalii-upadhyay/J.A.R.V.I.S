# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L56-61 def _rot
# L64-86 def local_points: 21x3 points of a pose in hand units (wrist at the origin, upright, palm…
# L89-111 def make_hand: A Hand in frame coordinates. anchor "palm" puts the palm centre at `at`…
# L114-177 class Seq: Builds a timed list of HandFrames at a fixed rate. Segments run back to…
# L180-185 def run: Feed frames, return all events.
# ==== END FILE MAP ====
"""Synthetic hand landmarks for the gesture recogniser tests (D127): plausible 21-point hands and 30 fps sequences.

A hand is built in its own frame (wrist at the origin, fingers up, y down like the image, 1 unit = wrist to middle
knuckle), each finger a chain of segments flexed toward the palm, then rotated (roll in the image plane, yaw and pitch
in depth), scaled, mirrored for a left hand and placed so its palm centre sits at the requested point.
"""

from __future__ import annotations

import math

import numpy as np

from jarvis.vision.recognizer import Hand, HandFrame

# Finger states: E extended, R relaxed (half bent), C curled into a fist. Thumb also F (folded across the palm).
POSES = {
    "open": "EEEEE",
    "five": "EEEEE",
    "fist": "CCCCC",
    "relaxed": "RRRRR",
    "thumb_up": "ECCCC",
    "thumb_down": "ECCCC",
    "thumb_side": "ECCCC",
    "victory": "CEECC",
    "pointing": "CECCC",
    "one": "CECCC",
    "two": "CEECC",
    "three": "CEEEC",
    "three_thumb": "EEECC",
    "four": "FEEEE",
    "pinch": "ERCCC",  # thumb tip brought onto the index tip in local_points (D139)
}

MCP = {1: (-0.30, -0.95), 2: (0.0, -1.0), 3: (0.25, -0.95), 4: (0.46, -0.85)}  # index..pinky knuckles
LENGTHS = {1: (0.45, 0.27, 0.22), 2: (0.50, 0.30, 0.24), 3: (0.46, 0.28, 0.22), 4: (0.36, 0.22, 0.20)}
FLEX = {"E": (4, 4, 3), "R": (35, 45, 30), "C": (78, 98, 60)}  # degrees at MCP, PIP, DIP
SPREAD = {1: -6.0, 2: 0.0, 3: 5.0, 4: 10.0}  # extra sideways angle of each finger, degrees
THUMB_CMC = (-0.25, -0.15, 0.0)
THUMB_SHAPES = {  # MCP, IP, tip in hand units
    "E": ((-0.44, -0.36, 0.0), (-0.61, -0.55, 0.0), (-0.76, -0.71, 0.0)),
    "C": ((-0.42, -0.35, -0.05), (-0.38, -0.58, -0.25), (-0.18, -0.75, -0.42)),
    "R": ((-0.43, -0.36, -0.03), (-0.50, -0.55, -0.12), (-0.36, -0.66, -0.25)),
    "F": ((-0.38, -0.32, -0.08), (-0.20, -0.45, -0.18), (0.05, -0.55, -0.22)),
}
PALM = (0, 5, 9, 13, 17)


def _rot(roll: float, yaw: float, pitch: float) -> np.ndarray:
    r, y, p = (math.radians(a) for a in (roll, yaw, pitch))
    rz = np.array([[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]])
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rx = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    return rz @ ry @ rx


def local_points(pose: str) -> np.ndarray:
    """21x3 points of a pose in hand units (wrist at the origin, upright, palm toward the camera)."""
    states = POSES.get(pose, pose)
    pts = np.zeros((21, 3))
    pts[1] = THUMB_CMC
    for k, p in zip((2, 3, 4), THUMB_SHAPES[states[0]]):
        pts[k] = p
    normal = np.array([0.0, 0.0, -1.0])  # fingers curl toward the camera
    for f in range(1, 5):
        base = 1 + 4 * f
        m = np.array([*MCP[f], 0.0])
        a = math.atan2(m[1], m[0]) + math.radians(SPREAD[f]) * (1 if states[f] == "E" else 0.3)
        u = np.array([math.cos(a), math.sin(a), 0.0])
        pts[base] = m
        theta, cur = 0.0, m
        for j, (length, flex) in enumerate(zip(LENGTHS[f], FLEX[states[f]])):
            theta += math.radians(flex)
            cur = cur + length * (math.cos(theta) * u + math.sin(theta) * normal)
            pts[base + 1 + j] = cur
    if pose == "pinch":  # thumb tip touching the index tip, the thumb's IP joint between
        pts[4] = pts[8] + np.array([-0.04, 0.02, 0.0])
        pts[3] = (pts[2] + pts[4]) / 2 + np.array([-0.05, 0.0, 0.0])
    return pts


def make_hand(pose: str = "open", at: tuple = (0.5, 0.5), size: float = 0.16, roll: float = 0.0,
              yaw: float = 0.0, pitch: float = 0.0, handedness: str = "Right", noise: float = 0.0,
              rng: np.random.Generator | None = None, label: str | None = None, label_score: float = 0.0,
              anchor: str = "palm", score: float = 0.97) -> Hand:
    """A Hand in frame coordinates. anchor "palm" puts the palm centre at `at`; "index_tip" puts the index tip there."""
    pts = local_points(pose)
    if pose in ("thumb_up", "thumb_down", "thumb_side"):  # turn the fist so the thumb points up / down / sideways
        v = pts[4, :2] - pts[2, :2]
        want = {"thumb_up": -math.pi / 2, "thumb_down": math.pi / 2, "thumb_side": math.pi}[pose]
        roll = roll + math.degrees(want - math.atan2(v[1], v[0]))
    pts = pts @ _rot(roll, yaw, pitch).T
    if handedness == "Left":
        pts[:, 0] *= -1
    pts *= size
    ref = pts[8] if anchor == "index_tip" else pts[list(PALM)].mean(axis=0)
    pts[:, 0] += at[0] - ref[0]
    pts[:, 1] += at[1] - ref[1]
    pts[:, 2] -= ref[2]
    if noise:
        rng = rng or np.random.default_rng(0)
        pts += rng.normal(0.0, noise, pts.shape)
    return Hand(points=[tuple(float(c) for c in p) for p in pts], handedness=handedness, score=score, label=label,
                label_score=label_score)


class Seq:
    """Builds a timed list of HandFrames at a fixed rate. Segments run back to back.

    Defaults (size, noise, roll, typing, mouth, face_width, handedness, ...) apply to every segment; any segment can
    override them with keyword arguments. `second` adds a still second hand: dict(pose=..., at=..., size=...).
    """

    def __init__(self, fps: float = 30.0, seed: int = 0, t0: float = 100.0, **defaults):
        self.fps, self.t = fps, t0
        self.rng = np.random.default_rng(seed)
        self.defaults = {"size": 0.16, "noise": 0.002, "typing": False, "mouth": None, "face_width": 0.0}
        self.defaults.update(defaults)
        self.frames: list[HandFrame] = []

    def _frame(self, hands: list, opts: dict) -> None:
        self.frames.append(HandFrame(t=round(self.t, 6), hands=hands, mouth=opts.get("mouth"),
                                     face_width=opts.get("face_width", 0.0), typing=opts.get("typing", False)))
        self.t += 1.0 / self.fps

    def _hand_opts(self, opts: dict) -> dict:
        keys = ("size", "roll", "yaw", "pitch", "handedness", "noise", "label", "label_score", "anchor", "score")
        return {k: opts[k] for k in keys if k in opts}

    def path(self, pose, seconds: float, fn, **kw) -> "Seq":
        """fn(u) -> (x, y) for u in [0, 1); pose may also be a function of u."""
        opts = {**self.defaults, **kw}
        n = max(1, int(round(seconds * self.fps)))
        for i in range(n):
            u = i / n
            p = pose(u) if callable(pose) else pose
            ho = self._hand_opts(opts)
            if callable(opts.get("label")):
                ho["label"], ho["label_score"] = opts["label"](u, self.rng)
            hands = [make_hand(p, fn(u), rng=self.rng, **ho)]
            if opts.get("second"):
                s = opts["second"]
                hands.append(make_hand(s.get("pose", "relaxed"), s.get("at", (0.2, 0.6)), size=s.get("size", 0.1),
                                       handedness=s.get("handedness", "Left"), noise=opts.get("noise", 0.0),
                                       rng=self.rng))
            self._frame(hands, opts)
        return self

    def hold(self, pose, seconds: float, at: tuple = (0.5, 0.5), **kw) -> "Seq":
        return self.path(pose, seconds, lambda u: at, **kw)

    def move(self, pose, seconds: float, start: tuple, end: tuple, ease: bool = True, **kw) -> "Seq":
        def fn(u: float) -> tuple:
            e = (1 - math.cos(math.pi * u)) / 2 if ease else u
            return (start[0] + (end[0] - start[0]) * e, start[1] + (end[1] - start[1]) * e)
        # include the end point exactly
        self.path(pose, seconds, fn, **kw)
        return self

    def wave(self, seconds: float, center: tuple = (0.5, 0.45), amplitude: float = 0.08, hz: float = 2.0,
             pose: str = "open", **kw) -> "Seq":
        return self.path(pose, seconds,
                         lambda u: (center[0] + amplitude * math.sin(2 * math.pi * hz * u * seconds), center[1]),
                         **kw)

    def gap(self, seconds: float, **kw) -> "Seq":
        opts = {**self.defaults, **kw}
        for _ in range(max(1, int(round(seconds * self.fps)))):
            self._frame([], opts)
        return self


def run(recognizer, frames) -> list:
    """Feed frames, return all events."""
    out = []
    for f in frames:
        out.extend(recognizer.feed(f))
    return out
