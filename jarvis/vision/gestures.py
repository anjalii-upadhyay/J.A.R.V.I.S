# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L155-156 def models_dir
# L159-172 def ensure_models: The model files (MODEL_URLS, or `urls`), downloaded on first use (to a…
# L175-178 def _download
# L181 --- Windows helpers (replaced in tests) ---
# L183-229 def list_cameras: DirectShow video devices in OpenCV's CAP_DSHOW index order (names only;…
# L232-243 def pick_camera: The index of the laptop camera: JARVIS_CAMERA (an index or part of a na…
# L246-251 class CameraError: `reason` is what the console shows: "no camera" or "camera busy".
#   L249-251 __init__
# L254-285 def open_camera: The laptop camera through DirectShow: widescreen 1280x720 when it has i…
# L288-291 def _tick_ms
# L294-308 def last_input_ms: GetLastInputInfo: the tick (ms) of the last keyboard or mouse input, or…
# L314-348 def send_keys: Press a key combination with SendInput (modifiers down in order, the la…
# L351-366 def gesture_target_app: The program a swipe acts on. Usually the window in front; but when that…
# L369-400 def _window_behind: (handle, program) of the next real window under `handle` in z-order: vi…
# L403-417 def _bring_forward: Put a window in front. Windows lets a background program do that right…
# L420-428 def foreground_app: The program of the window in front, without ".exe" ("" when unknown).
# L431-439 def on_battery: True on battery, False plugged in, None when there is no battery or it…
# L442-448 def owner_mode: JARVIS_GESTURES_OWNER_ONLY: "on" (default: only the owner's hands once…
# L451-455 def _true_side: The owner's real hand from MediaPipe's label on a mirrored frame (JARVI…
# L458-461 def _mirror
# L464-466 def app_label
# L469 --- the runtime ---
# L471-1078 class GestureRuntime: Gesture mode for one Jarvis: the camera thread, the recogniser, the act…
#   L478-524 __init__
# L526 --- on and off ---
#   L528-567 start: Turn gesture mode on. Never on battery (D132: the load shut the laptop…
#   L569-590 stop: Turn gesture mode off and release the camera. Idempotent; never waits o…
#   L592-597 _new_recognizer
#   L599-604 _fail
#   L606-656 _run: The camera thread: models first (so the camera light is not on during a…
# L658 --- the battery rule ---
#   L660-672 check_battery: Unplugging turns gesture mode off with one spoken line (turning it on i…
#   L674-680 _say
# L682 --- frames ---
#   L684-691 typing: Keyboard or mouse used in the last second, not counting Jarvis's own ke…
#   L693-748 process: One HandFrame: feed the recogniser, keep its status and the hand points…
#   L750-753 hand_message: (sequence number, the latest {"type": "hand", ...} message) — only whil…
# L755 --- actions ---
#   L757-761 handle
#   L763-776 _act
#   L778-817 act: Carry out one gesture. Returns (activity name, the gesture log line, th…
#   L819-823 _press
#   L825-838 _wake
#   L840-851 open_question: (Jarvis's last turn asked something or a plan waits, it offered numbere…
#   L853-869 _answer
# L871 --- the console ---
#   L873-899 snapshot: state["gestures"] exactly as docs/gestures.md says.
#   L901-907 _idle_owner: The owner label before any frame: "not learned" without a face print, e…
# L909 --- the owner's face (D129) ---
#   L911-913 gating: Are hands being checked against the owner (a face print, and the gate n…
#   L915-919 face_every: Look for faces every this many camera frames (0: not at all).
#   L921-927 pick_mouth: (mouth, face width) for "finger on lips": the owner's face only while g…
#   L929-933 _models
#   L935-952 look: One mirrored camera frame for the face: feeds the enrolment, or finds t…
#   L954-959 _speaking
#   L961-986 learn_face: "Learn my face": prompts through a few poses and keeps a few good views…
#   L988-1028 _enroll_run: The camera just for learning the face (gesture mode off). Hands the cam…
#   L1030-1054 _end_enrollment: Save the new face print (or say why not). Runs once per enrolment.
#   L1056-1063 cancel_face_learning
#   L1065-1078 forget_face: "Forget my face": deletes the face print (only numbers were ever kept).
# L1081-1084 def _ticks_between: later - earlier in GetTickCount milliseconds, across the 49-day wrap (n…
# L1087-1094 def _hand_score: The tracking score of the hand the recogniser follows (the first hand w…
# L1097-1103 def _needs_owner: A plan a gesture may never approve: any level-2 action (D66), a typed c…
# L1106 --- MediaPipe ---
# L1108-1253 class MediaPipeEngine: GestureRecognizer + FaceDetector (+ PoseLandmarker and face ID, D129) i…
#   L1115-1148 __init__
#   L1150-1178 submit
#   L1180-1187 _look_loop
#   L1189-1196 _on_pose
#   L1198-1209 _on_face
#   L1211-1243 _on_hands
#   L1245-1253 close
# L1256 --- quick tools ---
# L1258-1266 def _asked_about_gestures
# L1276-1284 def _gesture_mode
# L1289-1297 def _gesture_mode_status
# L1300-1304 def _asked_about_face
# L1313-1318 def _learn_my_face
# L1322-1327 def _forget_my_face
# ==== END FILE MAP ====
"""Hand gestures, the runtime (roadmap 3.15, D127; contract in docs/gestures.md, part 2).

A thread opens the laptop camera (only while gesture mode is on), runs MediaPipe Tasks' GestureRecognizer (21 points
and a label per hand, up to 2 hands) and FaceDetector (the mouth, for "finger on lips") in live-stream mode, builds a
`HandFrame` per camera frame and feeds the pure recogniser (recognizer.py). Its events become actions through
Jarvis's normal paths, each written to the activity log. No video is shown, stored or sent: only hand points leave
this module (to the console's skeleton panel).

MediaPipe and OpenCV are imported only when the camera starts, so this module imports anywhere and the tests run
without a camera. Everything that touches Windows (keys, the window in front, input times, the battery) is a small
function the tests replace.
"""

from __future__ import annotations

import os
import re
import threading
import time
import urllib.request
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from jarvis.core import activity
from jarvis.core.tools import quick_tool
from jarvis.vision import faceprint
from jarvis.vision.owner import OwnerTracker

# Official MediaPipe model files, downloaded once to ~/.jarvis/models.
MODEL_URLS = {
    "gesture_recognizer.task": "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/"
    "gesture_recognizer/float16/latest/gesture_recognizer.task",
    "blaze_face_short_range.tflite": "https://storage.googleapis.com/mediapipe-models/face_detector/"
    "blaze_face_short_range/float16/latest/blaze_face_short_range.tflite",
    # Whose hand is it (D129): one pose per person, to tie the owner's face to the owner's wrists.
    "pose_landmarker_lite.task": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
}
CAMERA_NAME = "HP True Vision"  # the laptop's own camera; "Sharing Camera" is a virtual one (JARVIS_CAMERA overrides)
FRAME_SIZE = (640, 480)  # the fallback when the camera has no widescreen mode
WIDE_SIZE = (1280, 720)  # D142: asked for first; 4:3 crops the sides of the sensor, where swipes need room
PROCESS_WIDTH = 640  # frames are scaled down to this width before the models see them (same work as 640x480)
FPS = 15  # 30 shut the laptop off on battery twice (D132); hands judge by time, not frame count
HAND_RATE = 15  # hand-point socket messages per second, at most
TABBED_APPS = {"chrome", "msedge", "firefox", "code", "explorer", "windowsterminal"}
APP_NAMES = {"chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "code": "VS Code",
             "explorer": "File Explorer", "windowsterminal": "Terminal"}
LOG_KEPT = 8
TYPING_WINDOW = 1.0  # keyboard or mouse used this recently: the owner is typing, not gesturing
OWN_INPUT_GRACE = 0.4  # input in this window after Jarvis's own key presses is Jarvis's, not the owner's
BATTERY_CHECK_SECONDS = 5.0
BATTERY_LINE = "Gesture mode is off because you unplugged. Plug in to use it again."
PLUG_IN_LINE = ("Gesture mode needs the charger: on battery the camera and hand models shut the laptop off. "
                "Plug in and ask again.")
LEVEL2_LINE = "Say yes or click Approve for this one."
# Jarvis offered choices ("1. ...", "option two", "which one"): a finger count can pick one.
_OPTIONS = re.compile(r"(^|\n)\s*[1-5][.)]\s|\b(option|options|which one|choose|pick one)\b", re.I)
GESTURE_WORDS = ("gesture", "hand", "camera")
FACE_WORDS = ("face",)
# Only the owner's hand (D129): face ID and pose run at a lower rate than hands (15 fps, D132).
FACE_ID_EVERY = 6  # every 6th camera frame: about 2.5 a second (the owner is re-checked every 0.4 s)
ENROLL_EVERY = 2  # while learning the owner's face: about 7 a second
POSE_EVERY = 3  # about 5 a second
FACE_DONE_LINE = ("Got it, I know your face now. From now on only your hands drive gestures. I keep only numbers "
                  "that describe your face, never a picture; say \"forget my face\" to delete them.")
FACE_FAILED_LINE = "I couldn't get enough clear views of your face. Say \"learn my face\" to try again."
_LOAD = object()

runtime: "GestureRuntime | None" = None  # the server's runtime, for the quick tools


def models_dir() -> Path:
    return Path(os.getenv("JARVIS_HOME") or Path.home() / ".jarvis") / "models"


def ensure_models(download: Callable[[str, Path], None] | None = None, urls: dict[str, str] | None = None
                  ) -> dict[str, Path]:
    """The model files (MODEL_URLS, or `urls`), downloaded on first use (to a .part file, renamed when complete)."""
    folder = models_dir()
    folder.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, url in (MODEL_URLS if urls is None else urls).items():
        path = folder / name
        if not path.exists() or path.stat().st_size == 0:
            part = path.with_suffix(path.suffix + ".part")
            (download or _download)(url, part)
            part.replace(path)
        paths[name] = path
    return paths


def _download(url: str, path: Path) -> None:
    with urllib.request.urlopen(url, timeout=60) as response, open(path, "wb") as out:
        while chunk := response.read(1 << 16):
            out.write(chunk)


# --- Windows helpers (replaced in tests) -------------------------------------------------------------------------

def list_cameras() -> list[str]:
    """DirectShow video devices in OpenCV's CAP_DSHOW index order (names only; nothing is opened)."""
    import ctypes
    from ctypes import POINTER, byref, c_ulong, c_void_p

    import comtypes
    import comtypes.client
    from comtypes import GUID, HRESULT, IUnknown, STDMETHOD
    from comtypes.automation import VARIANT
    from comtypes.persist import IPropertyBag

    class IMoniker(IUnknown):
        _iid_ = GUID("{0000000f-0000-0000-C000-000000000046}")
        _methods_ = [  # IPersist, IPersistStream, then the two IMoniker methods used here
            STDMETHOD(HRESULT, "GetClassID", [c_void_p]),
            STDMETHOD(HRESULT, "IsDirty", []),
            STDMETHOD(HRESULT, "Load", [c_void_p]),
            STDMETHOD(HRESULT, "Save", [c_void_p, ctypes.c_int]),
            STDMETHOD(HRESULT, "GetSizeMax", [c_void_p]),
            STDMETHOD(HRESULT, "BindToObject", [c_void_p, c_void_p, POINTER(GUID), POINTER(c_void_p)]),
            STDMETHOD(HRESULT, "BindToStorage", [c_void_p, c_void_p, POINTER(GUID), POINTER(POINTER(IPropertyBag))]),
        ]

    class IEnumMoniker(IUnknown):
        _iid_ = GUID("{00000102-0000-0000-C000-000000000046}")
        _methods_ = [STDMETHOD(HRESULT, "Next", [c_ulong, POINTER(POINTER(IMoniker)), POINTER(c_ulong)])]

    class ICreateDevEnum(IUnknown):
        _iid_ = GUID("{29840822-5B84-11D0-BD3B-00A0C911CE86}")
        _methods_ = [STDMETHOD(HRESULT, "CreateClassEnumerator", [POINTER(GUID), POINTER(POINTER(IEnumMoniker)), c_ulong])]

    comtypes.CoInitialize()
    try:
        devices = comtypes.client.CreateObject(GUID("{62BE5D10-60EB-11d0-BD3B-00A0C911CE86}"), interface=ICreateDevEnum)
        found = POINTER(IEnumMoniker)()
        devices.CreateClassEnumerator(byref(GUID("{860BB310-5D01-11d0-BD3B-00A0C911CE86}")), byref(found), 0)
        names: list[str] = []
        while found:
            moniker, fetched = POINTER(IMoniker)(), c_ulong()
            if found.Next(1, byref(moniker), byref(fetched)) != 0 or not fetched.value:
                break
            bag = POINTER(IPropertyBag)()
            moniker.BindToStorage(None, None, byref(IPropertyBag._iid_), byref(bag))
            names.append(str(bag.Read("FriendlyName", VARIANT(), None) or ""))
        return names
    finally:
        comtypes.CoUninitialize()


def pick_camera(names: list[str], wanted: str | None = None) -> int | None:
    """The index of the laptop camera: JARVIS_CAMERA (an index or part of a name), else the HP camera, else the first
    camera that is not a virtual one. None when there is no camera."""
    wanted = (wanted if wanted is not None else os.getenv("JARVIS_CAMERA", "")).strip()
    if wanted.isdigit():
        return int(wanted)
    for part in ([wanted] if wanted else []) + [CAMERA_NAME]:
        for index, name in enumerate(names):
            if part.casefold() in name.casefold():
                return index
    real = [i for i, name in enumerate(names) if not re.search(r"sharing|virtual|obs|droidcam|snap", name, re.I)]
    return real[0] if real else None


class CameraError(Exception):
    """`reason` is what the console shows: "no camera" or "camera busy"."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def open_camera():
    """The laptop camera through DirectShow: widescreen 1280x720 when it has it (a wider view than 4:3, D142),
    else 640x480; 15 fps. Raises CameraError."""
    import cv2

    try:
        names = list_cameras()
    except Exception as error:
        print(f"Jarvis gestures: could not list cameras ({error}); trying the first one.")
        names = []
    index = pick_camera(names) if names else (0 if not os.getenv("JARVIS_CAMERA") else pick_camera([]))
    if index is None:
        raise CameraError("no camera")
    capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    if not capture.isOpened():
        capture.release()
        raise CameraError("camera busy" if names else "no camera")
    capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))  # cheap to decode at 720p
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, WIDE_SIZE[0])
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, WIDE_SIZE[1])
    capture.set(cv2.CAP_PROP_FPS, FPS)
    ok, image = capture.read()
    if ok and image is not None and image.shape[1] / max(image.shape[0], 1) < 1.5:
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_SIZE[0])  # no widescreen mode: the old size
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_SIZE[1])
        ok, image = capture.read()
    if not ok:
        capture.release()
        raise CameraError("camera busy")  # opened, but another app holds the picture
    size = f"{image.shape[1]}x{image.shape[0]}" if image is not None else "?"
    print(f"Jarvis gestures: camera {index} ({names[index] if index < len(names) else 'unnamed'}) is on ({size}).")
    return capture


def _tick_ms() -> int:
    import ctypes

    return ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF


def last_input_ms() -> int | None:
    """GetLastInputInfo: the tick (ms) of the last keyboard or mouse input, or None when it cannot be read."""
    try:
        import ctypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(info)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return None
        return int(info.dwTime)
    except Exception:
        return None


_VK = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "tab": 0x09, "win": 0x5B, "left": 0x25, "right": 0x27, "d": 0x44}


def send_keys(keys: tuple[str, ...]) -> None:
    """Press a key combination with SendInput (modifiers down in order, the last key tapped, modifiers up)."""
    import ctypes
    from ctypes import wintypes

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class MOUSEINPUT(ctypes.Structure):  # only here so the union has Windows' real size
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    def key(code: int, up: bool) -> INPUT:
        item = INPUT(type=1)
        item.u.ki = KEYBDINPUT(wVk=code, wScan=0, dwFlags=2 if up else 0, time=0, dwExtraInfo=0)
        return item

    *mods, last = [_VK[name] for name in keys]

    def send(items: list[INPUT]) -> None:
        array = (INPUT * len(items))(*items)
        ctypes.windll.user32.SendInput(len(items), array, ctypes.sizeof(INPUT))

    send([key(code, False) for code in mods])
    time.sleep(0.03)  # Alt+Tab needs Alt held before Tab arrives
    send([key(last, False), key(last, True)])
    time.sleep(0.05)
    send([key(code, True) for code in reversed(mods)])


def gesture_target_app() -> str:
    """The program a swipe acts on. Usually the window in front; but when that is Jarvis's own console (the owner
    watches it while gesturing), the window just behind it is brought to the front first, so Ctrl+Tab reaches the
    owner's real Chrome or VS Code instead of the one-tab console (D138)."""
    try:
        from jarvis.tools.screen import JARVIS_TITLES, _foreground

        title, program, handle = _foreground()
    except Exception:
        return ""
    if handle and any(title.startswith(own) for own in JARVIS_TITLES):
        behind = _window_behind(handle)
        if behind is not None:
            _bring_forward(behind[0])
            program = behind[1]
    return program[:-4] if program.lower().endswith(".exe") else program


def _window_behind(handle: int) -> tuple[int, str] | None:
    """(handle, program) of the next real window under `handle` in z-order: visible, not minimised, titled, not a
    tool window, not Jarvis's own."""
    try:
        import psutil
        import win32con
        import win32gui
        import win32process

        from jarvis.tools.screen import JARVIS_TITLES
    except Exception:
        return None
    current = handle
    for _ in range(200):
        current = win32gui.GetWindow(current, win32con.GW_HWNDNEXT)
        if not current:
            return None
        if not win32gui.IsWindowVisible(current) or win32gui.IsIconic(current):
            continue
        title = win32gui.GetWindowText(current).strip()
        if not title or title == "Program Manager" or any(title.startswith(own) for own in JARVIS_TITLES):
            continue
        if win32gui.GetWindowLong(current, win32con.GWL_EXSTYLE) & win32con.WS_EX_TOOLWINDOW:
            continue
        if win32gui.GetWindow(current, win32con.GW_OWNER):
            continue
        try:
            program = psutil.Process(win32process.GetWindowThreadProcessId(current)[1]).name()
        except Exception:
            program = ""
        return current, program
    return None


def _bring_forward(handle: int) -> None:
    """Put a window in front. Windows lets a background program do that right after it sent a key event, so an F24
    press goes first: no app uses F24 (a lone Alt, the usual trick, put the window in menu mode and ate the Tab)."""
    try:
        import ctypes

        import win32gui

        user32 = ctypes.windll.user32
        user32.keybd_event(0x87, 0, 0, 0)
        user32.keybd_event(0x87, 0, 2, 0)
        win32gui.SetForegroundWindow(handle)
        time.sleep(0.35)  # let the window take focus before the keys arrive (0.15 lost the first Tab in a test)
    except Exception as error:
        print(f"Jarvis gestures: couldn't bring the window behind the console forward ({error}).")


def foreground_app() -> str:
    """The program of the window in front, without ".exe" ("" when unknown)."""
    try:
        from jarvis.tools.screen import _foreground

        program = _foreground()[1]
    except Exception:
        return ""
    return program[:-4] if program.lower().endswith(".exe") else program


def on_battery() -> bool | None:
    """True on battery, False plugged in, None when there is no battery or it cannot be read."""
    try:
        import psutil

        battery = psutil.sensors_battery()
    except Exception:
        return None
    return None if battery is None else not battery.power_plugged


def owner_mode() -> str:
    """JARVIS_GESTURES_OWNER_ONLY: "on" (default: only the owner's hands once the face is learned, any hand before),
    "strict" (no gestures at all until the face is learned) or "off" (any hand, always)."""
    mode = os.getenv("JARVIS_GESTURES_OWNER_ONLY", "on").strip().lower()
    if mode in {"strict", "always"}:
        return "strict"
    return "off" if mode in {"off", "0", "no", "false"} else "on"


def _true_side(label: str) -> str:
    """The owner's real hand from MediaPipe's label on a mirrored frame (JARVIS_HANDEDNESS=asis keeps it)."""
    if os.getenv("JARVIS_HANDEDNESS", "").lower() == "asis":
        return label
    return {"Left": "Right", "Right": "Left"}.get(label, label)


def _mirror(image):
    import cv2

    return cv2.flip(image, 1)


def app_label(program: str) -> str:
    stem = (program or "").lower()
    return APP_NAMES.get(stem, program[:1].upper() + program[1:] if program else "")


# --- the runtime --------------------------------------------------------------------------------------------------

class GestureRuntime:
    """Gesture mode for one Jarvis: the camera thread, the recogniser, the actions and the console state.

    `state` is the server's JarvisState (anything with its few methods). The other arguments exist for the tests:
    `recognizer` (a fresh one per start when None), `camera` (opens the camera, raises CameraError), `engine`
    (camera frame -> runs MediaPipe and calls `self.process`), and the Windows helpers."""

    def __init__(self, state=None, *, recognizer_factory=None, camera=None, engine_factory=None, keys=None,
                 foreground=None, battery=None, last_input=None, tick=None, clock=time.monotonic, background=True,
                 face_print=_LOAD, face_models=None, mirror=None):
        self.state = state
        # Only the owner's hand (D129): the face print, the face models (YuNet + SFace, loaded on first use) and who
        # is who in the picture. `face_models` and `mirror` exist for the tests.
        self.face_print = faceprint.load_face_print() if face_print is _LOAD else face_print
        self._face_models_factory = face_models or faceprint.FaceModels
        self._face_models = None
        self._models_lock = threading.Lock()
        self._mirror = mirror or _mirror
        self.owner = OwnerTracker()
        self._owner_state: str | None = None
        self._owner_locked = False  # the owner's face was confirmed this session: from then on, hands only (D135)
        self.enroller: faceprint.FaceEnroller | None = None
        self._enroll_thread: threading.Thread | None = None
        self._enroll_stop = threading.Event()
        self._recognizer_factory = recognizer_factory
        self._camera = camera or open_camera
        self._engine_factory = engine_factory or MediaPipeEngine
        self._keys = keys or send_keys
        self._foreground = foreground or gesture_target_app
        self._battery = battery or on_battery
        self._last_input = last_input or last_input_ms
        self._tick = tick or _tick_ms
        self._clock = clock
        self._background = background
        self.lock = threading.RLock()
        self.on = False
        self.reason: str | None = None
        self.recognizer = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._plugged = True  # was the laptop plugged in at the last battery check?
        self._last_battery_check = 0.0
        self._own_input_until = 0  # tick (ms) until which input is Jarvis's own key presses
        self._status: dict[str, Any] = {}
        self._sure: float | None = None  # the driving hand's tracking score
        self._app = ""
        self._frames: deque[float] = deque(maxlen=90)
        self._latency = 0.0
        self._shown = {"fps": 0, "latency_ms": None, "at": 0.0}  # refreshed once a second, so the state stays calm
        self.log: deque[dict[str, str]] = deque(maxlen=LOG_KEPT)
        self._hand: dict[str, Any] | None = None
        self.hand_seq = 0
        self._actions = threading.Lock()  # one gesture action at a time

    # --- on and off ---------------------------------------------------------------------------------------------

    def start(self, wait: float = 0.0) -> str:
        """Turn gesture mode on. Never on battery (D132: the load shut the laptop off twice). Idempotent. With `wait`,
        wait that long for the camera and say how it went."""
        with self.lock:
            if self.on and self._thread is not None and self._thread.is_alive():
                return "Gesture mode is already on."
        if self._battery() is True:
            with self.lock:
                self.reason = "battery"
            activity.log_activity("gesture mode on", "action", "gesture_mode", "on", "you", "refused: on battery",
                                  "gesture")
            return PLUG_IN_LINE
        with self.lock:
            enrolling = self._enroll_thread
        if enrolling is not None and enrolling.is_alive():
            # Learning the face with its own camera: hand the camera over; gesture mode's frames feed it from now on.
            self._enroll_stop.set()
            enrolling.join(timeout=3.0)
        with self.lock:
            self.on, self.reason = True, None
            self._owner_locked = False
            self.owner.reset()
            self._owner_state = self._idle_owner()
            self._stop = threading.Event()
            self._ready = threading.Event()
            self.recognizer = self._new_recognizer()
            self._status, self._hand = {}, None
            self._frames.clear()
            self._plugged = True
            self._last_battery_check = self._clock()
            self._thread = threading.Thread(target=self._run, args=(self._stop, self._ready), name="Jarvis gestures",
                                            daemon=True)
            self._thread.start()
        activity.log_activity("gesture mode on", "action", "gesture_mode", "on", "you", "on", "gesture")
        if wait and self._ready.wait(wait):
            with self.lock:
                if not self.on:
                    return f"Couldn't turn gesture mode on: {self.reason or 'the camera failed'}."
            return "Gesture mode is on. I'm watching for your hand."
        return "Gesture mode is on. I'm watching for your hand."

    def stop(self, reason: str | None = None) -> str:
        """Turn gesture mode off and release the camera. Idempotent; never waits on itself."""
        with self.lock:
            was_on = self.on
            self.on = False
            self.reason = reason
            self._stop.set()
            thread = self._thread
            self._thread = None
            self._hand = {"type": "hand", "points": [], "raw": []}
            self.hand_seq += 1
            self._status = {}
            enroller = self.enroller if was_on and self._enroll_thread is None else None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=3.0)
        if enroller is not None and not enroller.done:  # it was fed by gesture mode's camera, which is now off
            enroller.cancel("gesture mode off")
            self._end_enrollment(enroller)
        if was_on:
            activity.log_activity("gesture mode off", "action", "gesture_mode", "off", "you" if reason is None else
                                  "instant", reason or "off", "gesture")
        return "Gesture mode is off." if was_on else "Gesture mode was already off."

    def _new_recognizer(self):
        if self._recognizer_factory is not None:
            return self._recognizer_factory()
        from jarvis.vision.recognizer import Recognizer

        return Recognizer()

    def _fail(self, reason: str) -> None:
        print(f"Jarvis gestures: off ({reason}).")
        with self.lock:
            self.on = False
            self.reason = reason
            self._thread = None

    def _run(self, stop: threading.Event, ready: threading.Event) -> None:
        """The camera thread: models first (so the camera light is not on during a download), then the camera, then
        frames until stopped. Errors end gesture mode with a reason; they never reach Jarvis."""
        capture = engine = None
        try:
            try:
                engine = self._engine_factory(self)
            except Exception as error:
                print(f"Jarvis gestures: MediaPipe could not start ({error}).")
                self._fail("no model")
                return
            if stop.is_set():
                return
            try:
                capture = self._camera()
            except CameraError as error:
                self._fail(error.reason)
                return
            except Exception as error:
                print(f"Jarvis gestures: the camera failed ({error}).")
                self._fail("no camera")
                return
            ready.set()
            failures = 0
            while not stop.is_set():
                ok, image = capture.read()
                if not ok:
                    failures += 1
                    if failures > 30:  # a second without pictures: another app took the camera
                        self._fail("camera busy")
                        return
                    stop.wait(0.03)
                    continue
                failures = 0
                engine.submit(image, self._clock())
                self.check_battery()
        except Exception as error:
            print(f"Jarvis gestures: stopped by an error ({error}).")
            self._fail("camera busy")
        finally:
            ready.set()
            if capture is not None:
                try:
                    capture.release()
                except Exception:
                    pass
            if engine is not None:
                try:
                    engine.close()
                except Exception:
                    pass

    # --- the battery rule ---------------------------------------------------------------------------------------

    def check_battery(self, force: bool = False) -> None:
        """Unplugging turns gesture mode off with one spoken line (turning it on is refused on battery, D132)."""
        now = self._clock()
        if not force and now - self._last_battery_check < BATTERY_CHECK_SECONDS:
            return
        self._last_battery_check = now
        battery = self._battery()
        if battery is None:
            return
        was_plugged, self._plugged = self._plugged, not battery
        if battery and was_plugged and self.on:
            self.stop("battery")
            self._say(BATTERY_LINE)

    def _say(self, text: str) -> None:
        state = self.state
        if state is None:
            return
        with state.lock:
            state.messages.append({"speaker": "Jarvis", "text": text})
        state.speaker.say(text)

    # --- frames -------------------------------------------------------------------------------------------------

    def typing(self) -> bool:
        """Keyboard or mouse used in the last second, not counting Jarvis's own key presses."""
        last = self._last_input()
        if last is None:
            return False
        if _ticks_between(last, self._own_input_until) >= 0:
            return False  # Jarvis's own key presses (or earlier input)
        return _ticks_between(last, self._tick()) < TYPING_WINDOW * 1000

    def process(self, frame, captured: float | None = None) -> list:
        """One HandFrame: feed the recogniser, keep its status and the hand points, act on its events."""
        with self.lock:
            if not self.on or self.recognizer is None:
                return []
            recognizer = self.recognizer
        # Only the owner's hands (and the owner's mouth) reach the recogniser (D129).
        # D135: the face is checked only at the start. Once the owner is confirmed, every hand is followed and the
        # face check and pose model stop (a hand swiping across the face broke the per-frame check).
        mode = owner_mode()
        if self._owner_locked:
            owner = "you"
        elif mode != "off":
            frame, owner = self.owner.gate(frame, enrolled=self.face_print is not None, strict=mode == "strict")
            if owner == "you" and self.face_print is not None:
                self._owner_locked = True
                activity.log_activity("gestures: your face confirmed; following your hands now", "action",
                                      "gesture_owner", "", "jarvis", "locked", "gesture")
        else:
            owner = None
        # An open palm is "stop" unless Jarvis just offered numbered options: then it counts as 5.
        if hasattr(recognizer, "counting"):
            try:
                recognizer.counting = self.open_question()[1]
            except Exception:  # noqa: BLE001 - never let the state check stop the camera loop
                recognizer.counting = False
        # D139: the open palm only stops Jarvis mid-sentence; while he is quiet it does nothing (no false stops
        # every time a hand is raised).
        if hasattr(recognizer, "stop_armed"):
            recognizer.stop_armed = self._speaking()
        if hasattr(recognizer, "log_misses"):
            recognizer.log_misses = True  # near-miss strokes go to the log for tuning (D140)
        # D140: thumbs and counts only when Jarvis asked something (a held pinch read as "2" blocked its throw).
        if hasattr(recognizer, "answers_armed"):
            try:
                recognizer.answers_armed = self.open_question()[0]
            except Exception:  # noqa: BLE001
                recognizer.answers_armed = False
        events = recognizer.feed(frame)
        status = recognizer.status() or {}
        now = self._clock()
        with self.lock:
            self._frames.append(now)
            if captured is not None:
                latency = max(0.0, now - captured) * 1000
                self._latency = latency if not self._latency else 0.8 * self._latency + 0.2 * latency
            self._status = status
            self._owner_state = owner
            self._sure = _hand_score(frame, status.get("hand"))
            points, raw = list(status.get("points") or []), list(status.get("raw") or [])
            if points or raw or (self._hand and (self._hand["points"] or self._hand["raw"])):
                self._hand = {"type": "hand", "points": points, "raw": raw}
                self.hand_seq += 1
        for event in events:
            self.handle(event)
        return events

    def hand_message(self) -> tuple[int, dict[str, Any] | None]:
        """(sequence number, the latest {"type": "hand", ...} message) — only while on (one empty one after)."""
        with self.lock:
            return self.hand_seq, (dict(self._hand) if self._hand is not None else None)

    # --- actions ------------------------------------------------------------------------------------------------

    def handle(self, event) -> None:
        if self._background:
            threading.Thread(target=self._act, args=(event,), name="Jarvis gesture action", daemon=True).start()
        else:
            self._act(event)

    def _act(self, event) -> None:
        with self._actions:
            try:
                name, text, result = self.act(event)
            except Exception as error:
                name, text, result = f"gesture_{event.kind}", f"{event.kind} → failed", f"failed: {error}"
                print(f"Jarvis gestures: {event.kind} failed ({error}).")
            if name is None:
                return
            with self.lock:
                self.log.append({"at": datetime.now().strftime("%H:%M:%S"), "text": text})
            approval = "refused" if result.startswith("refused") else "instant"
            activity.log_activity(f"gesture {event.kind} {event.value or ''}".strip(), "action", name,
                                  self._app, approval, result, "gesture")

    def act(self, event) -> tuple[str | None, str, str]:
        """Carry out one gesture. Returns (activity name, the gesture log line, the result); name None = nothing."""
        kind, value = event.kind, event.value
        if kind == "stop":
            self.state.stop_talking()
            return "gesture_stop", "Open palm → Stop", "stopped talking"
        # D141 (the owner's revision of D139): two fingers = tabs, four fingers = windows, pinch and throw = desktops,
        # four fingers down = show desktop.
        right = value == "right"
        if kind == "tab_swipe":
            program = self._foreground()  # the window behind Jarvis's console when the console is in front (D138)
            label = app_label(program)
            with self.lock:
                self._app = label
            self._press(("ctrl", "tab") if right else ("ctrl", "shift", "tab"))
            what = "Next tab" if right else "Previous tab"
            line = f"Two-finger swipe {value} → {what}" + (f" · {label}" if label else "")
            return f"gesture_{what.lower().replace(' ', '_')}", line, what.lower()
        if kind == "desktop_swipe":  # four fingers sideways: windows (D141)
            self._press(("alt", "tab") if right else ("alt", "shift", "tab"))
            what = "Next window" if right else "Previous window"
            return f"gesture_{what.lower().replace(' ', '_')}", f"Four-finger swipe {value} → {what}", what.lower()
        if kind == "throw":  # pinch and throw: virtual desktops (D141)
            self._press(("ctrl", "win", "right") if right else ("ctrl", "win", "left"))
            what = "Next desktop" if right else "Previous desktop"
            return f"gesture_{what.lower().replace(' ', '_')}", f"Pinch and throw {value} → {what}", what.lower()
        if kind == "show_desktop":
            self._press(("win", "d"))
            return "gesture_show_desktop", "Four-finger swipe down → Show desktop", "show desktop"
        if kind in {"yes", "no", "count"}:
            return self._answer(kind, value)
        if kind == "wake":
            return self._wake()
        if kind == "sleep":
            try:
                self.state.go_to_sleep()
            except RuntimeError as error:
                return "gesture_sleep", "Finger on lips → Sleep (not now)", f"not done: {error}"
            return "gesture_sleep", "Finger on lips → Sleep", "asleep"
        return None, "", ""

    def _press(self, keys: tuple[str, ...]) -> None:
        # Input from here on, for a moment, is Jarvis's own: it must not count as the owner typing.
        self._own_input_until = (self._tick() + int(OWN_INPUT_GRACE * 1000)) & 0xFFFFFFFF
        self._keys(keys)
        self._own_input_until = (self._tick() + int(OWN_INPUT_GRACE * 1000)) & 0xFFFFFFFF

    def _wake(self):
        state = self.state
        with state.lock:
            voice, asleep = state.voice_mode, state.asleep
        try:
            if voice:
                if not asleep:
                    return "gesture_wake", "Wave → Wake (already awake)", "already awake"
                state.wake()
            else:
                state.start_microphone("server")  # waving at a Jarvis that is not listening starts voice mode
        except RuntimeError as error:
            return "gesture_wake", "Wave → Wake (not now)", f"not done: {error}"
        return "gesture_wake", "Wave → Wake", "awake"

    def open_question(self) -> tuple[bool, bool]:
        """(Jarvis's last turn asked something or a plan waits, it offered numbered options)."""
        state = self.state
        with state.lock:
            if state.pending_plan is not None and state.pending_plan.status == "pending":
                return True, False
            last = state.messages[-1] if state.messages else None
        if not last or last.get("speaker") != "Jarvis":
            return False, False  # the owner (or a result) spoke since: nothing is waiting for an answer
        text = last.get("text", "")
        options = bool(_OPTIONS.search(text))
        return ("?" in text or options), options

    def _answer(self, kind: str, value) -> tuple[str | None, str, str]:
        name = f"gesture_{kind}"
        shown = {"yes": "Thumbs up", "no": "Thumbs down"}.get(kind, f"{value} finger{'s' if value != 1 else ''}")
        asked, options = self.open_question()
        if not asked or (kind == "count" and not options):
            return name, f"{shown} → (no question open)", "ignored: no open question"
        state = self.state
        plan = state.pending_plan
        if kind in {"yes", "count"} and plan is not None and _needs_owner(plan, state):
            self._say(LEVEL2_LINE)
            return name, f"{shown} → Say yes or click Approve", "refused: level 2 plan needs voice or the button"
        answer = {"yes": "yes", "no": "no"}.get(kind) or f"option {value}"
        try:
            state.submit_message(answer, speaker="You (gesture)")
        except (RuntimeError, ValueError) as error:
            return name, f"{shown} → (busy)", f"not done: {error}"
        return name, f"{shown} → \"{answer}\"", f"answered {answer!r}"

    # --- the console --------------------------------------------------------------------------------------------

    def snapshot(self) -> dict[str, Any]:
        """state["gestures"] exactly as docs/gestures.md says."""
        with self.lock:
            now = self._clock()
            if now - self._shown["at"] >= 1.0:
                recent = [t for t in self._frames if now - t <= 1.0]
                self._shown = {"fps": len(recent) if self.on else 0,
                               "latency_ms": round(self._latency) if self.on and self._latency else None, "at": now}
            status = self._status if self.on else {}
            progress = status.get("progress") or 0
            return {
                "on": self.on,
                "reason": self.reason,
                "fps": self._shown["fps"],
                "latency_ms": self._shown["latency_ms"],
                "app": self._app or None,
                "phase": status.get("phase"),
                "gesture": status.get("gesture"),
                "progress": round(float(progress) * 10) / 10,
                "check": status.get("check"),
                "hand": status.get("hand"),
                "sure": self._sure if self.on else None,
                "log": [dict(row) for row in self.log],
                "owner": self._owner_state if self.on else self._idle_owner(),
                "face": {"enrolled": self.face_print is not None,
                         "training": self.enroller.status() if self.enroller is not None else None},
            }

    def _idle_owner(self) -> str | None:
        """The owner label before any frame: "not learned" without a face print, else "no face" while on."""
        if owner_mode() == "off":
            return None
        if self.face_print is None:
            return "not learned"
        return "no face" if self.on else None

    # --- the owner's face (D129) ----------------------------------------------------------------------------------

    def gating(self) -> bool:
        """Are hands being checked against the owner (a face print, and the gate not switched off)?"""
        return self.face_print is not None and owner_mode() != "off" and not self._owner_locked

    def face_every(self) -> int:
        """Look for faces every this many camera frames (0: not at all)."""
        if self.enroller is not None:
            return ENROLL_EVERY
        return FACE_ID_EVERY if self.on and self.gating() else 0

    def pick_mouth(self, candidates: list, t: float):
        """(mouth, face width) for "finger on lips": the owner's face only while gating, else the biggest face."""
        if not candidates:
            return None
        if not self.gating():
            return max(candidates, key=lambda c: c[1])
        return next((c for c in candidates if self.owner.mouth_ok(c[0], t)), None)

    def _models(self):
        with self._models_lock:  # not self.lock: loading takes a moment, and hand frames must not wait for it
            if self._face_models is None:
                self._face_models = self._face_models_factory()
            return self._face_models

    def look(self, image, captured: float | None = None) -> None:
        """One mirrored camera frame for the face: feeds the enrolment, or finds the owner's face. Never raises."""
        t = self._clock() if captured is None else captured
        try:
            models = self._models()
            faces = models.detect(image)
            enroller = self.enroller
            if enroller is not None:
                enroller.feed(image, faces)
                if enroller.done:
                    self._end_enrollment(enroller)
                return
            face_print = self.face_print
            if face_print is None or not self.on or not self.gating():
                return
            self.owner.faces(t, faces, lambda face: face_print.score(models.embed(image, face)), face_print.bar())
        except Exception as error:  # noqa: BLE001 - the camera loop must go on
            print(f"Jarvis gestures: face check skipped ({error}).")

    def _speaking(self) -> bool:
        speaker = getattr(self.state, "speaker", None)
        try:
            return bool(speaker is not None and hasattr(speaker, "is_busy") and speaker.is_busy())
        except Exception:
            return False

    def learn_face(self) -> str:
        """"Learn my face": prompts through a few poses and keeps a few good views of each. Uses gesture mode's
        camera when it is on, else opens the camera just for this and closes it after."""
        with self.lock:
            if self.enroller is not None and not self.enroller.done:
                return "I'm already learning your face. Follow my prompts."
            camera_needed = not self.on
        if camera_needed and self._battery() is True:
            return "Learning your face needs the charger: the camera load can shut the laptop off on battery. Plug in first."
        try:
            models = self._models()  # before the camera, so its light is not on during a download
        except Exception as error:
            print(f"Jarvis gestures: the face models could not be loaded ({error}).")
            return "I couldn't load the face models, so I can't learn your face right now."
        enroller = faceprint.FaceEnroller(models.embed, models.sharpness, self._say, busy=self._speaking,
                                          clock=self._clock)
        activity.log_activity("learn my face", "action", "learn_face", "", "you", "started", "gesture")
        with self.lock:
            self.enroller = enroller
            if not self.on:
                self._enroll_stop = threading.Event()
                self._enroll_thread = threading.Thread(target=self._enroll_run, args=(self._enroll_stop, enroller),
                                                       name="Jarvis face learning", daemon=True)
                self._enroll_thread.start()
        return ("Okay, let's learn your face: follow my prompts. I keep only numbers that describe your face, never a "
                "picture, and they stay on this laptop.")

    def _enroll_run(self, stop: threading.Event, enroller) -> None:
        """The camera just for learning the face (gesture mode off). Hands the camera to gesture mode if it starts."""
        capture = None
        try:
            try:
                capture = self._camera()
            except CameraError as error:
                enroller.cancel(error.reason)
                return
            except Exception as error:
                print(f"Jarvis gestures: the camera failed ({error}).")
                enroller.cancel("no camera")
                return
            count = failures = 0
            while not stop.is_set() and not enroller.done:
                ok, image = capture.read()
                if not ok:
                    failures += 1
                    if failures > 30:
                        enroller.cancel("camera busy")
                        return
                    stop.wait(0.03)
                    continue
                failures = 0
                count += 1
                if count % ENROLL_EVERY == 0:
                    self.look(self._mirror(image), self._clock())
        except Exception as error:
            print(f"Jarvis gestures: face learning stopped by an error ({error}).")
            enroller.cancel("camera busy")
        finally:
            if capture is not None:
                try:
                    capture.release()
                except Exception:
                    pass
            with self.lock:
                if self._enroll_thread is threading.current_thread():
                    self._enroll_thread = None
            if enroller.done:
                self._end_enrollment(enroller)

    def _end_enrollment(self, enroller, quiet: bool = False) -> None:
        """Save the new face print (or say why not). Runs once per enrolment."""
        with self.lock:
            if self.enroller is not enroller:
                return
            self.enroller = None
        if enroller.result is not None:
            faceprint.save_face_print(enroller.result)
            with self.lock:
                self.face_print = enroller.result
                self.owner.reset()
            calibration = enroller.result.calibration
            activity.log_activity("learn my face", "action", "learn_face", "", "you",
                                  f"learned: {calibration.get('shots')} views, bar {enroller.result.threshold:.3f}",
                                  "gesture")
            self._say(FACE_DONE_LINE)
            return
        reason = enroller.error or "stopped"
        activity.log_activity("learn my face", "action", "learn_face", "", "you", f"not done: {reason}", "gesture")
        lines = {"camera busy": "I can't learn your face: another app has the camera.",
                 "no camera": "I can't learn your face: I couldn't find a camera.",
                 "gesture mode off": "Gesture mode went off, so I stopped learning your face.",
                 "cancelled": "Okay, I stopped learning your face."}
        if not quiet:
            self._say(lines.get(reason, FACE_FAILED_LINE))

    def cancel_face_learning(self, quiet: bool = False) -> bool:
        enroller = self.enroller
        if enroller is None or enroller.done:
            return False
        enroller.cancel("cancelled")
        self._enroll_stop.set()
        self._end_enrollment(enroller, quiet)
        return True

    def forget_face(self) -> str:
        """"Forget my face": deletes the face print (only numbers were ever kept)."""
        self.cancel_face_learning(quiet=True)
        existed = faceprint.forget_face()
        with self.lock:
            had = self.face_print is not None
            self.face_print = None
            self.owner.reset()
            self._owner_state = self._idle_owner()
        activity.log_activity("forget my face", "action", "forget_face", "", "you",
                              "deleted" if existed or had else "nothing to delete", "gesture")
        if existed or had:
            return "Done: I've deleted your face print. Gestures work for any hand again until you say \"learn my face\"."
        return "I didn't have your face saved."


def _ticks_between(earlier: int, later: int) -> int:
    """later - earlier in GetTickCount milliseconds, across the 49-day wrap (negative when `later` is earlier)."""
    diff = (later - earlier) & 0xFFFFFFFF
    return diff - 0x100000000 if diff >= 0x80000000 else diff


def _hand_score(frame, side) -> float | None:
    """The tracking score of the hand the recogniser follows (the first hand when it names none), 2 decimals."""
    hands = list(getattr(frame, "hands", None) or [])
    if not hands:
        return None
    chosen = next((hand for hand in hands if getattr(hand, "handedness", None) == side), hands[0])
    score = getattr(chosen, "score", None)
    return None if score is None else round(float(score), 2)


def _needs_owner(plan, state) -> bool:
    """A plan a gesture may never approve: any level-2 action (D66), a typed confirmation, or a screen-only action."""
    if getattr(plan, "confirmation_phrase", None) is not None:
        return True
    if hasattr(state, "_voice_approvable") and not state._voice_approvable(plan):
        return True
    return any(activity.action_level(a["name"]) >= 2 or a["name"] in activity.NEVER_TRUSTED for a in plan.actions)


# --- MediaPipe ----------------------------------------------------------------------------------------------------

class MediaPipeEngine:
    """GestureRecognizer + FaceDetector (+ PoseLandmarker and face ID, D129) in live-stream mode. `submit` mirrors a camera frame to the owner's view and
    sends it in; results come back on MediaPipe's thread and go to `runtime.process` as HandFrames. Feeding a
    mirrored image also makes MediaPipe's handedness the owner's own hand."""

    FACE_EVERY = 2  # the face moves slowly: every other frame (about 7 a second) is enough

    def __init__(self, runtime: GestureRuntime):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python import vision

        self.mp = mp
        self.runtime = runtime
        paths = ensure_models()
        live = vision.RunningMode.LIVE_STREAM
        self.hands = vision.GestureRecognizer.create_from_options(vision.GestureRecognizerOptions(
            base_options=BaseOptions(model_asset_path=str(paths["gesture_recognizer.task"])), running_mode=live,
            num_hands=2, min_hand_detection_confidence=0.6, min_hand_presence_confidence=0.6,
            min_tracking_confidence=0.5, result_callback=self._on_hands))
        self.face = vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
            base_options=BaseOptions(model_asset_path=str(paths["blaze_face_short_range.tflite"])), running_mode=live,
            min_detection_confidence=0.5, result_callback=self._on_face))
        # Whose hand is it (D129): up to 3 people's poses, about 10 a second, only while a face print is in use.
        self.pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(paths["pose_landmarker_lite.task"])), running_mode=live,
            num_poses=3, min_pose_detection_confidence=0.5, min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5, result_callback=self._on_pose))
        self._captured: dict[int, float] = {}
        self._pose_captured: dict[int, float] = {}
        self._last_ms = 0
        self._count = 0
        self._faces: list[tuple[tuple[float, float], float]] = []  # (mouth, face width) of every face BlazeFace saw
        self._face_at = 0.0
        # Face ID (YuNet + SFace, OpenCV, synchronous) runs on its own thread on the latest frame only, so the camera
        # loop never waits for it.
        self._look: tuple | None = None
        self._look_ready = threading.Event()
        self._closing = threading.Event()
        self._looker = threading.Thread(target=self._look_loop, name="Jarvis face check", daemon=True)
        self._looker.start()

    def submit(self, image, captured: float) -> None:
        import cv2

        if image.shape[1] > PROCESS_WIDTH:  # widescreen 720p: the models get 640 wide, like before (D142)
            scale = PROCESS_WIDTH / image.shape[1]
            image = cv2.resize(image, (PROCESS_WIDTH, round(image.shape[0] * scale)), interpolation=cv2.INTER_AREA)
        mirrored = cv2.flip(image, 1)
        rgb = cv2.cvtColor(mirrored, cv2.COLOR_BGR2RGB)
        frame = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        stamp = max(int(captured * 1000), self._last_ms + 1)  # strictly increasing, as MediaPipe requires
        self._last_ms = stamp
        self._captured[stamp] = captured
        if len(self._captured) > 60:
            for old in sorted(self._captured)[:-30]:
                del self._captured[old]
        self.hands.recognize_async(frame, stamp)
        self._count += 1
        if self._count % self.FACE_EVERY == 0:
            self.face.detect_async(frame, stamp)
        if self.runtime.gating() and self._count % POSE_EVERY == 1:
            self._pose_captured[stamp] = captured
            if len(self._pose_captured) > 30:
                for old in sorted(self._pose_captured)[:-10]:
                    del self._pose_captured[old]
            self.pose.detect_async(frame, stamp)
        every = self.runtime.face_every()
        if every and self._count % every == 0:
            self._look = (mirrored, captured)
            self._look_ready.set()

    def _look_loop(self) -> None:
        while not self._closing.is_set():
            if not self._look_ready.wait(0.5):
                continue
            self._look_ready.clear()
            job, self._look = self._look, None
            if job is not None and not self._closing.is_set():
                self.runtime.look(*job)

    def _on_pose(self, result, image, stamp: int) -> None:
        try:
            captured = self._pose_captured.pop(stamp, None)
            poses = [[(float(p.x), float(p.y), 1.0 if getattr(p, "visibility", None) is None else float(p.visibility))
                      for p in landmarks] for landmarks in result.pose_landmarks]
            self.runtime.owner.poses(captured if captured is not None else stamp / 1000.0, poses)
        except Exception as error:
            print(f"Jarvis gestures: pose result skipped ({error}).")

    def _on_face(self, result, image, stamp: int) -> None:
        try:
            width = image.width
            faces = []
            for detection in result.detections:
                if detection.keypoints and len(detection.keypoints) >= 4:
                    mouth = detection.keypoints[3]  # BlazeFace: right eye, left eye, nose tip, mouth, right ear, left ear
                    faces.append(((float(mouth.x), float(mouth.y)), detection.bounding_box.width / width))
            self._faces = faces
            self._face_at = time.monotonic()
        except Exception as error:
            print(f"Jarvis gestures: face result skipped ({error}).")

    def _on_hands(self, result, image, stamp: int) -> None:
        try:
            from jarvis.vision.recognizer import Hand, HandFrame

            captured = self._captured.pop(stamp, None)
            hands = []
            for i, landmarks in enumerate(result.hand_landmarks[:2]):
                side = result.handedness[i][0] if i < len(result.handedness) and result.handedness[i] else None
                gesture = result.gestures[i][0] if i < len(result.gestures) and result.gestures[i] else None
                label = gesture.category_name if gesture is not None and gesture.category_name not in {"", "None"} else None
                hands.append(Hand(
                    # MediaPipe 1.3 already labels hands as seen in a mirror; on our flipped frame its label is the
                    # other hand (checked on camera 2026-12-08: the raised right hand came back "Left" at 0.98).
                    handedness=_true_side(side.category_name) if side is not None else "Right",
                    points=[(float(p.x), float(p.y), float(p.z)) for p in landmarks],
                    score=float(side.score) if side is not None else 0.0,
                    label=label,
                    label_score=float(gesture.score) if label is not None else 0.0,
                ))
            fresh = time.monotonic() - self._face_at < 0.3
            t = captured if captured is not None else time.monotonic()
            # The mouth for "finger on lips": the owner's face only, once the face is learned (D129).
            face = self.runtime.pick_mouth(self._faces, t) if fresh else None
            frame = HandFrame(
                t=t,
                hands=hands,
                mouth=face[0] if face else None,
                face_width=face[1] if face else 0.0,
                typing=self.runtime.typing(),
            )
            self.runtime.process(frame, captured)
        except Exception as error:
            print(f"Jarvis gestures: frame skipped ({error}).")

    def close(self) -> None:
        self._closing.set()
        self._look_ready.set()
        self._looker.join(timeout=1.0)
        for task in (self.hands, self.face, self.pose):
            try:
                task.close()
            except Exception:
                pass


# --- quick tools --------------------------------------------------------------------------------------------------

def _asked_about_gestures() -> bool:
    from jarvis.core import tools

    said = (tools.current_message or "").casefold()
    if not said:
        return True
    # D136: the owner's previous message counts too ("switch on gesture mode" ... "it's not on, switch it on").
    earlier = " ".join(getattr(tools, "recent_owner_messages", ()) or ()).casefold()
    return any(word in said or word in earlier for word in GESTURE_WORDS)


@quick_tool(
    "gesture_mode",
    "Turn hand-gesture mode (the camera watches for hand gestures) on or off. Use this, not gesture_mode_status, "
    "whenever the owner asks to switch on, turn on, start, enable, stop or turn off gesture mode. Say only what it "
    "returns.",
    {"on": "'on' or 'off'"},
)
def _gesture_mode(on: str = "on") -> str:
    if runtime is None:
        return "Gesture mode is not available."
    turn_on = str(on).strip().lower() not in {"off", "false", "0", "no", "stop"}
    if turn_on:
        if not _asked_about_gestures():  # opening the camera needs the owner's own words (D118)
            return "Not done: the owner did not ask for gesture mode. Ask first."
        return runtime.start(wait=6.0)
    return runtime.stop()


@quick_tool("gesture_mode_status", "Only reports whether hand-gesture mode is on ('is gesture mode on?'); it never "
            "turns it on or off (that is gesture_mode).")
def _gesture_mode_status() -> str:
    if runtime is None:
        return "Gesture mode is not available."
    shown = runtime.snapshot()
    if shown["on"]:
        return f"Gesture mode is on ({shown['fps']} frames a second)."
    reasons = {"battery": "it needs the charger", "camera busy": "another app has the camera",
               "no camera": "no camera was found", "no model": "the hand model could not be loaded"}
    return "Gesture mode is off" + (f": {reasons.get(shown['reason'], shown['reason'])}." if shown["reason"] else ".")


def _asked_about_face() -> bool:
    from jarvis.core import tools

    said = (tools.current_message or "").casefold()
    return not said or any(word in said for word in FACE_WORDS)


@quick_tool(
    "learn_my_face",
    "Learn the owner's face so only the owner's hands drive gestures: 'learn my face', 'train my face'. Opens the "
    "camera for about a minute; Jarvis speaks the prompts.",
    final=True,
)
def _learn_my_face() -> str:
    if runtime is None:
        return "Learning your face is not available."
    if not _asked_about_face():  # opening the camera needs the owner's own words (D118)
        return "Not done: the owner did not ask to learn their face. Ask first."
    return runtime.learn_face()


@quick_tool("forget_my_face", "Delete the owner's saved face print: 'forget my face', 'delete my face'.", final=True)
def _forget_my_face() -> str:
    if runtime is None:
        return "Face learning is not available."
    if not _asked_about_face():
        return "Not done: the owner did not ask to forget their face. Ask first."
    return runtime.forget_face()
