<!-- FILE MAP (python tools/file_map.py refreshes it)
L15 Steps
L23 Rules I agreed
L38 The three parts and how they connect
  L40 1. The recogniser (pure Python, no camera): `jarvis/vision/recognizer.p…
  L67 2. The runtime: `jarvis/vision/gestures.py` (+ server wiring)
  L84 3. The console panel: `jarvis/web/static/` (hud.js, style.css, index.ht…
L91 Only my hand (D129, 2026-12-08)
END FILE MAP -->
# Hand gestures for Jarvis (roadmap 3.15, D127)

Written 2026-12-04. I asked for Iron Man style hand gestures. Preview approved the same day:
https://claude.ai/artifact/1HNY96cPaiSjACUGrY5Goj (the console's gesture panel with a demo hand).

## Steps
1. **Now (my scheme, D139, revised in D141):** open palm (stop, only while Jarvis talks), two-finger swipe
   (tabs), four-finger swipe (windows), pinch and throw (virtual desktops), four-finger swipe down (show desktop),
   thumbs up and down and finger count 1-5 (only to answer Jarvis's question, D140), wave (wake), finger on lips
   (sleep), and the hand skeleton panel in the console.
2. Later: pinch to grab and throw windows, with a four-corner calibration.
3. Later: point at the screen and ask "what's this?".

## Rules I agreed
- The camera is on only in gesture mode: "gesture mode on" / "gesture mode off" (also a console button). The HUD shows
  when it is watching.
- Never on battery (D132): unplugging turns gesture mode off with one spoken line, and asking for it (or "learn my
  face") on battery is refused with "plug in first". On battery the full load shut the laptop off twice.
- Camera at 15 fps: hands about 15 a second, faces about 7, pose about 5, face ID about 2.5 (D132).
- Your face is checked once when gesture mode starts; after that every hand is followed (D135). Swipes that run off the frame count, and the gesture area covers almost the whole frame.
- Widescreen camera view (1280x720 when the camera has it) and shorter moves, for a laptop that sits close (D142):
  a sideways swipe needs about a fifth of the frame width, a hand-down about a sixth of its height (done briskly).
- Pinch and throw (D143): pinch, then throw; letting go on the way is fine. It may take up to about a second.
- Every action a gesture triggers goes in the activity log.
- No video is shown, stored or sent anywhere. Only hand points are used; the console draws only the skeleton.
- A gesture never approves a level-2 action (send, buy, delete, submit, sign in). Thumbs up on such a plan answers
  "Say yes or click Approve for this one."

## The three parts and how they connect

### 1. The recogniser (pure Python, no camera): `jarvis/vision/recognizer.py`
Input, once per camera frame, a `HandFrame`:
- `t`: seconds (monotonic).
- `hands`: up to 2 `Hand`s, each with `handedness` ("Left" / "Right" as I see it), `points`: 21 `(x, y, z)`
  in MediaPipe's normalized image coordinates **already mirrored to my view** (x grows to my right,
  y grows downward), `score`, and `label` / `label_score` from MediaPipe's gesture recogniser (`None`, "Open_Palm",
  "Closed_Fist", "Pointing_Up", "Thumb_Up", "Thumb_Down", "Victory", "ILoveYou").
- `mouth`: `(x, y)` of the mouth in the same coordinates, or `None` when no face is seen; `face_width` (same units).
- `typing`: True when the keyboard or mouse was used in the last second.

Output: `feed(frame) -> list[GestureEvent]` and `status() -> dict`.
- `GestureEvent(kind, value, t, confidence)`, kinds:
  `stop` (open palm held 0.5 s); `swipe` (open hand, value "left" / "right" in my view);
  `window_swipe` (index and middle finger up, value "left" / "right"); `yes` / `no` (thumb up / down held 0.5 s);
  `count` (value 1-5, held 0.7 s, stable count); `wake` (wave: at least 2 side-to-side swings of an open palm within
  1.5 s); `sleep` (index finger up, its tip within half a face width of the mouth, held 0.5 s).
- What makes a gesture deliberate: the hand is inside the active zone (x 0.12-0.88, y 0.10-0.90) and big enough
  (wrist to middle-finger knuckle > 0.08); no `typing`; One Euro filter smoothing on every point; distances scaled by
  hand size; hysteresis on every threshold; a swipe needs enough distance (> 0.25 of the frame width), speed, a
  mostly horizontal path and a clean start and end; a 1 s cooldown after any event, and the hand must change pose or
  leave before the same held gesture fires again.
- `status()`: `{"phase": "watching" | "checking" | "done", "gesture": "<name shown on the HUD>" | None,
  "progress": 0..1, "check": "Held steady" | "Distance and speed" | "Swings counted", "hand": "Right" | "Left" | None,
  "points": [[x, y] * 21] smoothed or [], "raw": [[x, y] * 21] or []}`.
- Tuned and tested with synthetic landmark sequences, and with recorded traces in `tests/data/gestures/*.jsonl` when
  they exist (one `HandFrame` as JSON per line, written by `tools/record_gestures.py`).

### 2. The runtime: `jarvis/vision/gestures.py` (+ server wiring)
- A thread that opens the laptop camera (the "HP True Vision FHD Camera", not the virtual "Sharing Camera"), runs
  MediaPipe Tasks `GestureRecognizer` (21 points + label, 2 hands) and `FaceDetector` (mouth from its keypoints) in
  live-stream mode at about 30 fps, mirrors the points, builds `HandFrame`s and feeds the recogniser. Model files are
  downloaded once to `~/.jarvis/models/`.
- Turns events into actions through Jarvis's normal paths, each logged in the activity log:
  `stop` → the same interrupt as a spoken "stop"; `swipe` → Ctrl+Tab / Ctrl+Shift+Tab when the app in front has tabs
  (chrome, msedge, firefox, Code, explorer, WindowsTerminal), else switch windows; `window_swipe` → switch windows;
  `yes` / `no` / `count` → answer Jarvis's open question as if I typed "yes", "no" or "option N" (only when
  Jarvis just asked one; never level 2); `wake` / `sleep` → the same as the voice wake and "go to sleep".
- Gesture mode on/off: quick tool ("gesture mode on/off"), `POST /api/gestures` `{"on": true|false}`, battery rule.
- State for the console: `state["gestures"] = {"on", "reason" ("battery" | "camera busy" | "no camera" | "no model" | None), "fps",
  "latency_ms", "app" (name of the app in front), "phase", "gesture", "progress", "check", "hand", "sure" (the driving hand's tracking score 0..1, or None), "log": [{"at":
  "HH:MM:SS", "text": "Swipe right → Next tab · Chrome"}] (last 8), "owner" and "face" (see "Only my hand")}`. Hand points go over the live socket as
  `{"type": "hand", "points": [[x, y] * 21], "raw": [[x, y] * 21]}` at up to 15 per second, only while on.
- `tools/record_gestures.py`: records `HandFrame` traces for tuning (with me present; nothing else saved).

### 3. The console panel: `jarvis/web/static/` (hud.js, style.css, index.html)
The approved preview's panel in the right column under the system log: skeleton canvas (active-zone box, glow turns
green when a gesture fires, hold ring, swipe trail, "Show raw points"), readouts (frame rate, delay, sure, in front),
"Now" (gesture, action, context, the "Deliberate?" meter), the gesture list and the gesture log, and a Gesture mode
on/off button. When off it collapses to one line "Gestures off" (with the reason). Draws from `state.gestures` and the
`hand` socket messages.

## Only my hand (D129, 2026-12-08)
Gestures act only on my own hand. A face can be recognised, a hand cannot, so: find my face, find
the body that face belongs to, and take only the hands at that body's wrists.

1. **Face print** (`jarvis/vision/faceprint.py`, like the voice print). OpenCV's YuNet finds faces, SFace turns a face
   into 128 numbers. "Learn my face" / "train my face": Jarvis speaks 8 short prompts (look straight, a little left, a
   little right, chin up, chin down, closer, farther, glasses on or off) and keeps 3 good frames of each: only one face
   in the picture, big enough, sharp, and the same person throughout. A frame with two faces is never kept. Works with
   gesture mode on (its frames) or off (the camera opens just for this and closes after). The match: the better of
   "close to the average" and "close to the two nearest enrolled views"; the bar starts at SFace's 0.363 and is
   lowered to fit my own spread, never below 0.33.
2. **Privacy.** Only the numbers are kept, in `~/.jarvis/faceprint.json` on the laptop; never a picture, never sent
   anywhere. "Forget my face" deletes them. Models (OpenCV Zoo, Apache-2.0) in `~/.jarvis/models`.
3. **Whose hand** (`jarvis/vision/owner.py`). Each person in view is one MediaPipe pose (pose_landmarker_lite, up to
   3). My pose is the one whose nose and eyes are inside my face box. A hand is mine when its
   wrist is within 0.6 hand sizes of one of that pose's wrists and its handedness agrees. Face ID runs about 5 times a
   second and pose about 10; in between, my face is followed by box overlap and each hand by its nearest wrist,
   and anything unconfirmed for 1 s is dropped. Hands stay at 30 fps.
4. **The gate.** Only my hands reach the recogniser and the console skeleton; "finger on lips" uses only
   my mouth. Not confirmed as me: no gestures. No face print yet: every hand works as before, and the panel says
   "Face not learned: say 'learn my face'" (`JARVIS_GESTURES_OWNER_ONLY=strict` blocks gestures until it is learned;
   `=off` turns the gate off).
5. **State and console.** `state["gestures"]["owner"]`: "you" | "not you" | "no face" | "not learned" (None while off
   once learned). `state["gestures"]["face"]`: `{"enrolled": bool, "training": {"step", "of", "prompt", "shots"} |
   None}`. The panel header shows a chip: "You ✓" (green), "Not your hand" / "I don't see you" (amber), "Face not
   learned" (muted); while learning, the prompt and "Step n of 8".
