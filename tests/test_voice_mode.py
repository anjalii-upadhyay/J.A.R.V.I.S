# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L28-37 class FakePlanner
# L40-42 class FakeBrowserLoop
# L45-62 class FakeStream: A reply being spoken in pieces: records what was added, and whether it…
# L65-102 class FakeSpeaker: Records what Jarvis would say. After say() it counts as busy until the…
# L105-109 def wait_until
# L112-125 class Transcriber: Stands in for the microphone: the first call hears a sentence, later ca…
# L128-134 class StreamingPlanner: Like the real planner: hands the reply over in pieces while it is still…
# L137-140 class BrokenStreamingPlanner
# L143-188 class StreamedReplyTests
# L191-275 class FillerTests
# L278-285 class RecordingPlanner
# L288-307 class ScriptedMicrophone: Hears the given things in turn, "" meaning you stayed quiet. After the…
# L310-420 class TurnTakingTests
# L423-495 class SpokenReplyTests
# L498-604 class VoiceModeTests
# ==== END FILE MAP ====
import os
import threading
import time
import unittest
from unittest.mock import patch

from jarvis.voice.conversation import INVITE_REPLIES, NUDGES
from jarvis.web.server import JarvisState


class FakePlanner:
    def __init__(self, reply="Hi, I'm here.", actions=()):
        self.reply = reply
        self.actions = list(actions)

    def plan(self, _message):
        return {"reply": self.reply, "actions": self.actions}

    def add_action_results(self, _results):
        pass


class FakeBrowserLoop:
    def close(self):
        pass


class FakeStream:
    """A reply being spoken in pieces: records what was added, and whether it was finished."""

    def __init__(self):
        self.events = []

    def add(self, text):
        self.events.append(("add", text))

    def end_sentence(self):
        self.events.append(("end_sentence",))

    def finish(self):
        self.events.append(("finish",))

    @property
    def text(self):
        return "".join(event[1] for event in self.events if event[0] == "add")


class FakeSpeaker:
    """Records what Jarvis would say. After say() it counts as busy until the test says it has finished."""

    generation = 0

    def __init__(self):
        self.said = []
        self.streams = []
        self.prepared_played = 0
        self.prepared_groups = []
        self.auto_release = False  # True: Jarvis counts as finished speaking at once
        self.audio_count = 0
        self.busy = False
        self.stops = 0

    def say(self, text):
        self.said.append(text)
        self.busy = not self.auto_release

    def begin(self):
        stream = FakeStream()
        self.streams.append(stream)
        self.busy = not self.auto_release
        return stream

    def say_prepared(self, group="filler"):
        self.prepared_played += 1
        self.prepared_groups.append(group)
        return True

    def stop(self):
        self.stops += 1

    def is_busy(self):
        return self.busy

    def close(self):
        pass


def wait_until(condition, timeout=2.0):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    return condition()


class Transcriber:
    """Stands in for the microphone: the first call hears a sentence, later calls hear silence until stopped."""

    def __init__(self, first="hello there"):
        self.first = first
        self.calls = 0

    def __call__(self, stop_event, on_transcribing):
        self.calls += 1
        if self.calls == 1:
            on_transcribing()
            return self.first
        stop_event.wait(timeout=2)
        return ""


class StreamingPlanner(FakePlanner):
    """Like the real planner: hands the reply over in pieces while it is still being written."""

    def plan_streaming(self, _message, on_text):
        for piece in ("Paris, ", "darling. ", "Next question"):
            on_text(piece)
        return {"reply": "Paris, darling. Next question", "actions": self.actions}


class BrokenStreamingPlanner(FakePlanner):
    def plan_streaming(self, _message, on_text):
        on_text("Well, ")
        raise RuntimeError("Gemini fell over")


class StreamedReplyTests(unittest.TestCase):
    def test_the_reply_is_spoken_while_it_arrives_and_not_said_twice(self):
        speaker = FakeSpeaker()
        state = JarvisState(StreamingPlanner(), FakeBrowserLoop(), speaker)

        state.submit_message("Capital of France?")

        stream = speaker.streams[0]
        self.assertEqual(stream.text, "Paris, darling. Next question")
        self.assertEqual(stream.events[-1], ("finish",))
        self.assertEqual(speaker.said, [])
        self.assertIn({"speaker": "Jarvis", "text": "Paris, darling. Next question"}, state.snapshot()["messages"])

    def test_a_plan_adds_the_approval_reminder_as_its_own_sentence(self):
        speaker = FakeSpeaker()
        action = {"name": "calculator", "arguments": {"expression": "2 + 2"}, "destructive": False}
        state = JarvisState(StreamingPlanner(actions=[action]), FakeBrowserLoop(), speaker)

        state.submit_message("Calculate 2 + 2.")

        stream = speaker.streams[0]
        self.assertEqual(
            stream.events[-3:],
            [("end_sentence",), ("add", " Approve it on screen when you're ready."), ("finish",)],
        )

    def test_a_failure_part_way_still_ends_the_stream_and_apologises(self):
        speaker = FakeSpeaker()
        state = JarvisState(BrokenStreamingPlanner(), FakeBrowserLoop(), speaker)

        snapshot = state.submit_message("Hi")

        self.assertEqual(speaker.streams[0].events[-1], ("finish",))
        self.assertEqual(speaker.said, ["Sorry, I couldn't prepare a plan for that."])
        self.assertEqual(snapshot["status"], "speaking")  # the apology; the planner error is on screen

    def test_a_typed_message_still_cuts_off_the_previous_reply(self):
        speaker = FakeSpeaker()
        state = JarvisState(StreamingPlanner(), FakeBrowserLoop(), speaker)

        state.submit_message("First.")
        speaker.busy = False
        before = speaker.stops
        state.submit_message("Second.")

        self.assertGreater(speaker.stops, before)


class FillerTests(unittest.TestCase):
    def run_one_turn(self, *, answer_starts=False, **env):
        speaker = FakeSpeaker()

        class SlowPlanner(FakePlanner):
            def plan(self, message):
                if answer_starts:
                    speaker.audio_count += 1  # the answer's first words are already playing
                time.sleep(0.4)  # Gemini is slow today
                return super().plan(message)

        state = JarvisState(SlowPlanner(), FakeBrowserLoop(), speaker)
        calls = []

        def fake_transcribe(stop_event, on_transcribing):
            calls.append(1)
            if len(calls) > 1:
                stop_event.wait(timeout=2)
                return ""
            on_transcribing()  # you finished talking; Whisper is working
            return "Tell me something about France."

        with patch.dict(os.environ, {"JARVIS_FILLER_SECONDS": "0.05", **env}):
            with patch("jarvis.web.server.transcribe_microphone", side_effect=fake_transcribe):
                state.start_microphone()
                self.assertTrue(wait_until(lambda: speaker.said))  # the reply has been given
                state.cancel_microphone()
                wait_until(lambda: not state.snapshot()["voice_mode"])
        return speaker

    def test_a_short_reaction_plays_when_the_answer_is_slow(self):
        speaker = self.run_one_turn()

        self.assertEqual(speaker.prepared_played, 1)

    def test_no_reaction_when_the_answer_is_already_on_its_way(self):
        speaker = self.run_one_turn(answer_starts=True)

        self.assertEqual(speaker.prepared_played, 0)

    def test_the_reaction_can_be_turned_off(self):
        speaker = self.run_one_turn(JARVIS_FILLER_SECONDS="0")

        self.assertEqual(speaker.prepared_played, 0)

    def test_at_most_one_reaction_a_minute(self):
        """The owner heard "Hmm. Right." on almost every reply (D84): a second slow answer soon after gets none."""
        speaker = FakeSpeaker()
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), speaker)
        state.status = "thinking"
        stop = threading.Event()
        with patch.dict(os.environ, {"JARVIS_FILLER_SECONDS": "0.01"}):
            state._fill_silence(stop)
            self.assertTrue(wait_until(lambda: speaker.prepared_played == 1))
            state._fill_silence(stop)
            time.sleep(0.1)
        self.assertEqual(speaker.prepared_played, 1)

    def test_the_default_waits_for_a_real_pause_and_never_says_hmm(self):
        from jarvis.voice.speech import FILLERS
        from jarvis.voice.conversation import BACKCHANNELS

        speaker = FakeSpeaker()
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), speaker)
        state.status = "thinking"
        env = {key: value for key, value in os.environ.items() if key != "JARVIS_FILLER_SECONDS"}
        with patch.dict(os.environ, env, clear=True):
            state._fill_silence(threading.Event())
            time.sleep(0.5)  # an ordinary answer starts within about a second: no filler yet
        self.assertEqual(speaker.prepared_played, 0)
        self.assertFalse([phrase for phrase in FILLERS + BACKCHANNELS if phrase.startswith(("Hmm", "Right"))])

    def test_the_voice_loop_does_not_cut_off_what_jarvis_is_saying_when_it_submits(self):
        speaker = FakeSpeaker()
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), speaker)
        transcriber = Transcriber()

        with patch("jarvis.web.server.transcribe_microphone", side_effect=transcriber):
            state.start_microphone()
            self.assertTrue(wait_until(lambda: speaker.said))
            stops_after_reply = speaker.stops
            state.cancel_microphone()
            wait_until(lambda: not state.snapshot()["voice_mode"])

        self.assertEqual(stops_after_reply, 1)  # only start_microphone's own stop, none from submitting


class RecordingPlanner(FakePlanner):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.messages = []

    def plan(self, message):
        self.messages.append(message)
        return super().plan(message)


class ScriptedMicrophone:
    """Hears the given things in turn, "" meaning you stayed quiet. After the script it just waits to be stopped."""

    def __init__(self, *heard, pauses=0):
        self.heard = list(heard)
        self.pauses = pauses
        self.calls = []

    def __call__(self, stop_event, on_transcribing, **options):
        self.calls.append(options)
        if not self.heard:
            stop_event.wait(timeout=2)
            return ""
        text = self.heard.pop(0)
        for _ in range(self.pauses):
            if "on_pause" in options:
                options["on_pause"](5.0)
        if text:
            on_transcribing()
        return text


class TurnTakingTests(unittest.TestCase):
    def converse(self, *heard, planner=None, source="server", pauses=0, until=None, **env):
        self.speaker = FakeSpeaker()
        self.speaker.auto_release = True
        self.planner = planner or RecordingPlanner()
        self.microphone = ScriptedMicrophone(*heard, pauses=pauses)
        self.state = JarvisState(self.planner, FakeBrowserLoop(), self.speaker)
        with patch.dict(os.environ, {"JARVIS_CONTINUE_SECONDS": "0.1", **env}):
            with patch("jarvis.web.server.transcribe_microphone", side_effect=self.microphone):
                self.state.start_microphone(source)
                wait_until(lambda: len(self.microphone.calls) > len(heard) and until is None or (until and until()))
                time.sleep(0.05)
                self.state.cancel_microphone()
                wait_until(lambda: not self.state.snapshot()["voice_mode"])

    def jarvis_lines(self):
        return [m["text"] for m in self.state.snapshot()["messages"] if m["speaker"] == "Jarvis"]

    def test_a_finished_sentence_is_answered_straight_away(self):
        self.converse("What is the capital of France?")

        self.assertEqual(self.planner.messages, ["What is the capital of France?"])
        self.assertNotIn("start_timeout", self.microphone.calls[1])  # nothing was held, so no short wait

    def test_an_unfinished_sentence_is_held_and_joined_with_the_rest(self):
        self.converse("So I was thinking that we could", "build a small app that tells jokes.")

        self.assertEqual(self.planner.messages, ["So I was thinking that we could build a small app that tells jokes."])
        self.assertEqual(self.microphone.calls[1]["start_timeout"], 0.1)  # it only waited a moment for the rest
        self.assertEqual(self.speaker.said, ["Hi, I'm here."])  # one answer, to the whole sentence

    def test_a_long_story_in_several_parts_is_answered_once(self):
        self.converse("Well, first of all,", "I went to the shop and", "they didn't have it.")

        self.assertEqual(self.planner.messages, ["Well, first of all I went to the shop and they didn't have it."])

    def test_an_invitation_is_answered_with_go_ahead_without_asking_the_model(self):
        self.converse("Can I ask you something?")

        self.assertEqual(self.planner.messages, [])
        self.assertEqual(len(self.speaker.said), 1)
        self.assertIn(self.speaker.said[0], INVITE_REPLIES)
        self.assertIn({"speaker": "You (voice)", "text": "Can I ask you something?"}, self.state.snapshot()["messages"])

    def test_going_quiet_after_an_unfinished_sentence_gets_a_nudge_then_an_answer(self):
        self.converse("I was thinking about the", "", "")

        self.assertEqual(len(self.speaker.said), 2)
        self.assertIn(self.speaker.said[0], NUDGES)  # "Go ahead, I'm listening."
        self.assertEqual(self.planner.messages, ["I was thinking about the"])  # then it answers what it has

    def test_the_nudge_is_not_repeated_beyond_the_limit(self):
        self.converse("I was thinking about the", "", "", "", JARVIS_MAX_NUDGES="2", JARVIS_NUDGE_GAP_SECONDS="0")

        self.assertEqual(sum(1 for line in self.speaker.said if line in NUDGES), 2)

    def test_a_murmur_is_ignored_and_the_unfinished_sentence_kept(self):
        self.converse("I was thinking that we could", "Mm-hmm.", "build something fun.")

        self.assertEqual(self.planner.messages, ["I was thinking that we could build something fun."])

    def test_a_leaked_murmur_at_the_edge_of_a_question_is_removed(self):
        self.converse("Mm-hmm. What time is it?")

        self.assertEqual(self.planner.messages, ["What time is it?"])

    def test_a_lone_opening_word_then_silence_is_dropped_quietly(self):
        self.converse("I", "", "")

        self.assertEqual(self.speaker.said, [])
        self.assertEqual(self.planner.messages, [])

    def test_nudges_are_spaced_out(self):
        self.converse("I was thinking about the", "", "", "I mean we could try the", "", "", JARVIS_MAX_NUDGES="1")

        self.assertEqual(sum(1 for line in self.speaker.said if line in NUDGES), 1)  # the second one was too soon

    def test_silence_with_nothing_held_still_just_keeps_listening(self):
        self.converse("", "")

        self.assertEqual(self.speaker.said, [])
        self.assertEqual(self.planner.messages, [])

    def test_turn_taking_can_be_turned_off(self):
        self.converse("So I was thinking that we could and", JARVIS_TURN_TAKING="0")

        self.assertEqual(self.planner.messages, ["So I was thinking that we could and"])

    def test_a_pause_in_long_talking_makes_a_quiet_backchannel_on_a_phone(self):
        self.converse("Hello there, how are you today?", source="browser", pauses=1)

        self.assertIn("on_pause", self.microphone.calls[0])
        self.assertEqual(self.speaker.prepared_groups, ["backchannel"])

    def test_backchannels_are_not_repeated_too_quickly(self):
        self.converse("Hello there, how are you today?", source="browser", pauses=3)

        self.assertEqual(self.speaker.prepared_groups.count("backchannel"), 1)

    def test_backchannels_are_off_on_the_laptop_speaker_by_default(self):
        self.converse("Hello there, how are you today?", source="server", pauses=2)

        self.assertNotIn("on_pause", self.microphone.calls[0])
        self.assertEqual(self.speaker.prepared_groups, [])

    def test_backchannels_can_be_forced_on_or_off(self):
        self.converse("Hello there, how are you today?", source="server", pauses=1, JARVIS_BACKCHANNEL="always")
        self.assertEqual(self.speaker.prepared_groups, ["backchannel"])

        self.converse("Hello there, how are you today?", source="browser", pauses=1, JARVIS_BACKCHANNEL="off")
        self.assertEqual(self.speaker.prepared_groups, [])


class SpokenReplyTests(unittest.TestCase):
    def test_a_plain_reply_is_spoken(self):
        speaker = FakeSpeaker()
        state = JarvisState(FakePlanner("Four."), FakeBrowserLoop(), speaker)

        state.submit_message("What is two plus two?")

        self.assertEqual(speaker.said, ["Four."])

    def test_a_plan_is_spoken_with_a_reminder_to_approve_it_on_screen(self):
        speaker = FakeSpeaker()
        action = {"name": "calculator", "arguments": {"expression": "2 + 2"}, "destructive": False}
        state = JarvisState(FakePlanner("I'll calculate that", [action]), FakeBrowserLoop(), speaker)

        state.submit_message("Calculate 2 + 2.")

        self.assertEqual(speaker.said, ["I'll calculate that. Approve it on screen when you're ready."])

    def test_finishing_a_plan_is_spoken_with_a_short_result(self):
        speaker = FakeSpeaker()
        action = {"name": "calculator", "arguments": {"expression": "2 + 2"}, "destructive": False}
        state = JarvisState(FakePlanner("Sure.", [action]), FakeBrowserLoop(), speaker)
        pending = state.submit_message("Calculate 2 + 2.")

        with patch("jarvis.web.server.execute_action", return_value="2 + 2 = 4"):
            state.approve_plan(pending["pending_plan"]["id"])

        self.assertEqual(speaker.said[-1], "2 + 2 = 4")

    def test_a_result_saying_it_could_not_do_it_is_never_called_done(self):
        speaker = FakeSpeaker()
        action = {"name": "youtube_search", "arguments": {"query": "lofi"}, "destructive": False}
        state = JarvisState(FakePlanner("Sure.", [action]), FakeBrowserLoop(), speaker)
        pending = state.submit_message("Play lofi")
        failure = "I don't know which browser the owner prefers yet."

        with patch("jarvis.web.server.execute_action", return_value=failure):
            state.approve_plan(pending["pending_plan"]["id"])

        self.assertEqual(speaker.said[-1], failure)
        self.assertNotIn("Done", speaker.said[-1])

    def test_long_results_stay_on_screen_only(self):
        speaker = FakeSpeaker()
        action = {"name": "read_page", "arguments": {}, "destructive": False}
        state = JarvisState(FakePlanner("Sure.", [action]), FakeBrowserLoop(), speaker)
        pending = state.submit_message("Read the page.")

        with patch("jarvis.web.server.execute_action", return_value="page text " * 100):
            state.approve_plan(pending["pending_plan"]["id"])

        self.assertEqual(speaker.said[-1], "Done. The details are on screen.")

    def test_a_new_request_cuts_off_what_jarvis_was_saying(self):
        speaker = FakeSpeaker()
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), speaker)

        state.submit_message("First.")
        speaker.busy = False
        stops_before = speaker.stops
        state.submit_message("Second.")

        self.assertGreater(speaker.stops, stops_before)

    def test_status_is_speaking_while_the_voice_is_busy(self):
        speaker = FakeSpeaker()
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), speaker)

        state.submit_message("Hello.")

        self.assertEqual(state.snapshot()["status"], "speaking")
        speaker.busy = False
        self.assertEqual(state.snapshot()["status"], "online")


class VoiceModeTests(unittest.TestCase):
    def start(self, planner=None, transcriber=None):
        self.speaker = FakeSpeaker()
        self.transcriber = transcriber or Transcriber()
        self.state = JarvisState(planner or FakePlanner(), FakeBrowserLoop(), self.speaker)
        patcher = patch("jarvis.web.server.transcribe_microphone", side_effect=self.transcriber)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.stop)
        self.state.start_microphone()

    def stop(self):
        if self.state.microphone_event is not None:
            self.state.cancel_microphone()
            wait_until(lambda: not self.state.snapshot()["voice_mode"])

    def test_it_keeps_listening_after_each_reply_without_another_click(self):
        self.start()

        self.assertTrue(wait_until(lambda: self.transcriber.calls >= 1 and self.speaker.said))
        self.speaker.busy = False  # Jarvis has finished speaking
        self.assertTrue(wait_until(lambda: self.transcriber.calls >= 2))

        snapshot = self.state.snapshot()
        self.assertTrue(snapshot["voice_mode"])
        self.assertEqual(snapshot["status"], "listening")
        self.assertEqual(self.speaker.said, ["Hi, I'm here."])
        self.assertIn({"speaker": "You (voice)", "text": "hello there"}, snapshot["messages"])

    def test_it_does_not_listen_while_jarvis_is_still_speaking(self):
        self.start()

        self.assertTrue(wait_until(lambda: self.speaker.said))
        time.sleep(0.3)
        self.assertEqual(self.transcriber.calls, 1)  # busy, so no second recording yet
        self.speaker.busy = False
        self.assertTrue(wait_until(lambda: self.transcriber.calls >= 2))

    def test_it_keeps_listening_for_a_spoken_yes_or_no(self):
        """D107: a plan that may be approved by voice keeps the microphone open for the answer."""
        action = {"name": "calculator", "arguments": {"expression": "2 + 2"}, "destructive": False}
        self.start(planner=FakePlanner("Shall I?", [action]))

        self.assertTrue(wait_until(lambda: self.state.snapshot()["status"] == "awaiting_approval"))
        self.speaker.busy = False
        self.assertTrue(wait_until(lambda: self.transcriber.calls >= 2))

    def test_it_waits_for_a_plan_that_needs_the_screen(self):
        action = {"name": "wifi_off", "arguments": {}, "destructive": False}
        self.start(planner=FakePlanner("Sure.", [action]))

        self.assertTrue(wait_until(lambda: self.state.snapshot()["status"] == "awaiting_approval"))
        self.speaker.busy = False
        time.sleep(0.3)
        self.assertEqual(self.transcriber.calls, 1)  # Wi-Fi off must be approved on screen, so the mic stays closed

        self.state.cancel_plan(self.state.snapshot()["pending_plan"]["id"])
        self.speaker.busy = False
        self.assertTrue(wait_until(lambda: self.transcriber.calls >= 2))

    def test_stopping_ends_voice_mode_and_silences_jarvis(self):
        self.start()
        self.assertTrue(wait_until(lambda: self.speaker.said))
        self.speaker.busy = False
        self.assertTrue(wait_until(lambda: self.transcriber.calls >= 2))
        stops_before = self.speaker.stops

        self.state.cancel_microphone()

        self.assertTrue(wait_until(lambda: not self.state.snapshot()["voice_mode"]))
        self.assertGreater(self.speaker.stops, stops_before)
        snapshot = self.state.snapshot()
        self.assertEqual(snapshot["status"], "online")
        self.assertIn({"speaker": "Jarvis", "text": "Voice mode is off."}, snapshot["messages"])

    def test_it_pauses_after_a_quiet_spell(self):
        def silence(stop_event, on_transcribing):
            return ""

        with patch.dict(os.environ, {"JARVIS_VOICE_IDLE_SECONDS": "0"}):
            self.start(transcriber=silence)
            self.assertTrue(wait_until(lambda: not self.state.snapshot()["voice_mode"]))

        texts = [message["text"] for message in self.state.snapshot()["messages"]]
        self.assertTrue(any("Voice mode paused" in text for text in texts))

    def test_a_microphone_error_ends_voice_mode_and_says_why(self):
        def broken(stop_event, on_transcribing):
            raise RuntimeError("no microphone")

        self.start(transcriber=broken)

        self.assertTrue(wait_until(lambda: not self.state.snapshot()["voice_mode"]))
        texts = [message["text"] for message in self.state.snapshot()["messages"]]
        self.assertIn("Microphone error: no microphone", texts)

    def test_voice_mode_cannot_be_started_twice(self):
        self.start()

        with self.assertRaisesRegex(RuntimeError, "already on"):
            self.state.start_microphone()

    def test_cancelling_when_voice_mode_is_off_is_an_error(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())

        with self.assertRaisesRegex(RuntimeError, "not on"):
            state.cancel_microphone()


if __name__ == "__main__":
    unittest.main()
