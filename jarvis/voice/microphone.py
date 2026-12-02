# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L62-71 class SpeechTurnDetector: Finish a turn only after speech was detected and VAD returns to quiet.
#   L65-66 __init__
#   L68-71 observe
# L74-86 def _whisper_model
# L89-94 def preload_whisper: Load the speech recognizer ahead of time. Failures are left for the fir…
# L97-99 def _end_pause: How long a pause means "I'm done" after a short remark or command.
# L102-104 def _long_end_pause: The longer pause allowed once you have been talking for a while, as in…
# L107-112 def _owner_wait: How long speech may go on without the owner's voice being heard in it b…
# L120-135 def _chat_vad
# L138-151 def barge_in_vad: The detector that listens for you talking over Jarvis. Stricter than th…
# L154-161 def _owner_in: Is the owner speaking in these frames? A failing callback counts as "no…
# L164-273 def _record_until_silence: Collect audio until you finish a sentence.
# L276-309 def _record
# L312-319 class Heard: What was recognized, plus how sure the recognizer was about its very la…
# L322-325 def _rejected
# L328 --- Whisper large-v3-turbo on Groq ---
# L338-340 def _cloud_stt_enabled
# L343-350 def _wav
# L353-354 def _field
# L357-428 def _transcribe_with_groq: Transcribe on Groq, or return None (then the local model is used).
# L431-434 def warm_cloud_stt: Open the connection to Groq at start-up, so the first thing you say is…
# L440-452 def quick_transcript: A short snippet as text, for deciding about it (the owner's word said w…
# L455-507 def _transcribe_frames
# L510-592 def transcribe_microphone: Record until a pause ends the detected speech turn, then transcribe loc…
# ==== END FILE MAP ====
"""Automatic speech-turn recording and local Whisper transcription.

Audio can come from the laptop's microphone (the default) or from a queue of frames that something
else fills, such as a phone streaming its microphone to the web console.
"""

import asyncio
import io
import os
import wave
import queue
import threading
import time
from collections.abc import Callable

import numpy as np
import pyaudio
from dotenv import load_dotenv
from faster_whisper import WhisperModel
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams, VADState

load_dotenv()

SAMPLE_RATE = 16000
CHUNK_SIZE = 1024
FRAME_BYTES = CHUNK_SIZE * 2  # one frame is CHUNK_SIZE 16-bit samples
FRAME_SECONDS = CHUNK_SIZE / SAMPLE_RATE  # 64 ms of audio per frame
DEFAULT_SPEECH_START_TIMEOUT = 10.0
DEFAULT_MAX_RECORDING_SECONDS = 60.0
PRE_ROLL_FRAMES = 16  # about one second of audio kept from before speech is detected
_model: WhisperModel | None = None
_model_lock = threading.Lock()


class SpeechTurnDetector:
    """Finish a turn only after speech was detected and VAD returns to quiet."""

    def __init__(self):
        self.speech_started = False

    def observe(self, state: VADState) -> bool:
        if state == VADState.SPEAKING:
            self.speech_started = True
        return self.speech_started and state == VADState.QUIET


def _whisper_model() -> WhisperModel:
    global _model
    with _model_lock:
        if _model is None:
            # base.en is about three times faster than small.en on this laptop's CPU (0.6 s against 1.8 s for a
            # three second sentence) and got the same words in testing. Set JARVIS_WHISPER_MODEL=small.en for
            # more accuracy on hard audio, at the cost of a slower reply.
            _model = WhisperModel(
                os.getenv("JARVIS_WHISPER_MODEL", "base.en"),
                device=os.getenv("JARVIS_WHISPER_DEVICE", "cpu"),
                compute_type=os.getenv("JARVIS_WHISPER_COMPUTE", "int8"),
            )
        return _model


def preload_whisper() -> None:
    """Load the speech recognizer ahead of time. Failures are left for the first real use to report."""
    try:
        _whisper_model()
    except Exception as error:
        print(f"Whisper could not be preloaded: {error}")


def _end_pause() -> float:
    """How long a pause means "I'm done" after a short remark or command."""
    return float(os.getenv("JARVIS_CHAT_VAD_STOP_SECS", "0.5"))


def _long_end_pause() -> float:
    """The longer pause allowed once you have been talking for a while, as in the middle of a story."""
    return max(_end_pause(), float(os.getenv("JARVIS_CHAT_LONG_PAUSE_SECS", "0.9")))


def _owner_wait() -> float:
    """How long speech may go on without the owner's voice being heard in it before the turn is given up."""
    try:
        return float(os.getenv("JARVIS_OWNER_WAIT_SECONDS", "4.0"))
    except ValueError:
        return 4.0


OWNER_WINDOW_FRAMES = 16  # the last second of audio is judged ...
OWNER_EVERY_FRAMES = 8  # ... every half second
OWNER_END_MARGIN_SECONDS = 0.3  # added to the end pause when the owner's voice is what is being waited for


def _chat_vad() -> SileroVADAnalyzer:
    analyzer = SileroVADAnalyzer(
        sample_rate=SAMPLE_RATE,
        params=VADParams(
            confidence=float(os.getenv("JARVIS_CHAT_VAD_CONFIDENCE", "0.7")),
            start_secs=float(os.getenv("JARVIS_CHAT_VAD_START_SECS", "0.2")),
            # The detector reports "quiet" after the longest pause we allow; the recorder ends the turn earlier
            # than that when the pause is long enough for the talking so far (see _record_until_silence).
            stop_secs=_long_end_pause() + 0.2,
            min_volume=float(os.getenv("JARVIS_VAD_MIN_VOLUME", "0.2")),
        ),
    )
    # Pipecat's transports normally make this call when a pipeline starts. Without it the analyzer has
    # no frame size yet and fails on the first audio ("no attribute '_vad_frames_num_bytes'").
    analyzer.set_sample_rate(SAMPLE_RATE)
    return analyzer


def barge_in_vad() -> SileroVADAnalyzer:
    """The detector that listens for you talking over Jarvis. Stricter than the normal one (surer it is speech,
    louder, and for longer), so the leftovers of Jarvis's own voice on a phone speaker do not cut it off."""
    analyzer = SileroVADAnalyzer(
        sample_rate=SAMPLE_RATE,
        params=VADParams(
            confidence=float(os.getenv("JARVIS_BARGE_IN_CONFIDENCE", "0.8")),
            start_secs=float(os.getenv("JARVIS_BARGE_IN_START_SECS", "0.3")),
            stop_secs=0.3,
            min_volume=float(os.getenv("JARVIS_BARGE_IN_MIN_VOLUME", "0.35")),
        ),
    )
    analyzer.set_sample_rate(SAMPLE_RATE)
    return analyzer


def _owner_in(owner_present: Callable[[np.ndarray], bool | None], window: list[bytes]) -> bool:
    """Is the owner speaking in these frames? A failing callback counts as "not the owner" and never stops the
    recording."""
    try:
        samples = np.frombuffer(b"".join(window), dtype=np.int16).astype(np.float32) / 32768.0
        return owner_present(samples) is True
    except Exception:
        return False


async def _record_until_silence(
    frame_queue: queue.Queue[bytes],
    stop_event: threading.Event,
    vad: SileroVADAnalyzer,
    *,
    start_timeout: float,
    max_duration: float,
    clock: Callable[[], float] = time.monotonic,
    overflow_event: threading.Event | None = None,
    on_pause: Callable[[float], None] | None = None,
    pause_seconds: float = 0.35,
    min_speech_seconds: float = 3.5,
    end_pause_seconds: float | None = None,
    long_end_pause_seconds: float | None = None,
    long_speech_seconds: float = 4.0,
    owner_present: Callable[[np.ndarray], bool | None] | None = None,
    owner_wait_seconds: float | None = None,
) -> list[bytes]:
    """Collect audio until you finish a sentence.

    `on_pause(seconds_spoken)` is called once at the start of a short pause in the middle of a long stretch of
    talking (at least `min_speech_seconds` so far), which is when a listener says "mm-hmm".

    A turn ends when you have been quiet for `end_pause_seconds`, or for the longer `long_end_pause_seconds` once
    you have been talking for `long_speech_seconds`: people pause longer in the middle of a story than after a
    quick command. Without these the voice detector's own end-of-speech time is used.

    `owner_present(samples)` (optional) is shown the last second of audio (16 kHz floats) every half second once
    speech has started and says whether the owner is speaking in it (False or None: not the owner). It is for a
    video playing on the same laptop, whose voices keep the detector "speaking" after the owner has stopped:
      * once the owner was heard in this turn, the turn ends when no window has had the owner for the end pause
        plus 0.3 s (the long pause after a long stretch of the owner talking), even if the detector still hears
        speech; the detector's own end rules keep working in parallel, whichever ends first;
      * if speech started but the owner was not heard within `owner_wait_seconds` (default 4, env
        JARVIS_OWNER_WAIT_SECONDS) the turn is given up and the frames are returned as they are (the voice check
        then rejects them), so a video cannot hold the loop.
    The whole recording is always returned, never trimmed. Timing here counts audio frames (64 ms each).
    """
    started_at = clock()
    detector = SpeechTurnDetector()
    frames = []
    frame_index = 0
    speech_frames = 0
    stopping_frames = 0
    pause_frames = max(1, round(pause_seconds / FRAME_SECONDS))
    speech_start_index: int | None = None
    owner_first_index: int | None = None  # where the first window with the owner began
    owner_last_index: int | None = None  # where the latest window with the owner ended
    if owner_present is not None and owner_wait_seconds is None:
        owner_wait_seconds = _owner_wait()
    while not stop_event.is_set():
        elapsed = clock() - started_at
        if elapsed >= max_duration:
            break
        if not detector.speech_started and elapsed >= start_timeout:
            break

        if overflow_event is not None and overflow_event.is_set():
            raise RuntimeError("Microphone audio could not be processed quickly enough. Try again.")
        try:
            frame = frame_queue.get_nowait()
        except queue.Empty:
            await asyncio.sleep(0.01)
            continue
        frames.append(frame)
        frame_index += 1
        if not detector.speech_started and len(frames) > PRE_ROLL_FRAMES:
            del frames[0]  # before anyone speaks, keep only a short lead-in so long silences are not transcribed
        state = await vad.analyze_audio(frame)
        finished = detector.observe(state)
        if detector.speech_started:
            speech_frames += 1
            if speech_start_index is None:
                speech_start_index = frame_index
        if state == VADState.STOPPING:
            stopping_frames += 1
            if (
                on_pause is not None
                and stopping_frames == pause_frames
                and speech_frames * FRAME_SECONDS >= min_speech_seconds
            ):
                try:
                    on_pause(speech_frames * FRAME_SECONDS)
                except Exception:  # a failing listener must never lose what you are saying
                    pass
            if end_pause_seconds is not None:
                talked = speech_frames * FRAME_SECONDS
                needed = long_end_pause_seconds if long_end_pause_seconds and talked >= long_speech_seconds else end_pause_seconds
                if stopping_frames * FRAME_SECONDS >= needed:
                    finished = True
        else:
            stopping_frames = 0
        if owner_present is not None and speech_start_index is not None and not finished:
            if frame_index % OWNER_EVERY_FRAMES == 0 and _owner_in(owner_present, frames[-OWNER_WINDOW_FRAMES:]):
                if owner_first_index is None:
                    owner_first_index = max(0, frame_index - OWNER_WINDOW_FRAMES)
                owner_last_index = frame_index
            if owner_last_index is None:
                # Speech, but never the owner's voice: a video, or someone else. Give the turn up.
                finished = (frame_index - speech_start_index) * FRAME_SECONDS >= owner_wait_seconds
            else:
                base = end_pause_seconds if end_pause_seconds is not None else _end_pause()
                long_pause = long_end_pause_seconds or base
                owner_talked = (owner_last_index - owner_first_index) * FRAME_SECONDS
                needed = (long_pause if owner_talked >= long_speech_seconds else base) + OWNER_END_MARGIN_SECONDS
                finished = (frame_index - owner_last_index) * FRAME_SECONDS >= needed
        if finished:
            break
    # Never hand silence to Whisper: it invents words ("Thank you.") for audio with no speech in it.
    return frames if detector.speech_started else []


def _record(
    frame_queue: queue.Queue[bytes],
    stop_event: threading.Event,
    overflow_event: threading.Event | None = None,
    *,
    start_timeout: float | None = None,
    on_pause: Callable[[float], None] | None = None,
    owner_present: Callable[[np.ndarray], bool | None] | None = None,
) -> list[bytes]:
    vad = _chat_vad()
    try:
        return asyncio.run(
            _record_until_silence(
                frame_queue,
                stop_event,
                vad,
                start_timeout=start_timeout
                if start_timeout is not None
                else float(os.getenv("JARVIS_CHAT_SPEECH_START_TIMEOUT", str(DEFAULT_SPEECH_START_TIMEOUT))),
                max_duration=float(
                    os.getenv("JARVIS_CHAT_MAX_RECORDING_SECONDS", str(DEFAULT_MAX_RECORDING_SECONDS))
                ),
                overflow_event=overflow_event,
                on_pause=on_pause,
                pause_seconds=float(os.getenv("JARVIS_BACKCHANNEL_PAUSE_SECONDS", "0.35")),
                min_speech_seconds=float(os.getenv("JARVIS_BACKCHANNEL_MIN_SPEECH_SECONDS", "6")),
                end_pause_seconds=_end_pause(),
                long_end_pause_seconds=_long_end_pause(),
                long_speech_seconds=float(os.getenv("JARVIS_CHAT_LONG_SPEECH_SECONDS", "4.0")),
                owner_present=owner_present,
            )
        )
    finally:
        asyncio.run(vad.cleanup())


class Heard(str):
    """What was recognized, plus how sure the recognizer was about its very last word (None if unknown).

    A last word the recognizer is unsure of usually means the speaker was cut off in the middle of it.
    """

    last_word_probability: float | None = None
    voice = None  # the voice check (jarvis.voice.voiceprint.VoiceCheck), when one was made


def _rejected(check) -> "Heard":
    heard = Heard("")
    heard.voice = check
    return heard


# --- Whisper large-v3-turbo on Groq ----------------------------------------------------------------------------
# Far better than the small local model at accents and names (the owner's "Hey Jarvis" came out as "Hey, darling"
# locally), and quick. Used whenever GROQ_API_KEY is set (JARVIS_STT=local turns it off). With a voice print, only
# your own voice is ever sent: other voices are dropped before this point. If Groq fails or is busy, the local
# model answers instead, and Groq is left alone for a little while.
_cloud_client = None
_backup_client = None  # the backup Groq key (GROQ_API_KEY_2), used when the main key is limited
_cloud_resting_until = 0.0


def _cloud_stt_enabled() -> bool:
    mode = os.getenv("JARVIS_STT", "auto").lower()
    return mode in {"groq", "cloud"} or (mode == "auto" and bool(os.getenv("GROQ_API_KEY")))


def _wav(samples: np.ndarray) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(SAMPLE_RATE)
        file.writeframes((np.clip(samples, -1.0, 1.0) * 32767).astype(np.int16).tobytes())
    return buffer.getvalue()


def _field(item, name: str, default=None):
    return item.get(name, default) if isinstance(item, dict) else getattr(item, name, default)


def _transcribe_with_groq(samples: np.ndarray, prompt: str | None) -> "Heard | None":
    """Transcribe on Groq, or return None (then the local model is used)."""
    global _cloud_client, _cloud_resting_until
    if time.monotonic() < _cloud_resting_until:
        return None
    try:
        if _cloud_client is None:
            from openai import OpenAI

            from jarvis.voice.speech import lasting_http_client

            _cloud_client = OpenAI(
                api_key=os.environ["GROQ_API_KEY"],
                base_url="https://api.groq.com/openai/v1",
                timeout=float(os.getenv("JARVIS_STT_TIMEOUT_SECONDS", "4")),
                max_retries=0,
                http_client=lasting_http_client(),
            )
        options = {
            "model": os.getenv("JARVIS_STT_MODEL", "whisper-large-v3"),
            "file": ("speech.wav", _wav(samples)),
            "response_format": "verbose_json",
            "temperature": 0,
        }
        # D117: "auto" lets Whisper hear Hindi and Hinglish (forced English turned "Hindi mein bolo" into "Indi Mevolo");
        # a language other than these is taken as a misdetection and that clip is redone in English.
        language = os.getenv("JARVIS_STT_LANGUAGE", "auto")
        if language == "auto" and prompt:
            language = "en"  # asleep (the "Jarvis" hint is given): the name must come out in Latin letters
        if language and language != "auto":
            options["language"] = language
        if prompt:
            options["prompt"] = prompt
        try:
            result = _cloud_client.audio.transcriptions.create(**options)
        except Exception as first:
            backup = os.getenv("GROQ_API_KEY_2")
            if not backup or "429" not in str(first):
                raise
            from openai import OpenAI

            from jarvis.voice.speech import lasting_http_client

            global _backup_client
            if _backup_client is None:
                _backup_client = OpenAI(api_key=backup, base_url="https://api.groq.com/openai/v1",
                                        timeout=float(os.getenv("JARVIS_STT_TIMEOUT_SECONDS", "4")), max_retries=0,
                                        http_client=lasting_http_client())
            options["file"] = ("speech.wav", _wav(samples))  # the first upload consumed nothing, but rebuild it
            result = _backup_client.audio.transcriptions.create(**options)
        detected = str(_field(result, "language", "") or "").lower()
        if "language" not in options and detected and detected not in SPOKEN_LANGUAGES:
            print(f"Jarvis: Whisper heard {detected}; redoing it in English.")
            options["language"] = "en"
            options["file"] = ("speech.wav", _wav(samples))
            result = _cloud_client.audio.transcriptions.create(**options)
    except Exception as error:  # offline, rate limited, key problem: the local model takes over
        _cloud_resting_until = time.monotonic() + (60.0 if "429" in str(error) else 20.0)
        print(f"Jarvis: Groq transcription failed ({str(error)[:160]}); using the local recognizer for now.")
        return None
    segments = _field(result, "segments") or []
    if segments:
        # Whisper sometimes "hears" words in noise ("Thank you."): drop parts it doubted were speech at all.
        kept = [
            segment
            for segment in segments
            if not (_field(segment, "no_speech_prob", 0.0) > 0.6 and _field(segment, "avg_logprob", 0.0) < -0.7)
        ]
        text = " ".join(str(_field(segment, "text", "")).strip() for segment in kept)
    else:
        text = str(_field(result, "text", "") or "")
    return Heard(text.strip())  # no per-word confidence from Groq: turn-taking falls back to the words alone


def warm_cloud_stt() -> None:
    """Open the connection to Groq at start-up, so the first thing you say is not slowed by setting it up."""
    if _cloud_stt_enabled():
        _transcribe_with_groq(np.zeros(SAMPLE_RATE // 2, dtype=np.float32), None)


SPOKEN_LANGUAGES = {"english", "en", "hindi", "hi", "marathi", "mr", "urdu", "ur"}  # Hindi is sometimes labelled Urdu


def quick_transcript(samples: np.ndarray) -> str:
    """A short snippet as text, for deciding about it (the owner's word said while Jarvis talks, D116). Groq first,
    then the laptop's Whisper. Never raises; "" when nothing could be heard."""
    try:
        if _cloud_stt_enabled():
            heard = _transcribe_with_groq(samples, None)
            if heard is not None:
                return str(heard).strip()
        segments, _info = _whisper_model().transcribe(samples, vad_filter=True)
        return " ".join(segment.text.strip() for segment in segments if segment.text.strip())
    except Exception as error:
        print(f"Jarvis: could not transcribe the snippet ({error}).")
        return ""


def _transcribe_frames(
    frames: list[bytes],
    stop_event: threading.Event,
    on_transcribing: Callable[[], None] | None,
    check_voice: Callable[[np.ndarray], object] | None = None,
    hotwords: str | None = None,
) -> str:
    if not frames or stop_event.is_set():
        return ""
    samples = np.frombuffer(b"".join(frames), dtype=np.int16).astype(np.float32) / 32768.0
    check = None
    if check_voice is not None:
        # Whose voice is it? Checked before transcribing, so someone else talking costs no Whisper time.
        check = check_voice(samples)
        if not check.accepted:
            if os.getenv("JARVIS_LOG_IGNORED", "off").lower() not in {"0", "off", "no", "false"}:
                # While the voice print is being tuned: what did the ignored voice say? Transcribed on the laptop
                # only, never sent anywhere, and only printed in the console.
                try:
                    segments, _info = _whisper_model().transcribe(samples, vad_filter=True)
                    said = " ".join(segment.text.strip() for segment in segments if segment.text.strip())
                    print(f"Jarvis: the ignored voice said {said!r} ({check.seconds:.1f} s of speech).")
                except Exception as error:
                    print(f"Jarvis: could not transcribe the ignored voice ({error}).")
            return _rejected(check)
    if check is not None and getattr(check, "samples", None) is not None:
        samples = check.samples  # you spoke over other voices: only your parts are transcribed
    if on_transcribing is not None:
        on_transcribing()
    if _cloud_stt_enabled():
        # The "Jarvis" hint (asleep only) is given only for a recording the voice print confirmed as yours: on short,
        # unchecked snippets of a series it made the name up, while your own "Jarvis, wake up" came out as
        # "He's always wake up" without it.
        verified = check is not None and getattr(check, "score", None) is not None and check.accepted
        heard = _transcribe_with_groq(samples, hotwords if verified else None)
        if heard is not None:
            heard.voice = check
            return heard
    segments, _info = _whisper_model().transcribe(
        samples,
        vad_filter=True,
        word_timestamps=True,
        # Off by default: priming words leaked into transcripts ("... VS Code Gemini Groq"). The planner is told
        # instead that it is reading speech that may be misheard. JARVIS_HOTWORDS can still turn it on.
        hotwords=hotwords or os.getenv("JARVIS_HOTWORDS") or None,
    )
    segments = [segment for segment in segments if segment.text.strip()]
    heard = Heard(" ".join(segment.text.strip() for segment in segments))
    heard.voice = check
    words = [word for segment in segments for word in (segment.words or [])]
    if words:
        heard.last_word_probability = float(words[-1].probability)
    return heard


def transcribe_microphone(
    stop_event: threading.Event,
    on_transcribing: Callable[[], None] | None = None,
    frame_queue: queue.Queue[bytes] | None = None,
    *,
    start_timeout: float | None = None,
    on_pause: Callable[[float], None] | None = None,
    check_voice: Callable[[np.ndarray], object] | None = None,
    hotwords: str | None = None,
    owner_present: Callable[[np.ndarray], bool | None] | None = None,
) -> str:
    """Record until a pause ends the detected speech turn, then transcribe locally.

    With `frame_queue`, audio is read from that queue (16 kHz, 16-bit mono frames of FRAME_BYTES each)
    instead of the laptop's microphone. `start_timeout` is how long to wait for you to start speaking, and
    `on_pause` hears about short pauses in the middle of long speech (see _record_until_silence).
    `check_voice` is shown the recording first (16 kHz floats) and returns a VoiceCheck; a recording it does
    not accept (someone else's voice) is not transcribed, and an empty Heard carrying the check is returned.
    `hotwords` nudges the recognizer toward a word it should expect (Jarvis uses "Jarvis" while asleep).
    `owner_present` is shown the last second of audio every half second and says whether the owner is speaking in
    it; the turn then ends when the owner stops talking even if a video keeps the detector hearing speech (see
    _record_until_silence).
    """
    if frame_queue is not None:
        return _transcribe_frames(
            _record(frame_queue, stop_event, start_timeout=start_timeout, on_pause=on_pause, owner_present=owner_present),
            stop_event,
            on_transcribing,
            check_voice,
            hotwords,
        )

    from jarvis.voice.devices import pick_audio_device

    device_index = pick_audio_device(os.getenv("JARVIS_INPUT_DEVICE"), output=False)
    audio = None
    stream = None
    local_queue: queue.Queue[bytes] = queue.Queue(maxsize=64)
    overflow_event = threading.Event()

    def audio_callback(in_data, _frame_count, _time_info, _status_flags):
        if stop_event.is_set():
            return None, pyaudio.paComplete
        if in_data:
            try:
                local_queue.put_nowait(in_data)
            except queue.Full:
                overflow_event.set()
        return None, pyaudio.paContinue

    try:
        audio = pyaudio.PyAudio()
        stream = audio.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=SAMPLE_RATE,
            input=True,
            input_device_index=device_index,
            frames_per_buffer=CHUNK_SIZE,
            stream_callback=audio_callback,
            start=False,
        )
        stream.start_stream()
        frames = _record(
            local_queue,
            stop_event,
            overflow_event,
            start_timeout=start_timeout,
            on_pause=on_pause,
            owner_present=owner_present,
        )
    finally:
        try:
            if stream is not None:
                try:
                    stream.stop_stream()
                finally:
                    stream.close()
        finally:
            if audio is not None:
                audio.terminate()

    return _transcribe_frames(frames, stop_event, on_transcribing, check_voice, hotwords)
