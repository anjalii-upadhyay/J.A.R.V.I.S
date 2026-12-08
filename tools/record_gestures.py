# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L49-66 class Recorder: Stands in for the runtime: the MediaPipe engine hands it each HandFrame.
#   L52-55 __init__
#   L57-59 typing
#   L61-66 process
# L69-106 def main
# ==== END FILE MAP ====
r"""Record hand traces for tuning the gesture recogniser (docs/gestures.md, D127). The owner must be at the laptop.

Run (Jarvis's gesture mode off, so the camera is free):
    .venv\Scripts\python.exe tools/record_gestures.py              # every gesture, one file each
    .venv\Scripts\python.exe tools/record_gestures.py swipe_right  # only these

It opens the laptop camera, shows nothing, prints what to do ("Do: open palm, hold"), and writes one HandFrame as
JSON per line to tests/data/gestures/<name>.jsonl. Only hand points, the mouth point and the typing flag are saved:
no picture ever leaves memory. The camera is released at the end, or on Ctrl+C.
"""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jarvis.vision import gestures  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "tests" / "data" / "gestures"
# name, what to do, seconds
TAKES = [
    ("stop", "open palm towards the camera, hold it still", 4),
    ("swipe_right", "open hand, swipe to your right, three times (pause between)", 8),
    ("swipe_left", "open hand, swipe to your left, three times (pause between)", 8),
    ("window_swipe_right", "index and middle finger up, swipe to your right, three times", 8),
    ("window_swipe_left", "index and middle finger up, swipe to your left, three times", 8),
    ("yes", "thumb up, hold", 4),
    ("no", "thumb down, hold", 4),
    ("count", "show 1, then 2, 3, 4 and 5 fingers, about a second each", 9),
    ("wave", "wave your open palm side to side", 5),
    ("sleep", "index finger up on your lips, hold", 4),
    ("typing", "now type normally for 10 s (hands on the keyboard)", 10),
    ("idle", "now just sit, talk, scratch your face, drink: no gestures, for 15 s", 15),
]


class Recorder:
    """Stands in for the runtime: the MediaPipe engine hands it each HandFrame."""

    def __init__(self):
        self.file = None
        self.lock = threading.Lock()
        self.count = 0

    def typing(self) -> bool:
        last = gestures.last_input_ms()
        return last is not None and gestures._ticks_between(last, gestures._tick_ms()) < gestures.TYPING_WINDOW * 1000

    def process(self, frame, captured=None):
        with self.lock:
            if self.file is not None:
                self.file.write(json.dumps(frame.to_json()) + "\n")
                self.count += 1
        return []


def main(names: list[str]) -> None:
    takes = [take for take in TAKES if not names or take[0] in names]
    if not takes:
        sys.exit(f"Unknown take. Choose from: {', '.join(t[0] for t in TAKES)}")
    OUT.mkdir(parents=True, exist_ok=True)
    recorder = Recorder()
    engine = gestures.MediaPipeEngine(recorder)  # downloads the models on first use
    camera = gestures.open_camera()
    stop = threading.Event()

    def frames():
        while not stop.is_set():
            ok, image = camera.read()
            if ok:
                engine.submit(image, time.monotonic())

    reader = threading.Thread(target=frames, daemon=True)
    reader.start()
    try:
        for name, what, seconds in takes:
            print(f"\nNext: {name}. Get ready...")
            time.sleep(2)
            path = OUT / f"{name}.jsonl"
            with open(path, "w", encoding="utf-8") as out:
                with recorder.lock:
                    recorder.file, recorder.count = out, 0
                print(f"Do: {what} ({seconds} s)")
                time.sleep(seconds)
                with recorder.lock:
                    recorder.file = None
            print(f"Saved {recorder.count} frames to {path}")
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        stop.set()
        reader.join(timeout=2)
        camera.release()
        engine.close()


if __name__ == "__main__":
    main(sys.argv[1:])
