# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L113-114 def _home
# L117-118 def print_path
# L121-122 def models_dir
# L125-128 def _unit
# L131-132 def similarity
# L135 --- faces in a frame ---
# L138-145 class Face: One face found in a frame: `box` (x, y, w, h) in 0..1 of the frame (the…
# L148-157 def iou: Overlap of two (x, y, w, h) boxes: intersection over union, 0..1.
# L160-166 def inside: Is (x, y) inside the box, grown by `pad` of its size on every side?
# L169-181 def shot_problem: Why this frame is no good for enrolment ("no face", "two faces", "too s…
# L184 --- the models (OpenCV; not used by the tests) ---
# L186-244 class FaceModels: YuNet (find faces, ~2 ms at 320x240 on this laptop) and SFace (one face…
#   L191-205 __init__
#   L207-227 detect: The faces in a BGR frame, biggest first.
#   L229-232 embed
#   L234-244 sharpness
# L247 --- your face print ---
# L249-252 def _top_mean
# L256-306 class FacePrint
#   L264-269 score: How much this face looks like you: the average view, or your two closes…
#   L271-275 bar
#   L277-278 is_owner
#   L280-291 to_json
#   L294-306 from_json
# L309-331 def build_face_print: The face print from the enrolment shots, with a bar measured on the own…
# L334-340 def save_face_print
# L343-351 def load_face_print
# L354-360 def forget_face: Delete the face print. True when there was one.
# L363 --- enrolment ---
# L365-466 class FaceEnroller: Walks the owner through STEPS, keeping SHOTS_PER_STEP good shots of eac…
#   L373-390 __init__
#   L392-398 status
#   L400-402 cancel
#   L404-410 _next_step
#   L412-417 _finish
#   L419-426 _ready: Jarvis has finished the prompt and the owner had SETTLE seconds to move.
#   L428-466 feed
# ==== END FILE MAP ====
"""Your face print: lets gesture mode tell your face apart from other people's, so only your hands drive it (D129).

Like the voice print (jarvis/voice/voiceprint.py), but for a face. OpenCV's YuNet finds faces (with five points:
eyes, nose, mouth corners) and SFace turns an aligned face into 128 numbers that describe the person rather than the
pose or the light. Faces of the same person give similar numbers; a score (cosine similarity, -1 to 1) at or above
the threshold means "this is you". SFace's own bar is 0.363; enrolment measures how your own views spread and lowers
the bar a little when they spread widely, never below FLOOR.

Enrolment ("learn my face"): Jarvis asks for a few poses (straight, turned left and right, chin up and down, nearer and
farther, glasses on or off) and keeps a few good frames of each: only one face in the picture, big enough and sharp.

Only the numbers are kept (~/.jarvis/faceprint.json): never a picture. Nothing leaves the laptop. "Forget my face"
deletes the file. The two model files (OpenCV Zoo, Apache-2.0) are downloaded once to ~/.jarvis/models.

The logic here is plain Python + numpy; OpenCV is imported only by FaceModels, so the tests run without models.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np

MODEL_URLS = {
    "face_detection_yunet_2023mar.onnx": "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/"
    "face_detection_yunet_2023mar.onnx",
    "face_recognition_sface_2021dec.onnx": "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/"
    "face_recognition_sface_2021dec.onnx",
}
SIZE = 128  # SFace embedding length
DEFAULT_THRESHOLD = 0.363  # SFace's published cosine bar for "same person"
FLOOR = 0.33  # the bar never goes below this, whatever the owner's spread: other people start to pass down there
CALIBRATION_MARGIN = 0.05  # the bar sits this far under the owner's lowest leave-one-out score
SAME_FACE_MIN = 0.2  # during enrolment, a shot this unlike the first straight views is someone else: not kept

# Enrolment poses: (key, what Jarvis says). The glasses step is "as you usually are, the other way round".
STEPS = (
    ("straight", "Look straight at the camera."),
    ("left", "Turn your head a little to the left."),
    ("right", "Now a little to the right."),
    ("up", "Lift your chin a little."),
    ("down", "Now tip your chin down a little."),
    ("near", "Lean in a bit closer."),
    ("far", "Now lean back a bit."),
    ("glasses", "If you wear glasses, take them off or put them on, and look at the camera. If not, just look at me."),
)
SHOTS_PER_STEP = 3
SHOT_GAP = 0.3  # seconds between kept shots of one step, so they differ a little
SETTLE = 0.6  # after Jarvis finishes a prompt, wait this long before taking shots (the owner moves)
START_DELAY = 2.0  # before the first prompt: Jarvis's own reply to "learn my face" is spoken first
STEP_TIMEOUT = 12.0  # a step with no good shot this long is skipped (with a hint on the way)
HINT_EVERY = 4.0  # at most one hint ("just you in the picture, please") this often
MIN_SHOTS = 9  # fewer good shots than this in the end: nothing is saved
# Shot quality
MIN_FACE_SCORE = 0.8  # YuNet's confidence for the face kept
OTHER_FACE_SCORE = 0.6  # any second face at least this sure rejects the shot
MIN_FACE_WIDTH = 0.14  # of the frame width (about 90 px of 640): smaller faces give poor embeddings
MIN_SHARPNESS = 35.0  # variance of the Laplacian of the face, resized to 112 px wide: lower is blurred

HINTS = {
    "no face": "I can't see your face. Look at the camera.",
    "two faces": "I can see more than one face. Just you in the picture, please.",
    "too small": "Come a little closer to the camera.",
    "blurry": "Hold still for a moment.",
    "someone else": "That doesn't look like the same face. Just you in the picture, please.",
}


def _home() -> Path:
    return Path(os.getenv("JARVIS_HOME") or Path.home() / ".jarvis")


def print_path() -> Path:
    return _home() / "faceprint.json"


def models_dir() -> Path:
    return _home() / "models"


def _unit(vector) -> np.ndarray:
    vector = np.asarray(vector, dtype=np.float32).reshape(-1)
    norm = float(np.linalg.norm(vector))
    return vector / norm if norm > 0 else vector


def similarity(first, second) -> float:
    return float(np.dot(_unit(first), _unit(second)))


# --- faces in a frame ---------------------------------------------------------------------------------------------

@dataclass
class Face:
    """One face found in a frame: `box` (x, y, w, h) in 0..1 of the frame (the mirrored, owner's view), YuNet's
    `score`, the `mouth` (middle of the mouth corners, same units) and YuNet's raw row in pixels (for alignment)."""

    box: tuple
    score: float = 1.0
    mouth: tuple | None = None
    row: Any = None


def iou(a, b) -> float:
    """Overlap of two (x, y, w, h) boxes: intersection over union, 0..1."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    w = min(ax + aw, bx + bw) - max(ax, bx)
    h = min(ay + ah, by + bh) - max(ay, by)
    if w <= 0 or h <= 0:
        return 0.0
    inter = w * h
    return inter / (aw * ah + bw * bh - inter)


def inside(point, box, pad: float = 0.0) -> bool:
    """Is (x, y) inside the box, grown by `pad` of its size on every side?"""
    if point is None or box is None:
        return False
    x, y = point[0], point[1]
    bx, by, bw, bh = box
    return bx - pad * bw <= x <= bx + bw * (1 + pad) and by - pad * bh <= y <= by + bh * (1 + pad)


def shot_problem(faces: list[Face], sharpness: float | None) -> str | None:
    """Why this frame is no good for enrolment ("no face", "two faces", "too small", "blurry"), or None if it is."""
    sure = [face for face in faces if face.score >= OTHER_FACE_SCORE]
    if len(sure) > 1:
        return "two faces"
    good = [face for face in sure if face.score >= MIN_FACE_SCORE]
    if not good:
        return "no face"
    if good[0].box[2] < MIN_FACE_WIDTH:
        return "too small"
    if sharpness is not None and sharpness < MIN_SHARPNESS:
        return "blurry"
    return None


# --- the models (OpenCV; not used by the tests) ---------------------------------------------------------------------

class FaceModels:
    """YuNet (find faces, ~2 ms at 320x240 on this laptop) and SFace (one face to 128 numbers, ~10 ms)."""

    DETECT_WIDTH = 320  # frames are halved before detection: faces at laptop distance are big

    def __init__(self, paths: dict[str, Path] | None = None):
        import threading

        import cv2

        if paths is None:
            from jarvis.vision.gestures import ensure_models

            paths = ensure_models(urls=MODEL_URLS)
        self.cv2 = cv2
        self._size = (self.DETECT_WIDTH, 240)
        self.detector = cv2.FaceDetectorYN.create(str(paths["face_detection_yunet_2023mar.onnx"]), "", self._size,
                                                  0.6, 0.3, 50)
        self.recognizer = cv2.FaceRecognizerSF.create(str(paths["face_recognition_sface_2021dec.onnx"]), "")
        self._lock = threading.Lock()  # one OpenCV call at a time (the face worker and an enrolment thread)

    def detect(self, image) -> list[Face]:
        """The faces in a BGR frame, biggest first."""
        cv2 = self.cv2
        height, width = image.shape[:2]
        scale = width / self.DETECT_WIDTH
        small_size = (self.DETECT_WIDTH, max(1, int(round(height / scale))))
        small = cv2.resize(image, small_size)
        with self._lock:
            if small_size != self._size:
                self.detector.setInputSize(small_size)
                self._size = small_size
            _, rows = self.detector.detect(small)
        faces = []
        for row in [] if rows is None else rows:
            row = np.asarray(row, dtype=np.float32).copy()
            row[:14] *= scale
            x, y, w, h = (float(v) for v in row[:4])
            mouth = ((row[10] + row[12]) / 2 / width, (row[11] + row[13]) / 2 / height)
            faces.append(Face((x / width, y / height, w / width, h / height), float(row[14]),
                              (float(mouth[0]), float(mouth[1])), row))
        return sorted(faces, key=lambda face: -face.box[2])

    def embed(self, image, face: Face) -> np.ndarray:
        with self._lock:
            aligned = self.recognizer.alignCrop(image, face.row)
            return _unit(self.recognizer.feature(aligned))

    def sharpness(self, image, face: Face) -> float:
        cv2 = self.cv2
        height, width = image.shape[:2]
        x, y, w, h = face.box
        left, top = max(0, int(x * width)), max(0, int(y * height))
        crop = image[top:max(top + 1, int((y + h) * height)), left:max(left + 1, int((x + w) * width))]
        if crop.size == 0:
            return 0.0
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, (112, max(1, int(112 * gray.shape[0] / max(1, gray.shape[1])))))
        return float(cv2.Laplacian(gray, cv2.CV_64F).var())


# --- your face print ------------------------------------------------------------------------------------------------

def _top_mean(bank: list[np.ndarray], embedding, top: int = 2) -> float | None:
    if len(bank) < top:
        return None
    return float(np.mean(np.sort(np.stack(bank) @ _unit(embedding))[-top:]))


@dataclass
class FacePrint:
    centroid: np.ndarray  # the average of the enrolled views, unit length
    bank: list[np.ndarray] = field(default_factory=list)  # every enrolled view (about 20, several poses)
    steps: list[str] = field(default_factory=list)  # the pose of each bank entry
    threshold: float = DEFAULT_THRESHOLD
    calibration: dict = field(default_factory=dict)
    created: str = ""

    def score(self, embedding) -> float:
        """How much this face looks like you: the average view, or your two closest enrolled views, whichever is
        closer (a turned head matches the turned views better than the average)."""
        average = similarity(self.centroid, embedding)
        nearest = _top_mean(self.bank, embedding, top=2)
        return average if nearest is None else max(average, nearest)

    def bar(self) -> float:
        try:
            return max(FLOOR, float(os.getenv("JARVIS_FACE_THRESHOLD", self.threshold)))
        except ValueError:
            return self.threshold

    def is_owner(self, embedding) -> bool:
        return self.score(embedding) >= self.bar()

    def to_json(self) -> dict:
        return {
            "version": 1,
            "model": "opencv-zoo sface 2021dec",
            "note": "Numbers that describe a face, not a picture. Say 'forget my face' to delete.",
            "centroid": [round(float(v), 6) for v in self.centroid],
            "bank": [[round(float(v), 5) for v in vector] for vector in self.bank],
            "steps": list(self.steps),
            "threshold": round(self.threshold, 3),
            "calibration": self.calibration,
            "created": self.created,
        }

    @classmethod
    def from_json(cls, data: dict) -> "FacePrint":
        centroid = np.asarray(data["centroid"], dtype=np.float32)
        if centroid.shape != (SIZE,):
            raise ValueError("The saved face print has the wrong size.")
        bank = [np.asarray(v, dtype=np.float32) for v in data.get("bank") or []]
        return cls(
            centroid=_unit(centroid),
            bank=[_unit(v) for v in bank if v.shape == (SIZE,)],
            steps=[str(s) for s in data.get("steps") or []],
            threshold=max(FLOOR, float(data.get("threshold", DEFAULT_THRESHOLD))),
            calibration=dict(data.get("calibration") or {}),
            created=str(data.get("created", "")),
        )


def build_face_print(embeddings: list, steps: list[str] | None = None) -> FacePrint:
    """The face print from the enrolment shots, with a bar measured on the owner's own spread.

    Each shot is scored as if it were new (against all the OTHER shots), so `owner_low` is how low your own face
    really goes (a turned head, chin down). The bar sits CALIBRATION_MARGIN under it, never above SFace's 0.363 and
    never below FLOOR (like build_trained_print for the voice)."""
    if len(embeddings) < 4:
        raise ValueError("A face print needs at least four good views.")
    vectors = [_unit(v) for v in embeddings]
    steps = (list(steps or []) + ["straight"] * len(vectors))[: len(vectors)]
    loo, by_step = [], {}
    for index, vector in enumerate(vectors):
        rest = [other for position, other in enumerate(vectors) if position != index]
        score = FacePrint(_unit(np.mean(rest, axis=0)), rest).score(vector)
        loo.append(score)
        by_step[steps[index]] = round(min(by_step.get(steps[index], 1.0), score), 3)
    owner_low = min(loo)
    threshold = float(min(DEFAULT_THRESHOLD, max(FLOOR, owner_low - CALIBRATION_MARGIN)))
    return FacePrint(
        _unit(np.mean(vectors, axis=0)), vectors, steps, threshold,
        {"owner_low": round(owner_low, 3), "owner_mean": round(float(np.mean(loo)), 3), "by_step": by_step,
         "shots": len(vectors)},
        time.strftime("%Y-%m-%d %H:%M"))


def save_face_print(face_print: FacePrint) -> Path:
    path = print_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(face_print.to_json()), encoding="utf-8")
    temporary.replace(path)
    return path


def load_face_print() -> FacePrint | None:
    path = print_path()
    if not path.exists():
        return None
    try:
        return FacePrint.from_json(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Jarvis: ignoring an unreadable face print ({error}).")
        return None


def forget_face() -> bool:
    """Delete the face print. True when there was one."""
    try:
        print_path().unlink()
        return True
    except FileNotFoundError:
        return False


# --- enrolment ------------------------------------------------------------------------------------------------------

class FaceEnroller:
    """Walks the owner through STEPS, keeping SHOTS_PER_STEP good shots of each.

    Fed with frames (`feed(image, faces)`, faces from FaceModels.detect) by whoever has the camera. Speaks its prompts
    through `say`; waits while `busy()` (Jarvis talking) and SETTLE after, so the owner has time to move. `embed` and
    `sharpness` are FaceModels' (fakes in the tests). When finished, `done` is True and `result` is a FacePrint (or
    None, with `error` saying why)."""

    def __init__(self, embed: Callable, sharpness: Callable | None, say: Callable[[str], None], *,
                 busy: Callable[[], bool] = lambda: False, clock: Callable[[], float] = time.monotonic,
                 steps=STEPS, shots: int = SHOTS_PER_STEP):
        self._embed, self._sharpness, self._say, self._busy, self._clock = embed, sharpness, say, busy, clock
        self.steps, self.shots = tuple(steps), shots
        self.index = -1  # -1: before the first prompt
        self.embeddings: list[np.ndarray] = []
        self.kept_steps: list[str] = []
        self.done, self.result, self.error = False, None, None
        self.skipped: list[str] = []
        self.last_problem: str | None = None
        now = clock()
        self._started = now
        self._step_at = now  # when the current prompt was said
        self._quiet_since: float | None = None  # Jarvis stopped talking at
        self._last_shot = -1e9
        self._last_hint = -1e9
        self._step_shots = 0

    def status(self) -> dict | None:
        if self.done:
            return None
        index = max(0, self.index)
        return {"step": index + 1, "of": len(self.steps),
                "prompt": self.steps[index][1] if self.index >= 0 else "Getting ready...",
                "shots": len(self.embeddings)}

    def cancel(self, reason: str = "cancelled") -> None:
        if not self.done:
            self.done, self.error = True, reason

    def _next_step(self, now: float) -> None:
        self.index += 1
        self._step_shots, self._quiet_since, self._step_at = 0, None, now
        if self.index >= len(self.steps):
            self._finish()
            return
        self._say(self.steps[self.index][1])

    def _finish(self) -> None:
        self.done = True
        if len(self.embeddings) < MIN_SHOTS:
            self.error = "not enough good views"
            return
        self.result = build_face_print(self.embeddings, self.kept_steps)

    def _ready(self, now: float) -> bool:
        """Jarvis has finished the prompt and the owner had SETTLE seconds to move."""
        if self._busy():
            self._quiet_since = None
            return False
        if self._quiet_since is None:
            self._quiet_since = now
        return now - self._quiet_since >= SETTLE

    def feed(self, image, faces: list[Face]) -> None:
        if self.done:
            return
        now = self._clock()
        if self.index < 0:
            if now - self._started >= START_DELAY and not self._busy():
                self._next_step(now)
            return
        if now - self._step_at > STEP_TIMEOUT:
            self.skipped.append(self.steps[self.index][0])
            self._next_step(now)
            return
        if not self._ready(now) or now - self._last_shot < SHOT_GAP:
            return
        problem = shot_problem(faces, None)
        face = None
        if problem is None:
            face = next(f for f in faces if f.score >= MIN_FACE_SCORE)
            if self._sharpness is not None and self._sharpness(image, face) < MIN_SHARPNESS:
                problem = "blurry"
        embedding = None
        if problem is None:
            embedding = _unit(self._embed(image, face))
            if len(self.embeddings) >= 2 and similarity(np.mean(self.embeddings[:SHOTS_PER_STEP], axis=0),
                                                        embedding) < SAME_FACE_MIN:
                problem = "someone else"
        self.last_problem = problem
        if problem is not None:
            if now - self._last_hint >= HINT_EVERY and now - self._quiet_since >= 2.5:
                self._last_hint = now
                self._say(HINTS[problem])
                self._quiet_since = None
            return
        self.embeddings.append(embedding)
        self.kept_steps.append(self.steps[self.index][0])
        self._last_shot = now
        self._step_shots += 1
        if self._step_shots >= self.shots:
            self._next_step(now)
