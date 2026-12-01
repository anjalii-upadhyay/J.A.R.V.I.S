# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L52-55 def heard
# L58-60 def owner: A recording the voice print positively confirmed as the owner's.
# L63-75 class SleepyPlanner: Stands in for the language model, which decides when you are done for n…
# L78-87 class FixedPlanner: Always proposes the same plan, whatever was said.
# L90-93 def read_line: You reading enrollment line `index`, with the voice check the real gate…
# L96-142 class WakeWordPhraseTests
# L145-187 class SleepRequestTests
# L190 --- the web server ---
# L193-195 def _no_real_microphone
# L198-238 class ServerTestCase: A temporary JARVIS_HOME, no wake/voice settings from the machine, and g…
# L241-268 class ScriptedMicrophone: Hears the scripted things in turn ("" is silence; a callable is run fir…
# L271-286 class VoiceLoopTestCase
# L289-408 class WakeWordLoopTests
# L411-437 class WithoutWakeWordTests
# L440-501 class WakeAndSleepButtonTests
# L504-519 class TypedWhileListeningTests
# L522-544 class SnapshotTests
# L547-584 class CheckVoiceTests
# L587-695 class EnrollmentTests
# L698-718 class EnrollmentThroughTheVoiceLoopTests
# L721-843 class RegressionTests: Bugs the first version of the wake word had (found by these tests, fixe…
# L846-889 class SleepFlagTests: The language model decides when you are done for now ("sleep": true in…
# L892-956 class CallingJarvisWhileAsleepTests: Asleep, when the name did not come through but the voice print confirme…
# ==== END FILE MAP ====
"""Waking by name, going to sleep, and setting up the voice print, in conversation.py and the web server's voice loop.

The microphone, the planner, the speaker and the voice model are all fakes: nothing here records audio or loads a model.
"""

import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from jarvis.voice import voiceprint
from jarvis.voice.conversation import WAKE_REPLIES, is_sleep_request, wake_phrase
from jarvis.voice.microphone import Heard
from jarvis.voice.voiceprint import ENROLLMENT_SENTENCES, VoiceCheck, VoiceGate
from jarvis.web.server import JarvisState
from tests.test_voice_mode import FakeBrowserLoop, FakeSpeaker, RecordingPlanner, wait_until
from tests.test_voiceprint import FakeModel, axis, print_at, quiet, tone, toward

ACKS = ("Got it.", "Good.", "Nice.", "Next one.", "Okay.")
GOODBYE = "Good night. Say Hey Jarvis when you need me."
CALCULATE = {"name": "calculator", "arguments": {"expression": "2 + 2"}, "destructive": False}  # as validated


def heard(text: str, check: VoiceCheck | None = None) -> Heard:
    result = Heard(text)
    result.voice = check
    return result


def owner(text: str, score: float = 0.7) -> Heard:
    """A recording the voice print positively confirmed as the owner's."""
    return heard(text, VoiceCheck(True, score, 1.5))


class SleepyPlanner(RecordingPlanner):
    """Stands in for the language model, which decides when you are done for now: it answers the messages in
    `goodbyes` with "sleep": true (as Planner._finish passes it on) and everything else with a plain reply."""

    def __init__(self, *args, goodbyes=("go to sleep.", "that's all, thanks.", "jarvis, go to sleep."), **kwargs):
        super().__init__(*args, **kwargs)
        self.goodbyes = set(goodbyes)

    def plan(self, message):
        result = super().plan(message)
        if message.strip().lower() in self.goodbyes:
            return {"reply": GOODBYE, "actions": [], "sleep": True}
        return result


class FixedPlanner(RecordingPlanner):
    """Always proposes the same plan, whatever was said."""

    def __init__(self, proposed):
        super().__init__()
        self.proposed = proposed

    def plan(self, message):
        self.messages.append(message)
        return dict(self.proposed)


def read_line(index: int, seconds: float = 2.5, match: float = 0.95) -> Heard:
    """You reading enrollment line `index`, with the voice check the real gate would have attached."""
    embedding = toward(0, index + 1, match)
    return heard(ENROLLMENT_SENTENCES[index], VoiceCheck(True, None, seconds, embedding, "no voice print"))


class WakeWordPhraseTests(unittest.TestCase):
    def test_calling_jarvis_returns_what_followed_the_name(self):
        cases = {
            "Hey Jarvis": "",
            "Hey Jarvis.": "",
            "hey jarvis!": "",
            "Hey, Jarvis": "",
            "  Hey Jarvis  ": "",
            "Hello Jarvis": "",
            "OK Jarvis": "",
            "Wake up Jarvis": "",
            "Wake up, Jarvis.": "",
            "Jarvis": "",
            "Jarvis?": "",
            "Jarvis, what time is it?": "what time is it?",
            "Hey Jarvis, open YouTube": "open YouTube",
            "Hey Jarvis open YouTube.": "open YouTube.",
            "Okay Jarvis, play some music": "play some music",
        }
        for text, rest in cases.items():
            with self.subTest(text=text):
                self.assertEqual(wake_phrase(text), rest)

    def test_common_mishearings_of_the_name_count(self):
        for text in ("Hey Jervis", "Jervis, open YouTube", "Hey Javis", "Hey Jarvish.", "Garvis?"):
            with self.subTest(text=text):
                self.assertIsNotNone(wake_phrase(text))
        self.assertEqual(wake_phrase("Jervis, open YouTube"), "open YouTube")

    def test_travis_counts_only_right_after_hey_or_wake_up(self):
        self.assertEqual(wake_phrase("Hey Travis"), "")
        self.assertEqual(wake_phrase("Wake up Travis."), "")
        self.assertIsNone(wake_phrase("Travis is my friend"))
        self.assertIsNone(wake_phrase("Travis, open YouTube"))

    def test_mentioning_jarvis_is_not_calling_it(self):
        for text in (
            "I told Jarvis about it",
            "My friend said hey Jarvis",
            "What time is it?",
            "Hey there",
            "Hey, can you help?",
            "Jarvisville is far away",
            "",
        ):
            with self.subTest(text=text):
                self.assertIsNone(wake_phrase(text))


class SleepRequestTests(unittest.TestCase):
    def test_ways_of_saying_you_are_done(self):
        for text in (
            "go to sleep",
            "Go to sleep.",
            "You can go back to sleep",
            "please go to sleep",
            "Sleep now.",
            "stop listening",
            "That's all, thanks.",
            "that's all for now",
            "Thanks, that's all.",
            "Okay, that'll be all.",
            "Goodbye Jarvis",
            "Goodbye, Jarvis.",
            "bye",
            "Good night, Jarvis",
            "goodnight",
            "See you later Jarvis",
            "I'm done",
            "nothing else, thank you",
        ):
            with self.subTest(text=text):
                self.assertTrue(is_sleep_request(text))

    def test_sentences_that_only_contain_those_words_are_not_sleep_requests(self):
        for text in (
            "that's all I wanted to ask about the trip",
            "That's all I wanted.",
            "How do I get my kids to go to sleep?",
            "Go to sleep mode.",
            "Is that all?",
            "Say goodbye to the old version",
            "Okay",
            "",
        ):
            with self.subTest(text=text):
                self.assertFalse(is_sleep_request(text))

    def test_at_most_eight_words(self):
        self.assertTrue(is_sleep_request("Okay thanks, okay thanks, go to sleep"))  # 7 words
        self.assertTrue(is_sleep_request("that's all for now, thanks Jarvis, thank you"))  # 8 words
        self.assertFalse(is_sleep_request("Okay thanks, okay thanks, okay thanks, go to sleep"))  # 9 words


# --- the web server --------------------------------------------------------------------------------------------


def _no_real_microphone(stop_event, *_args, **_options):
    stop_event.wait(timeout=1)
    return ""


class ServerTestCase(unittest.TestCase):
    """A temporary JARVIS_HOME, no wake/voice settings from the machine, and guards so the real microphone or voice
    model can never be reached, even if a test fails half-way."""

    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        env = {key: value for key, value in os.environ.items() if not key.startswith(("JARVIS_VOICE", "JARVIS_WAKE"))}
        env.update(JARVIS_HOME=str(self.home), JARVIS_FILLER_SECONDS="0", JARVIS_CONTINUE_SECONDS="0.1")
        for patcher in (
            patch.dict(os.environ, env, clear=True),
            patch("jarvis.web.server.transcribe_microphone", side_effect=_no_real_microphone),
            patch.object(voiceprint, "VoiceModel", side_effect=AssertionError("the real voice model must not load")),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        # The fast intent model is never really asked; it "could not be asked" unless a test says otherwise.
        calling = patch("jarvis.web.server.calling_jarvis", return_value=None)
        self.calling_jarvis = calling.start()
        self.addCleanup(calling.stop)
        self.addCleanup(self._stop_voice_mode)  # runs first, while the guards are still in place
        self.state = None

    def _stop_voice_mode(self):
        if self.state is not None and self.state.microphone_event is not None:
            self.state.cancel_microphone()
            wait_until(lambda: not self.state.snapshot()["voice_mode"], timeout=5)

    def make_state(self, *, wake_word=True, voice_gate=None):
        self.speaker = FakeSpeaker()
        self.speaker.auto_release = True  # Jarvis finishes speaking at once
        self.planner = SleepyPlanner()
        self.state = JarvisState(self.planner, FakeBrowserLoop(), self.speaker)
        self.state.wake_word = wake_word
        self.state.voice_gate = voice_gate or VoiceGate(model_factory=FakeModel, load=False)
        return self.state

    def lines(self, who, snapshot=None):
        snapshot = snapshot or self.state.snapshot()
        return [message["text"] for message in snapshot["messages"] if message["speaker"] == who]


class ScriptedMicrophone:
    """Hears the scripted things in turn ("" is silence; a callable is run first and returns what was heard).
    Once the script is used up it signals `finished` and waits to be stopped."""

    def __init__(self, state, *script, hold_first=False):
        self.state = state
        self.script = list(script)
        self.calls = []
        self.statuses = []  # the status shown on screen while each recording was being transcribed
        self.finished = threading.Event()
        self.go = threading.Event()
        if not hold_first:
            self.go.set()

    def __call__(self, stop_event, on_transcribing, **options):
        self.calls.append(options)
        self.go.wait(timeout=3)
        if not self.script:
            self.finished.set()
            stop_event.wait(timeout=3)
            return ""
        item = self.script.pop(0)
        if callable(item):
            item = item(self.state)
        if item:
            on_transcribing()
            self.statuses.append(self.state.status)
        return item


class VoiceLoopTestCase(ServerTestCase):
    def listen(self, *script, asleep=True, wake_word=True, voice_gate=None, setup=None, **env):
        """Run voice mode through the script; returns the snapshot taken once everything scripted was heard."""
        state = self.make_state(wake_word=wake_word, voice_gate=voice_gate)
        self.microphone = ScriptedMicrophone(state, *script, hold_first=setup is not None)
        with patch.dict(os.environ, env), patch("jarvis.web.server.transcribe_microphone", side_effect=self.microphone):
            try:
                state.start_microphone("server", asleep=asleep)
                if setup is not None:
                    setup(state)
                    self.microphone.go.set()
                self.assertTrue(self.microphone.finished.wait(timeout=3), "voice mode ended before the script did")
                self.snap = state.snapshot()
            finally:
                self._stop_voice_mode()
        return self.snap


class WakeWordLoopTests(VoiceLoopTestCase):
    def test_starting_asleep_says_it_is_listening_for_its_name(self):
        snap = self.listen(asleep=True)

        self.assertTrue(snap["asleep"])
        self.assertTrue(snap["wake_word"])
        self.assertIn('Listening for my name. Say "Hey Jarvis" when you need me.', self.lines("Jarvis", snap))

    def test_starting_awake_with_the_wake_word_mentions_go_to_sleep(self):
        snap = self.listen(asleep=False)

        self.assertFalse(snap["asleep"])
        self.assertTrue(any('Say "go to sleep"' in line for line in self.lines("Jarvis", snap)))

    def test_asleep_it_ignores_speech_without_its_name_and_keeps_it_off_the_screen(self):
        snap = self.listen("I told Jarvis about it.", "Travis is my friend.", "What is the capital of France?")

        self.assertTrue(snap["asleep"])
        self.assertEqual(self.planner.messages, [])
        self.assertEqual(self.lines("You (voice)", snap), [])
        self.assertEqual(self.speaker.said, [])
        self.assertEqual(self.speaker.prepared_groups, [])
        self.assertEqual(self.microphone.statuses, ["listening"] * 3)  # never shown as "transcribing" while asleep

    def test_hey_jarvis_alone_wakes_it_with_the_prepared_reply(self):
        snap = self.listen("Hey Jarvis.")

        self.assertFalse(snap["asleep"])
        self.assertEqual(self.speaker.prepared_groups, ["wake"])
        self.assertEqual(self.speaker.said, [])  # the prepared "Yes?" played; nothing was synthesised
        self.assertEqual(self.planner.messages, [])
        self.assertEqual(self.lines("You (voice)", snap), ["Hey Jarvis."])

    def test_after_waking_the_next_sentence_is_answered(self):
        self.listen("Hey Jarvis", "What time is it?")

        self.assertEqual(self.planner.messages, ["What time is it?"])

    def test_a_request_after_the_name_wakes_it_and_goes_to_the_planner_whole(self):
        snap = self.listen("Hey Jarvis, open YouTube.")

        self.assertFalse(snap["asleep"])
        self.assertEqual(self.planner.messages, ["Hey Jarvis, open YouTube."])
        self.assertNotIn("wake", self.speaker.prepared_groups)  # no "Yes?" before answering the request
        self.assertEqual(self.lines("You (voice)", snap), ["Hey Jarvis, open YouTube."])

    def test_misheard_names_still_wake_it(self):
        for phrase in ("Hey Jervis.", "Wake up, Travis.", "Jarvis?"):
            with self.subTest(phrase=phrase):
                snap = self.listen(phrase)

                self.assertFalse(snap["asleep"])
                self.assertEqual(self.speaker.prepared_groups, ["wake"])

    def test_go_to_sleep_while_awake_puts_it_back_to_sleep(self):
        # The planner (the language model) decides it was a goodbye; its reply is the goodbye that is spoken.
        snap = self.listen("Go to sleep.", "What time is it?", asleep=False)

        self.assertTrue(snap["asleep"])
        self.assertTrue(snap["voice_mode"])
        self.assertEqual(self.planner.messages, ["Go to sleep."])  # what came after, while asleep, is not answered
        self.assertEqual(self.speaker.said, [GOODBYE])
        self.assertEqual(self.lines("You (voice)", snap), ["Go to sleep."])
        self.assertEqual(self.lines("Jarvis", snap)[-1], GOODBYE)

    def test_it_can_be_woken_again_after_going_to_sleep(self):
        self.listen("That's all, thanks.", "hello there", "Hey Jarvis", "What time is it?", asleep=False)

        self.assertEqual(self.planner.messages, ["That's all, thanks.", "What time is it?"])

    def test_with_the_wake_word_a_quiet_spell_sends_it_to_sleep_instead_of_ending_voice_mode(self):
        snap = self.listen("", "", asleep=False, JARVIS_VOICE_IDLE_SECONDS="0")

        self.assertTrue(snap["voice_mode"])
        self.assertTrue(snap["asleep"])
        self.assertIn('I\'ll go quiet now. Say "Hey Jarvis" when you need me.', self.lines("Jarvis", snap))
        self.assertFalse(any("Voice mode paused" in line for line in self.lines("Jarvis", snap)))
        self.assertEqual(self.speaker.said, [])  # it goes quiet without saying so out loud

    def test_asleep_a_quiet_spell_changes_nothing(self):
        snap = self.listen("", "", "", asleep=True, JARVIS_VOICE_IDLE_SECONDS="0")

        self.assertTrue(snap["voice_mode"])
        self.assertTrue(snap["asleep"])
        self.assertFalse(any("go quiet" in line for line in self.lines("Jarvis", snap)))

    def test_a_typed_message_is_answered_while_voice_mode_listens(self):
        results = []

        def type_while_listening(state):
            results.append(state.submit_message("Open YouTube"))
            return ""

        snap = self.listen(type_while_listening, asleep=False)

        self.assertEqual(self.planner.messages, ["Open YouTube"])
        self.assertEqual(len(results), 1)
        self.assertIn("Open YouTube", self.lines("You", snap))

    def test_with_a_voice_print_every_recording_is_checked(self):
        gate = VoiceGate(model_factory=FakeModel, voice_print=print_at(0), load=False)

        self.listen("What time is it?", asleep=False, voice_gate=gate)

        self.assertEqual(self.microphone.calls[0]["check_voice"], self.state._check_voice)

    def test_without_a_voice_print_recordings_are_not_checked(self):
        self.listen("What time is it?", asleep=False)

        self.assertNotIn("check_voice", self.microphone.calls[0])

    def test_a_recording_the_voice_check_rejected_is_ignored(self):
        gate = VoiceGate(model_factory=FakeModel, voice_print=print_at(0), load=False)
        someone_else = heard("", VoiceCheck(False, 0.1, 2.0, axis(1), "not your voice"))

        snap = self.listen(someone_else, asleep=False, voice_gate=gate)

        self.assertEqual(self.planner.messages, [])
        self.assertEqual(self.lines("You (voice)", snap), [])
        self.assertEqual(self.speaker.said, [])


class WithoutWakeWordTests(VoiceLoopTestCase):
    def test_starting_asleep_is_ignored_when_waking_by_name_is_off(self):
        snap = self.listen("What time is it?", asleep=True, wake_word=False)

        self.assertFalse(snap["asleep"])
        self.assertEqual(self.planner.messages, ["What time is it?"])
        self.assertIn("Voice mode is on. I'll keep listening after every reply. Press Stop to end it.", self.lines("Jarvis", snap))

    def test_go_to_sleep_is_just_a_request_when_waking_by_name_is_off(self):
        snap = self.listen("Go to sleep.", asleep=False, wake_word=False)

        self.assertFalse(snap["asleep"])
        self.assertEqual(self.planner.messages, ["Go to sleep."])

    def test_a_quiet_spell_still_ends_voice_mode(self):
        state = self.make_state(wake_word=False)
        microphone = ScriptedMicrophone(state, "")

        with patch.dict(os.environ, {"JARVIS_VOICE_IDLE_SECONDS": "0"}):
            with patch("jarvis.web.server.transcribe_microphone", side_effect=microphone):
                try:
                    state.start_microphone("server")
                    self.assertTrue(wait_until(lambda: not state.snapshot()["voice_mode"]))
                finally:
                    self._stop_voice_mode()

        self.assertIn("Voice mode paused after a quiet spell. Press Voice to start it again.", self.lines("Jarvis"))


class WakeAndSleepButtonTests(ServerTestCase):
    def sleeping_state(self):
        state = self.make_state(wake_word=True)
        state.voice_mode = True
        state.asleep = True
        return state

    def test_wake_is_the_same_as_saying_hey_jarvis(self):
        state = self.sleeping_state()

        snap = state.wake()

        self.assertFalse(snap["asleep"])
        self.assertEqual(self.speaker.prepared_groups, ["wake"])
        self.assertEqual(self.lines("You (voice)", snap), ["Hey Jarvis"])

    def test_wake_when_already_awake_does_nothing(self):
        state = self.sleeping_state()
        state.asleep = False

        state.wake()

        self.assertEqual(self.speaker.prepared_groups, [])
        self.assertEqual(self.speaker.said, [])

    def test_wake_says_a_reply_when_no_prepared_audio_is_ready(self):
        state = self.sleeping_state()
        self.speaker.say_prepared = lambda group="filler": False

        state.wake()

        self.assertEqual(len(self.speaker.said), 1)
        self.assertIn(self.speaker.said[0], WAKE_REPLIES)

    def test_wake_needs_voice_mode(self):
        state = self.make_state()

        with self.assertRaisesRegex(RuntimeError, "not on"):
            state.wake()

    def test_go_to_sleep_stops_talking_and_waits_for_the_name(self):
        state = self.sleeping_state()
        state.asleep = False
        stops = self.speaker.stops

        snap = state.go_to_sleep()
        state.go_to_sleep()  # pressing it again adds nothing

        self.assertTrue(snap["asleep"])
        self.assertGreater(self.speaker.stops, stops)
        self.assertEqual(self.speaker.said, [])
        self.assertEqual(self.lines("Jarvis").count('Sleeping. Say "Hey Jarvis" to wake me.'), 1)

    def test_go_to_sleep_needs_voice_mode_and_the_wake_word(self):
        state = self.make_state(wake_word=True)
        with self.assertRaisesRegex(RuntimeError, "not on"):
            state.go_to_sleep()

        state.voice_mode = True
        state.wake_word = False
        with self.assertRaisesRegex(RuntimeError, "JARVIS_WAKE_WORD"):
            state.go_to_sleep()


class TypedWhileListeningTests(ServerTestCase):
    def test_typing_is_allowed_while_voice_mode_waits_for_speech(self):
        state = self.make_state()
        state.voice_mode = True
        state.status = "listening"

        state.submit_message("Open YouTube")

        self.assertEqual(self.planner.messages, ["Open YouTube"])

    def test_listening_outside_voice_mode_still_counts_as_busy(self):
        state = self.make_state()
        state.status = "listening"

        with self.assertRaisesRegex(RuntimeError, "busy"):
            state.submit_message("Open YouTube")


class SnapshotTests(ServerTestCase):
    def test_new_keys_have_quiet_defaults(self):
        snap = self.make_state(wake_word=False).snapshot()

        self.assertFalse(snap["wake_word"])
        self.assertFalse(snap["asleep"])
        self.assertIsNone(snap["enrollment"])
        self.assertEqual(snap["voice_print"], {"enrolled": False, "active": False, "last": None})

    def test_asleep_is_only_reported_while_voice_mode_is_on(self):
        state = self.make_state()
        state.asleep = True

        self.assertFalse(state.snapshot()["asleep"])
        state.voice_mode = True
        self.assertTrue(state.snapshot()["asleep"])

    def test_voice_print_status_is_reported(self):
        state = self.make_state(voice_gate=VoiceGate(model_factory=FakeModel, voice_print=print_at(0), load=False))

        self.assertEqual(state.snapshot()["voice_print"], {"enrolled": True, "active": True, "last": None})
        with patch.dict(os.environ, {"JARVIS_VOICE_PRINT": "off"}):
            self.assertEqual(state.snapshot()["voice_print"]["active"], False)


class CheckVoiceTests(ServerTestCase):
    def state_with_print(self, vector):
        return self.make_state(voice_gate=VoiceGate(model_factory=lambda: FakeModel(vector), voice_print=print_at(0), load=False))

    def test_a_judged_recording_is_recorded_as_the_last_voice(self):
        state = self.state_with_print(toward(0, 1, 0.8))

        check = state._check_voice(tone(2.0))

        self.assertTrue(check.accepted)
        self.assertEqual(state.last_voice, {"score": 0.8, "accepted": True, "seconds": 2.0})
        self.assertEqual(state.snapshot()["voice_print"]["last"], state.last_voice)

    def test_a_rejected_voice_is_recorded_too(self):
        state = self.state_with_print(axis(1))

        with quiet():
            check = state._check_voice(tone(2.0))

        self.assertFalse(check.accepted)
        self.assertEqual(state.last_voice, {"score": 0.0, "accepted": False, "seconds": 2.0})

    def test_a_recording_too_short_to_judge_leaves_the_last_voice_alone(self):
        state = self.state_with_print(axis(1))

        state._check_voice(tone(0.2))

        self.assertIsNone(state.last_voice)

    def test_while_enrolling_everything_is_kept_with_its_embedding(self):
        state = self.state_with_print(axis(1))  # does not match the old print, but you are setting up a new one
        state.enrollment = {"index": 0, "embeddings": []}

        check = state._check_voice(tone(2.0))

        self.assertTrue(check.accepted)
        self.assertIsNotNone(check.embedding)
        self.assertIsNone(state.last_voice)


class EnrollmentTests(ServerTestCase):
    def enrolling_state(self):
        state = self.make_state()
        state.voice_mode = True
        state.asleep = True
        state.start_enrollment()
        return state

    def test_enrollment_needs_voice_mode(self):
        with self.assertRaisesRegex(RuntimeError, "Turn voice on first"):
            self.make_state().start_enrollment()

    def test_starting_wakes_jarvis_and_shows_the_first_line(self):
        state = self.enrolling_state()

        snap = state.snapshot()

        self.assertFalse(snap["asleep"])
        self.assertEqual(snap["enrollment"], {"index": 0, "total": len(ENROLLMENT_SENTENCES), "sentence": ENROLLMENT_SENTENCES[0], "style": "normal"})
        self.assertEqual(len(self.speaker.said), 1)
        self.assertIn("Read each line on the screen. First, your normal voice", self.speaker.said[0])

    def test_a_long_enough_line_moves_on_to_the_next(self):
        state = self.enrolling_state()

        state._enrollment_turn(read_line(0))

        self.assertEqual(state.snapshot()["enrollment"]["index"], 1)
        self.assertEqual(state.snapshot()["enrollment"]["sentence"], ENROLLMENT_SENTENCES[1])
        self.assertIn(self.speaker.said[-1], ACKS)

    def test_exactly_the_minimum_amount_of_speech_is_enough(self):
        state = self.enrolling_state()

        state._enrollment_turn(read_line(0, seconds=voiceprint.MIN_ENROLLMENT_SECONDS))

        self.assertEqual(state.enrollment["index"], 1)

    def test_short_or_unjudged_lines_are_read_again(self):
        state = self.enrolling_state()
        attempts = (
            read_line(0, seconds=1.0),  # under 1.2 s of speech
            heard(ENROLLMENT_SENTENCES[0], VoiceCheck(True, None, 0.3, reason="too short to judge")),  # no embedding
            heard(ENROLLMENT_SENTENCES[0]),  # no voice check at all
        )

        for attempt in attempts:
            state._enrollment_turn(attempt)

        self.assertEqual(state.enrollment["index"], 0)
        self.assertEqual(state.enrollment["embeddings"], [])
        self.assertEqual(self.speaker.said[-3:], ["That was a bit short. Read the whole line, please."] * 3)

    def test_saying_cancel_stops_without_saving(self):
        state = self.enrolling_state()
        state._enrollment_turn(read_line(0))

        state._enrollment_turn(heard("Cancel.", VoiceCheck(True, None, 0.6, axis(0))))

        self.assertIsNone(state.enrollment)
        self.assertIn("Voice print setup cancelled. Nothing was changed.", self.lines("Jarvis"))
        self.assertEqual(self.speaker.said[-1], "Okay, cancelled.")
        self.assertFalse((self.home / "voiceprint.json").exists())
        self.assertIsNone(state.voice_gate.voice_print)

    def test_a_voice_model_that_will_not_load_ends_the_setup(self):
        state = self.enrolling_state()

        state._enrollment_turn(heard(ENROLLMENT_SENTENCES[0], VoiceCheck(True, None, 2.5, reason="voice check unavailable")))

        self.assertIsNone(state.enrollment)
        self.assertEqual(self.speaker.said[-1], "Sorry, my voice model didn't load.")

    def test_the_cancel_button(self):
        state = self.enrolling_state()

        state.cancel_enrollment()

        self.assertIsNone(state.snapshot()["enrollment"])
        with self.assertRaisesRegex(RuntimeError, "No voice print"):
            state.cancel_enrollment()

    def test_noisy_lines_still_make_a_print_with_a_gentler_threshold(self):
        state = self.enrolling_state()

        with quiet():
            for index in range(len(ENROLLMENT_SENTENCES)):
                state._enrollment_turn(read_line(index, match=0.55))

        voice_print = state.voice_gate.voice_print
        self.assertLess(voice_print.threshold, voiceprint.DEFAULT_THRESHOLD)
        self.assertLess(voice_print.threshold, voice_print.calibration["owner_low"])  # every training line passes
        self.assertEqual(len(voice_print.trained), len(ENROLLMENT_SENTENCES))
        self.assertTrue(any("so the bar is" in line for line in self.lines("Jarvis")))
        self.assertTrue(any(line.startswith("Now LOUD") for line in self.lines("Jarvis")))  # told when the way changes

    def test_forgetting_the_voice_print(self):
        state = self.make_state(voice_gate=VoiceGate(model_factory=FakeModel, voice_print=print_at(0), load=False))
        voiceprint.save_print(print_at(0))
        state.last_voice = {"score": 0.8, "accepted": True, "seconds": 2.0}

        snap = state.forget_voice_print()

        self.assertFalse((self.home / "voiceprint.json").exists())
        self.assertIsNone(state.voice_gate.voice_print)
        self.assertEqual(snap["voice_print"], {"enrolled": False, "active": False, "last": None})
        self.assertIn("Voice print deleted. I'll listen to anyone again.", self.lines("Jarvis"))
        state.forget_voice_print()
        self.assertIn("There was no voice print to delete.", self.lines("Jarvis"))


class EnrollmentThroughTheVoiceLoopTests(VoiceLoopTestCase):
    def test_reading_every_line_saves_a_voice_print_that_is_then_used(self):
        script = [read_line(0), read_line(1), read_line(2, seconds=0.9)]  # the third one is too short: read again
        script += [read_line(index) for index in range(2, len(ENROLLMENT_SENTENCES))]

        with quiet():
            snap = self.listen(*script, asleep=False, setup=lambda state: state.start_enrollment())

        saved = voiceprint.load_print()
        self.assertIsNotNone(saved)
        self.assertTrue((self.home / "voiceprint.json").exists())
        self.assertGreater(voiceprint.similarity(saved.centroid, axis(0)), 0.9)
        self.assertIsNotNone(self.state.voice_gate.voice_print)
        self.assertIsNone(snap["enrollment"])
        self.assertEqual(snap["voice_print"]["enrolled"], True)
        self.assertEqual(snap["voice_print"]["active"], True)
        self.assertEqual(self.speaker.said[-1], "Done. I know your voice now.")
        self.assertIn("That was a bit short. Read the whole line, please.", self.speaker.said)
        # The lines include "Hey Jarvis, open YouTube ..." but nothing read for the voice print reaches the planner.
        self.assertEqual(self.planner.messages, [])
        self.assertIn("check_voice", self.microphone.calls[1])  # later recordings carry their voice embedding


class RegressionTests(VoiceLoopTestCase):
    """Bugs the first version of the wake word had (found by these tests, fixed on 2026-11-25)."""

    def test_a_murmur_before_the_name_still_wakes_it(self):
        snap = self.listen("Um, hey Jarvis.", asleep=True)

        self.assertFalse(snap["asleep"])
        self.assertEqual(self.planner.messages, [])

    def test_misheard_names_after_a_greeting_still_wake_it(self):
        from jarvis.voice.conversation import wake_phrase

        for heard in ("Hey, Jaris!", "A Jarvis.", "Okay, hey Jarvis.", "Hey Jar vis, open YouTube", "Hi Davis"):
            self.assertIsNotNone(wake_phrase(heard), heard)
        for heard in ("A Davis report is due", "I need a service", "Hey, how are you?", "Hello, Charles", "Okay, thanks."):
            self.assertIsNone(wake_phrase(heard), heard)

    def test_what_is_heard_while_asleep_is_shown_on_the_microphone_line_only(self):
        snap = self.listen("I was talking about lunch.", asleep=True)

        self.assertTrue(snap["asleep"])
        self.assertEqual(snap["heard_asleep"], "I was talking about lunch.")
        self.assertNotIn("I was talking about lunch.", [message["text"] for message in snap["messages"]])

    def test_a_newer_page_takes_over_voice_and_the_old_page_is_ignored(self):
        # Live bug (21:24): a refresh left voice mode owned by the vanished page; the new page was refused and went deaf.
        import threading

        state = self.make_state()
        state.wake_word = True
        state.microphone_event = threading.Event()
        state.voice_mode, state.voice_source, state.voice_page, state.status = True, "browser", "old-page", "listening"

        snap = state.start_microphone("browser", asleep=True, page="new-page")

        self.assertEqual(snap["voice_page"], "new-page")
        self.assertEqual(state.browser_audio(bytes(4096), "old-page"), {"listening": False})
        self.assertEqual(state.browser_audio(bytes(4096), "new-page"), {"listening": True})
        with self.assertRaisesRegex(RuntimeError, "already on"):
            state.start_microphone("server")

    def test_how_the_name_is_heard_in_your_voice_is_learned_from_the_setup_lines(self):
        # Live (21:31): the owner's "Hey Jarvis, can you hear me?" was transcribed "Hey, darling, can you hear me?".
        from jarvis.voice.conversation import heard_name, wake_phrase

        line = "Hey Jarvis, open YouTube in my Chrome profile."
        self.assertEqual(heard_name("Hey, darling, open YouTube in my Chrome profile.", line), "darling")
        self.assertIsNone(heard_name("Hey Jarvis, open YouTube in my Chrome profile.", line))  # nothing to learn
        self.assertIsNone(heard_name("Hate darling open YouTube", line))  # garbled: learn nothing
        self.assertEqual(heard_name("Darling, what is the weather like?", "Jarvis, what is the weather like?"), "darling")
        self.assertEqual(wake_phrase("Hey, darling, can you hear me?", frozenset({"darling"})), "can you hear me?")
        self.assertIsNone(wake_phrase("Hey, darling, can you hear me?"))

    def test_the_recognizer_is_told_to_expect_the_name_only_while_asleep(self):
        self.listen("Hey Jarvis.", "What time is it?", asleep=True)

        hints = [call.get("hotwords") for call in self.microphone.calls]
        self.assertEqual(hints[0], "Jarvis")  # asleep
        self.assertIsNone(hints[1])  # awake: the owner's vocabulary hint is switched off in tests (D81)

    def test_your_verified_voice_saying_wake_up_wakes_it_even_with_a_garbled_name(self):
        # Live (22:10): the owner's "Jarvis, wake up" came out as "Dyrus wake up." and "He's always wake up."
        from jarvis.voice.microphone import Heard
        from jarvis.voice.voiceprint import VoiceCheck

        def owner(text, score):
            heard = Heard(text)
            heard.voice = VoiceCheck(True, score, 1.4)
            return heard

        self.calling_jarvis.return_value = (True, False)  # the intent model: called, nothing asked

        snap = self.listen(owner("Dyrus wake up.", 0.6), asleep=True)
        self.assertFalse(snap["asleep"])
        self.calling_jarvis.assert_called_once_with("Dyrus wake up.")

    def test_an_unverified_wake_up_without_the_name_does_not_wake_it(self):
        self.calling_jarvis.return_value = (True, False)

        snap = self.listen("Dyrus wake up.", asleep=True)  # no voice print check behind it
        self.assertTrue(snap["asleep"])
        self.calling_jarvis.assert_not_called()

    def test_a_one_word_request_after_the_name_is_not_dropped(self):
        self.listen("Jarvis, stop.", asleep=True)

        self.assertEqual(self.planner.messages, ["Jarvis, stop."])

    def test_jarvis_go_to_sleep_puts_it_to_sleep(self):
        # "Jarvis, go to sleep" goes to the planner whole; the language model understands it as a goodbye.
        snap = self.listen("Jarvis, go to sleep.", asleep=False)

        self.assertEqual(self.planner.messages, ["Jarvis, go to sleep."])
        self.assertTrue(snap["asleep"])
        self.assertEqual(self.speaker.said, [GOODBYE])

    def test_pressing_wake_restarts_the_quiet_spell_timer(self):
        # Saying "Hey Jarvis" resets the idle timer, but the Wake button (documented as "the same as saying Hey
        # Jarvis") does not: after a long sleep, the first silent listen after pressing Wake sends it straight back.
        def asleep_for_a_while(_state):
            time.sleep(0.45)  # longer than the 0.3 s idle limit below
            return ""

        def press_wake_then_say_nothing_yet(state):
            state.wake()
            return ""

        snap = self.listen(
            asleep_for_a_while, press_wake_then_say_nothing_yet, asleep=True, JARVIS_VOICE_IDLE_SECONDS="0.3"
        )

        self.assertFalse(snap["asleep"])

    def test_typing_while_a_recording_is_transcribed_is_refused(self):
        # submit_message only refuses "thinking", "executing" and "listening" outside voice mode; "transcribing" is
        # never refused. A message typed while Whisper works makes the voice turn that follows fail with
        # "I couldn't use that: Jarvis is busy", or both get answered, depending on timing.
        state = self.make_state()
        state.voice_mode = True
        state.status = "transcribing"

        with self.assertRaisesRegex(RuntimeError, "busy"):
            state.submit_message("Open YouTube")


class SleepFlagTests(ServerTestCase):
    """The language model decides when you are done for now ("sleep": true in its plan). The server obeys it only
    with voice mode and waking by name both on, and only for a plain reply (never a plan with actions)."""

    def submit(self, proposed, *, voice_mode=True, wake_word=True):
        state = self.make_state(wake_word=wake_word)
        state.planner = FixedPlanner(proposed)
        state.voice_mode = voice_mode
        return state.submit_message("Good night, Jarvis.", speaker="You (voice)")

    def test_the_planners_sleep_flag_puts_it_to_sleep_after_saying_goodbye(self):
        snap = self.submit({"reply": GOODBYE, "actions": [], "sleep": True})

        self.assertTrue(self.state.asleep)
        self.assertTrue(snap["asleep"])
        self.assertEqual(snap["status"], "online")
        self.assertEqual(self.lines("Jarvis", snap)[-1], GOODBYE)  # the reply is the goodbye, shown and spoken
        self.assertEqual(self.speaker.said, [GOODBYE])

    def test_the_flag_is_ignored_when_waking_by_name_is_off(self):
        self.submit({"reply": GOODBYE, "actions": [], "sleep": True}, wake_word=False)

        self.assertFalse(self.state.asleep)
        self.assertEqual(self.speaker.said, [GOODBYE])

    def test_the_flag_is_ignored_outside_voice_mode(self):
        self.submit({"reply": GOODBYE, "actions": [], "sleep": True}, voice_mode=False)

        self.assertFalse(self.state.asleep)

    def test_a_reply_without_the_flag_keeps_it_awake(self):
        for extra in ({}, {"sleep": False}, {"sleep": "true"}):
            with self.subTest(extra=extra):
                snap = self.submit({"reply": "Sleep well later, then.", "actions": [], **extra})

                self.assertFalse(self.state.asleep)
                self.assertFalse(snap["asleep"])

    def test_a_plan_with_actions_never_puts_it_to_sleep(self):
        snap = self.submit({"reply": "Calculating, then good night.", "actions": [CALCULATE], "sleep": True})

        self.assertFalse(self.state.asleep)
        self.assertEqual(snap["status"], "awaiting_approval")
        self.assertIsNotNone(self.state.pending_plan)


class CallingJarvisWhileAsleepTests(VoiceLoopTestCase):
    """Asleep, when the name did not come through but the voice print confirmed it is you, the fast intent model
    (jarvis.web.server.calling_jarvis, patched here) judges whether you meant Jarvis."""

    def test_called_with_nothing_else_wakes_it_with_the_prepared_reply(self):
        self.calling_jarvis.return_value = (True, False)

        snap = self.listen(owner("Dyrus wake up."))

        self.calling_jarvis.assert_called_once_with("Dyrus wake up.")
        self.assertFalse(snap["asleep"])
        self.assertEqual(self.speaker.prepared_groups, ["wake"])
        self.assertEqual(self.planner.messages, [])
        self.assertEqual(self.lines("You (voice)", snap), ["Dyrus wake up."])

    def test_called_with_a_request_wakes_it_and_sends_the_whole_sentence_to_the_planner(self):
        self.calling_jarvis.return_value = (True, True)

        snap = self.listen(owner("Dyrus, what time is it?"))

        self.assertFalse(snap["asleep"])
        self.assertEqual(self.planner.messages, ["Dyrus, what time is it?"])
        self.assertNotIn("wake", self.speaker.prepared_groups)  # no "Yes?" before answering the request

    def test_not_called_leaves_it_asleep(self):
        self.calling_jarvis.return_value = (False, False)

        snap = self.listen(owner("I'll call Davis about lunch."))

        self.calling_jarvis.assert_called_once()
        self.assertTrue(snap["asleep"])
        self.assertEqual(snap["heard_asleep"], "I'll call Davis about lunch.")
        self.assertEqual(self.planner.messages, [])
        self.assertEqual(self.speaker.prepared_groups, [])
        self.assertEqual(self.speaker.said, [])

    def test_when_the_model_cannot_be_asked_it_stays_asleep(self):
        self.calling_jarvis.return_value = None

        snap = self.listen(owner("Dyrus wake up."))

        self.calling_jarvis.assert_called_once()
        self.assertTrue(snap["asleep"])
        self.assertEqual(self.planner.messages, [])

    def test_recordings_the_voice_print_did_not_confirm_never_reach_the_model(self):
        self.calling_jarvis.return_value = (True, True)

        snap = self.listen(
            "Dyrus wake up.",  # no voice check at all
            heard("Dyrus wake up.", VoiceCheck(True, None, 1.0, reason="no voice print")),  # let through, not compared
            heard("Dyrus wake up.", VoiceCheck(False, 0.2, 1.5)),  # judged not to be you
        )

        self.calling_jarvis.assert_not_called()
        self.assertTrue(snap["asleep"])
        self.assertEqual(self.planner.messages, [])

    def test_the_model_is_not_asked_when_the_name_came_through_or_while_awake(self):
        self.calling_jarvis.return_value = (False, False)

        self.listen(owner("Hey Jarvis."), owner("What time is it?"))

        self.calling_jarvis.assert_not_called()
        self.assertEqual(self.planner.messages, ["What time is it?"])


if __name__ == "__main__":
    unittest.main()
