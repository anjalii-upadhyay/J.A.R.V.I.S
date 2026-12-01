# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L108-109 def _home
# L112-113 def model_path
# L116-117 def print_path
# L120-121 def enabled
# L124 --- turning audio into a voice embedding ---
# L126-140 def voiced_part: Keep only the parts of a recording where someone is actually speaking (…
# L143-157 def _features: 80 log-mel filterbank values every 10 ms, the way the model was trained…
# L160-179 class VoiceModel: The speaker-embedding network, loaded once (about 0.03 s per recording…
#   L163-172 __init__
#   L174-179 embed: One unit-length 512-number description of the voice in `samples` (16 kH…
# L186-191 def voice_model
# L194-197 def _unit
# L200-201 def similarity
# L204 --- your voice print ---
# L215-220 def _top_mean: The average similarity of `embedding` to its `top` closest entries in `…
# L224-299 class VoicePrint
#   L239-243 enrolled_score: How close this is to what you recorded on purpose (the average, or your…
#   L245-249 score: How much this sounds like you: the enrollment, or your closest recent r…
#   L251-253 other_score: How much this sounds like the voices that were clearly not you (None un…
#   L255-256 learn
#   L258-259 remember_other
#   L261-277 to_json
#   L280-299 from_json
# L302-321 def build_print: Make a voice print from the enrollment recordings and pick a threshold…
# L327-365 def build_trained_print: The voice print from voice training (D112), with a bar measured on real…
# L368-383 def save_training_clip: Keep the raw training audio (~/.jarvis/voice_training), so a better voi…
# L386-392 def save_print
# L395-403 def load_print
# L406-407 def wake_names_path
# L410-419 def load_wake_names: How the recognizer writes "Jarvis" in your voice, learned while you set…
# L422-425 def save_wake_names
# L428-433 def forget_print
# L436 --- checking a recording ---
# L439-447 class VoiceCheck: What the voice check found in one recording.
# L450-454 def _env_float
# L457-622 class VoiceGate: Decides whether a recording is you. Without a voice print every recordi…
#   L465-468 __init__
#   L470-475 warm: Load the voice model now (in the background), so the first check is not…
#   L478-479 active
#   L483-487 _window_bar: The bar for one-second windows when looking for the owner inside a mixe…
#   L489-493 owner_bar: The score a short window needs to count as "the owner is speaking in th…
#   L495-507 window_score: How much about 1 s of audio (16 kHz floats) sounds like the owner: the…
#   L509-521 threshold
#   L523-564 check: Check one recording. `want_embedding` also returns the voice embedding…
#   L566-575 _closer_to_you: A borderline recording (a little under the bar) still counts as you whe…
#   L577-600 adapt: Learn from one checked recording, so the print follows how you really s…
#   L602-622 _your_parts: The parts of a recording that are your voice: one-second windows, half…
# ==== END FILE MAP ====
"""Your voice print: lets Jarvis tell your voice apart from other people's (speaker verification).

A small neural network (WeSpeaker CAM++, about 29 MB, Apache-2.0) turns a few seconds of speech into 512 numbers
that describe the voice rather than the words. Recordings of the same person give similar numbers; Jarvis
compares each new recording with the average of the sentences you read when you set it up, and a score
(cosine similarity, -1 to 1) above the threshold means "this is you".

Everything stays on the laptop: the model in ~/.jarvis/models, your voice print in ~/.jarvis/voiceprint.json.
JARVIS_VOICE_PRINT=off turns the check off without deleting anything.
"""

from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16000
DEFAULT_THRESHOLD = 0.5  # same person usually scores 0.6 to 0.85, different people 0.0 to 0.3
MIN_THRESHOLD = 0.35
SHORT_CLIP_FLOOR = 0.3  # the lowest threshold ever used, even for short recordings
MODEL_URL = (
    "https://huggingface.co/Wespeaker/wespeaker-voxceleb-campplus-LM/resolve/main/voxceleb_CAM%2B%2B_LM.onnx"
)

# Voice training (D112): lines read out loud in the ways the owner really talks to Jarvis, so a shout from the
# kitchen, a quiet voice at night and a quick mumble all match. (style, what Jarvis asks for, the line).
TRAINING_LINES = (
    ("normal", "your normal voice, at your normal distance", "Hey Jarvis, open YouTube in my Chrome profile."),
    ("normal", "", "Could you search for the best coffee shops near me?"),
    ("normal", "", "Remind me to call my friend about the project tomorrow evening."),
    ("normal", "", "Seven purple elephants were dancing quietly in the rain."),
    ("normal", "", "Jarvis, what is the weather like this weekend?"),
    ("loud", "LOUD now, as if you're shouting from another room", "Jarvis! Can you hear me from over here?"),
    ("loud", "", "Turn the volume down, it's way too loud!"),
    ("loud", "", "Hey Jarvis, stop the music right now!"),
    ("loud", "", "Jarvis, what time is it? I'm in the kitchen!"),
    ("soft", "softly now, as if someone next to you is asleep (quiet, not a whisper)", "Jarvis, set a quiet alarm for six thirty."),
    ("soft", "", "Hey Jarvis, read my new messages, softly please."),
    ("soft", "", "Pause the video, everyone is sleeping."),
    ("soft", "", "Jarvis, what's on my calendar tomorrow morning?"),
    ("fast", "fast and casual, the way you talk when you're busy", "Jarvis open Chrome and play some lo-fi real quick."),
    ("fast", "", "Ugh, remind me to submit the assignment before midnight."),
    ("fast", "", "Okay okay, skip this song and go to the next one."),
    ("tired", "tired and low, leaning back away from the laptop", "Jarvis... can you turn the brightness down a bit."),
    ("tired", "", "I'm done for today, what's left on my list?"),
    ("hinglish", "in Hinglish, the way you'd say it to a friend", "Jarvis, kal ka schedule batao please."),
    ("hinglish", "", "Arre Jarvis, music thoda slow kar do."),
)
ENROLLMENT_SENTENCES = tuple(line for _style, _hint, line in TRAINING_LINES)
MIN_ENROLLMENT_SECONDS = 1.2  # a clip with less actual speech than this is read again


def _home() -> Path:
    return Path(os.getenv("JARVIS_HOME") or Path.home() / ".jarvis")


def model_path() -> Path:
    return Path(os.getenv("JARVIS_VOICE_MODEL") or _home() / "models" / "campplus_lm.onnx")


def print_path() -> Path:
    return _home() / "voiceprint.json"


def enabled() -> bool:
    return os.getenv("JARVIS_VOICE_PRINT", "on").lower() not in {"0", "off", "no", "false"}


# --- turning audio into a voice embedding ---------------------------------------------------------------------

def voiced_part(samples: np.ndarray, frame_seconds: float = 0.02) -> np.ndarray:
    """Keep only the parts of a recording where someone is actually speaking (drops silence and the quiet lead-in).

    Silence carries no voice, and a recording that is half silence describes the voice less well.
    """
    samples = np.asarray(samples, dtype=np.float32)
    size = int(SAMPLE_RATE * frame_seconds)
    count = len(samples) // size
    if count == 0:
        return samples[:0]
    frames = samples[: count * size].reshape(count, size)
    loudness = np.sqrt(np.mean(frames**2, axis=1))
    # The fixed floor is low enough for a quiet voice on the laptop mic (D112: 0.004 cut parts of soft speech).
    gate = max(0.002, 0.12 * float(np.percentile(loudness, 95)))
    return frames[loudness > gate].reshape(-1)


def _features(samples: np.ndarray) -> np.ndarray:
    """80 log-mel filterbank values every 10 ms, the way the model was trained (Kaldi style, mean-normalised)."""
    import kaldi_native_fbank as knf

    options = knf.FbankOptions()
    options.frame_opts.samp_freq = SAMPLE_RATE
    options.frame_opts.dither = 0.0
    options.frame_opts.window_type = "hamming"
    options.mel_opts.num_bins = 80
    options.use_energy = False
    fbank = knf.OnlineFbank(options)
    fbank.accept_waveform(SAMPLE_RATE, (np.asarray(samples, dtype=np.float32) * 32768.0).tolist())
    fbank.input_finished()
    frames = np.stack([fbank.get_frame(index) for index in range(fbank.num_frames_ready)])
    return (frames - frames.mean(axis=0)).astype(np.float32)


class VoiceModel:
    """The speaker-embedding network, loaded once (about 0.03 s per recording on this laptop's CPU)."""

    def __init__(self, path: Path | None = None):
        import onnxruntime

        path = path or model_path()
        if not path.exists():
            raise FileNotFoundError(f"The voice model is missing: {path}. Download it from {MODEL_URL}")
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 2  # small model: leave the other cores to Whisper
        self._session = onnxruntime.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
        self._lock = threading.Lock()

    def embed(self, samples: np.ndarray) -> np.ndarray:
        """One unit-length 512-number description of the voice in `samples` (16 kHz floats from -1 to 1)."""
        features = _features(samples)
        with self._lock:
            output = self._session.run(["embs"], {"feats": features[None]})[0][0]
        return _unit(output)


_model: VoiceModel | None = None
_model_lock = threading.Lock()


def voice_model() -> VoiceModel:
    global _model
    with _model_lock:
        if _model is None:
            _model = VoiceModel()
        return _model


def _unit(vector: np.ndarray) -> np.ndarray:
    vector = np.asarray(vector, dtype=np.float32)
    norm = float(np.linalg.norm(vector))
    return vector / norm if norm > 0 else vector


def similarity(first: np.ndarray, second: np.ndarray) -> float:
    return float(np.dot(_unit(first), _unit(second)))


# --- your voice print -----------------------------------------------------------------------------------------

MAX_LEARNED = 60  # your own recent, confidently matched recordings (D83; 60 since D112)
MAX_OTHERS = 60  # recordings that were clearly someone else: a series, guests, a call (D83)
LEARN_MIN_SCORE = 0.5  # a recording is learned from only when it matched at least this well ...
LEARN_MIN_ENROLLED = 0.42  # ... and still matches the enrollment itself this well, so the print cannot drift away
LEARN_MIN_SECONDS = 1.5
OTHER_MAX_SCORE = 0.22  # a recording this far from you is kept as an example of "not you"
OTHER_MIN_SECONDS = 1.0


def _top_mean(bank: list[np.ndarray], embedding: np.ndarray, top: int = 3) -> float | None:
    """The average similarity of `embedding` to its `top` closest entries in `bank` (None for a small bank)."""
    if len(bank) < top:
        return None
    scores = np.sort(np.stack(bank) @ _unit(embedding))[-top:]
    return float(np.mean(scores))


@dataclass
class VoicePrint:
    centroid: np.ndarray  # the average of your enrollment recordings, unit length
    threshold: float = DEFAULT_THRESHOLD
    clip_scores: list[float] = field(default_factory=list)  # how well each enrollment clip matched the others
    created: str = ""
    # Enrollment happens once, on one microphone and in one room. These two banks let the print keep up with how
    # you actually sound to Jarvis (earbuds, laptop mic, a noisy room) and with which voices are around you (D83).
    learned: list[np.ndarray] = field(default_factory=list)
    others: list[np.ndarray] = field(default_factory=list)
    # Voice training (D112): every training clip is kept with its style, because one average cannot describe both
    # a shout and a quiet voice. A recording matches when it is close to the two nearest training clips.
    trained: list[np.ndarray] = field(default_factory=list)
    styles: list[str] = field(default_factory=list)
    calibration: dict = field(default_factory=dict)

    def enrolled_score(self, embedding: np.ndarray) -> float:
        """How close this is to what you recorded on purpose (the average, or your nearest training clips)."""
        average = similarity(self.centroid, embedding)
        nearest = _top_mean(self.trained, embedding, top=2) if len(self.trained) >= 4 else None
        return average if nearest is None else max(average, nearest)

    def score(self, embedding: np.ndarray) -> float:
        """How much this sounds like you: the enrollment, or your closest recent recordings, whichever is closer."""
        enrolled = self.enrolled_score(embedding)
        recent = _top_mean(self.learned, embedding)
        return enrolled if recent is None else max(enrolled, recent)

    def other_score(self, embedding: np.ndarray) -> float | None:
        """How much this sounds like the voices that were clearly not you (None until enough are known)."""
        return _top_mean(self.others, embedding)

    def learn(self, embedding: np.ndarray) -> None:
        self.learned = (self.learned + [_unit(embedding)])[-MAX_LEARNED:]

    def remember_other(self, embedding: np.ndarray) -> None:
        self.others = (self.others + [_unit(embedding)])[-MAX_OTHERS:]

    def to_json(self) -> dict:
        def vectors(bank):
            return [[round(float(value), 4) for value in vector] for vector in bank]

        return {
            "version": 2,
            "model": "wespeaker-voxceleb-campplus-LM",
            "centroid": [round(float(value), 6) for value in self.centroid],
            "threshold": round(self.threshold, 3),
            "clip_scores": [round(value, 3) for value in self.clip_scores],
            "created": self.created,
            "learned": vectors(self.learned),
            "others": vectors(self.others),
            "trained": vectors(self.trained),
            "styles": list(self.styles),
            "calibration": self.calibration,
        }

    @classmethod
    def from_json(cls, data: dict) -> "VoicePrint":
        centroid = np.asarray(data["centroid"], dtype=np.float32)
        if centroid.shape != (512,):
            raise ValueError("The saved voice print has the wrong size.")

        def bank(name, limit):
            vectors = [np.asarray(vector, dtype=np.float32) for vector in data.get(name) or []]
            return [_unit(vector) for vector in vectors if vector.shape == (512,)][-limit:]

        return cls(
            centroid=_unit(centroid),
            threshold=float(data.get("threshold", DEFAULT_THRESHOLD)),
            clip_scores=[float(value) for value in data.get("clip_scores", [])],
            created=str(data.get("created", "")),
            learned=bank("learned", MAX_LEARNED),
            others=bank("others", MAX_OTHERS),
            trained=bank("trained", 200),
            styles=[str(style) for style in data.get("styles") or []],
            calibration=dict(data.get("calibration") or {}),
        )


def build_print(embeddings: list[np.ndarray]) -> VoicePrint:
    """Make a voice print from the enrollment recordings and pick a threshold that suits this voice.

    Each clip is scored against the average of the others. If even your own clips match only weakly (a noisy
    room, a quiet microphone), the threshold is lowered so Jarvis does not start ignoring you, but never
    below MIN_THRESHOLD, where other people would start to pass.
    """
    if len(embeddings) < 3:
        raise ValueError("A voice print needs at least three recordings.")
    vectors = [_unit(vector) for vector in embeddings]
    centroid = _unit(np.mean(vectors, axis=0))
    scores = []
    for index, vector in enumerate(vectors):
        others = _unit(np.mean([other for position, other in enumerate(vectors) if position != index], axis=0))
        scores.append(similarity(others, vector))
    threshold = DEFAULT_THRESHOLD
    lowest = min(scores)
    if lowest - 0.1 < threshold:
        threshold = max(MIN_THRESHOLD, lowest - 0.1)
    return VoicePrint(centroid, threshold, scores, time.strftime("%Y-%m-%d %H:%M"))


LIKELY_YOU = 0.45  # a saved "other voice" this close to the new training was probably you, turned away before


def build_trained_print(embeddings: list[np.ndarray], styles: list[str], others: list[np.ndarray] = ()) -> VoicePrint:
    """The voice print from voice training (D112), with a bar measured on real data instead of guessed.

    Each training clip is scored as if it were new (against all the OTHER clips), so `owner_low` is how low your
    own voice really goes. Saved voices that were not you (a series, guests) are scored the same way: `others_high`.
    The bar sits under your lowest clip, above the other voices, and never above the old default. When the two
    overlap (it can happen with a TV voice like yours), the bar goes halfway and the overlap is reported.
    """
    if len(embeddings) < 4:
        raise ValueError("Voice training needs at least four recordings.")
    vectors = [_unit(vector) for vector in embeddings]
    styles = (list(styles) + ["normal"] * len(vectors))[: len(vectors)]
    loo, by_style = [], {}
    for index, vector in enumerate(vectors):
        rest = [other for position, other in enumerate(vectors) if position != index]
        trial = VoicePrint(_unit(np.mean(rest, axis=0)), trained=rest)
        score = trial.enrolled_score(vector)
        loo.append(score)
        by_style[styles[index]] = round(min(by_style.get(styles[index], 1.0), score), 3)
    voice_print = VoicePrint(_unit(np.mean(vectors, axis=0)), DEFAULT_THRESHOLD, [round(s, 3) for s in loo],
                             time.strftime("%Y-%m-%d %H:%M"), trained=vectors, styles=styles[: len(vectors)])
    kept = [_unit(o) for o in others if voice_print.enrolled_score(o) < LIKELY_YOU]
    voice_print.others = kept[-MAX_OTHERS:]
    owner_low = min(loo)
    others_high = max((voice_print.enrolled_score(o) for o in kept), default=None)
    threshold = min(DEFAULT_THRESHOLD, owner_low - 0.05)
    overlap = others_high is not None and others_high + 0.03 > threshold
    if overlap and others_high < owner_low:
        threshold = (owner_low + others_high) / 2
    # When an other voice scores above your lowest clip, you still win: the owner asked to be heard every time.
    voice_print.threshold = float(min(DEFAULT_THRESHOLD, max(SHORT_CLIP_FLOOR, threshold)))
    voice_print.calibration = {
        "owner_low": round(owner_low, 3),
        "others_high": None if others_high is None else round(others_high, 3),
        "by_style": by_style,
        "dropped_others": len(others) - len(kept),
        "overlap": bool(overlap),
    }
    return voice_print


def save_training_clip(samples: np.ndarray, style: str, index: int) -> None:
    """Keep the raw training audio (~/.jarvis/voice_training), so a better voice model later can re-learn from it
    without asking the owner to read everything again. Never raises."""
    try:
        import wave

        folder = _home() / "voice_training"
        folder.mkdir(parents=True, exist_ok=True)
        pcm = (np.clip(np.asarray(samples, dtype=np.float32), -1, 1) * 32767).astype("<i2").tobytes()
        with wave.open(str(folder / f"{index:02d}-{style}.wav"), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(SAMPLE_RATE)
            out.writeframes(pcm)
    except Exception as error:
        print(f"Jarvis: could not keep the training clip ({error}).")


def save_print(voice_print: VoicePrint) -> Path:
    path = print_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(voice_print.to_json()), encoding="utf-8")
    temporary.replace(path)
    return path


def load_print() -> VoicePrint | None:
    path = print_path()
    if not path.exists():
        return None
    try:
        return VoicePrint.from_json(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Jarvis: ignoring an unreadable voice print ({error}).")
        return None


def wake_names_path() -> Path:
    return _home() / "wake_names.json"


def load_wake_names() -> frozenset[str]:
    """How the recognizer writes "Jarvis" in your voice, learned while you set up your voice print."""
    try:
        names = json.loads(wake_names_path().read_text(encoding="utf-8"))
        return frozenset(str(name) for name in names if isinstance(name, str))
    except FileNotFoundError:
        return frozenset()
    except (OSError, ValueError) as error:
        print(f"Jarvis: ignoring an unreadable wake_names.json ({error}).")
        return frozenset()


def save_wake_names(names) -> None:
    path = wake_names_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sorted(names)), encoding="utf-8")


def forget_print() -> bool:
    try:
        print_path().unlink()
        return True
    except FileNotFoundError:
        return False


# --- checking a recording -------------------------------------------------------------------------------------

@dataclass
class VoiceCheck:
    """What the voice check found in one recording."""

    accepted: bool
    score: float | None  # None when it was not compared (no voice print, or too little speech to judge)
    seconds: float  # how much actual speech the recording held
    embedding: np.ndarray | None = None
    reason: str = ""
    samples: np.ndarray | None = None  # only your parts of the recording, when it was mixed with other voices


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


class VoiceGate:
    """Decides whether a recording is you. Without a voice print every recording passes.

    Short recordings carry less of the voice, so up to 1.5 s gets a threshold 0.05 lower. With a voice print,
    a blip under a quarter of a second (too short to judge) is dropped: letting short clips through unjudged
    let snippets of a series playing in the background get answered.
    """

    def __init__(self, model_factory=voice_model, voice_print: VoicePrint | None = None, *, load: bool = True):
        self._model_factory = model_factory
        self.voice_print = voice_print if voice_print is not None else (load_print() if load else None)
        self.last: VoiceCheck | None = None

    def warm(self) -> None:
        """Load the voice model now (in the background), so the first check is not slow."""
        try:
            self._model_factory()
        except Exception as error:
            print(f"Jarvis: the voice model could not be loaded ({error}).")

    @property
    def active(self) -> bool:
        return self.voice_print is not None and enabled()

    in_conversation = False  # set by the server while Jarvis is awake (see threshold)

    def _window_bar(self) -> float:
        """The bar for one-second windows when looking for the owner inside a mixed recording. Fixed (base minus
        0.05), not the awake or asleep bar: the lenient bars are for whole short commands, not for picking parts."""
        base = _env_float("JARVIS_VOICE_PRINT_THRESHOLD", self.voice_print.threshold if self.voice_print else DEFAULT_THRESHOLD)
        return max(SHORT_CLIP_FLOOR, base - 0.05)

    def owner_bar(self) -> float:
        """The score a short window needs to count as "the owner is speaking in this window" (used to end a turn when
        the owner stops talking while a video keeps playing: the video alone scored 0.02 to 0.2, the owner over a
        video 0.35 to 0.5). JARVIS_OWNER_WINDOW_BAR changes it."""
        return _env_float("JARVIS_OWNER_WINDOW_BAR", 0.30)

    def window_score(self, samples: np.ndarray) -> float | None:
        """How much about 1 s of audio (16 kHz floats) sounds like the owner: the cosine score of its voiced part
        against the voice print. None when there is nothing to judge (no voice print, the check switched off, under
        0.3 s of voiced audio) or the model fails. Never raises, and does not touch `last`."""
        try:
            if not self.active:
                return None
            speech = voiced_part(samples)
            if len(speech) < SAMPLE_RATE * 0.3:
                return None
            return float(self.voice_print.score(self._model_factory().embed(speech)))
        except Exception:
            return None

    def threshold(self, seconds: float) -> float:
        base = _env_float("JARVIS_VOICE_PRINT_THRESHOLD", self.voice_print.threshold if self.voice_print else DEFAULT_THRESHOLD)
        if not self.in_conversation and self.voice_print is not None:
            # Asleep, waking also needs the name (or the model's judgement), so the voice bar can be lower: the
            # owner's wake attempts over a video scored 0.33 to 0.46 with a voice print made on another mic.
            return max(SHORT_CLIP_FLOOR, min(base, _env_float("JARVIS_VOICE_PRINT_ASLEEP", 0.36)))
        if seconds < _env_float("JARVIS_VOICE_PRINT_LONG_SECONDS", 1.5):
            if self.in_conversation:
                # Awake and mid-conversation, a short command ("pause", "lower it") said over a playing video
                # scores lower (0.35 to 0.41 seen) while the video alone stays under about 0.2. Asleep stays strict.
                return max(SHORT_CLIP_FLOOR, _env_float("JARVIS_VOICE_PRINT_AWAKE_SHORT", 0.33))
            return max(SHORT_CLIP_FLOOR, base - 0.05)  # a little lenient, but never so low that anyone passes
        return base

    def check(self, samples: np.ndarray, *, want_embedding: bool = False) -> VoiceCheck:
        """Check one recording. `want_embedding` also returns the voice embedding (used while enrolling)."""
        speech = voiced_part(samples)
        seconds = len(speech) / SAMPLE_RATE
        if not (self.active or want_embedding):
            return VoiceCheck(True, None, seconds, reason="no voice print")
        if seconds < _env_float("JARVIS_VOICE_PRINT_MIN_SECONDS", 0.25):
            # A blip too short to hold a word. Without a voice print (or while enrolling) it passes as before;
            # with one it is dropped: short snippets of a series in the background were getting through.
            result = VoiceCheck(not self.active, None, seconds, reason="too short to judge")
            self.last = result
            return result
        try:
            embedding = self._model_factory().embed(speech)
        except Exception as error:  # a missing model or package must never make Jarvis deaf
            print(f"Jarvis: voice check unavailable ({error}); letting the recording through.")
            return VoiceCheck(True, None, seconds, reason="voice check unavailable")
        if not self.active:
            return VoiceCheck(True, None, seconds, embedding, reason="no voice print")
        score = self.voice_print.score(embedding)
        threshold = self.threshold(seconds)
        accepted = score >= threshold
        result = VoiceCheck(accepted, score, seconds, embedding, "your voice" if accepted else "not your voice")
        if not accepted and self._closer_to_you(embedding, score, threshold):
            result = VoiceCheck(True, score, seconds, embedding, "your voice, closer to you than to other voices")
            accepted = True
        audio = np.asarray(samples, dtype=np.float32)
        if not accepted and seconds >= 1.5 and score >= _env_float("JARVIS_VOICE_PRINT_MIXED_HINT", 0.15):
            # As a whole it is not you, but there is a trace of you: perhaps you spoke over a series or other
            # people. Look at it a second at a time and keep only the parts that are clearly your voice.
            mine = self._your_parts(audio, keep_at=self._window_bar(), need=self._window_bar() + 0.05)
            if mine is not None:
                kept, best = mine
                result = VoiceCheck(True, best, len(voiced_part(kept)) / SAMPLE_RATE, embedding, "your voice, mixed", kept)
        elif accepted and seconds >= 2.5:
            # You, but a longer recording may also hold someone else (the series before or after you spoke): cut
            # out the stretches that are clearly not you, so their words are not transcribed as yours.
            mine = self._your_parts(audio, keep_at=self._window_bar() - 0.2, need=-1.0)
            if mine is not None and len(mine[0]) < 0.85 * len(audio):
                result.samples = mine[0]
        self.last = result
        return result

    def _closer_to_you(self, embedding: np.ndarray, score: float, threshold: float) -> bool:
        """A borderline recording (a little under the bar) still counts as you when it is clearly closer to you
        than to every voice Jarvis has already turned away. Your own voice on another microphone scored 0.41 to
        0.48 and was ignored, while a series scored under 0.31 (D83). JARVIS_VOICE_PRINT_GRAY and
        JARVIS_VOICE_PRINT_MARGIN change the zone and the margin; the floor is never below 0.33."""
        others = self.voice_print.other_score(embedding)
        if others is None:
            return False
        floor = max(SHORT_CLIP_FLOOR + 0.03, threshold - _env_float("JARVIS_VOICE_PRINT_GRAY", 0.12))
        return score >= floor and score - others >= _env_float("JARVIS_VOICE_PRINT_MARGIN", 0.15)

    def adapt(self, check: VoiceCheck) -> bool:
        """Learn from one checked recording, so the print follows how you really sound (D83). Returns True when the
        print changed (the caller saves it now and then).

        Only clear cases count: a confident match of yours (that still matches the enrollment, so the print cannot
        drift to someone else) with nobody else cut out of it, or a clear "not you" of at least a second.
        """
        if not self.active or check.embedding is None or check.score is None:
            return False
        if check.accepted:
            if (
                check.reason == "your voice"
                and check.samples is None
                and check.seconds >= LEARN_MIN_SECONDS
                and check.score >= max(LEARN_MIN_SCORE, self.threshold(check.seconds))
                and self.voice_print.enrolled_score(check.embedding) >= LEARN_MIN_ENROLLED
            ):
                self.voice_print.learn(check.embedding)
                return True
            return False
        if check.seconds >= OTHER_MIN_SECONDS and check.score <= OTHER_MAX_SCORE:
            self.voice_print.remember_other(check.embedding)
            return True
        return False

    def _your_parts(self, samples: np.ndarray, keep_at: float, need: float):
        """The parts of a recording that are your voice: one-second windows, half a second apart, kept (with a little
        padding) when they score at least `keep_at`, joined together, with the best window's score. None unless at
        least a second is kept and the best window reaches `need`."""
        window, hop, pad = SAMPLE_RATE, SAMPLE_RATE // 2, SAMPLE_RATE // 5
        if len(samples) < window:
            return None
        keep = np.zeros(len(samples), dtype=bool)
        best = -1.0
        model = self._model_factory()
        for start in list(range(0, len(samples) - window + 1, hop))[:60]:  # at most 30 s of audio
            speech = voiced_part(samples[start:start + window])
            if len(speech) < SAMPLE_RATE * 0.4:
                continue
            score = self.voice_print.score(model.embed(speech))
            best = max(best, score)
            if score >= keep_at:
                keep[max(0, start - pad):start + window + pad] = True
        if keep.sum() < SAMPLE_RATE or best < need:
            return None
        return samples[keep], best
