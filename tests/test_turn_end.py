# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L55-58 def _frame
# L64-75 class ScriptedStream: Frames in the order given as (kind, count) parts, then `then` for ever.
# L78-89 class ScriptVAD: Reports the given states, then `then` for ever (SPEAKING for ever is a…
# L92-94 def stuck_vad: Two quiet frames, then speech from frame 3 on, for ever.
# L97-105 class FrameClock: One frame of audio time per call, so the maximum duration is determinis…
# L108-112 def owner_in_window: A stand-in for the voice check: the owner is the loud tone, and needs 0…
# L115-130 class Watcher: The owner check, remembering when (at which frame) it was asked and wha…
# L133-147 def record
# L150-151 def seconds_after
# L154-159 class Isolated
# L162-234 class OwnerEndsTheTurnTests
# L237-278 class NoOwnerTests
# L281-295 class WithoutOwnerCheckTests
# L298-351 class WiringTests
# L354 --- VoiceGate.window_score / owner_bar ---
# L357-360 def axis
# L363-364 def toward
# L367-369 def tone
# L372-373 def silence
# L376-386 class FakeModel
# L389-393 class LoudnessModel: Describes loud audio as the owner (score 0.45 against axis 0) and quiet…
# L396-397 def print_at
# L400-403 def _gate
# L406-474 class WindowScoreTests
# ==== END FILE MAP ====
"""Ending a turn when the OWNER stops talking, judged by the voice print, while a video keeps the detector busy.

Synthetic audio frames (owner = loud tone, video = quiet tone), a fake detector stuck on "speaking" and a fake
owner check stand in for the real ones: no Silero, Whisper or voice model is loaded here.
"""

import asyncio
import os
import threading
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from jarvis.voice import microphone, voiceprint
from jarvis.voice.microphone import (
    CHUNK_SIZE,
    FRAME_BYTES,
    FRAME_SECONDS,
    SAMPLE_RATE,
    _record_until_silence,
)
from jarvis.voice.voiceprint import VoiceGate, VoicePrint
from pipecat.audio.vad.vad_analyzer import VADState

SIZE = 512


def _frame(kind: str) -> bytes:
    amplitude, frequency = {"owner": (0.3, 220.0), "video": (0.04, 330.0), "quiet": (0.0, 1.0)}[kind]
    t = np.arange(CHUNK_SIZE) / SAMPLE_RATE
    return (amplitude * np.sin(2 * np.pi * frequency * t) * 32767).astype(np.int16).tobytes()


FRAMES = {kind: _frame(kind) for kind in ("owner", "video", "quiet")}


class ScriptedStream:
    """Frames in the order given as (kind, count) parts, then `then` for ever."""

    def __init__(self, *parts, then: str = "video"):
        self.sequence = [kind for kind, count in parts for _ in range(count)]
        self.then = then
        self.read_count = 0

    def get_nowait(self):
        kind = self.sequence[self.read_count] if self.read_count < len(self.sequence) else self.then
        self.read_count += 1
        return FRAMES[kind]


class ScriptVAD:
    """Reports the given states, then `then` for ever (SPEAKING for ever is a video that never stops)."""

    def __init__(self, states, then=VADState.SPEAKING):
        self.states = list(states)
        self.then = then
        self.count = 0

    async def analyze_audio(self, frame):
        state = self.states[self.count] if self.count < len(self.states) else self.then
        self.count += 1
        return state


def stuck_vad() -> ScriptVAD:
    """Two quiet frames, then speech from frame 3 on, for ever."""
    return ScriptVAD([VADState.QUIET, VADState.QUIET])


class FrameClock:
    """One frame of audio time per call, so the maximum duration is deterministic."""

    def __init__(self):
        self.now = -FRAME_SECONDS

    def __call__(self):
        self.now += FRAME_SECONDS
        return self.now


def owner_in_window(samples: np.ndarray) -> bool:
    """A stand-in for the voice check: the owner is the loud tone, and needs 0.3 s of it in the window."""
    blocks = samples[: len(samples) // 320 * 320].reshape(-1, 320)
    loud = np.sqrt(np.mean(blocks**2, axis=1)) > 0.1
    return bool(loud.sum() * 0.02 >= 0.3)


class Watcher:
    """The owner check, remembering when (at which frame) it was asked and what it answered."""

    def __init__(self, stream: ScriptedStream, judge=owner_in_window):
        self.stream = stream
        self.judge = judge
        self.calls: list[tuple[int, object, int]] = []

    def __call__(self, samples):
        result = self.judge(samples)
        self.calls.append((self.stream.read_count, result, len(samples)))
        return result

    @property
    def last_true(self) -> int:
        return max(count for count, result, _ in self.calls if result is True)


def record(stream, vad, owner_present, *, max_duration: float = 10.0, **options) -> list[bytes]:
    options.setdefault("end_pause_seconds", 0.5)
    options.setdefault("long_end_pause_seconds", 0.9)
    return asyncio.run(
        _record_until_silence(
            stream,
            threading.Event(),
            vad,
            start_timeout=10,
            max_duration=max_duration,
            clock=FrameClock(),
            owner_present=owner_present,
            **options,
        )
    )


def seconds_after(frames: list[bytes], frame_number: int) -> float:
    return (len(frames) - frame_number) * FRAME_SECONDS


class Isolated(unittest.TestCase):
    def setUp(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("JARVIS_VOICE", "JARVIS_OWNER"))}
        environment = patch.dict(os.environ, env, clear=True)
        environment.start()
        self.addCleanup(environment.stop)


class OwnerEndsTheTurnTests(Isolated):
    def test_a_video_the_detector_keeps_hearing_does_not_hold_the_turn_once_the_owner_stopped(self):
        stream = ScriptedStream(("owner", 40))  # the owner talks for 2.6 s, then only the video is left
        watcher = Watcher(stream)

        frames = record(stream, stuck_vad(), watcher)

        self.assertTrue(any(result is True for _, result, _ in watcher.calls))
        gap = seconds_after(frames, watcher.last_true)
        self.assertGreaterEqual(gap, 0.8)
        self.assertLessEqual(gap, 1.1)
        self.assertLess(len(frames) * FRAME_SECONDS, 5.0)  # not the 10 s cap
        self.assertEqual(len(frames), stream.read_count)  # everything recorded is returned, nothing trimmed

    def test_the_owner_check_sees_the_last_second_every_half_second(self):
        stream = ScriptedStream(("owner", 40))
        watcher = Watcher(stream)

        record(stream, stuck_vad(), watcher)

        self.assertTrue(all(count % 8 == 0 for count, _, _ in watcher.calls))
        # (the very first window is shorter if speech was only just heard)
        self.assertEqual({length for count, _, length in watcher.calls if count >= 16}, {16 * CHUNK_SIZE})

    def test_a_turn_goes_on_while_the_owner_keeps_talking(self):
        stream = ScriptedStream(("owner", 400))
        watcher = Watcher(stream)

        frames = record(stream, stuck_vad(), watcher, max_duration=8.0)

        self.assertGreaterEqual(len(frames) * FRAME_SECONDS, 7.9)  # only the maximum duration stopped it
        self.assertTrue(all(result is True for _, result, _ in watcher.calls))

    def test_a_half_second_pause_in_the_middle_of_a_sentence_does_not_end_the_turn(self):
        stream = ScriptedStream(("owner", 20), ("video", 8), ("owner", 20))  # 1.3 s, 0.5 s pause, 1.3 s
        watcher = Watcher(stream)

        frames = record(stream, stuck_vad(), watcher)

        self.assertGreater(len(frames), 48)  # it got through the pause and the second half
        self.assertGreater(watcher.last_true, 48)
        gap = seconds_after(frames, watcher.last_true)
        self.assertGreaterEqual(gap, 0.8)
        self.assertLessEqual(gap, 1.1)

    def test_after_a_long_stretch_of_talking_the_longer_pause_is_allowed(self):
        stream = ScriptedStream(("owner", 100))  # 6.4 s of the owner: a story
        watcher = Watcher(stream)

        frames = record(stream, stuck_vad(), watcher)

        gap = seconds_after(frames, watcher.last_true)
        self.assertGreaterEqual(gap, 1.2)  # long end pause 0.9 + 0.3
        self.assertLessEqual(gap, 1.5)

    def test_the_owner_stopping_during_a_video_that_started_long_before_is_still_judged_by_the_owners_own_talk(self):
        # The video has been talking for 8 s before a short command: the pause is the short one, not the story one.
        stream = ScriptedStream(("video", 125), ("owner", 24))
        watcher = Watcher(stream)

        frames = record(stream, stuck_vad(), watcher, max_duration=20.0, owner_wait_seconds=30.0)

        gap = seconds_after(frames, watcher.last_true)
        self.assertGreaterEqual(gap, 0.8)
        self.assertLessEqual(gap, 1.1)

    def test_the_detectors_own_end_of_speech_still_ends_the_turn_in_parallel(self):
        stream = ScriptedStream(("owner", 400))  # the owner check never says "stopped"
        vad = ScriptVAD([VADState.QUIET] * 2 + [VADState.SPEAKING] * 28, then=VADState.STOPPING)

        frames = record(stream, vad, Watcher(stream))

        self.assertEqual(len(frames), 38)  # 30 frames, then 8 x 64 ms of "stopping" >= the 0.5 s end pause


class NoOwnerTests(Isolated):
    def test_speech_without_the_owner_is_given_up_after_the_wait_and_the_frames_are_returned(self):
        stream = ScriptedStream()  # only the video, from the start
        watcher = Watcher(stream)

        frames = record(stream, stuck_vad(), watcher)

        self.assertTrue(frames)  # not dropped: the voice check rejects them later
        self.assertEqual(len(frames), stream.read_count)
        self.assertGreaterEqual((len(frames) - 3) * FRAME_SECONDS, 4.0)  # speech started at frame 3
        self.assertLess((len(frames) - 3) * FRAME_SECONDS, 4.2)
        self.assertTrue(all(result is False for _, result, _ in watcher.calls))

    def test_the_wait_can_be_set_by_argument_or_environment(self):
        frames = record(ScriptedStream(), stuck_vad(), Watcher(ScriptedStream()), owner_wait_seconds=2.0)
        self.assertLess((len(frames) - 3) * FRAME_SECONDS, 2.2)

        with patch.dict(os.environ, {"JARVIS_OWNER_WAIT_SECONDS": "1.0"}):
            frames = record(ScriptedStream(), stuck_vad(), Watcher(ScriptedStream()))
        self.assertGreaterEqual((len(frames) - 3) * FRAME_SECONDS, 1.0)
        self.assertLess((len(frames) - 3) * FRAME_SECONDS, 1.2)

    def test_an_owner_who_comes_in_late_but_inside_the_wait_is_kept(self):
        stream = ScriptedStream(("video", 30), ("owner", 30))  # 1.9 s of video first
        watcher = Watcher(stream)

        frames = record(stream, stuck_vad(), watcher)

        self.assertTrue(any(result is True for _, result, _ in watcher.calls))
        self.assertGreater(len(frames), 60)  # past the wait: the turn was not abandoned
        gap = seconds_after(frames, watcher.last_true)
        self.assertGreaterEqual(gap, 0.8)
        self.assertLessEqual(gap, 1.1)

    def test_none_and_failures_count_as_not_the_owner_and_never_stop_the_recording(self):
        for judge in (lambda samples: None, MagicMock(side_effect=RuntimeError("model exploded"))):
            with self.subTest(judge=judge):
                stream = ScriptedStream(("owner", 400))

                frames = record(stream, stuck_vad(), judge)

                self.assertLess((len(frames) - 3) * FRAME_SECONDS, 4.2)  # given up, not crashed


class WithoutOwnerCheckTests(Isolated):
    def test_a_detector_stuck_on_speaking_runs_to_the_maximum_duration_as_before(self):
        stream = ScriptedStream(("owner", 10))

        frames = record(stream, stuck_vad(), None, max_duration=10.0)

        self.assertGreaterEqual(len(frames) * FRAME_SECONDS, 9.9)

    def test_the_detectors_pause_ends_the_turn_as_before(self):
        stream = ScriptedStream(("owner", 400))
        vad = ScriptVAD([VADState.QUIET] * 2 + [VADState.SPEAKING] * 28, then=VADState.STOPPING)

        frames = record(stream, vad, None)

        self.assertEqual(len(frames), 38)


class WiringTests(Isolated):
    def test_the_gates_window_score_and_bar_can_be_the_owner_check(self):
        # The wiring the server uses: a window counts when it scores at least the owner bar.
        gate = _gate(owner_if_loud=True)
        stream = ScriptedStream(("owner", 40))
        watcher = Watcher(stream, lambda samples: (s := gate.window_score(samples)) is not None and s >= gate.owner_bar())

        frames = record(stream, stuck_vad(), watcher)

        self.assertTrue(any(result is True for _, result, _ in watcher.calls))
        gap = seconds_after(frames, watcher.last_true)
        self.assertGreaterEqual(gap, 0.8)
        self.assertLessEqual(gap, 1.1)
        self.assertLess(len(frames) * FRAME_SECONDS, 5.0)

    def test_the_owner_check_is_passed_from_transcribe_microphone_to_the_recorder_on_both_paths(self):
        owner_present = lambda samples: True  # noqa: E731
        seen = []

        def fake_record(*args, **kwargs):
            seen.append(kwargs.get("owner_present"))
            return []

        frame_queue = MagicMock()
        with patch.object(microphone, "_record", side_effect=fake_record):
            microphone.transcribe_microphone(threading.Event(), frame_queue=frame_queue, owner_present=owner_present)
            microphone.transcribe_microphone(threading.Event(), frame_queue=frame_queue)
            with patch.object(microphone, "pyaudio", MagicMock()), patch(
                "jarvis.voice.devices.pick_audio_device", return_value=0
            ):
                microphone.transcribe_microphone(threading.Event(), owner_present=owner_present)

        self.assertEqual(seen, [owner_present, None, owner_present])

    def test_record_hands_the_owner_check_to_the_turn_recorder(self):
        owner_present = lambda samples: True  # noqa: E731
        captured = {}

        async def fake_turn(*args, **kwargs):
            captured.update(kwargs)
            return []

        vad = MagicMock()

        async def cleanup():
            return None

        vad.cleanup = cleanup
        with patch.object(microphone, "_chat_vad", return_value=vad), patch.object(
            microphone, "_record_until_silence", fake_turn
        ):
            microphone._record(MagicMock(), threading.Event(), owner_present=owner_present)

        self.assertIs(captured["owner_present"], owner_present)


# --- VoiceGate.window_score / owner_bar -----------------------------------------------------------------------


def axis(index: int) -> np.ndarray:
    vector = np.zeros(SIZE, dtype=np.float32)
    vector[index] = 1.0
    return vector


def toward(base: int, other: int, score: float) -> np.ndarray:
    return (score * axis(base) + np.sqrt(1.0 - score**2) * axis(other)).astype(np.float32)


def tone(seconds: float, amplitude: float = 0.3, frequency: float = 220.0) -> np.ndarray:
    t = np.arange(int(round(seconds * SAMPLE_RATE))) / SAMPLE_RATE
    return (amplitude * np.sin(2 * np.pi * frequency * t)).astype(np.float32)


def silence(seconds: float) -> np.ndarray:
    return np.zeros(int(round(seconds * SAMPLE_RATE)), dtype=np.float32)


class FakeModel:
    def __init__(self, vector=None, error=None):
        self.vector = axis(0) if vector is None else vector
        self.error = error
        self.calls = []

    def embed(self, samples):
        self.calls.append(np.asarray(samples))
        if self.error is not None:
            raise self.error
        return self.vector


class LoudnessModel:
    """Describes loud audio as the owner (score 0.45 against axis 0) and quiet audio as someone else (0.1)."""

    def embed(self, samples):
        return toward(0, 1, 0.45) if float(np.max(np.abs(samples))) > 0.2 else toward(0, 1, 0.1)


def print_at(index: int = 0) -> VoicePrint:
    return VoicePrint(axis(index), 0.5, [0.9, 0.9, 0.9], "2026-01-01 10:00")


def _gate(model=None, voice_print="default", owner_if_loud: bool = False) -> VoiceGate:
    model = LoudnessModel() if owner_if_loud else (model or FakeModel())
    voice_print = print_at(0) if voice_print == "default" else voice_print
    return VoiceGate(model_factory=lambda: model, voice_print=voice_print, load=False)


class WindowScoreTests(Isolated):
    def setUp(self):
        super().setUp()
        guard = patch.object(voiceprint, "VoiceModel", side_effect=AssertionError("the real voice model must not load"))
        guard.start()
        self.addCleanup(guard.stop)

    def test_without_a_voice_print_there_is_nothing_to_judge(self):
        model = FakeModel()

        self.assertIsNone(_gate(model, voice_print=None).window_score(tone(1.0)))
        self.assertEqual(model.calls, [])

    def test_a_switched_off_check_judges_nothing(self):
        model = FakeModel()
        with patch.dict(os.environ, {"JARVIS_VOICE_PRINT": "off"}):
            self.assertIsNone(_gate(model).window_score(tone(1.0)))
        self.assertEqual(model.calls, [])

    def test_under_three_tenths_of_a_second_of_voice_is_not_judged(self):
        model = FakeModel()
        window = np.concatenate([silence(0.8), tone(0.2)])  # 1 s, but only 0.2 s of it is voiced

        self.assertIsNone(_gate(model).window_score(window))
        self.assertIsNone(_gate(model).window_score(silence(1.0)))
        self.assertIsNone(_gate(model).window_score(np.zeros(0, dtype=np.float32)))
        self.assertEqual(model.calls, [])

    def test_the_cosine_score_of_the_voiced_part_is_returned(self):
        model = FakeModel(toward(0, 1, 0.42))
        window = np.concatenate([silence(0.5), tone(0.5)])

        score = _gate(model).window_score(window)

        self.assertIsInstance(score, float)
        self.assertAlmostEqual(score, 0.42, places=5)
        self.assertEqual(len(model.calls), 1)
        self.assertAlmostEqual(len(model.calls[0]) / SAMPLE_RATE, 0.5, places=1)  # the silence was left out

    def test_a_failing_model_gives_none_and_never_raises(self):
        self.assertIsNone(_gate(FakeModel(error=RuntimeError("onnxruntime exploded"))).window_score(tone(1.0)))

        def missing():
            raise FileNotFoundError("the voice model is missing")

        gate = VoiceGate(model_factory=missing, voice_print=print_at(0), load=False)
        self.assertIsNone(gate.window_score(tone(1.0)))
        self.assertIsNone(_gate().window_score(None))  # nonsense in, None out

    def test_it_does_not_touch_the_last_recording_check(self):
        gate = _gate(FakeModel(toward(0, 1, 0.5)))

        gate.window_score(tone(1.0))

        self.assertIsNone(gate.last)

    def test_the_owner_bar_is_three_tenths_unless_the_environment_says_otherwise(self):
        gate = _gate()
        self.assertAlmostEqual(gate.owner_bar(), 0.30)
        with patch.dict(os.environ, {"JARVIS_OWNER_WINDOW_BAR": "0.4"}):
            self.assertAlmostEqual(gate.owner_bar(), 0.4)
        with patch.dict(os.environ, {"JARVIS_OWNER_WINDOW_BAR": "nonsense"}):
            self.assertAlmostEqual(gate.owner_bar(), 0.30)

    def test_the_bar_separates_a_video_from_the_owner_over_a_video(self):
        for score, is_owner in ((0.02, False), (0.2, False), (0.35, True), (0.5, True)):
            gate = _gate(FakeModel(toward(0, 1, score)))
            with self.subTest(score=score):
                self.assertEqual(gate.window_score(tone(1.0)) >= gate.owner_bar(), is_owner)


if __name__ == "__main__":
    unittest.main()
