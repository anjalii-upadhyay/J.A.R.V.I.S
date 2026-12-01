# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L60-63 def axis
# L66-68 def toward: A unit vector whose similarity with axis(base) is exactly `score`.
# L71-73 def tone
# L76-77 def silence
# L80-81 def quiet
# L84-96 class FakeModel: Stands in for the CAM++ network: always describes the voice as `vector`…
# L99-103 def gate_for: A gate as used while Jarvis is awake (the asleep bar is tested on its o…
# L106-107 def print_at
# L110-112 def noisy_clips: `count` clips that each match axis 0 by `match` and differ from each ot…
# L115-117 def leave_one_out_score: What build_print should score each of noisy_clips(match, count) against…
# L120-134 class Isolated: Every test gets its own JARVIS_HOME, no JARVIS_VOICE_* settings, and a…
# L137-160 class VoicedPartTests
# L163-176 class SimilarityTests
# L179-209 class VoicePrintJsonTests
# L212-268 class BuildPrintTests
# L271-325 class StorageTests
# L328-476 class VoiceGateTests
# L479 --- the microphone checks the voice before Whisper runs ---
# L482-484 def frames_of
# L487-496 class FakeWhisper
# L502-587 class MicrophoneVoiceCheckTests
# L591-596 class AsleepBarTests
# L601-708 class AdaptiveVoicePrintTests: D83: the print learns how the owner sounds on other microphones, and wh…
# ==== END FILE MAP ====
"""Voice print (speaker verification) tests. No real model is ever loaded: a fake one returns vectors we choose."""

import contextlib
import io
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from jarvis.voice import microphone, voiceprint
from jarvis.voice.voiceprint import (
    DEFAULT_THRESHOLD,
    MIN_THRESHOLD,
    SAMPLE_RATE,
    VoiceCheck,
    VoiceGate,
    VoicePrint,
    build_print,
    forget_print,
    load_print,
    save_print,
    similarity,
    voiced_part,
)

SIZE = 512


def axis(index: int) -> np.ndarray:
    vector = np.zeros(SIZE, dtype=np.float32)
    vector[index] = 1.0
    return vector


def toward(base: int, other: int, score: float) -> np.ndarray:
    """A unit vector whose similarity with axis(base) is exactly `score`."""
    return (score * axis(base) + np.sqrt(1.0 - score**2) * axis(other)).astype(np.float32)


def tone(seconds: float, amplitude: float = 0.3, frequency: float = 220.0) -> np.ndarray:
    t = np.arange(int(round(seconds * SAMPLE_RATE))) / SAMPLE_RATE
    return (amplitude * np.sin(2 * np.pi * frequency * t)).astype(np.float32)


def silence(seconds: float) -> np.ndarray:
    return np.zeros(int(round(seconds * SAMPLE_RATE)), dtype=np.float32)


def quiet():
    return contextlib.redirect_stdout(io.StringIO())


class FakeModel:
    """Stands in for the CAM++ network: always describes the voice as `vector`, or fails with `error`."""

    def __init__(self, vector=None, error=None):
        self.vector = axis(0) if vector is None else vector
        self.error = error
        self.calls = []

    def embed(self, samples):
        self.calls.append(np.asarray(samples))
        if self.error is not None:
            raise self.error
        return self.vector


def gate_for(model, voice_print=None, awake: bool = True) -> VoiceGate:
    """A gate as used while Jarvis is awake (the asleep bar is tested on its own)."""
    gate = VoiceGate(model_factory=lambda: model, voice_print=voice_print, load=False)
    gate.in_conversation = awake
    return gate


def print_at(index: int = 0, threshold: float = DEFAULT_THRESHOLD) -> VoicePrint:
    return VoicePrint(axis(index), threshold, [0.9, 0.9, 0.9], "2026-01-01 10:00")


def noisy_clips(match: float, count: int = 5) -> list[np.ndarray]:
    """`count` clips that each match axis 0 by `match` and differ from each other in their own direction."""
    return [toward(0, index + 1, match) for index in range(count)]


def leave_one_out_score(match: float, count: int) -> float:
    """What build_print should score each of noisy_clips(match, count) against the average of the others."""
    return match**2 / np.sqrt(match**2 + (1 - match**2) / (count - 1))


class Isolated(unittest.TestCase):
    """Every test gets its own JARVIS_HOME, no JARVIS_VOICE_* settings, and a real model that refuses to load."""

    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        env = {key: value for key, value in os.environ.items() if not key.startswith("JARVIS_VOICE")}
        env["JARVIS_HOME"] = str(self.home)
        environment = patch.dict(os.environ, env, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        guard = patch.object(voiceprint, "VoiceModel", side_effect=AssertionError("the real voice model must not load"))
        guard.start()
        self.addCleanup(guard.stop)


class VoicedPartTests(Isolated):
    def test_silence_holds_no_voice(self):
        self.assertEqual(len(voiced_part(silence(1.0))), 0)

    def test_silence_around_speech_is_dropped(self):
        speech = tone(1.0)
        kept = voiced_part(np.concatenate([silence(0.5), speech, silence(0.5)]))

        np.testing.assert_array_equal(kept, speech)

    def test_a_quiet_lead_in_is_dropped_even_above_the_absolute_floor(self):
        lead_in = tone(0.5, amplitude=0.01)  # louder than the 0.004 floor, far quieter than the speech
        kept = voiced_part(np.concatenate([lead_in, tone(1.0)]))

        self.assertEqual(len(kept), SAMPLE_RATE)

    def test_less_than_one_frame_gives_nothing(self):
        self.assertEqual(len(voiced_part(tone(0.01))), 0)

    def test_the_result_is_float32_even_from_a_plain_list(self):
        kept = voiced_part(list(tone(0.2)))

        self.assertEqual(kept.dtype, np.float32)
        self.assertEqual(len(kept), int(0.2 * SAMPLE_RATE))


class SimilarityTests(unittest.TestCase):
    def test_same_direction_scores_one_whatever_the_length(self):
        self.assertAlmostEqual(similarity(axis(3), axis(3)), 1.0, places=6)
        self.assertAlmostEqual(similarity(axis(3), 7.5 * axis(3)), 1.0, places=6)

    def test_opposite_and_unrelated_voices(self):
        self.assertAlmostEqual(similarity(axis(0), -axis(0)), -1.0, places=6)
        self.assertAlmostEqual(similarity(axis(0), axis(1)), 0.0, places=6)

    def test_a_chosen_match_is_reproduced(self):
        self.assertAlmostEqual(similarity(axis(0), toward(0, 1, 0.7)), 0.7, places=5)

    def test_a_zero_vector_scores_zero_instead_of_failing(self):
        self.assertEqual(similarity(np.zeros(SIZE), axis(0)), 0.0)


class VoicePrintJsonTests(unittest.TestCase):
    def test_round_trip_keeps_everything(self):
        original = VoicePrint(toward(0, 1, 0.8), 0.42, [0.71, 0.66, 0.8], "2026-11-25 09:30")

        restored = VoicePrint.from_json(json.loads(json.dumps(original.to_json())))

        np.testing.assert_allclose(restored.centroid, original.centroid, atol=1e-5)
        self.assertAlmostEqual(restored.threshold, 0.42)
        self.assertEqual(restored.clip_scores, [0.71, 0.66, 0.8])
        self.assertEqual(restored.created, "2026-11-25 09:30")

    def test_json_names_the_format_and_rounds_numbers(self):
        data = VoicePrint(axis(0), 0.123456, [0.987654], "x").to_json()

        self.assertEqual(data["version"], 2)
        self.assertEqual(data["model"], "wespeaker-voxceleb-campplus-LM")
        self.assertEqual(data["threshold"], 0.123)
        self.assertEqual(data["clip_scores"], [0.988])
        self.assertEqual(len(data["centroid"]), SIZE)

    def test_a_print_of_the_wrong_size_is_refused(self):
        with self.assertRaises(ValueError):
            VoicePrint.from_json({"centroid": [0.1] * 192})

    def test_missing_fields_get_defaults_and_the_centroid_is_made_unit_length(self):
        restored = VoicePrint.from_json({"centroid": list(4.0 * axis(2))})

        self.assertAlmostEqual(float(np.linalg.norm(restored.centroid)), 1.0, places=6)
        self.assertEqual(restored.threshold, DEFAULT_THRESHOLD)
        self.assertEqual(restored.clip_scores, [])
        self.assertEqual(restored.created, "")


class BuildPrintTests(unittest.TestCase):
    def test_it_needs_at_least_three_recordings(self):
        with self.assertRaises(ValueError):
            build_print([axis(0), axis(0)])

    def test_each_clip_is_scored_against_the_average_of_the_others(self):
        voice_print = build_print(noisy_clips(0.95))

        expected = leave_one_out_score(0.95, 5)
        self.assertEqual(len(voice_print.clip_scores), 5)
        for score in voice_print.clip_scores:
            self.assertAlmostEqual(score, expected, places=5)

    def test_clips_that_match_well_keep_the_default_threshold(self):
        self.assertEqual(build_print(noisy_clips(0.95)).threshold, DEFAULT_THRESHOLD)

    def test_just_above_the_lowering_point_the_default_stays(self):
        voice_print = build_print(noisy_clips(0.7))  # each clip scores about 0.62, so lowest - 0.1 is still >= 0.5

        self.assertGreater(min(voice_print.clip_scores) - 0.1, DEFAULT_THRESHOLD)
        self.assertEqual(voice_print.threshold, DEFAULT_THRESHOLD)

    def test_noisy_clips_lower_the_threshold_to_the_lowest_score_minus_a_margin(self):
        voice_print = build_print(noisy_clips(0.65))  # each clip scores about 0.56

        self.assertAlmostEqual(voice_print.threshold, min(voice_print.clip_scores) - 0.1, places=6)
        self.assertLess(voice_print.threshold, DEFAULT_THRESHOLD)
        self.assertGreater(voice_print.threshold, MIN_THRESHOLD)

    def test_very_noisy_clips_never_go_below_the_minimum(self):
        voice_print = build_print(noisy_clips(0.4))  # each clip scores about 0.26

        self.assertEqual(voice_print.threshold, MIN_THRESHOLD)

    def test_one_bad_clip_decides_the_threshold(self):
        clips = noisy_clips(0.95, count=4) + [toward(0, 9, 0.5)]

        voice_print = build_print(clips)

        self.assertEqual(voice_print.clip_scores.index(min(voice_print.clip_scores)), 4)
        self.assertAlmostEqual(voice_print.threshold, max(MIN_THRESHOLD, min(voice_print.clip_scores) - 0.1), places=6)

    def test_the_centroid_is_unit_length_and_points_at_the_voice(self):
        voice_print = build_print(noisy_clips(0.9))

        self.assertAlmostEqual(float(np.linalg.norm(voice_print.centroid)), 1.0, places=5)
        self.assertGreater(similarity(voice_print.centroid, axis(0)), 0.95)
        self.assertTrue(voice_print.created)

    def test_loudness_of_an_embedding_does_not_matter(self):
        clips = noisy_clips(0.8)
        scaled = [clip * factor for clip, factor in zip(clips, (1, 10, 0.1, 3, 100))]

        np.testing.assert_allclose(build_print(scaled).centroid, build_print(clips).centroid, atol=1e-5)

    def test_the_print_can_be_written_as_json(self):
        json.dumps(build_print(noisy_clips(0.65)).to_json())  # no numpy floats left in it


class StorageTests(Isolated):
    def test_saved_print_is_loaded_back_from_jarvis_home(self):
        original = build_print(noisy_clips(0.9))

        path = save_print(original)
        restored = load_print()

        self.assertEqual(path, self.home / "voiceprint.json")
        self.assertTrue(path.exists())
        self.assertFalse(path.with_suffix(".tmp").exists())
        np.testing.assert_allclose(restored.centroid, original.centroid, atol=1e-5)
        self.assertAlmostEqual(restored.threshold, original.threshold, places=3)

    def test_saving_creates_a_missing_folder(self):
        nested = self.home / "new" / "place"
        with patch.dict(os.environ, {"JARVIS_HOME": str(nested)}):
            path = save_print(print_at())

        self.assertEqual(path, nested / "voiceprint.json")
        self.assertTrue(path.exists())

    def test_no_saved_print_loads_as_none(self):
        self.assertIsNone(load_print())

    def test_an_unreadable_print_is_ignored(self):
        (self.home / "voiceprint.json").write_text("{not json", encoding="utf-8")

        with quiet():
            self.assertIsNone(load_print())

    def test_a_print_of_the_wrong_size_is_ignored(self):
        (self.home / "voiceprint.json").write_text(json.dumps({"centroid": [0.5] * 10}), encoding="utf-8")

        with quiet():
            self.assertIsNone(load_print())

    def test_a_print_missing_its_centroid_is_ignored(self):
        (self.home / "voiceprint.json").write_text(json.dumps({"threshold": 0.5}), encoding="utf-8")

        with quiet():
            self.assertIsNone(load_print())

    def test_forgetting_deletes_the_file_once(self):
        path = save_print(print_at())

        self.assertTrue(forget_print())
        self.assertFalse(path.exists())
        self.assertFalse(forget_print())

    def test_a_gate_loads_the_saved_print_unless_told_not_to(self):
        save_print(print_at())

        self.assertIsNotNone(VoiceGate(model_factory=FakeModel).voice_print)
        self.assertTrue(VoiceGate(model_factory=FakeModel).active)
        self.assertIsNone(VoiceGate(model_factory=FakeModel, load=False).voice_print)


class VoiceGateTests(Isolated):
    def test_without_a_print_everything_passes_unjudged(self):
        model = FakeModel(axis(5))

        check = gate_for(model).check(tone(2.0))

        self.assertTrue(check.accepted)
        self.assertIsNone(check.score)
        self.assertIsNone(check.embedding)
        self.assertEqual(check.reason, "no voice print")
        self.assertAlmostEqual(check.seconds, 2.0, places=2)
        self.assertEqual(model.calls, [])  # no print: the model is not even run

    def test_your_voice_is_accepted_and_remembered_as_the_last_check(self):
        gate = gate_for(FakeModel(axis(0)), print_at(0))

        check = gate.check(tone(2.0))

        self.assertTrue(check.accepted)
        self.assertAlmostEqual(check.score, 1.0, places=5)
        self.assertEqual(check.reason, "your voice")
        np.testing.assert_array_equal(check.embedding, axis(0))
        self.assertIs(gate.last, check)

    def test_someone_elses_voice_is_rejected(self):
        check = gate_for(FakeModel(axis(1)), print_at(0)).check(tone(2.0))

        self.assertFalse(check.accepted)
        self.assertAlmostEqual(check.score, 0.0, places=5)
        self.assertEqual(check.reason, "not your voice")

    def test_a_long_recording_is_held_to_the_full_threshold(self):
        print_ = print_at(0)

        self.assertFalse(gate_for(FakeModel(toward(0, 1, 0.45)), print_).check(tone(2.0)).accepted)
        self.assertTrue(gate_for(FakeModel(toward(0, 1, 0.55)), print_).check(tone(2.0)).accepted)
        self.assertAlmostEqual(gate_for(FakeModel(), print_).threshold(2.0), 0.5)

    def test_awake_a_short_command_gets_the_lenient_bar(self):
        # D77: short commands said over a playing video scored 0.35 to 0.41; the video alone stays under 0.2.
        print_ = print_at(0)

        self.assertTrue(gate_for(FakeModel(toward(0, 1, 0.36)), print_).check(tone(1.0)).accepted)
        self.assertFalse(gate_for(FakeModel(toward(0, 1, 0.25)), print_).check(tone(1.0)).accepted)
        self.assertAlmostEqual(gate_for(FakeModel(), print_).threshold(1.0), 0.33)
        self.assertAlmostEqual(gate_for(FakeModel(), print_).threshold(1.5), 0.5)  # 1.5 s already counts as long

    def test_with_a_voice_print_a_blip_too_short_to_judge_is_dropped(self):
        # Live (21:50): short snippets of a series playing in the background passed unjudged and were answered.
        model = FakeModel(axis(0))  # would even match, but there is too little to judge
        gate = gate_for(model, print_at(0))

        check = gate.check(np.concatenate([tone(0.2), silence(2.0)]))  # the silence does not count as speech

        self.assertFalse(check.accepted)
        self.assertIsNone(check.score)
        self.assertEqual(check.reason, "too short to judge")
        self.assertAlmostEqual(check.seconds, 0.2, places=2)
        self.assertEqual(model.calls, [])
        self.assertIs(gate.last, check)

    def test_with_a_voice_print_short_words_are_judged_not_waved_through(self):
        gate = gate_for(FakeModel(axis(1)), print_at(0))  # someone else's voice

        check = gate.check(tone(0.4))

        self.assertFalse(check.accepted)
        self.assertIsNotNone(check.score)

    def test_without_a_voice_print_a_blip_still_passes(self):
        self.assertTrue(gate_for(FakeModel()).check(tone(0.2)).accepted)

    def test_the_model_only_hears_the_voiced_part(self):
        model = FakeModel(axis(0))

        gate_for(model, print_at(0)).check(np.concatenate([silence(0.5), tone(1.0), silence(1.0)]))

        self.assertEqual(len(model.calls[0]), SAMPLE_RATE)

    def test_a_failing_model_never_makes_jarvis_deaf(self):
        failing = FakeModel(error=RuntimeError("onnxruntime exploded"))

        with quiet():
            check = gate_for(failing, print_at(0)).check(tone(2.0))

        self.assertTrue(check.accepted)
        self.assertIsNone(check.score)
        self.assertIsNone(check.embedding)
        self.assertEqual(check.reason, "voice check unavailable")

    def test_a_missing_model_file_never_makes_jarvis_deaf(self):
        def missing():
            raise FileNotFoundError("campplus_lm.onnx")

        with quiet():
            check = VoiceGate(model_factory=missing, voice_print=print_at(0), load=False).check(tone(2.0))

        self.assertTrue(check.accepted)
        self.assertEqual(check.reason, "voice check unavailable")

    def test_want_embedding_returns_one_even_without_a_print(self):
        model = FakeModel(axis(7))

        check = gate_for(model).check(tone(2.0), want_embedding=True)

        self.assertTrue(check.accepted)
        self.assertIsNone(check.score)
        np.testing.assert_array_equal(check.embedding, axis(7))
        self.assertEqual(len(model.calls), 1)

    def test_want_embedding_on_a_very_short_clip_gives_none(self):
        check = gate_for(FakeModel()).check(tone(0.2), want_embedding=True)

        self.assertIsNone(check.embedding)
        self.assertEqual(check.reason, "too short to judge")

    def test_the_check_can_be_turned_off_without_deleting_the_print(self):
        for value in ("off", "OFF", "0", "no", "false"):
            with self.subTest(value=value), patch.dict(os.environ, {"JARVIS_VOICE_PRINT": value}):
                model = FakeModel(axis(1))
                gate = gate_for(model, print_at(0))

                check = gate.check(tone(2.0))

                self.assertFalse(gate.active)
                self.assertTrue(check.accepted)
                self.assertIsNone(check.score)
                self.assertEqual(model.calls, [])
                self.assertIsNotNone(gate.voice_print)

    def test_the_calibrated_threshold_of_the_print_is_used(self):
        check = gate_for(FakeModel(toward(0, 1, 0.4)), print_at(0, threshold=0.35)).check(tone(2.0))

        self.assertTrue(check.accepted)

    def test_the_threshold_can_be_set_by_hand(self):
        with patch.dict(os.environ, {"JARVIS_VOICE_PRINT_THRESHOLD": "0.8"}):
            check = gate_for(FakeModel(toward(0, 1, 0.7)), print_at(0)).check(tone(2.0))

        self.assertFalse(check.accepted)

    def test_warming_up_a_missing_model_only_prints(self):
        def missing():
            raise FileNotFoundError("no model")

        with quiet() as output:
            VoiceGate(model_factory=missing, load=False).warm()

        self.assertIn("could not be loaded", output.getvalue())


# --- the microphone checks the voice before Whisper runs --------------------------------------------------------


def frames_of(samples: np.ndarray) -> list[bytes]:
    data = (np.clip(samples, -1.0, 1.0) * 32767).astype(np.int16).tobytes()
    return [data[start : start + microphone.FRAME_BYTES] for start in range(0, len(data), microphone.FRAME_BYTES)]


class FakeWhisper:
    def __init__(self, text="open YouTube", probability=0.93):
        self.text = text
        self.probability = probability
        self.calls = []

    def transcribe(self, samples, **options):
        self.calls.append((samples, options))
        segment = SimpleNamespace(text=f" {self.text}", words=[SimpleNamespace(probability=self.probability)])
        return iter([segment]), None


NO_WHISPER = AssertionError("Whisper must not run for a recording the voice check rejected")


class MicrophoneVoiceCheckTests(Isolated):
    def test_a_rejected_voice_is_never_transcribed(self):
        rejected = VoiceCheck(False, 0.1, 2.0, axis(1), "not your voice")
        transcribing = []

        with patch("jarvis.voice.microphone._whisper_model", side_effect=NO_WHISPER) as whisper:
            heard = microphone._transcribe_frames(
                frames_of(tone(2.0)), threading.Event(), lambda: transcribing.append(1), lambda _samples: rejected
            )

        self.assertEqual(heard, "")
        self.assertIsInstance(heard, microphone.Heard)
        self.assertIs(heard.voice, rejected)
        self.assertEqual(transcribing, [])  # nothing on screen says "transcribing" for someone else's voice
        whisper.assert_not_called()

    def test_an_accepted_voice_is_checked_first_then_transcribed(self):
        accepted = VoiceCheck(True, 0.8, 2.0, axis(0), "your voice")
        order = []
        whisper = FakeWhisper()

        def check(_samples):
            order.append("check")
            return accepted

        with patch("jarvis.voice.microphone._whisper_model", side_effect=lambda: order.append("whisper") or whisper):
            heard = microphone._transcribe_frames(
                frames_of(tone(2.0)), threading.Event(), lambda: order.append("transcribing"), check
            )

        self.assertEqual(heard, "open YouTube")
        self.assertIs(heard.voice, accepted)
        self.assertAlmostEqual(heard.last_word_probability, 0.93)
        self.assertEqual(order, ["check", "transcribing", "whisper"])

    def test_the_check_sees_the_recording_as_16_khz_floats(self):
        seen = []

        def check(samples):
            seen.append(samples)
            return VoiceCheck(False, 0.0, 2.0)

        with patch("jarvis.voice.microphone._whisper_model", side_effect=NO_WHISPER):
            microphone._transcribe_frames(frames_of(tone(2.0)), threading.Event(), None, check)

        samples = seen[0]
        self.assertEqual(samples.dtype, np.float32)
        self.assertEqual(len(samples), 2 * SAMPLE_RATE)
        self.assertAlmostEqual(float(np.max(np.abs(samples))), 0.3, places=3)

    def test_without_a_check_whisper_runs_as_before(self):
        with patch("jarvis.voice.microphone._whisper_model", return_value=FakeWhisper("hello")):
            heard = microphone._transcribe_frames(frames_of(tone(1.0)), threading.Event(), None)

        self.assertEqual(heard, "hello")
        self.assertIsNone(heard.voice)

    def test_nothing_recorded_or_stopped_skips_the_check(self):
        calls = []
        stopped = threading.Event()
        stopped.set()

        with patch("jarvis.voice.microphone._whisper_model", side_effect=NO_WHISPER):
            self.assertEqual(microphone._transcribe_frames([], threading.Event(), None, calls.append), "")
            self.assertEqual(microphone._transcribe_frames(frames_of(tone(1.0)), stopped, None, calls.append), "")

        self.assertEqual(calls, [])

    def test_with_a_real_gate_someone_else_costs_no_whisper_time(self):
        gate = gate_for(FakeModel(axis(1)), print_at(0))

        with patch("jarvis.voice.microphone._whisper_model", side_effect=NO_WHISPER):
            heard = microphone._transcribe_frames(frames_of(tone(2.0)), threading.Event(), None, gate.check)

        self.assertEqual(heard, "")
        self.assertFalse(heard.voice.accepted)
        self.assertEqual(heard.voice.reason, "not your voice")

    def test_with_a_real_gate_your_voice_is_transcribed(self):
        gate = gate_for(FakeModel(axis(0)), print_at(0))

        with patch("jarvis.voice.microphone._whisper_model", return_value=FakeWhisper("what time is it")):
            heard = microphone._transcribe_frames(frames_of(tone(2.0)), threading.Event(), None, gate.check)

        self.assertEqual(heard, "what time is it")
        self.assertTrue(heard.voice.accepted)



class AsleepBarTests(Isolated):
    def test_asleep_the_bar_is_lower_because_the_name_is_also_needed(self):
        gate = gate_for(FakeModel(), print_at(0), awake=False)
        self.assertAlmostEqual(gate.threshold(1.0), 0.36)
        self.assertAlmostEqual(gate.threshold(3.0), 0.36)
        self.assertAlmostEqual(gate_for(FakeModel(), print_at(0)).threshold(3.0), 0.5)  # awake, long: the full bar




class AdaptiveVoicePrintTests(Isolated):
    """D83: the print learns how the owner sounds on other microphones, and which voices are around them."""

    def gate(self, vector, threshold=0.5):
        return gate_for(FakeModel(vector), print_at(0, threshold))

    def test_a_confident_long_match_is_learned_and_lifts_the_same_voice_on_that_microphone(self):
        gate = self.gate(toward(0, 1, 0.6))
        check = gate.check(tone(2.0))
        self.assertTrue(gate.adapt(check))
        for _ in range(2):
            gate.adapt(gate.check(tone(2.0)))
        # The same voice on the new microphone, a bit further from the enrollment, now matches the learned clips.
        later = toward(0, 1, 0.45)
        self.assertGreater(gate.voice_print.score(later), 0.9)

    def test_short_weak_or_mixed_recordings_are_not_learned(self):
        self.assertFalse(self.gate(toward(0, 1, 0.6)).adapt(self.gate(toward(0, 1, 0.6)).check(tone(1.0))))  # short
        weak = self.gate(toward(0, 1, 0.45), threshold=0.4)
        self.assertFalse(weak.adapt(weak.check(tone(2.0))))  # accepted, but not confident enough to learn from
        gate = self.gate(toward(0, 1, 0.6))
        check = gate.check(tone(2.0))
        check.reason = "your voice, mixed"
        self.assertFalse(gate.adapt(check))

    def test_the_print_cannot_drift_away_from_the_enrollment(self):
        gate = self.gate(toward(0, 1, 0.6))
        gate.voice_print.learned = [axis(1)] * 3  # learned clips that point somewhere else
        drifting = gate_for(FakeModel(toward(1, 2, 0.95)), gate.voice_print)
        check = drifting.check(tone(2.0))
        self.assertTrue(check.accepted)  # it matches the learned clips ...
        self.assertFalse(drifting.adapt(check))  # ... but not the enrollment, so it is not learned

    def test_a_clear_other_voice_is_remembered_but_not_a_borderline_one(self):
        gate = self.gate(toward(0, 2, 0.1))
        self.assertTrue(gate.adapt(gate.check(tone(1.5))))
        self.assertEqual(len(gate.voice_print.others), 1)
        border = self.gate(toward(0, 2, 0.3))
        self.assertFalse(border.adapt(border.check(tone(1.5))))

    def test_a_borderline_recording_closer_to_you_than_to_known_voices_is_accepted(self):
        voice_print = print_at(0, 0.5)
        voice_print.others = [axis(5), axis(6), axis(7)]
        check = gate_for(FakeModel(toward(0, 1, 0.43)), voice_print).check(tone(2.0))
        self.assertTrue(check.accepted)
        self.assertIn("closer", check.reason)

    def test_without_known_voices_or_near_one_the_bar_stays(self):
        self.assertFalse(gate_for(FakeModel(toward(0, 1, 0.43)), print_at(0, 0.5)).check(tone(2.0)).accepted)
        voice_print = print_at(0, 0.5)
        voice_print.others = [axis(1), axis(1), axis(1)]  # the series sounds just like this recording
        self.assertFalse(gate_for(FakeModel(toward(0, 1, 0.43)), voice_print).check(tone(2.0)).accepted)

    def test_the_borderline_zone_has_a_floor(self):
        voice_print = print_at(0, 0.5)
        voice_print.others = [axis(5), axis(6), axis(7)]
        self.assertFalse(gate_for(FakeModel(toward(0, 1, 0.32)), voice_print).check(tone(2.0)).accepted)

    def test_the_banks_are_saved_capped_and_restored(self):
        voice_print = print_at(0)
        for index in range(voiceprint.MAX_LEARNED + 10):
            voice_print.learn(toward(0, 1 + index % 5, 0.7))
        for index in range(70):
            voice_print.remember_other(axis(10 + index % 50))
        save_print(voice_print)
        restored = load_print()
        self.assertEqual(len(restored.learned), voiceprint.MAX_LEARNED)
        self.assertEqual(len(restored.others), voiceprint.MAX_OTHERS)
        np.testing.assert_allclose(restored.learned[-1], voice_print.learned[-1], atol=1e-3)

    def test_voice_training_hears_a_shout_that_the_average_alone_would_miss(self):
        # D112: normal clips near axis 0; shouted ones sound different (another direction); TV voices far away.
        normal = [toward(0, 10 + k, 0.9) for k in range(8)]
        shout_direction = voiceprint._unit(0.1 * axis(0) + 0.99 * axis(1))
        shout = [voiceprint._unit(0.9 * shout_direction + 0.44 * axis(20 + k)) for k in range(4)]
        tv = [toward(2, 40 + k, 0.9) for k in range(5)]
        was_you = [voiceprint._unit(0.9 * shout_direction + 0.44 * axis(45))]  # turned away earlier, really you
        voice_print = voiceprint.build_trained_print(normal + shout, ["normal"] * 8 + ["loud"] * 4, tv + was_you)
        new_shout = voiceprint._unit(0.9 * shout_direction + 0.44 * axis(30))

        self.assertLess(similarity(voice_print.centroid, new_shout), voice_print.threshold)  # the average misses it
        with quiet():
            self.assertTrue(gate_for(FakeModel(new_shout), voice_print).check(tone(2.0)).accepted)
            self.assertFalse(gate_for(FakeModel(toward(2, 49, 0.9)), voice_print).check(tone(2.0)).accepted)
        calibration = voice_print.calibration
        self.assertEqual(calibration["dropped_others"], 1)
        self.assertEqual(len(voice_print.others), 5)
        self.assertLess(voice_print.threshold, calibration["owner_low"])
        self.assertGreater(voice_print.threshold, calibration["others_high"])
        self.assertEqual(set(calibration["by_style"]), {"normal", "loud"})
        restored = VoicePrint.from_json(json.loads(json.dumps(voice_print.to_json())))
        self.assertEqual((len(restored.trained), restored.styles, restored.calibration), (12, voice_print.styles, calibration))
        self.assertAlmostEqual(restored.score(new_shout), voice_print.score(new_shout), places=2)

    def test_training_keeps_the_raw_audio_for_a_better_model_later(self):
        voiceprint.save_training_clip(tone(1.0), "soft", 3)
        self.assertTrue((self.home / "voice_training" / "03-soft.wav").exists())

    def test_a_quiet_voice_is_not_cut_away_as_silence(self):
        soft = np.concatenate([silence(0.5) + 0.0003, tone(1.0, amplitude=0.004)])  # very quiet speech, faint hiss
        self.assertGreater(len(voiced_part(soft)), 0.9 * SAMPLE_RATE)

    def test_an_old_print_without_banks_still_loads(self):
        data = print_at(0).to_json()
        del data["learned"], data["others"]
        data["version"] = 1
        restored = VoicePrint.from_json(data)
        self.assertEqual((restored.learned, restored.others), ([], []))


if __name__ == "__main__":
    unittest.main()
