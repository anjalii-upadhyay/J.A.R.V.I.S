# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L168-172 def _what_i_did
# L176-178 def _trusted_actions
# L186-188 def _ask_again_before
# L191-193 def _as_sentence
# L196-1506 class JarvisState
#   L197-250 __init__
#   L252-359 submit_message
#   L361-366 reminder_due: A reminder came due (the scheduler already showed it on the laptop and…
#   L368-401 moodle_alert: Jarvis speaks up (Moodle D93, briefing and proactivity D99): a laptop n…
#   L403-416 _spoken_alert: What is said aloud for an alert (D109): Claude's reports, test results…
#   L418-422 _auto_approve
#   L424-440 _after_plan: Remember what the model marked as lasting, and keep the conversation on…
#   L442-456 _run_quick_tools: Run the quick tools the model asked for (all instant ones) and log each…
#   L458-497 approve_plan
#   L500-502 _log_action
#   L505-512 _completion_speech: What Jarvis says after a plan ran. Long results (like page text) stay o…
#   L517-524 _voice_approvable: May the owner approve or cancel this plan by saying so (D107)? Not when…
#   L526-552 _decide_pending_plan: A plan is waiting and the owner said something: the language model judg…
#   L554-569 cancel_plan
#   L571-613 start_microphone: Turn on voice mode: listen, answer out loud, then listen again until it…
#   L615-644 _fill_silence: If Jarvis has still not started answering a moment after you stopped ta…
#   L646-656 _drop_plan_after_interruption: You talked over Jarvis while it was explaining a plan: drop the plan (n…
#   L659-663 _backchannels_enabled: Murmur "mm-hmm" while you talk? By default only on a phone: there the b…
#   L665-669 _say_to_user: A short remark from Jarvis that is not an answer: shown in the chat and…
#   L671-675 _answer_invitation: You said something like "can I ask you something?": say "go ahead" at o…
#   L677-684 _ready_to_listen: True once Jarvis has finished talking and no plan is waiting for approv…
#   L686-905 _voice_loop: Listen, answer, speak, and listen again, until voice mode is stopped or…
# L907 --- sleeping and waking by name ---
#   L909-916 _fall_asleep: Go back to listening only for "Hey Jarvis" (voice mode stays on).
#   L919-922 _verified_owner: Did the voice print positively confirm this recording as yours (not mer…
#   L924-928 _note_heard_while_asleep
#   L930-939 _owner_present: Is the owner speaking in this one-second window? (Used to end a turn by…
#   L942-953 _duck: Turn other apps (a playing video) down while you talk to Jarvis, or bac…
#   L955-966 _wake_up: You called Jarvis by name. With `heard` (just the name, nothing after i…
#   L968-976 wake: The Wake button: the same as saying "Hey Jarvis".
#   L978-989 go_to_sleep: The Sleep button: stop talking and wait for "Hey Jarvis" again.
# L991 --- your voice print ---
#   L993-1017 _check_voice: Shown every recording before it is transcribed: is this your voice? (Se…
#   L1019-1029 _adapt_voice_print: Let the voice print learn from clear cases (D83) and save it every few…
#   L1031-1053 start_enrollment: Set up (or redo) your voice print: you read a few lines out loud, one a…
#   L1055-1061 cancel_enrollment
#   L1063-1082 forget_voice_print
#   L1084-1140 _enrollment_turn: One line read for the voice print: keep it if it held enough speech, th…
#   L1142-1186 _finish_enrollment
#   L1188-1195 cancel_microphone: Turn voice mode off at any moment: stop listening, drop what is being t…
# L1197 --- voice through the browser (phone) ---
#   L1199-1206 set_voice_source: Remember where Jarvis should speak next: the laptop, or the browser tha…
#   L1208-1215 _reset_browser_audio
#   L1217-1229 browser_audio: Take microphone audio streamed from the browser (16 kHz, 16-bit mono).
#   L1231-1246 _route_audio: Send live microphone audio (phone, or the laptop's always-open micropho…
#   L1249-1262 _add_frames: Cut incoming audio into whole frames; if nobody keeps up, drop the olde…
#   L1264-1295 _open_laptop_microphone: Keep the laptop microphone open for the whole of voice mode, so Jarvis…
#   L1297-1301 _barge_in_enabled_for
#   L1304-1308 _barge_in_enabled: Can you talk over Jarvis? On the phone by default, where the browser ca…
#   L1310-1364 _run_barge_monitor: While Jarvis thinks or speaks, watch the phone's audio for you starting…
#   L1366-1386 _interrupt: You talked over Jarvis: stop it at once and keep what you said for the…
#   L1388-1399 open_voice_output: Where the next spoken reply goes: the laptop's speaker, or a clip for t…
#   L1401-1412 publish_clip
#   L1414-1428 wait_for_clip: Hold Jarvis in "speaking" until the browser reports the clip finished,…
#   L1430-1434 clip_finished
#   L1436-1438 get_clip
#   L1440-1448 speech_failed: Called by the speaker when the voice breaks. Tell the user once; text r…
#   L1451-1459 _plan_snapshot
#   L1461-1467 _enrollment_snapshot
#   L1469-1499 snapshot
#   L1501-1506 close
# L1512-1541 def laptop_barge_in_setting: Should the laptop microphone stay open so you can talk over Jarvis?
# L1544-1613 def serve_websocket: Run one live connection until it ends.
# L1616-1712 class JarvisHTTPServer
#   L1620-1649 __init__
#   L1651-1712 _wire_wave_one: Quick tools, meaning-based memory and reminders (Wave 1). Each part fai…
# L1715-2135 class JarvisRequestHandler
#   L1718-1719 log_message
#   L1721-1743 _send
#   L1745-1747 _send_json
#   L1752-1753 _host
#   L1755-1757 _is_remote
#   L1759-1760 _host_ok
#   L1762-1763 _session_ok
#   L1765-1771 _origin_ok
#   L1773-1782 _authorized
#   L1784-1808 _websocket: GET /api/ws: the live connection. Same checks as any API call; the toke…
#   L1810-1848 _extension_socket: GET /api/ext: the Jarvis Chrome extension's connection (D80). Only from…
#   L1850-1903 do_GET
#   L1905-1915 _content_length: The request body size, or None after answering with an error when it is…
#   L1917-1933 _read_json: The JSON object in the request body, or None after answering with an er…
#   L1935-1952 _login: Exchange the right PIN for a session cookie. Only for requests that cam…
# L1954 --- guest mode: friends with the guest PIN (D73) ---
#   L1956-1960 _guest: (session, token) of this request's guest pass. On the laptop itself, /g…
#   L1962-1968 _guest_page
#   L1970-2029 _guest_api
#   L2031-2135 do_POST
# L2138-2161 def main
# ==== END FILE MAP ====
"""Loopback-only Jarvis web application and approved action service."""

import asyncio
import copy
import json
import os
import queue
import random
import re
import secrets
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import numpy as np
from dotenv import load_dotenv
from pipecat.audio.vad.vad_analyzer import VADState

from jarvis.voice import voiceprint
from jarvis.voice.conversation import (
    INVITE_REPLIES,
    NUDGES,
    WAKE_REPLIES,
    classify_turn,
    heard_name,
    merge_turns,
    pick,
    strip_murmurs,
    wake_phrase,
)
from jarvis.brain.intent import calling_jarvis
from jarvis.core import activity
from jarvis.core.tools import TOOLS, quick_tool, run_tool
from jarvis.brain.planner import Planner
from jarvis.actions.engine import (
    MAX_INPUT_LENGTH,
    BrowserActionLoop,
    PendingPlan,
    confirmation_for,
    execute_action,
    validate_confirmation,
)
from jarvis.web.live import OP_BINARY, WebSocket, WebSocketError, accept_key, is_upgrade_request
from jarvis.voice.microphone import FRAME_BYTES, Heard, preload_whisper, transcribe_microphone, warm_cloud_stt
from jarvis.web.remote_access import COOKIE_NAME, GUEST_COOKIE_NAME, LockedOut, RemoteAccess
from jarvis.voice.speech import ClipOutput, NullSpeaker, PyAudioOutput, create_speaker, strip_directions

load_dotenv()

WEB_ROOT = Path(__file__).with_name("static")
MAX_REQUEST_BYTES = 16 * 1024
MAX_AUDIO_BYTES = 128 * 1024  # a plain-request upload may batch up to 16 chunks of phone microphone audio
CLIPS_KEPT = 4
SESSION_COOKIE_SECONDS = 12 * 3600
STATIC_FILES = {
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/login.js": ("login.js", "text/javascript; charset=utf-8"),
    "/pcm-worklet.js": ("pcm-worklet.js", "text/javascript; charset=utf-8"),
    "/voice-core.js": ("voice-core.js", "text/javascript; charset=utf-8"),
    "/phone-voice.js": ("phone-voice.js", "text/javascript; charset=utf-8"),
    "/guest.js": ("guest.js", "text/javascript; charset=utf-8"),
    "/guest.css": ("guest.css", "text/css; charset=utf-8"),
}


@quick_tool("what_i_did", "What Jarvis did today (actions, approvals, tools), for 'what did you do today?'.")
def _what_i_did() -> str:
    from datetime import datetime

    start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    return activity.summary_text(start) or "Nothing yet today."


@quick_tool("trusted_actions", "Which actions now run without asking (approved by the owner three times or more).")
def _trusted_actions() -> str:
    rows = activity.trusted_list()
    return "\n".join(f"{name} {target}".strip() + f" ({count} approvals)" for name, target, count in rows) or "Nothing yet."


@quick_tool(
    "ask_again_before",
    "Make Jarvis ask for approval again before an action it had learned to trust ('always ask before opening apps').",
    {"action": "action name such as open_app, or empty for everything"},
)
def _ask_again_before(action: str = "") -> str:
    activity.reset_trust(action or "")
    return f"Okay, I'll ask before {action or 'everything'} again."


def _as_sentence(text: str) -> str:
    text = text.strip()
    return text if not text or text[-1] in ".!?" else f"{text}."


class JarvisState:
    def __init__(self, planner=None, browser_loop=None, speaker=None):
        self.lock = threading.RLock()
        self.token = secrets.token_urlsafe(32)
        self.planner = planner or Planner()
        self.browser_loop = browser_loop or BrowserActionLoop()
        # Silent unless a real speaker is passed in, so tests and tools never make noise by accident.
        self.speaker = speaker or NullSpeaker()
        self.voice_mode = False
        self._speech_error_reported = False
        # Where voice happens: "server" is the laptop's own microphone and speaker, "browser" is the device
        # showing the page (the phone), which streams its microphone here and plays reply clips.
        self.voice_source = "server"
        self.browser_frames: queue.Queue[bytes] = queue.Queue(maxsize=256)  # up to 16 s waiting to be heard
        self._browser_buffer = bytearray()
        # Talking over Jarvis (barge-in): while it thinks or speaks, phone audio goes to a stricter detector.
        self._barge_queue: queue.Queue[bytes] = queue.Queue(maxsize=128)
        self._barge_buffer = bytearray()
        self._barged_in = threading.Event()  # set when you interrupted; your words wait for the next listen
        self.barge_ins = 0
        self._monitor_running = False
        self.laptop_barge_in = False  # the real server turns this on; tests never open the real microphone
        self.speech: list[dict[str, Any]] = []  # reply clips the browser should play, in order
        self._clips: dict[str, bytes] = {}
        self._clip_events: dict[str, threading.Event] = {}
        self._clip_generation: dict[str, int] = {}
        self.messages: list[dict[str, str]] = [
            {
                "speaker": "Jarvis",
                "text": (
                    "Online. Tell me what you want done. I’ll prepare an action plan for your "
                    "approval before I touch apps or the browser."
                ),
            }
        ]
        self.status = "online"
        self.error: str | None = None
        self.pending_plan: PendingPlan | None = None
        self.last_plan: dict[str, Any] | None = None
        self.microphone_event: threading.Event | None = None
        # Waking by name: asleep, voice mode only listens for "Hey Jarvis" or "Wake up Jarvis". The real server
        # turns this on (JARVIS_WAKE_WORD); without it voice mode ends after a quiet spell, as before.
        self.wake_word = False
        self.asleep = False
        self._woken_at = 0.0  # when Jarvis was last woken (by name or by the Wake button)
        self._last_duck = 0.0  # when other apps were last turned down for you (throttles ducking calls)
        self.heard_asleep: str | None = None  # the last thing heard while asleep that was not the name
        self.wake_names: frozenset[str] = frozenset()  # how the recognizer writes "Jarvis" in your voice (learned)
        # Which open page owns voice mode (its microphone is heard, it plays Jarvis's voice). The newest page wins:
        # after a refresh or in a new tab, the old page's microphone is ignored.
        self.voice_page: str | None = None
        # Your voice print (voiceprint.py): once one is saved, Jarvis ignores voices that are not yours.
        self.voice_gate = voiceprint.VoiceGate(load=False)
        self.enrollment: dict[str, Any] | None = None  # setting up the voice print: which line you are on
        self.last_voice: dict[str, Any] | None = None  # how well the last recording matched your voice

    def submit_message(self, message: str, speaker: str = "You", *, interrupt: bool = True) -> dict[str, Any]:
        message = message.strip()
        if not message or len(message) > MAX_INPUT_LENGTH:
            raise ValueError(f"Message must be between 1 and {MAX_INPUT_LENGTH} characters.")
        with self.lock:
            pending = self.pending_plan
        if pending is not None and self._voice_approvable(pending):
            return self._decide_pending_plan(message, speaker)  # "yes, send it" / "no" (D107)
        with self.lock:
            if self.pending_plan is not None:
                raise RuntimeError("Review or cancel the pending action plan before sending another request.")
            # While voice mode is only waiting for you to speak, typing is fine too.
            waiting_for_voice = self.status == "listening" and self.voice_mode
            if self.status in {"thinking", "transcribing", "executing"} or (
                self.status == "listening" and not waiting_for_voice
            ):
                raise RuntimeError("Jarvis is busy. Wait for the current task to finish.")
            if interrupt:
                self.speaker.stop()  # a new request cuts off whatever Jarvis was still saying
            self.messages.append({"speaker": speaker, "text": message})
            self.status = "thinking"
            self.error = None
            # If you talk over Jarvis while it thinks, the speaker's generation moves on and this answer stays silent.
            generation = self.speaker.generation

        def may_speak() -> bool:
            return self.speaker.generation == generation

        spoken = None
        try:
            streaming = getattr(self.planner, "plan_streaming", None)
            if streaming is not None:
                # Jarvis starts talking as soon as the model has written the first sentence.
                spoken = self.speaker.begin()
                proposed = streaming(message, spoken.add)
            else:
                proposed = self.planner.plan(message)
            plan = PendingPlan(
                id=secrets.token_urlsafe(16),
                request=message,
                reply=proposed["reply"],
                actions=proposed["actions"],
                confirmation_phrase=confirmation_for(proposed["actions"]),
            )
        except (RuntimeError, ValueError) as error:
            if spoken is not None:
                spoken.finish()
            busy = str(error).startswith("Every language model failed") or any(
                code in str(error) for code in ("429", "500", "502", "503", "504", "UNAVAILABLE", "RESOURCE_EXHAUSTED")
            )
            print(f"Jarvis brain: {error}")  # the full technical detail stays in the console
            shown = (
                "Every language model I can reach is busy or unavailable right now. Try again in a moment."
                if busy
                else f"I couldn't prepare a plan: {error}"
            )
            with self.lock:
                self.status = "online"
                self.error = shown
                self.messages.append({"speaker": "Jarvis", "text": shown})
                if may_speak():
                    self.speaker.say(
                        "My brain's overloaded right now. Give me a moment and say that again."
                        if busy
                        else "Sorry, I couldn't prepare a plan for that."
                    )
            return self.snapshot()

        self._after_plan(message, speaker, proposed)
        trusted = (
            os.getenv("JARVIS_AUTO_APPROVE", "on").lower() not in {"0", "off", "no", "false"}
            and bool(plan.actions)
            and plan.confirmation_phrase is None
            and all(activity.is_trusted(action["name"], action.get("arguments", {})) for action in plan.actions)
        )
        with self.lock:
            if trusted:
                # Approved by you three times before (D65): run it now, say so, and log it as automatic.
                self.pending_plan = plan
                self.last_plan = self._plan_snapshot(plan)
                if spoken is not None:
                    spoken.finish()
                elif may_speak():
                    self.speaker.say(plan.reply)
                threading.Thread(target=self._auto_approve, args=(plan.id,), name="Jarvis auto-approve", daemon=True).start()
                return self.snapshot()
            if plan.actions:
                self.pending_plan = plan
                self.status = "awaiting_approval"
                self.last_plan = self._plan_snapshot(plan)
                if spoken is not None:
                    spoken.end_sentence()
                    spoken.add(" Approve it on screen when you're ready.")
                    spoken.finish()
                elif may_speak():
                    self.speaker.say(f"{_as_sentence(plan.reply)} Approve it on screen when you're ready.")
            else:
                self.messages.append({"speaker": "Jarvis", "text": plan.reply})
                self.status = "online"
                if proposed.get("sleep") is True and self.voice_mode and self.wake_word:
                    # The model understood you are done for now ("good night Jarvis"): its reply was the goodbye.
                    self.asleep = True
                    print(f"Jarvis: going to sleep (you said {message!r}).")
                if spoken is not None:
                    spoken.finish()
                elif may_speak():
                    self.speaker.say(plan.reply)
            return self.snapshot()

    def reminder_due(self, reminder: dict[str, Any]) -> None:
        """A reminder came due (the scheduler already showed it on the laptop and the phone): say it."""
        text = reminder.get("message") or f"Reminder: {reminder.get('text', '')}"
        with self.lock:
            self.messages.append({"speaker": "Jarvis", "text": text})
        self.speaker.say(text)

    def moodle_alert(self, alert: dict[str, Any]) -> None:
        """Jarvis speaks up (Moodle D93, briefing and proactivity D99): a laptop notification and a phone push, and
        Jarvis says it aloud outside quiet hours (JARVIS_QUIET_HOURS, default 22-8). While alerts are paused
        ("not now"), it only appears on screen."""
        from jarvis.reminders.notify import notify_laptop, notify_phone
        from jarvis.tools import proactive

        text = alert["text"]
        if proactive.is_muted():
            print(f"Jarvis: alert while paused ({alert.get('kind')}): {text}")
            with self.lock:
                self.messages.append({"speaker": "Jarvis", "text": text})
            return
        # The laptop and the phone get the same short, human version that is spoken (D110); the console keeps the full
        # text. Each kind of alert has its own icon on the phone.
        short = self._spoken_alert(alert)
        kind = alert.get("kind", "")
        icon = {"new": "moodle", "reminder": "moodle", "passed": "moodle", "overdue": "overdue",
                "tests": "tests_failed" if "fail" in text.lower() else "tests_ok"}.get(kind, kind)
        from jarvis.reminders.notify import ICONS

        notify_laptop(alert.get("title", "Jarvis"), short)
        notify_phone(alert.get("title", "Jarvis"), short, priority="high", icon=ICONS.get(icon, "bell"))
        print(f"Jarvis: alert ({kind}): {text}")
        with self.lock:
            self.messages.append({"speaker": "Jarvis", "text": text})
        try:
            start, end = (int(part) for part in os.getenv("JARVIS_QUIET_HOURS", "22-8").split("-"))
        except ValueError:
            start, end = 22, 8
        hour = time.localtime().tm_hour
        quiet = (start <= hour or hour < end) if start > end else (start <= hour < end)
        if not quiet:
            self.speaker.say(short)

    def _spoken_alert(self, alert: dict[str, Any]) -> str:
        """What is said aloud for an alert (D109): Claude's reports, test results and anything with paths or file
        names are rewritten by the language model into a short spoken summary; the screen and the phone keep the full
        text. Without a model, paths are at least cut down to the file name."""
        from jarvis.brain.planner import _FILE, _PATH, plain_paths

        text = alert["text"]
        if alert.get("kind") in {"agent", "tests"} or _PATH.search(text) or _FILE.search(text):
            try:
                return self.planner.for_speech(text)
            except Exception as error:
                print(f"Jarvis: could not rephrase an alert for speech ({error}).")
                return plain_paths(text)
        return text

    def _auto_approve(self, plan_id: str) -> None:
        try:
            self.approve_plan(plan_id, auto=True)
        except (RuntimeError, ValueError) as error:
            print(f"Jarvis: automatic approval failed ({error}).")

    def _after_plan(self, message: str, speaker: str, proposed: dict[str, Any]) -> None:
        """Remember what the model marked as lasting, and keep the conversation on disk so it survives restarts."""
        if os.getenv("JARVIS_MEMORY", "on").lower() in {"0", "off", "no", "false"}:
            return
        try:
            from jarvis.memory import store as memory

            memory.save_turn("user", message)
            memory.save_turn("assistant", proposed.get("reply", ""))
            for old in proposed.get("forget", []):
                print(f"Jarvis memory: {memory.forget(old)}")
            for fact in proposed.get("remember", []):
                print(f"Jarvis memory: {memory.remember(fact)} ({fact!r})")
            for rule in proposed.get("learn", []):  # a lesson about how to behave (D103)
                print(f"Jarvis learned: {memory.remember(rule, kind='manner')} ({rule!r})")
        except Exception as error:  # memory must never break a reply
            print(f"Jarvis memory: could not save ({error}).")

    def _run_quick_tools(self, tools: list[dict[str, Any]]) -> list[str]:
        """Run the quick tools the model asked for (all instant ones) and log each run."""
        results = []
        for tool in tools:
            name, arguments = tool["name"], tool.get("arguments", {})
            quick = TOOLS.get(name)
            if quick is not None and quick.level > 0 and not activity.is_trusted(name, arguments):
                result = f"{name}: needs the owner's approval first; propose it as an action instead."
            else:
                result = run_tool(name, arguments)
            # Clipboard and screen contents are never written to the log, only that they were read.
            logged = "(contents not logged)" if name in {"read_clipboard", "look_at_screen"} else result[:300]
            activity.log_activity(f"tool {name}", "tool", name, "", "instant", logged, "voice")
            results.append(f"- {name}: {result}")
        return results

    def approve_plan(self, plan_id: str, confirmation: str | None = None, auto: bool = False) -> dict[str, Any]:
        with self.lock:
            plan = self.pending_plan
            if plan is None or plan.id != plan_id:
                raise RuntimeError("That action plan is no longer pending.")
            if plan.status != "pending":
                raise RuntimeError("That action plan is already being processed.")
            if plan.confirmation_phrase is not None:
                if confirmation is None:
                    raise RuntimeError("A destructive action requires its exact typed confirmation.")
                validate_confirmation(plan, confirmation)
            elif confirmation is not None:
                raise RuntimeError("This plan does not require destructive confirmation.")
            plan.status = "executing"
            self.status = "executing"
            self.last_plan = self._plan_snapshot(plan)

        for action in plan.actions:
            try:
                result = execute_action(action, self.browser_loop)
            except (OSError, RuntimeError, ValueError) as error:
                result = f"Action failed: {error}"
                plan.results.append(result)
                plan.status = "failed"
                self._log_action(plan, action, "auto" if auto else "you", result)
                break
            plan.results.append(result)
            self._log_action(plan, action, "auto" if auto else "you", result)

        if plan.status == "executing":
            plan.status = "completed"
        self.planner.add_action_results(plan.results)
        with self.lock:
            self.messages.append({"speaker": "Jarvis", "text": plan.reply})
            self.messages.extend({"speaker": "Result", "text": result} for result in plan.results)
            self.last_plan = self._plan_snapshot(plan)
            self.pending_plan = None
            self.status = "online"
            self.speaker.say(self._completion_speech(plan))
            return self.snapshot()

    @staticmethod
    def _log_action(plan: PendingPlan, action: dict[str, Any], approval: str, result: str) -> None:
        arguments = action.get("arguments", {})
        activity.log_activity(plan.request, "action", action["name"], activity.trust_target(action["name"], arguments), approval, result)

    @staticmethod
    def _completion_speech(plan: PendingPlan) -> str:
        """What Jarvis says after a plan ran. Long results (like page text) stay on screen only."""
        if plan.status != "completed":
            return "Something went wrong with that plan."
        # Read the results out when they are short, so a result like "I couldn't..." is never covered by "Done".
        if plan.results and all(len(result) <= 160 and "\n" not in result for result in plan.results):
            return " ".join(plan.results)
        return "Done. The details are on screen."

    # Actions that may never be approved by voice: they need the screen (a typed phrase, or Wi-Fi going off).
    SCREEN_ONLY_ACTIONS = frozenset({"delete_file", "wifi_off"})

    def _voice_approvable(self, plan) -> bool:
        """May the owner approve or cancel this plan by saying so (D107)? Not when it needs a typed confirmation or
        holds an action that must be approved on screen."""
        return (
            plan.status == "pending"
            and plan.confirmation_phrase is None
            and not any(action["name"] in self.SCREEN_ONLY_ACTIONS for action in plan.actions)
        )

    def _decide_pending_plan(self, message: str, speaker: str) -> dict[str, Any]:
        """A plan is waiting and the owner said something: the language model judges whether it is a yes, a no or
        something else, and the plan is approved, cancelled or left waiting accordingly."""
        with self.lock:
            plan = self.pending_plan
            self.messages.append({"speaker": speaker, "text": message})
        steps = "; ".join(f"{a['name']} {json.dumps(a.get('arguments', {}))[:300]}" for a in plan.actions)
        question = (
            f"A plan is waiting for the user's approval. You said: \"{plan.reply}\" Steps: {steps}. "
            f"The user now says: \"{message}\". Decide what they mean: put \"decision\": \"approve\" if it is a "
            "clear yes (yes, go ahead, send it, do it), \"cancel\" if it is a no or a change of mind, or \"other\" "
            "if it is neither. Keep \"reply\" very short and propose no actions."
        )
        try:
            decision = self.planner.decide(question)
        except Exception as error:
            print(f"Jarvis: could not judge the answer to the plan ({error}).")
            decision = "other"
        if decision == "approve":
            print(f"Jarvis: plan approved by voice: {message!r}.")
            return self.approve_plan(plan.id)
        if decision == "cancel":
            return self.cancel_plan(plan.id)
        with self.lock:
            self.messages.append({"speaker": "Jarvis", "text": "That plan is still waiting. Say yes to go ahead, or no to drop it."})
        self.speaker.say("That plan's still waiting. Yes or no?")
        return self.snapshot()

    def cancel_plan(self, plan_id: str) -> dict[str, Any]:
        with self.lock:
            if self.pending_plan is None or self.pending_plan.id != plan_id:
                raise RuntimeError("That action plan is no longer pending.")
            if self.pending_plan.status != "pending":
                raise RuntimeError("An action plan cannot be cancelled after execution starts.")
            self.pending_plan.status = "cancelled"
            for action in self.pending_plan.actions:
                activity.log_activity(self.pending_plan.request, "action", action["name"],
                                      activity.trust_target(action["name"], action.get("arguments", {})), "refused")
            self.last_plan = self._plan_snapshot(self.pending_plan)
            self.pending_plan = None
            self.status = "online"
            self.messages.append({"speaker": "Jarvis", "text": "Action plan cancelled. Nothing was run."})
            self.speaker.say("Okay, cancelled.")
            return self.snapshot()

    def start_microphone(self, source: str = "server", asleep: bool = False, page: str | None = None) -> dict[str, Any]:
        """Turn on voice mode: listen, answer out loud, then listen again until it is stopped.

        `source` is "server" for the laptop's microphone and speaker, or "browser" when the page itself
        (on a phone) provides the microphone and plays Jarvis's voice. `asleep` starts it listening only for
        its name (the page does this by itself when it opens, so you never have to press Voice).
        """
        if source not in {"server", "browser"}:
            raise ValueError("Voice source must be 'server' or 'browser'.")
        with self.lock:
            if self.microphone_event is not None:
                if source == "browser" and self.voice_source == "browser" and page:
                    # A newer page (a refresh, another tab) takes over the microphone and Jarvis's voice.
                    self.voice_page = page
                    return self.snapshot()
                raise RuntimeError("Voice mode is already on.")
            if self.pending_plan is not None:
                raise RuntimeError("Review or cancel the pending plan before starting the microphone.")
            if self.status != "online":
                raise RuntimeError("Jarvis is busy.")
            self.speaker.stop()
            stop_event = threading.Event()
            self.microphone_event = stop_event
            self.voice_mode = True
            self.voice_source = source
            self.voice_page = page if source == "browser" else None
            self.asleep = asleep and self.wake_word
            self.status = "listening"
            self.error = None
            if self.asleep:
                text = "Listening for my name. Say \"Hey Jarvis\" when you need me."
            elif self.wake_word:
                text = "Voice mode is on. I'll keep listening after every reply. Say \"go to sleep\" when you're done."
            else:
                text = "Voice mode is on. I'll keep listening after every reply. Press Stop to end it."
            self.messages.append({"speaker": "Jarvis", "text": text})
            threading.Thread(
                target=self._voice_loop,
                args=(stop_event, source),
                name="Jarvis microphone",
                daemon=True,
            ).start()
            return self.snapshot()

    def _fill_silence(self, stop_event: threading.Event) -> None:
        """If Jarvis has still not started answering a moment after you stopped talking, say a short "Hmm."

        People do this too: a quick reaction makes the pause feel like thinking instead of lag. It is played
        from audio made in advance, so it starts instantly, and it is skipped when the answer is already coming.
        """
        # The owner found "Hmm. Right." on almost every reply too much (2026-12-01, D84): at 0.35 s it fired on nearly
        # every answer, since the first word takes about a second. Now only a real wait gets one, at most once a minute.
        delay = float(os.getenv("JARVIS_FILLER_SECONDS", "1.2"))
        if delay <= 0:
            return
        gap = float(os.getenv("JARVIS_FILLER_GAP_SECONDS", "60"))
        if time.monotonic() - getattr(self, "_last_filler", -1e9) < gap:
            return
        started = self.speaker.audio_count

        def fire() -> None:
            with self.lock:
                waiting = (
                    self.status in {"transcribing", "thinking"}
                    and not stop_event.is_set()
                    and not self._barged_in.is_set()  # you are talking: no filler over you
                )
            if waiting and self.speaker.audio_count == started:
                if self.speaker.say_prepared("filler"):
                    self._last_filler = time.monotonic()

        timer = threading.Timer(delay, fire)
        timer.daemon = True
        timer.start()

    def _drop_plan_after_interruption(self) -> None:
        """You talked over Jarvis while it was explaining a plan: drop the plan (nothing has run) and listen."""
        with self.lock:
            plan = self.pending_plan
            if plan is None or plan.status != "pending":
                return
            plan.status = "cancelled"
            self.last_plan = self._plan_snapshot(plan)
            self.pending_plan = None
            self.status = "online"
            self.messages.append({"speaker": "Jarvis", "text": "You cut in, so I dropped that plan. Nothing was run."})

    @staticmethod
    def _backchannels_enabled(source: str) -> bool:
        """Murmur "mm-hmm" while you talk? By default only on a phone: there the browser cancels echo, so Jarvis's
        own murmur is not heard back as part of what you said. JARVIS_BACKCHANNEL=always, or off, changes that."""
        mode = os.getenv("JARVIS_BACKCHANNEL", "phone").lower()
        return mode in {"1", "on", "yes", "always"} or (mode == "phone" and source == "browser")

    def _say_to_user(self, text: str) -> None:
        """A short remark from Jarvis that is not an answer: shown in the chat and spoken."""
        with self.lock:
            self.messages.append({"speaker": "Jarvis", "text": text})
        self.speaker.say(text)

    def _answer_invitation(self, text: str) -> None:
        """You said something like "can I ask you something?": say "go ahead" at once, without asking the model."""
        with self.lock:
            self.messages.append({"speaker": "You (voice)", "text": text})
        self._say_to_user(pick(INVITE_REPLIES))

    def _ready_to_listen(self) -> bool:
        """True once Jarvis has finished talking and no plan is waiting for approval."""
        with self.lock:
            return (
                (self.pending_plan is None or self._voice_approvable(self.pending_plan))  # keep listening for "yes" (D107)
                and self.status in {"online", "listening", "awaiting_approval"}
                and not self.speaker.is_busy()
            )

    def _voice_loop(self, stop_event: threading.Event, source: str = "server") -> None:
        """Listen, answer, speak, and listen again, until voice mode is stopped or goes quiet for too long."""
        idle_limit = float(os.getenv("JARVIS_VOICE_IDLE_SECONDS", "180"))
        last_heard = time.monotonic()
        notice: str | None = None
        # Human-style turn taking (see conversation.py). JARVIS_TURN_TAKING=0 goes back to answering every pause.
        take_turns = os.getenv("JARVIS_TURN_TAKING", "1") != "0"
        continue_seconds = float(os.getenv("JARVIS_CONTINUE_SECONDS", "3.0"))  # how long to wait for the rest
        max_nudges = int(os.getenv("JARVIS_MAX_NUDGES", "1"))  # "go ahead" prompts before answering what it has
        backchannel_gap = float(os.getenv("JARVIS_BACKCHANNEL_GAP_SECONDS", "20"))
        backchannels = self._backchannels_enabled(source)
        held = ""  # an unfinished sentence, waiting for the rest
        nudges = 0
        last_nudge: str | None = None
        last_nudge_at = -1000.0
        spoken_count = self.speaker.audio_count
        nudge_gap = float(os.getenv("JARVIS_NUDGE_GAP_SECONDS", "20"))
        last_backchannel = 0.0

        def mark_transcribing() -> None:
            with self.lock:
                # Asleep, nothing changes on screen: most of what is heard then is not meant for Jarvis.
                if self.microphone_event is stop_event and not stop_event.is_set() and not self.asleep:
                    self.status = "transcribing"

        def on_pause(_seconds_spoken: float) -> None:
            """You paused for a moment in the middle of a long stretch of talking: murmur "mm-hmm"."""
            nonlocal last_backchannel
            if self.asleep or self.enrollment is not None:
                return  # no "mm-hmm" to people Jarvis is not listening to, or while you read your lines
            now = time.monotonic()
            if now - last_backchannel >= backchannel_gap + random.uniform(-2.0, 2.0):
                if self.speaker.say_prepared("backchannel"):
                    last_backchannel = now

        monitor_stop = threading.Event()  # ends the barge-in watcher however voice mode ends
        laptop_microphone = None
        if source == "server" and self._barge_in_enabled_for("server"):
            try:
                laptop_microphone = self._open_laptop_microphone()
            except Exception as error:  # no microphone: voice mode still works, just without talking over Jarvis
                print(f"Jarvis: could not keep the laptop microphone open, so no interrupting: {error}")
        live_audio = source == "browser" or laptop_microphone is not None
        if self._barge_in_enabled(source) or laptop_microphone is not None:
            self._monitor_running = True
            threading.Thread(target=self._run_barge_monitor, args=(monitor_stop,), name="Jarvis barge-in", daemon=True).start()

        try:
            while not stop_event.is_set():
                # Never listen while Jarvis is talking (it would hear itself) or while a plan awaits approval.
                while not stop_event.is_set() and not self._ready_to_listen():
                    if self._barged_in.is_set():
                        self._drop_plan_after_interruption()
                    time.sleep(0.05)
                if stop_event.is_set():
                    break
                if live_audio and not self._barged_in.is_set():
                    jarvis_spoke = self.speaker.audio_count != spoken_count
                    if jarvis_spoke:
                        # Jarvis just spoke: give the last of its voice a moment to leave the speaker, or the
                        # always-open microphone hears the tail of it ("...go on!") as the start of your turn.
                        time.sleep(float(os.getenv("JARVIS_AFTER_SPEECH_PAUSE_SECONDS", "0.4")))
                    # Drop anything left over (but never words you said over Jarvis). Asleep, audio that arrived
                    # while the last thing heard was being transcribed is kept: it may be "Hey Jarvis".
                    if jarvis_spoke or not self.asleep:
                        self._reset_browser_audio()
                spoken_count = self.speaker.audio_count
                with self.lock:
                    self.status = "listening"
                    self._barged_in.clear()
                options: dict[str, Any] = {"frame_queue": self.browser_frames} if live_audio else {}
                if backchannels:
                    options["on_pause"] = on_pause
                if held:
                    options["start_timeout"] = continue_seconds  # you trailed off: only wait a little for the rest
                if self.voice_gate.active or self.enrollment is not None:
                    options["check_voice"] = self._check_voice  # only your voice gets through
                if self.voice_gate.active and self.enrollment is None:
                    # End your turn when YOUR voice stops, not when everything goes quiet: a playing video keeps the
                    # silence detector busy (D79).
                    options["owner_present"] = self._owner_present
                if self.asleep:
                    # Asleep, the recognizer is told to expect the name ("Hey darling" was heard for "Hey Jarvis").
                    options["hotwords"] = os.getenv("JARVIS_WAKE_HOTWORDS", "Jarvis") or None
                else:
                    # Awake: the owner's own words (sites opened, names in memory) as a spelling hint, so that
                    # "Rudraksham.in" is not written as "Raksim" or "drakshim" (D81). Only used for your verified voice.
                    try:
                        from jarvis.voice.vocabulary import hint

                        vocabulary = hint()
                        if vocabulary:
                            options["hotwords"] = vocabulary
                    except Exception as error:
                        print(f"Jarvis: vocabulary hint unavailable ({error}).")
                try:
                    transcription = transcribe_microphone(stop_event, on_transcribing=mark_transcribing, **options)
                except (ImportError, OSError, RuntimeError, ValueError) as error:
                    with self.lock:
                        self.error = str(error)
                        self.messages.append({"speaker": "Jarvis", "text": f"Microphone error: {error}"})
                    break
                with self.lock:
                    if self.status in {"listening", "transcribing"}:
                        self.status = "online"
                if stop_event.is_set():
                    break

                forced = False
                if not transcription:
                    if self.asleep and isinstance(transcription, Heard) and transcription.voice is None:
                        self._note_heard_while_asleep("")  # a sound was recorded, but no words in it
                    if self.asleep or self.enrollment is not None:
                        continue
                    if not (held and take_turns):
                        # The Wake button counts as hearing you, the same as saying "Hey Jarvis".
                        if time.monotonic() - max(last_heard, self._woken_at) >= idle_limit:
                            if self.wake_word:
                                held, nudges = "", 0
                                self._fall_asleep("I'll go quiet now. Say \"Hey Jarvis\" when you need me.", speak=False)
                                continue
                            notice = "Voice mode paused after a quiet spell. Press Voice to start it again."
                            break
                        continue
                    # You started a sentence and then went quiet.
                    # Only nudge when you clearly started saying something, and not again within 20 s: a
                    # stream of "go ahead"s is worse than a quiet wait.
                    if len(held.split()) < 3:
                        held, nudges = "", 0  # a lone "I" or "so" and then silence: let it go quietly
                        continue
                    worth_nudging = time.monotonic() - last_nudge_at >= nudge_gap
                    if nudges < max_nudges and worth_nudging:
                        nudges += 1
                        last_nudge_at = time.monotonic()
                        last_nudge = pick(NUDGES, last_nudge)
                        self._say_to_user(last_nudge)  # "Go ahead, I'm listening."
                        continue
                    transcription, held, forced = held, "", True  # still nothing: answer what was said
                if self.enrollment is not None:
                    last_heard = time.monotonic()
                    self._enrollment_turn(transcription)  # one of the lines for your voice print
                    continue
                if not forced:
                    # "Hey Jarvis" or "Jarvis, ..." (None otherwise); a murmur first ("um, hey Jarvis") is fine.
                    called = wake_phrase(strip_murmurs(str(transcription)), self.wake_names)
                    if self.asleep and called is None and self._verified_owner(transcription):
                        # Your own voice (confirmed by the voice print), but the name did not come through clearly
                        # ("Dyrus wake up", "... you will do Jarvis makeup"): a fast model judges whether you meant me.
                        verdict = calling_jarvis(str(transcription))
                        if verdict is not None and verdict[0]:
                            called = str(transcription) if verdict[1] else ""
                    if self.asleep and called is None:
                        # Not called by name: stay asleep. Kept out of the chat, but shown on the microphone line and
                        # in the console, so a misheard "Hey Jarvis" can be spotted.
                        self._note_heard_while_asleep(str(transcription))
                        continue
                    if called is not None and not held and not called.strip(" .,!?…"):
                        # Just the name: answer "Yes?" at once and listen. With a request after the name
                        # ("Hey Jarvis, open YouTube") the whole thing goes on to be answered.
                        last_heard = time.monotonic()
                        self._wake_up(str(transcription))
                        continue
                    if self.asleep:
                        self._wake_up(None)
                last_heard = time.monotonic()

                # How sure the recognizer was of the last word: a shaky one means you were cut off mid-word.
                confidence = getattr(transcription, "last_word_probability", None)
                text = merge_turns(held, transcription) if held and not forced else str(transcription)
                cleaned = strip_murmurs(text)
                if cleaned != text.strip():
                    confidence = None  # the end of the sentence changed, so the confidence no longer applies
                text = cleaned
                kind = "complete" if forced or not take_turns else classify_turn(text, confidence)
                if kind == "noise":
                    continue  # just a murmur: keep listening (and keep any unfinished sentence)
                if kind == "incomplete":
                    held, nudges = text, 0  # wait for the rest instead of answering half a sentence
                    continue
                held, nudges = "", 0
                if kind == "invite":
                    self._answer_invitation(text)  # "can I ask you something?" -> "sure, go ahead"
                    continue
                try:
                    # interrupt=False: the loop only gets here once Jarvis is quiet, and a short "Hmm." that
                    # is just starting must not be cut off by the very answer it was covering for.
                    self._fill_silence(stop_event)
                    self.submit_message(text, speaker="You (voice)", interrupt=False)
                except (RuntimeError, ValueError) as error:
                    with self.lock:
                        self.messages.append({"speaker": "Jarvis", "text": f"I couldn't use that: {error}"})
        finally:
            monitor_stop.set()
            if laptop_microphone is not None:
                pyaudio_instance, stream = laptop_microphone
                try:
                    stream.stop_stream()
                    stream.close()
                finally:
                    pyaudio_instance.terminate()
            self._barged_in.clear()
            self._duck(False)
            if stop_event.is_set():
                self.speaker.stop()
            with self.lock:
                if self.microphone_event is stop_event:
                    self.microphone_event = None
                    self.voice_mode = False
                    self.asleep = False
                    self.enrollment = None
                    self.voice_page = None
                if self.status in {"listening", "transcribing"}:
                    self.status = "online"
                if sys.exc_info()[0] is not None:
                    self.error = "Microphone processing failed unexpectedly; see the Jarvis console."
                    self.messages.append({"speaker": "Jarvis", "text": self.error})
                elif notice:
                    self.messages.append({"speaker": "Jarvis", "text": notice})
                elif stop_event.is_set():
                    self.messages.append({"speaker": "Jarvis", "text": "Voice mode is off."})

    # --- sleeping and waking by name ----------------------------------------------------------------

    def _fall_asleep(self, reply: str, speak: bool = True) -> None:
        """Go back to listening only for "Hey Jarvis" (voice mode stays on)."""
        self._duck(False)
        with self.lock:
            self.asleep = True
            self.messages.append({"speaker": "Jarvis", "text": reply})
        if speak:
            self.speaker.say(reply)

    @staticmethod
    def _verified_owner(transcription) -> bool:
        """Did the voice print positively confirm this recording as yours (not merely let it through)?"""
        check = getattr(transcription, "voice", None)
        return check is not None and getattr(check, "score", None) is not None and check.accepted

    def _note_heard_while_asleep(self, text: str) -> None:
        with self.lock:
            self.heard_asleep = text[:120] or "(a sound, but no words)"
        if os.getenv("JARVIS_LOG_HEARD", "on").lower() not in {"0", "off", "no", "false"}:
            print(f"Jarvis (asleep) heard: {self.heard_asleep!r}; not my name, so I stayed asleep.")

    def _owner_present(self, samples) -> bool:
        """Is the owner speaking in this one-second window? (Used to end a turn by your voice, over a video.)
        The first yes also turns other apps down."""
        gate = self.voice_gate
        score = gate.window_score(samples)
        present = score is not None and score >= gate.owner_bar()
        if present and not self.asleep and time.monotonic() - self._last_duck > 2.0:
            self._last_duck = time.monotonic()
            self._duck(True)
        return present

    @staticmethod
    def _duck(on: bool) -> None:
        """Turn other apps (a playing video) down while you talk to Jarvis, or back up. Never raises."""

        def work() -> None:
            try:
                from jarvis.tools import ducking

                ducking.duck() if on else ducking.restore()
            except Exception as error:
                print(f"Jarvis: volume ducking unavailable ({error}).")

        threading.Thread(target=work, name="Jarvis ducking", daemon=True).start()

    def _wake_up(self, heard: str | None) -> None:
        """You called Jarvis by name. With `heard` (just the name, nothing after it) it answers "Yes?" at once."""
        with self.lock:
            self.asleep = False
            self._woken_at = time.monotonic()  # a fresh quiet-spell timer, however Jarvis was woken
            self.heard_asleep = None
            if heard:
                self.messages.append({"speaker": "You (voice)", "text": heard})
        print(f"Jarvis: awake{f' (heard {heard!r})' if heard else ''}.")
        self._duck(True)
        if heard and not self.speaker.say_prepared("wake"):
            self.speaker.say(pick(WAKE_REPLIES))

    def wake(self) -> dict[str, Any]:
        """The Wake button: the same as saying "Hey Jarvis"."""
        with self.lock:
            if not self.voice_mode:
                raise RuntimeError("Voice mode is not on.")
            asleep = self.asleep
        if asleep:
            self._wake_up("Hey Jarvis")
        return self.snapshot()

    def go_to_sleep(self) -> dict[str, Any]:
        """The Sleep button: stop talking and wait for "Hey Jarvis" again."""
        with self.lock:
            if not self.voice_mode:
                raise RuntimeError("Voice mode is not on.")
            if not self.wake_word:
                raise RuntimeError("Waking by name is turned off (JARVIS_WAKE_WORD).")
            already = self.asleep
        self.speaker.stop()
        if not already:
            self._fall_asleep("Sleeping. Say \"Hey Jarvis\" to wake me.", speak=False)
        return self.snapshot()

    # --- your voice print -----------------------------------------------------------------------------

    def _check_voice(self, samples):
        """Shown every recording before it is transcribed: is this your voice? (See voiceprint.VoiceGate.)"""
        enrolling = self.enrollment is not None
        self.voice_gate.in_conversation = self.voice_mode and not self.asleep  # asleep stays strict
        check = self.voice_gate.check(samples, want_embedding=enrolling)
        if enrolling:
            check.accepted = True  # setting it up: everything you read is kept
            check.samples = None
            self._training_audio = samples  # kept as a file once the line is accepted (D112)
        elif check.score is not None:
            with self.lock:
                self.last_voice = {
                    "score": round(check.score, 2),
                    "accepted": check.accepted,
                    "seconds": round(check.seconds, 1),
                }
            if not check.accepted:
                print(f"Jarvis: ignored a voice that does not sound like yours (match {check.score:.2f}).")
            else:
                extra = "; closer to you than to other voices" if "closer" in check.reason else ""
                print(f"Jarvis: your voice (match {check.score:.2f}, {check.seconds:.1f} s{extra}).")
                if not self.asleep:
                    self._duck(True)  # you are talking to Jarvis: keep other apps turned down
            self._adapt_voice_print(check)
        return check

    def _adapt_voice_print(self, check) -> None:
        """Let the voice print learn from clear cases (D83) and save it every few changes. Never raises."""
        try:
            if self.voice_gate.adapt(check):
                self._voice_print_changes = getattr(self, "_voice_print_changes", 0) + 1
                if self._voice_print_changes % 5 == 0:
                    voiceprint.save_print(self.voice_gate.voice_print)
                    vp = self.voice_gate.voice_print
                    print(f"Jarvis: voice print updated ({len(vp.learned)} of your recordings, {len(vp.others)} other voices).")
        except Exception as error:
            print(f"Jarvis: could not update the voice print ({error}).")

    def start_enrollment(self) -> dict[str, Any]:
        """Set up (or redo) your voice print: you read a few lines out loud, one at a time."""
        with self.lock:
            if not self.voice_mode:
                raise RuntimeError("Turn voice on first, then set up your voice print.")
            if self.pending_plan is not None:
                raise RuntimeError("Review or cancel the pending plan first.")
            self.asleep = False
            self.enrollment = {"index": 0, "embeddings": [], "styles": []}
            self.messages.append(
                {
                    "speaker": "Jarvis",
                    "text": (
                        f"Voice training: {len(voiceprint.ENROLLMENT_SENTENCES)} lines, read in the different ways you "
                        "really talk to me: normal, loud, soft, fast, tired and in Hinglish. I'll tell you when the "
                        "way changes. About three minutes. Say \"cancel\" to stop."
                    ),
                }
            )
            first_hint = voiceprint.TRAINING_LINES[0][1]
        threading.Thread(target=self.voice_gate.warm, name="Jarvis voice model", daemon=True).start()
        self.speaker.say(f"Let's train on your voice. Read each line on the screen. First, {first_hint}.")
        return self.snapshot()

    def cancel_enrollment(self) -> dict[str, Any]:
        with self.lock:
            if self.enrollment is None:
                raise RuntimeError("No voice print is being set up.")
            self.enrollment = None
            self.messages.append({"speaker": "Jarvis", "text": "Voice print setup cancelled. Nothing was changed."})
        return self.snapshot()

    def forget_voice_print(self) -> dict[str, Any]:
        removed = voiceprint.forget_print()
        with self.lock:
            self.voice_gate.voice_print = None
            self.last_voice = None
            # Learned spellings ("darling") are only safe while the voice print keeps other people out.
            self.wake_names = frozenset()
            try:
                voiceprint.wake_names_path().unlink(missing_ok=True)
            except OSError as error:
                print(f"Jarvis: could not delete the learned name spellings ({error}).")
            self.messages.append(
                {
                    "speaker": "Jarvis",
                    "text": "Voice print deleted. I'll listen to anyone again."
                    if removed
                    else "There was no voice print to delete.",
                }
            )
        return self.snapshot()

    def _enrollment_turn(self, transcription) -> None:
        """One line read for the voice print: keep it if it held enough speech, then show the next line."""
        text = str(transcription).strip()
        check = getattr(transcription, "voice", None)
        sentences = voiceprint.ENROLLMENT_SENTENCES
        reply = None
        with self.lock:
            enrollment = self.enrollment
            if enrollment is None:
                return
            if text:
                self.messages.append({"speaker": "You (voice)", "text": text})
            if text.lower().strip(" .!?") in {"cancel", "stop", "never mind", "nevermind", "cancel that"}:
                self.enrollment = None
                self.messages.append({"speaker": "Jarvis", "text": "Voice print setup cancelled. Nothing was changed."})
                reply = "Okay, cancelled."
            elif check is not None and check.embedding is None and check.reason == "voice check unavailable":
                self.enrollment = None
                self.messages.append(
                    {
                        "speaker": "Jarvis",
                        "text": "I couldn't load the voice model, so no voice print was made. See the Jarvis console.",
                    }
                )
                reply = "Sorry, my voice model didn't load."
            elif check is None or check.embedding is None or check.seconds < voiceprint.MIN_ENROLLMENT_SECONDS:
                reply = "That was a bit short. Read the whole line, please."
            else:
                learned = heard_name(text, sentences[enrollment["index"]])
                if learned and learned not in self.wake_names:
                    # The recognizer writes "Jarvis" differently in your voice: answer to that spelling too.
                    self.wake_names = self.wake_names | {learned}
                    try:
                        voiceprint.save_wake_names(self.wake_names)
                    except OSError as error:
                        print(f"Jarvis: could not save the learned name spelling ({error}).")
                    print(f"Jarvis: learned that your 'Jarvis' is heard as {learned!r}.")
                    self.messages.append(
                        {"speaker": "Jarvis", "text": f"Noted: in your voice I hear my name as \"{learned}\", so I'll answer to that too."}
                    )
                style = voiceprint.TRAINING_LINES[enrollment["index"]][0]
                audio = getattr(self, "_training_audio", None)
                if audio is not None:
                    voiceprint.save_training_clip(audio, style, enrollment["index"])
                enrollment["embeddings"].append(check.embedding)
                enrollment.setdefault("styles", []).append(style)
                enrollment["index"] += 1
                if enrollment["index"] < len(sentences):
                    hint = voiceprint.TRAINING_LINES[enrollment["index"]][1]
                    if hint:  # the way of speaking changes with this line
                        reply = f"Good. Now {hint}."
                        self.messages.append({"speaker": "Jarvis", "text": f"Now {hint}."})
                    else:
                        reply = pick(("Got it.", "Good.", "Nice.", "Next one.", "Okay."))
        if reply is None:  # that was the last line: make and save the voice print
            reply = self._finish_enrollment(enrollment["embeddings"], enrollment.get("styles"))
        self.speaker.say(reply)

    def _finish_enrollment(self, embeddings, styles=None) -> str:
        try:
            old = self.voice_gate.voice_print
            if styles and len(embeddings) >= 4:
                # Voice training (D112). Other people's voices are still not yours (D83), and they set the bar.
                voice_print = voiceprint.build_trained_print(embeddings, styles, old.others if old else [])
                if old is not None:  # your recordings learned since: still you, if they match the new training
                    voice_print.learned = [v for v in old.learned if voice_print.enrolled_score(v) >= voiceprint.LEARN_MIN_ENROLLED]
            else:
                voice_print = voiceprint.build_print(embeddings)
                if old is not None:
                    voice_print.others = list(old.others)
            voiceprint.save_print(voice_print)
        except (OSError, ValueError) as error:
            with self.lock:
                self.enrollment = None
                self.messages.append({"speaker": "Jarvis", "text": f"I couldn't save your voice print: {error}"})
            return "Sorry, I couldn't save your voice print."
        scores = ", ".join(f"{score:.2f}" for score in voice_print.clip_scores)
        print(f"Jarvis: voice print saved; clip matches {scores}; threshold {voice_print.threshold:.2f}.")
        text = "Done. I know your voice now, so I'll only listen to you."
        calibration = voice_print.calibration
        if calibration:
            print(f"Jarvis: voice training calibration {calibration}.")
            weakest = min(calibration["by_style"].items(), key=lambda item: item[1])
            text = (
                f"Done, trained on {len(embeddings)} recordings. Your lowest match was {calibration['owner_low']:.2f} "
                f"({weakest[0]} voice), so the bar is {voice_print.threshold:.2f}"
                + (f"; the other voices I've heard reach {calibration['others_high']:.2f}" if calibration["others_high"] is not None else "")
                + "."
            )
            if calibration["dropped_others"]:
                text += f" {calibration['dropped_others']} recordings I had wrongly filed as someone else were really you; I fixed that."
            if calibration["overlap"]:
                text += " Some other voice comes close to yours; if a video ever wakes me, tell me."
        elif voice_print.threshold < voiceprint.DEFAULT_THRESHOLD:
            text += (
                " Those recordings were a little noisy, so I'm going easy on the match. If I start ignoring you,"
                " set it up again somewhere quieter."
            )
        with self.lock:
            self.voice_gate.voice_print = voice_print
            self.enrollment = None
            self.messages.append({"speaker": "Jarvis", "text": text})
        return "Done. I know your voice now."

    def cancel_microphone(self) -> dict[str, Any]:
        """Turn voice mode off at any moment: stop listening, drop what is being transcribed, stop talking."""
        with self.lock:
            if self.microphone_event is None:
                raise RuntimeError("Voice mode is not on.")
            self.microphone_event.set()
            self.speaker.stop()
            return self.snapshot()

    # --- voice through the browser (phone) -------------------------------------------------------

    def set_voice_source(self, source: str) -> None:
        """Remember where Jarvis should speak next: the laptop, or the browser that last asked for something.

        Ignored while voice mode runs, because that mode keeps the source it started with.
        """
        with self.lock:
            if source in {"server", "browser"} and not self.voice_mode:
                self.voice_source = source

    def _reset_browser_audio(self) -> None:
        with self.lock:
            self._browser_buffer.clear()
            try:
                while True:
                    self.browser_frames.get_nowait()
            except queue.Empty:
                pass

    def browser_audio(self, data: bytes, page: str | None = None) -> dict[str, Any]:
        """Take microphone audio streamed from the browser (16 kHz, 16-bit mono).

        It is only kept while a browser-voice listen is under way, so a phone that keeps streaming while
        Jarvis speaks or thinks cannot make Jarvis hear itself or stale audio. The answer tells the phone
        whether it should keep sending.
        """
        with self.lock:
            if not (self.voice_mode and self.voice_source == "browser"):
                return {"listening": False}
            if page and self.voice_page and page != self.voice_page:
                return {"listening": False}  # an older page: another one has taken over
        return self._route_audio(data)

    def _route_audio(self, data: bytes) -> dict[str, Any]:
        """Send live microphone audio (phone, or the laptop's always-open microphone) where it belongs right now:
        to the recorder while Jarvis listens or after you interrupted, to the interruption watcher while Jarvis
        thinks or speaks, and nowhere otherwise."""
        with self.lock:
            if not self.voice_mode:
                return {"listening": False}
            if self.status == "listening" or self._barged_in.is_set():
                # Being heard, or you just interrupted: your words wait for the recorder.
                self._add_frames(self._browser_buffer, data, self.browser_frames)
                return {"listening": True}
            jarvis_busy = self.status == "thinking" or self.speaker.is_busy()
            if self._monitor_running and jarvis_busy:
                self._add_frames(self._barge_buffer, data, self._barge_queue)  # listen for you talking over it
                return {"listening": True}
            return {"listening": False}

    @staticmethod
    def _add_frames(buffer: bytearray, data: bytes, frames: queue.Queue) -> None:
        """Cut incoming audio into whole frames; if nobody keeps up, drop the oldest and keep the newest."""
        buffer.extend(data)
        while len(buffer) >= FRAME_BYTES:
            frame = bytes(buffer[:FRAME_BYTES])
            del buffer[:FRAME_BYTES]
            try:
                frames.put_nowait(frame)
            except queue.Full:
                try:
                    frames.get_nowait()
                except queue.Empty:
                    pass
                frames.put_nowait(frame)

    def _open_laptop_microphone(self):
        """Keep the laptop microphone open for the whole of voice mode, so Jarvis can hear you talk over it.

        Its audio goes through the same routing as the phone's. Returns (pyaudio, stream) to close later.
        """
        import pyaudio

        from jarvis.voice.devices import pick_audio_device
        from jarvis.voice.microphone import CHUNK_SIZE, SAMPLE_RATE

        audio = pyaudio.PyAudio()

        def deliver(in_data, _frames, _time, _status):
            if in_data:
                self._route_audio(in_data)
            return None, pyaudio.paContinue

        try:
            stream = audio.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=SAMPLE_RATE,
                input=True,
                input_device_index=pick_audio_device(os.getenv("JARVIS_INPUT_DEVICE"), output=False),
                frames_per_buffer=CHUNK_SIZE,
                stream_callback=deliver,
            )
            stream.start_stream()
        except Exception:
            audio.terminate()
            raise
        return audio, stream

    def _barge_in_enabled_for(self, source: str) -> bool:
        if source == "server":
            # The laptop has no echo cancellation: use earbuds or headphones, or Jarvis may hear itself.
            return self.laptop_barge_in and os.getenv("JARVIS_BARGE_IN", "on").lower() not in {"0", "off", "no", "phone"}
        return self._barge_in_enabled(source)

    @staticmethod
    def _barge_in_enabled(source: str) -> bool:
        """Can you talk over Jarvis? On the phone by default, where the browser cancels Jarvis's own voice from
        the microphone. The laptop's microphone is closed while Jarvis speaks, so it is not supported there.
        JARVIS_BARGE_IN=off turns it off."""
        return source == "browser" and os.getenv("JARVIS_BARGE_IN", "phone").lower() not in {"0", "off", "no"}

    def _run_barge_monitor(self, stop_event: threading.Event) -> None:
        """While Jarvis thinks or speaks, watch the phone's audio for you starting to talk, and cut Jarvis off."""
        from jarvis.voice.microphone import barge_in_vad

        # With a voice print, a voice is listened to for a moment longer before Jarvis stops, to check it is yours:
        # a series playing in the background must not cut Jarvis off.
        # 0.7 s and a bar of 0.40 (D87): with 0.5 s and the 0.33 short-command bar, the room and a goodnight chat cut
        # Jarvis off (2 false of 11 on 2026-11-27); the owner's own interruptions scored 0.42 to 0.66.
        verify_frames = max(1, round(float(os.getenv("JARVIS_BARGE_IN_VERIFY_SECONDS", "0.7")) / 0.064))
        barge_bar = float(os.getenv("JARVIS_BARGE_IN_VOICE_BAR", "0.40"))

        async def watch() -> None:
            vad = barge_in_vad()
            recent: list[bytes] = []  # the last second or so, so the start of what you said is not lost
            heard_for = 0  # frames since the detector first heard speech (0: nothing yet)
            try:
                while not stop_event.is_set():
                    try:
                        frame = self._barge_queue.get(timeout=0.05)
                    except queue.Empty:
                        continue
                    recent = (recent + [frame])[-24:]
                    state = await vad.analyze_audio(frame)
                    if heard_for == 0 and state != VADState.SPEAKING:
                        continue
                    if self._barged_in.is_set():
                        heard_for = 0
                        continue
                    heard_for += 1
                    if self.voice_gate.active and heard_for < verify_frames:
                        continue  # keep listening a little longer before judging whose voice it is
                    heard_for = 0
                    if self.voice_gate.active:
                        samples = np.frombuffer(b"".join(recent), dtype=np.int16).astype(np.float32) / 32768.0
                        check = self.voice_gate.check(samples)
                        score = "none" if check.score is None else f"{check.score:.2f}"
                        if not check.accepted or check.score is None or check.score < barge_bar:
                            print(f"Jarvis: someone else talked while I spoke (match {score}); carrying on.")
                            await vad.cleanup()
                            vad = barge_in_vad()
                            continue
                        print(f"Jarvis: you cut in (match {score}, {check.seconds:.1f} s).")
                    self._interrupt(recent)
                    recent = []
                    await vad.cleanup()
                    vad = barge_in_vad()  # start fresh for the next time
            finally:
                await vad.cleanup()

        try:
            asyncio.run(watch())
        except Exception as error:  # never let the watcher take voice mode down
            print(f"Jarvis barge-in watcher stopped: {error}")
        finally:
            self._monitor_running = False

    def _interrupt(self, recent: list[bytes]) -> None:
        """You talked over Jarvis: stop it at once and keep what you said for the next listen."""
        self.speaker.stop()
        with self.lock:
            self.barge_ins += 1
            self._barge_buffer.clear()
            while True:  # the detector's backlog is your speech too, but it is already in `recent`
                try:
                    self._barge_queue.get_nowait()
                except queue.Empty:
                    break
            self._browser_buffer.clear()
            while True:
                try:
                    self.browser_frames.get_nowait()
                except queue.Empty:
                    break
            for frame in recent:
                self.browser_frames.put_nowait(frame)
            self._barged_in.set()
        print("Jarvis: you talked over me, so I stopped.")

    def open_voice_output(self):
        """Where the next spoken reply goes: the laptop's speaker, or a clip for the browser to play."""
        with self.lock:
            to_browser = self.voice_source == "browser"
        if not to_browser:
            return PyAudioOutput()
        generation = self.speaker.generation
        return ClipOutput(
            self.publish_clip,
            self.wait_for_clip,
            aborted=lambda: self.speaker.generation != generation,
        )

    def publish_clip(self, wav: bytes, seconds: float) -> str:
        clip_id = secrets.token_urlsafe(8)
        with self.lock:
            self._clips[clip_id] = wav
            self._clip_events[clip_id] = threading.Event()
            self._clip_generation[clip_id] = self.speaker.generation
            self.speech.append({"id": clip_id, "seconds": round(seconds, 2)})
            while len(self._clips) > CLIPS_KEPT:
                oldest = next(iter(self._clips))
                for store in (self._clips, self._clip_events, self._clip_generation):
                    store.pop(oldest, None)
        return clip_id

    def wait_for_clip(self, clip_id: str, seconds: float) -> None:
        """Hold Jarvis in "speaking" until the browser reports the clip finished, the reply is cut off, or time is up."""
        with self.lock:
            event = self._clip_events.get(clip_id)
            generation = self._clip_generation.get(clip_id)
        deadline = time.monotonic() + seconds + 8  # the phone needs a moment to fetch and decode it
        while (
            event is not None
            and time.monotonic() < deadline
            and self.speaker.generation == generation
            and not event.wait(0.05)
        ):
            pass
        with self.lock:
            self.speech = []  # the reply is over (or was cut off): tells a phone still playing to stop

    def clip_finished(self, clip_id: str) -> None:
        with self.lock:
            event = self._clip_events.get(clip_id)
        if event is not None:
            event.set()

    def get_clip(self, clip_id: str) -> bytes | None:
        with self.lock:
            return self._clips.get(clip_id)

    def speech_failed(self, error: Exception) -> None:
        """Called by the speaker when the voice breaks. Tell the user once; text replies keep working."""
        print(f"Jarvis voice failed: {error}")
        with self.lock:
            if not self._speech_error_reported:
                self._speech_error_reported = True
                self.messages.append(
                    {"speaker": "Jarvis", "text": f"My voice failed, so I'll answer in text only: {error}"}
                )

    @staticmethod
    def _plan_snapshot(plan: PendingPlan) -> dict[str, Any]:
        return {
            "id": plan.id,
            "reply": strip_directions(plan.reply),
            "actions": copy.deepcopy(plan.actions),
            "status": plan.status,
            "confirmation_phrase": plan.confirmation_phrase,
            "results": list(plan.results),
        }

    def _enrollment_snapshot(self) -> dict[str, Any] | None:
        if self.enrollment is None:
            return None
        sentences = voiceprint.ENROLLMENT_SENTENCES
        index = min(self.enrollment["index"], len(sentences) - 1)
        style = voiceprint.TRAINING_LINES[index][0] if len(sentences) == len(voiceprint.TRAINING_LINES) else "normal"
        return {"index": index, "total": len(sentences), "sentence": sentences[index], "style": style}

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            status = self.status
            if status == "online" and self.speaker.is_busy():
                status = "speaking"
            return {
                # Vocal directions ([deadpan], [dark chuckle]) are for the voice, not the screen.
                "messages": [
                    {**message, "text": strip_directions(message["text"])} if message.get("speaker") == "Jarvis" else dict(message)
                    for message in self.messages[-80:]
                ],
                "status": status,
                "voice_mode": self.voice_mode,
                "voice_source": self.voice_source,
                "voice_page": self.voice_page,
                "wake_word": self.wake_word,
                "asleep": self.voice_mode and self.asleep,
                "heard_asleep": self.heard_asleep if self.voice_mode and self.asleep else None,
                "enrollment": self._enrollment_snapshot(),
                "voice_print": {
                    "enrolled": self.voice_gate.voice_print is not None,
                    "active": self.voice_gate.active,
                    "last": dict(self.last_voice) if self.last_voice else None,
                },
                "speech": [dict(clip) for clip in self.speech],
                "error": self.error,
                "pending_plan": (
                    self._plan_snapshot(self.pending_plan) if self.pending_plan is not None else None
                ),
                "last_plan": copy.deepcopy(self.last_plan),
            }

    def close(self) -> None:
        with self.lock:
            if self.microphone_event is not None:
                self.microphone_event.set()
        self.speaker.close()
        self.browser_loop.close()


HEADPHONE_WORDS = ("headphone", "headset", "earphone", "earbud", "buds", "airpods", "realme")


def laptop_barge_in_setting() -> bool:
    """Should the laptop microphone stay open so you can talk over Jarvis?

    JARVIS_LAPTOP_BARGE_IN=1 or 0 decides. By default ("auto") only when Jarvis plays through something that looks
    like headphones or earbuds: through the laptop speakers the microphone hears Jarvis and it interrupts itself
    (it did in testing on 2026-11-25). With FxSound or another virtual output in between, set JARVIS_OUTPUT_DEVICE
    to the earbuds (for example "realme") so they can be recognised, or set JARVIS_LAPTOP_BARGE_IN=1.
    """
    mode = os.getenv("JARVIS_LAPTOP_BARGE_IN", "auto").lower()
    if mode in {"1", "on", "yes"}:
        return True
    if mode in {"0", "off", "no"}:
        return False
    try:
        import pyaudio

        from jarvis.voice.devices import pick_audio_device

        audio = pyaudio.PyAudio()
        try:
            index = pick_audio_device(os.getenv("JARVIS_OUTPUT_DEVICE"), output=True)
            info = audio.get_device_info_by_index(index) if index is not None else audio.get_default_output_device_info()
        finally:
            audio.terminate()
        name = str(info.get("name", ""))
    except Exception:
        return False
    on = any(word in name.lower() for word in HEADPHONE_WORDS)
    print(f"Jarvis: talking over me on the laptop is {'ON' if on else 'OFF'} (output: {name}).")
    return on


def serve_websocket(state: JarvisState, ws: WebSocket) -> None:
    """Run one live connection until it ends.

    Going out: the console state whenever it changes, and reply audio the moment a clip exists (only to a
    browser that said it plays Jarvis's voice). Coming in: microphone audio as binary messages, and small JSON
    messages ({"type": "hello", "voice": ...}, {"type": "clip_done", "id": ...}).
    """
    wants_clips = threading.Event()
    stop = threading.Event()
    page: list[str | None] = [None]  # which page this connection belongs to (from its hello)

    def push() -> None:
        last_state = None
        sent: set[str] = set()
        last_ping = time.monotonic()
        while not stop.is_set() and not ws.closed:
            try:
                snapshot = state.snapshot()
                payload = json.dumps({"type": "state", "state": snapshot}, ensure_ascii=False)
                if payload != last_state:
                    ws.send_text(payload)
                    last_state = payload
                owner = snapshot.get("voice_page")
                if wants_clips.is_set() and (owner is None or owner == page[0]):  # only the page that owns voice
                    for clip in snapshot["speech"]:
                        if clip["id"] in sent:
                            continue
                        data = state.get_clip(clip["id"])
                        if data is not None:
                            name = clip["id"].encode("ascii")
                            ws.send_binary(bytes([len(name)]) + name + data)
                            sent.add(clip["id"])
                if time.monotonic() - last_ping > 20:  # keeps tunnels and phones from timing the connection out
                    ws.send_ping()
                    last_ping = time.monotonic()
            except WebSocketError:
                return
            stop.wait(0.05)

    threading.Thread(target=push, name="Jarvis live push", daemon=True).start()
    try:
        while True:
            message = ws.receive()
            if message is None:
                break
            opcode, payload = message
            if opcode == OP_BINARY:
                if len(payload) % 2 == 0:
                    state.browser_audio(payload, page[0])
                continue
            try:
                command = json.loads(payload)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if not isinstance(command, dict):
                continue
            kind = command.get("type")
            if kind == "hello" and command.get("voice") in {"server", "browser"}:
                if isinstance(command.get("page"), str) and 0 < len(command["page"]) <= 64:
                    page[0] = command["page"]
                if command["voice"] == "browser":
                    wants_clips.set()
                else:
                    wants_clips.clear()
                state.set_voice_source(command["voice"])
            elif kind == "clip_done" and isinstance(command.get("id"), str):
                state.clip_finished(command["id"])
    finally:
        stop.set()
        ws.close()


class JarvisHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, handler):
        super().__init__(address, handler)
        try:
            state = JarvisState()
        except RuntimeError:
            self.server_close()
            raise
        state.laptop_barge_in = laptop_barge_in_setting()
        state.wake_word = os.getenv("JARVIS_WAKE_WORD", "on").lower() not in {"0", "off", "no", "false"}
        state.voice_gate = voiceprint.VoiceGate()  # loads your voice print, if you have set one up
        state.wake_names = voiceprint.load_wake_names()
        state.speaker = create_speaker(on_error=state.speech_failed, open_output=state.open_voice_output)
        self.state = state
        self.access = RemoteAccess.from_env()
        # Load the speech recognizer now, so the first thing you say is not slow.
        threading.Thread(target=preload_whisper, name="Jarvis whisper warm-up", daemon=True).start()
        threading.Thread(target=warm_cloud_stt, name="Jarvis Groq warm-up", daemon=True).start()
        if os.getenv("GROQ_API_KEY"):  # open the connection for the "was I called?" judge (first call takes ~5 s)
            threading.Thread(target=calling_jarvis, args=("hello",), name="Jarvis intent warm-up", daemon=True).start()
        if state.voice_gate.active:
            threading.Thread(target=state.voice_gate.warm, name="Jarvis voice model", daemon=True).start()
        self.reminders = None
        self._wire_wave_one(state)
        self.guest_brain = None
        try:
            from jarvis.web.guest import GuestBrain

            self.guest_brain = GuestBrain()
        except Exception as error:
            print(f"Jarvis: guest mode is unavailable ({error}).")

    def _wire_wave_one(self, state) -> None:
        """Quick tools, meaning-based memory and reminders (Wave 1). Each part fails on its own, never Jarvis."""
        for module in ("jarvis.tools.info", "jarvis.tools.desktop", "jarvis.tools.youtube", "jarvis.tools.screen", "jarvis.tools.chrome_bridge", "jarvis.tools.google", "jarvis.tools.proactive", "jarvis.tools.system_settings", "jarvis.tools.notes", "jarvis.tools.coding", "jarvis.tools.agents", "jarvis.tools.coding_plan", "jarvis.tools.phone", "jarvis.reminders", "jarvis.memory.store"):
            try:
                __import__(module)  # importing registers the module's quick tools
            except Exception as error:
                print(f"Jarvis: {module} is unavailable ({error}).")
        state.planner.run_tools = state._run_quick_tools
        try:
            from jarvis.tools import screen

            screen.start_watching()
            state.planner.screen_for = screen.working_window
        except Exception as error:
            print(f"Jarvis: screen context is unavailable ({error}).")
        if os.getenv("JARVIS_MEMORY", "on").lower() not in {"0", "off", "no", "false"}:
            try:
                from jarvis.memory import store as memory

                memory.seed_core_from_profile()
                state.planner.history = [{"role": role, "text": text} for role, text in memory.recent_turns(20)]
                state.planner.context_for = memory.context_for
                threading.Thread(target=memory.warm, name="Jarvis memory model", daemon=True).start()
            except Exception as error:
                print(f"Jarvis: memory is unavailable ({error}).")
        try:
            from jarvis.reminders.scheduler import ReminderScheduler

            self.reminders = ReminderScheduler(on_due=state.reminder_due)
            self.reminders.start()
        except Exception as error:
            print(f"Jarvis: reminders are unavailable ({error}).")
        try:
            from jarvis.tools.moodle_watch import MoodleWatcher

            self.moodle_watcher = MoodleWatcher(on_alert=state.moodle_alert)
            self.moodle_watcher.start()
        except Exception as error:
            print(f"Jarvis: the Moodle watcher is unavailable ({error}).")
        try:
            from jarvis.tools.proactive import Announcer

            self.announcer = Announcer(on_alert=state.moodle_alert)
            self.announcer.start()
            from jarvis.tools import coding

            coding.announce = state.moodle_alert  # test results and failed builds are told like any alert (D106)
            from jarvis.tools import agents

            agents.announce = state.moodle_alert  # "Claude finished in X" (D107)
            from jarvis.tools import coding_plan

            coding_plan.announce = state.moodle_alert  # "Step 2 of 4 done", failures and the report (D113)
            coding_plan.brain = state.planner  # writes the questions and the plan

            def show_plan(text: str) -> None:  # the full plan goes in the chat; only a summary is spoken
                with state.lock:
                    state.messages.append({"speaker": "Jarvis", "text": text})

            coding_plan.show = show_plan
        except Exception as error:
            print(f"Jarvis: the announcer is unavailable ({error}).")


class JarvisRequestHandler(BaseHTTPRequestHandler):
    server: JarvisHTTPServer

    def log_message(self, format_string: str, *args: Any) -> None:
        print(f"Jarvis web: {format_string % args}")

    def _send(self, status: int, content_type: str, body: bytes, headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        # The live connection is a WebSocket to this same address, which some browsers do not count as 'self'.
        host = self._host()
        sockets = f" wss://{host} ws://{host}" if re.fullmatch(r"[a-z0-9.:\-]+", host) else ""
        self.send_header(
            "Content-Security-Policy",
            f"default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'{sockets}; "
            "img-src 'self' data: https://i.ytimg.com; frame-src https://www.youtube-nocookie.com; frame-ancestors 'none'",
        )
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            pass  # the page went away (closed or reloaded) before the answer arrived: nothing to do

    def _send_json(self, status: int, value: dict[str, Any], headers: dict[str, str] | None = None) -> None:
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self._send(status, "application/json; charset=utf-8", body, headers)

    # A request is "local" when it names the laptop's own address. Anything else arrived through a tunnel
    # and has to be an allowed address AND carry a session cookie from the PIN login (see remote_access.py).

    def _host(self) -> str:
        return self.headers.get("Host", "").casefold()

    def _is_remote(self) -> bool:
        local_host = f"{self.server.server_address[0]}:{self.server.server_address[1]}"
        return self._host() != local_host.casefold()

    def _host_ok(self) -> bool:
        return not self._is_remote() or self.server.access.host_allowed(self._host())

    def _session_ok(self) -> bool:
        return not self._is_remote() or self.server.access.valid_session(self.headers.get("Cookie", ""))

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        host = self._host()
        allowed = {f"https://{host}", f"http://{host}"} if self._is_remote() else {f"http://{host}"}
        return origin.casefold() in allowed

    def _authorized(self) -> bool:
        return (
            self._host_ok()
            and self._session_ok()
            and self._origin_ok()
            and secrets.compare_digest(
                self.headers.get("X-Jarvis-Token", ""),
                self.server.state.token,
            )
        )

    def _websocket(self) -> None:
        """GET /api/ws: the live connection. Same checks as any API call; the token comes in the address
        because a browser cannot add headers to a WebSocket."""
        token = parse_qs(urlsplit(self.path).query).get("t", [""])[0]
        if not (
            self._host_ok()
            and self._session_ok()
            and self._origin_ok()
            and secrets.compare_digest(token, self.server.state.token)
        ):
            self._send_json(403, {"error": "Local session authorization failed."})
            return
        if not is_upgrade_request(self.headers):
            self._send_json(400, {"error": "This address only speaks WebSocket."})
            return
        accept = accept_key(self.headers["Sec-WebSocket-Key"])
        self.wfile.write(
            (
                "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
            ).encode("ascii")
        )
        self.wfile.flush()
        self.close_connection = True
        serve_websocket(self.server.state, WebSocket(self.rfile, self.wfile))

    def _extension_socket(self) -> None:
        """GET /api/ext: the Jarvis Chrome extension's connection (D80). Only from the laptop itself (never through a
        tunnel), only from a chrome-extension page, and only with the secret token in ~/.jarvis/extension_token.txt."""
        from jarvis.tools.chrome_bridge import BRIDGE, token_ok

        token = parse_qs(urlsplit(self.path).query).get("t", [""])[0]
        origin = self.headers.get("Origin", "")
        if self._is_remote() or not token_ok(token) or not (not origin or origin.startswith("chrome-extension://")):
            self._send_json(403, {"error": "Extension authorization failed."})
            return
        if not is_upgrade_request(self.headers):
            self._send_json(400, {"error": "This address only speaks WebSocket."})
            return
        accept = accept_key(self.headers["Sec-WebSocket-Key"])
        self.wfile.write(
            (
                "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
            ).encode("ascii")
        )
        self.wfile.flush()
        self.close_connection = True
        ws = WebSocket(self.rfile, self.wfile)
        BRIDGE.attach(ws)
        print("Jarvis: the Chrome extension connected.")
        try:
            while True:
                message = ws.receive()
                if message is None:
                    break
                opcode, payload = message
                if opcode != OP_BINARY:
                    BRIDGE.on_message(payload if isinstance(payload, str) else payload.decode("utf-8", "replace"))
        except WebSocketError:
            pass
        finally:
            BRIDGE.detach(ws)
            ws.close()
            print("Jarvis: the Chrome extension disconnected.")

    def do_GET(self) -> None:
        route = urlsplit(self.path).path
        if not self._host_ok():
            self._send_json(403, {"error": "This address is not allowed."})
            return
        if route == "/api/ext":
            self._extension_socket()
            return
        if route == "/api/ws":
            self._websocket()
            return
        if route == "/guest" and not self._is_remote():
            self._guest_page()  # a preview of what friends see, only on the laptop itself
            return
        if route == "/":
            # Outside visitors without a session only get the PIN page, never the page that holds the token.
            if self._is_remote() and not self._session_ok() and self._guest() is not None:
                self._guest_page()
                return
            name = "index.html" if self._session_ok() else "login.html"
            try:
                page = (WEB_ROOT / name).read_text(encoding="utf-8")
            except OSError as error:
                self._send_json(500, {"error": f"Web interface unavailable: {error}"})
                return
            page = page.replace("__JARVIS_TOKEN__", self.server.state.token)
            self._send(200, "text/html; charset=utf-8", page.encode("utf-8"))
            return
        if route.startswith("/api/speech/"):
            if not self._authorized():
                self._send_json(403, {"error": "Local session authorization failed."})
                return
            clip = self.server.state.get_clip(route.rsplit("/", 1)[1])
            if clip is None:
                self._send_json(404, {"error": "That reply is no longer available."})
                return
            self._send(200, "audio/wav", clip)
            return
        if route in STATIC_FILES:
            name, content_type = STATIC_FILES[route]
            try:
                body = (WEB_ROOT / name).read_bytes()
            except OSError as error:
                self._send_json(500, {"error": f"Web asset unavailable: {error}"})
                return
            self._send(200, content_type, body)
            return
        if route == "/api/state":
            if not self._authorized():
                self._send_json(403, {"error": "Local session authorization failed."})
                return
            self._send_json(200, self.server.state.snapshot())
            return
        self._send_json(404, {"error": "Not found."})

    def _content_length(self, limit: int) -> int | None:
        """The request body size, or None after answering with an error when it is missing or too big."""
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"error": "Invalid request length."})
            return None
        if length < 1 or length > limit:
            self._send_json(413, {"error": "Request is empty or too large."})
            return None
        return length

    def _read_json(self) -> dict[str, Any] | None:
        """The JSON object in the request body, or None after answering with an error."""
        if self.headers.get_content_type() != "application/json":
            self._send_json(415, {"error": "Send application/json."})
            return None
        length = self._content_length(MAX_REQUEST_BYTES)
        if length is None:
            return None
        try:
            payload = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send_json(400, {"error": "Request JSON is invalid."})
            return None
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "Request JSON must be an object."})
            return None
        return payload

    def _login(self, payload: dict[str, Any]) -> None:
        """Exchange the right PIN for a session cookie. Only for requests that came through a tunnel."""
        access = self.server.access
        pin = payload.get("pin")
        if not self._is_remote() or not self._origin_ok() or not isinstance(pin, str) or len(pin) > 128:
            self._send_json(400, {"error": "Login is not available for this request."})
            return
        try:
            session, role = access.login_any(pin)
        except LockedOut as error:
            self._send_json(429, {"error": str(error)}, {"Retry-After": str(error.seconds)})
            return
        except PermissionError:
            self._send_json(401, {"error": "Wrong PIN."})
            return
        name = GUEST_COOKIE_NAME if role == "guest" else COOKIE_NAME
        cookie = f"{name}={session}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age={SESSION_COOKIE_SECONDS}"
        self._send_json(200, {"ok": True, "role": role}, {"Set-Cookie": cookie})

    # --- guest mode: friends with the guest PIN (D73) -----------------------------------------------------------

    def _guest(self) -> tuple[str, str] | None:
        """(session, token) of this request's guest pass. On the laptop itself, /guest previews the guest page."""
        if not self._is_remote():
            return ("local-preview", self.server.state.token)
        return self.server.access.guest_session(self.headers.get("Cookie", ""))

    def _guest_page(self) -> None:
        guest = self._guest()
        if guest is None:
            self._send_json(403, {"error": "Guest pass required."})
            return
        page = (WEB_ROOT / "guest.html").read_text(encoding="utf-8").replace("{{GUEST_TOKEN}}", guest[1])
        self._send(200, "text/html; charset=utf-8", page.encode("utf-8"))

    def _guest_api(self, route: str) -> None:
        guest = self._guest()
        if (
            guest is None
            or not self._origin_ok()
            or not secrets.compare_digest(self.headers.get("X-Guest-Token", ""), guest[1])
        ):
            self._send_json(403, {"error": "Your guest pass expired. Open the link again."})
            return
        brain = self.server.guest_brain
        if brain is None:
            self._send_json(503, {"error": "Guest mode is not available right now."})
            return
        session = guest[0]
        heard = None
        if route == "/api/guest/voice":
            length = self._content_length(2 * 1024 * 1024)
            if length is None:
                return
            heard = brain.transcribe(self.rfile.read(length), self.headers.get("Content-Type", "audio/webm"))
            print(f"Jarvis guest {session[:4]} voice ({length} bytes) heard: {heard[:200]!r}")
            if not heard.strip():
                self._send_json(200, {"heard": "", "reply": "", "actions": [], "audio": "", "voice": ""})
                return
            text = heard
        elif route == "/api/guest/chat":
            payload = self._read_json()
            if payload is None:
                return
            text = payload.get("text")
            if not isinstance(text, str) or not text.strip() or len(text) > 1000:
                self._send_json(400, {"error": "Say or type something (up to 1000 characters)."})
                return
        else:
            self._send_json(404, {"error": "Not found."})
            return
        who = session[:4]  # a short id to tell guests apart in the console
        print(f"Jarvis guest {who} said: {text[:300]!r}")
        answer = brain.chat(session, text)
        print(f"Jarvis guest {who} <- {answer.get('reply', '')[:300]!r} {answer.get('actions') or ''}")
        audio, voice = b"", ""
        if answer.get("spoken") or answer.get("reply"):
            try:
                audio, voice = brain.speak(answer.get("spoken") or answer["reply"])
            except Exception as error:  # a voice failure must not lose the text answer
                print(f"Jarvis guest voice: {error}")
        import base64

        status = 429 if answer.get("limited") else 200
        self._send_json(
            status,
            {
                **({"heard": heard} if heard is not None else {}),
                "reply": answer.get("reply", ""),
                "actions": answer.get("actions", []),
                "audio": base64.b64encode(audio).decode("ascii") if audio else "",
                "voice": voice,
                **({"error": answer["error"]} if answer.get("error") else {}),
            },
        )

    def do_POST(self) -> None:
        route = urlsplit(self.path).path
        if not self._host_ok():
            self._send_json(403, {"error": "This address is not allowed."})
            return
        if route == "/api/login":
            payload = self._read_json()
            if payload is not None:
                self._login(payload)
            return
        if route.startswith("/api/guest/"):
            self._guest_api(route)
            return
        if not self._authorized():
            self._send_json(403, {"error": "Local session authorization failed."})
            return
        app = self.server.state
        voice = self.headers.get("X-Jarvis-Voice")
        if voice:
            app.set_voice_source(voice)
        if route == "/api/audio":
            if self.headers.get_content_type() != "application/octet-stream":
                self._send_json(415, {"error": "Send application/octet-stream."})
                return
            length = self._content_length(MAX_AUDIO_BYTES)
            if length is None:
                return
            if length % 2:
                self._send_json(400, {"error": "Audio must be 16-bit samples."})
                return
            self._send_json(200, app.browser_audio(self.rfile.read(length), self.headers.get("X-Jarvis-Page")))
            return
        payload = self._read_json()
        if payload is None:
            return

        try:
            if route == "/api/chat":
                message = payload.get("message")
                if not isinstance(message, str):
                    raise ValueError("Message must be text.")
                state = self.server.state.submit_message(message)
            elif route == "/api/test_mode":
                # Testing without spending Groq voice clips (D102): {"minutes": 30} on, {"minutes": 0} off.
                from jarvis.voice import speech as speech_module

                minutes = payload.get("minutes", 30)
                speech_module.use_laptop_voice(float(minutes) if isinstance(minutes, (int, float)) else 30)
                print(f"Jarvis: test mode {'on for ' + str(minutes) + ' minutes (laptop voice)' if minutes else 'off'}.")
                state = self.server.state.snapshot()
            elif route == "/api/approve":
                plan_id = payload.get("plan_id")
                if not isinstance(plan_id, str):
                    raise ValueError("Plan ID is required.")
                state = self.server.state.approve_plan(plan_id)
            elif route == "/api/confirm":
                if self._is_remote() and os.getenv("JARVIS_REMOTE_ALLOW_DELETE") != "1":
                    self._send_json(
                        403,
                        {"error": "Destructive actions can only be confirmed on the laptop itself."},
                    )
                    return
                plan_id = payload.get("plan_id")
                confirmation = payload.get("confirmation")
                if not isinstance(plan_id, str) or not isinstance(confirmation, str):
                    raise ValueError("Plan ID and exact confirmation text are required.")
                state = self.server.state.approve_plan(plan_id, confirmation)
            elif route == "/api/cancel":
                plan_id = payload.get("plan_id")
                if not isinstance(plan_id, str):
                    raise ValueError("Plan ID is required.")
                state = self.server.state.cancel_plan(plan_id)
            elif route == "/api/microphone/start":
                source = payload.get("source", "server")
                if not isinstance(source, str):
                    raise ValueError("Voice source must be text.")
                page = payload.get("page")
                if page is not None and not (isinstance(page, str) and 0 < len(page) <= 64):
                    raise ValueError("Page ID must be short text.")
                state = self.server.state.start_microphone(source, asleep=payload.get("asleep") is True, page=page)
            elif route == "/api/microphone/cancel":
                state = self.server.state.cancel_microphone()
            elif route == "/api/microphone/wake":
                state = self.server.state.wake()
            elif route == "/api/microphone/sleep":
                state = self.server.state.go_to_sleep()
            elif route == "/api/voiceprint/start":
                state = self.server.state.start_enrollment()
            elif route == "/api/voiceprint/cancel":
                state = self.server.state.cancel_enrollment()
            elif route == "/api/voiceprint/forget":
                state = self.server.state.forget_voice_print()
            elif route == "/api/speech/done":
                clip_id = payload.get("id")
                if not isinstance(clip_id, str):
                    raise ValueError("Reply ID is required.")
                self.server.state.clip_finished(clip_id)
                state = self.server.state.snapshot()
            else:
                self._send_json(404, {"error": "Not found."})
                return
        except (RuntimeError, ValueError) as error:
            self._send_json(409, {"error": str(error), "state": self.server.state.snapshot()})
            return
        self._send_json(200, state)


def main() -> None:
    from jarvis.core import logs

    logs.install()  # error and guest log files next to the main log
    host = "127.0.0.1"
    port = int(os.getenv("JARVIS_WEB_PORT", "8765"))
    server = JarvisHTTPServer((host, port), JarvisRequestHandler)
    url = f"http://{host}:{server.server_address[1]}/"
    print(f"Jarvis is ready at {url}. Press Ctrl+C to stop.")
    if server.access.enabled:
        print("Remote access is ON: tunnel addresses are accepted after a PIN login (JARVIS_REMOTE_PIN).")
    elif os.getenv("JARVIS_REMOTE_PIN"):
        print("Remote access is OFF: JARVIS_REMOTE_PIN must be at least 6 characters.")
    if os.getenv("JARVIS_NO_BROWSER") != "1":
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping Jarvis.")
    finally:
        try:
            server.state.close()
        finally:
            server.server_close()


if __name__ == "__main__":
    main()
