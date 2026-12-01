# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L24-30 class FakeStream
# L33-40 class FakeVAD
# L43-45 class EmptyStream
# L48-57 class RealVADTests
# L60-284 class SpeechTurnDetectorTests
# ==== END FILE MAP ====
import asyncio
import queue
import threading
import unittest

from jarvis.voice.microphone import (
    CHUNK_SIZE,
    FRAME_SECONDS,
    PRE_ROLL_FRAMES,
    SpeechTurnDetector,
    _chat_vad,
    _record_until_silence,
)
from pipecat.audio.vad.vad_analyzer import VADState


class FakeStream:
    def __init__(self):
        self.read_count = 0

    def get_nowait(self):
        self.read_count += 1
        return bytes([self.read_count])


class FakeVAD:
    def __init__(self, states):
        self.states = iter(states)
        self.analyzed = []

    async def analyze_audio(self, frame):
        self.analyzed.append(frame)
        return next(self.states)


class EmptyStream:
    def get_nowait(self):
        raise queue.Empty


class RealVADTests(unittest.TestCase):
    def test_chat_vad_analyzes_audio_without_a_pipecat_transport(self):
        # The other tests use a fake VAD, which hid a crash: the real analyzer was never given its sample rate.
        vad = _chat_vad()
        try:
            state = asyncio.run(vad.analyze_audio(bytes(CHUNK_SIZE * 2)))
        finally:
            asyncio.run(vad.cleanup())

        self.assertEqual(state, VADState.QUIET)


class SpeechTurnDetectorTests(unittest.TestCase):
    def test_quiet_ends_a_turn_only_after_speech_started(self):
        detector = SpeechTurnDetector()

        self.assertFalse(detector.observe(VADState.QUIET))
        self.assertFalse(detector.observe(VADState.STARTING))
        self.assertFalse(detector.observe(VADState.SPEAKING))
        self.assertFalse(detector.observe(VADState.STOPPING))
        self.assertTrue(detector.observe(VADState.QUIET))

    def test_recording_captures_audio_through_end_of_speech_pause(self):
        states = [
            VADState.QUIET,
            VADState.STARTING,
            VADState.SPEAKING,
            VADState.STOPPING,
            VADState.QUIET,
            VADState.QUIET,
        ]
        stream = FakeStream()
        vad = FakeVAD(states)

        frames = asyncio.run(
            _record_until_silence(
                stream,
                threading.Event(),
                vad,
                start_timeout=10,
                max_duration=60,
            )
        )

        self.assertEqual(len(frames), 5)
        self.assertEqual(vad.analyzed, frames)

    def test_recording_stops_waiting_after_speech_start_timeout(self):
        stream = EmptyStream()
        vad = FakeVAD([VADState.QUIET] * 100)

        times = iter([0, 0.1, 0.16])
        frames = asyncio.run(
            _record_until_silence(
                stream,
                threading.Event(),
                vad,
                start_timeout=0.15,
                max_duration=60,
                clock=lambda: next(times),
            )
        )

        self.assertEqual(len(frames), 0)

    def test_recording_max_duration_applies_even_when_no_audio_frames_arrive(self):
        stream = EmptyStream()
        vad = FakeVAD([])
        times = iter([0, 0.4, 0.8, 1.1])

        frames = asyncio.run(
            _record_until_silence(
                stream,
                threading.Event(),
                vad,
                start_timeout=10,
                max_duration=1,
                clock=lambda: next(times),
            )
        )

        self.assertEqual(frames, [])

    def test_recording_has_a_maximum_duration(self):
        stream = FakeStream()
        vad = FakeVAD([VADState.SPEAKING] * 100)

        times = iter([0, 0.4, 0.8, 1.1])
        frames = asyncio.run(
            _record_until_silence(
                stream,
                threading.Event(),
                vad,
                start_timeout=10,
                max_duration=1,
                clock=lambda: next(times),
            )
        )

        self.assertEqual(len(frames), 2)

    def test_silence_with_no_speech_is_never_returned_for_transcription(self):
        # Whisper invents words such as "Thank you." for silence, so recordings without speech are dropped.
        stream = FakeStream()
        vad = FakeVAD([VADState.QUIET] * 100)

        times = iter([0, 0.4, 0.8, 1.1])
        frames = asyncio.run(
            _record_until_silence(
                stream,
                threading.Event(),
                vad,
                start_timeout=10,
                max_duration=1,
                clock=lambda: next(times),
            )
        )

        self.assertEqual(frames, [])

    def record_with_pauses(self, states, **kwargs):
        pauses = []
        frames = asyncio.run(
            _record_until_silence(
                FakeStream(),
                threading.Event(),
                FakeVAD(states),
                start_timeout=1000,
                max_duration=1000,
                on_pause=pauses.append,
                **kwargs,
            )
        )
        return frames, pauses

    def test_a_short_pause_in_long_talking_is_reported_once(self):
        # 70 frames of talking is about 4.5 s; the pause starts at the first STOPPING frame.
        states = [VADState.SPEAKING] * 70 + [VADState.STOPPING] * 6 + [VADState.SPEAKING] * 5 + [VADState.STOPPING, VADState.QUIET]

        frames, pauses = self.record_with_pauses(states)

        self.assertEqual(len(pauses), 1)
        self.assertAlmostEqual(pauses[0], 70 * FRAME_SECONDS + 5 * FRAME_SECONDS, delta=0.2)

    def test_pauses_are_ignored_while_the_turn_is_still_short(self):
        states = [VADState.SPEAKING] * 20 + [VADState.STOPPING] * 6 + [VADState.QUIET]

        _, pauses = self.record_with_pauses(states)

        self.assertEqual(pauses, [])

    def test_each_separate_pause_is_reported(self):
        long_talk = [VADState.SPEAKING] * 60
        pause = [VADState.STOPPING] * 6
        states = long_talk + pause + long_talk + pause + [VADState.QUIET]

        _, pauses = self.record_with_pauses(states)

        self.assertEqual(len(pauses), 2)

    def test_the_turn_still_ends_normally_with_a_listener_attached(self):
        states = [VADState.SPEAKING] * 70 + [VADState.STOPPING] * 8 + [VADState.QUIET]

        frames, pauses = self.record_with_pauses(states)

        self.assertEqual(len(frames), 79)
        self.assertEqual(len(pauses), 1)

    def test_a_failing_listener_does_not_lose_the_recording(self):
        def explode(_seconds):
            raise RuntimeError("boom")

        states = [VADState.SPEAKING] * 70 + [VADState.STOPPING] * 8 + [VADState.QUIET]
        frames = asyncio.run(
            _record_until_silence(
                FakeStream(),
                threading.Event(),
                FakeVAD(states),
                start_timeout=1000,
                max_duration=1000,
                on_pause=explode,
            )
        )

        self.assertEqual(len(frames), 79)

    def record_with_end_pauses(self, states):
        return asyncio.run(
            _record_until_silence(
                FakeStream(),
                threading.Event(),
                FakeVAD(states + [VADState.QUIET] * 40),
                start_timeout=1000,
                max_duration=1000,
                end_pause_seconds=0.5,
                long_end_pause_seconds=0.9,
                long_speech_seconds=4.0,
            )
        )

    def test_a_short_command_ends_after_the_short_pause(self):
        # 20 frames (1.3 s) of talking, then quiet: it ends after 0.5 s (8 frames), not the detector's own time.
        frames = self.record_with_end_pauses([VADState.SPEAKING] * 20 + [VADState.STOPPING] * 30)

        self.assertEqual(len(frames), 20 + 8)

    def test_after_long_talking_a_longer_pause_is_allowed(self):
        # 70 frames (4.5 s) of talking: a 0.64 s pause (10 frames) must not end the turn, so the rest is kept.
        states = [VADState.SPEAKING] * 70 + [VADState.STOPPING] * 10 + [VADState.SPEAKING] * 20 + [VADState.STOPPING] * 30

        frames = self.record_with_end_pauses(states)

        self.assertEqual(len(frames), 70 + 10 + 20 + 15)  # ends only after 0.9 s (15 frames) of real quiet

    def test_the_detectors_own_end_of_speech_still_ends_the_turn(self):
        frames = self.record_with_end_pauses([VADState.SPEAKING] * 20 + [VADState.STOPPING] * 3 + [VADState.QUIET])

        self.assertEqual(len(frames), 24)

    def test_only_a_short_lead_in_is_kept_before_speech_starts(self):
        states = [VADState.QUIET] * (PRE_ROLL_FRAMES + 10) + [
            VADState.SPEAKING,
            VADState.STOPPING,
            VADState.QUIET,
        ]

        frames = asyncio.run(
            _record_until_silence(
                FakeStream(),
                threading.Event(),
                FakeVAD(states),
                start_timeout=1000,
                max_duration=1000,
            )
        )

        self.assertEqual(len(frames), PRE_ROLL_FRAMES + 2)


if __name__ == "__main__":
    unittest.main()
