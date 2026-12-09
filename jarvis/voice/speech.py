# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L168-172 def _spoken_big_number: A number too long to read digit by digit, said the way a person would:…
# L175-177 def _unit: '32 h' -> '32 hours', '1 h' -> '1 hour': the number stays, the short un…
# L180-186 def spoken_units: Short units written for the screen, said in full (D128: the briefing's…
# L189-202 def speakable: Make text fit for reading aloud: no code blocks, links or markdown mark…
# L205-206 def split_sentences
# L209-233 def take_sentences: Pull finished sentences out of text that is still arriving. Returns (se…
# L236-237 def _silence
# L240 --- names said properly ---
# L247-257 def _pronunciations
# L260-278 def pronounce: The sentence as exact sounds when it contains a listed word, or None wh…
# L284-286 def strip_directions: Remove vocal directions such as [deadpan] or [dark chuckle]: for the sc…
# L289-297 def expressive_voice_enabled: Is Jarvis speaking with an expressive voice (Orpheus on Groq, or Gemini…
# L300-314 def build_voice: The voice chain (D119): Orpheus on Groq while it has quota, then Gemini…
# L317-322 def _respell: Apply the plain respellings from the pronunciation list (exact /sounds/…
# L325-337 def _pieces: Cut text into pieces Groq accepts (at most `limit` characters), at sent…
# L340-342 def groq_keys: The main Groq key and, if set, the backup key (GROQ_API_KEY_2), in the…
# L345-350 def lasting_http_client: An HTTP client that keeps its connection to Groq open for minutes, so a…
# L353-362 def _trim_silence: Cut the silence Orpheus pads around each clip (up to a second), keeping…
# L368-382 def opening_piece: Split off the first few words of a reply at a natural break ("Okay," /…
# L385-495 class GroqVoice: Orpheus on Groq: an expressive voice that laughs, sighs and changes ton…
#   L394-402 __init__
#   L404-417 load
#   L419-434 _clients: One client per Groq key (main first, backup second), created once.
#   L436-439 _cache_file
#   L441-460 _request
#   L462-466 synthesize: The sentence as 16-bit PCM at the owner's speaking rate (D95). The cach…
#   L468-487 _synthesize
#   L489-495 _fall_back: The next voice down. Gemini (D119) gets the directions and says whether…
# L498 --- Gemini's voice (D119): expressive, between Orpheus and the laptop voice ---
# L512-531 def gemini_style: Split a reply written for Orpheus into (words Gemini should say, how to…
# L534-535 def gemini_key
# L538-540 def gemini_voice_enabled: Gemini's voice is used when a Gemini key is set, unless JARVIS_GEMINI_T…
# L543-557 def _wav_or_pcm: 16-bit mono samples at the playback rate from Gemini's audio (a WAV fil…
# L560-670 class GeminiVoice: Gemini text-to-speech (D119): an expressive voice with no small daily c…
#   L571-581 __init__
#   L583-588 load
#   L590-593 _cache_file
#   L595-640 _request
#   L642-644 synthesize
#   L646-670 synthesize_flagged: (16-bit PCM at the voice's own pace, True) from Gemini, or (laptop voic…
# L673 --- sounds for the laptop voice (D146) ---
# L689-693 def sound_of: Which recorded sound a direction is ('[dark chuckle]' -> 'chuckle'), or…
# L696-697 def has_sound
# L700-701 def sounds_dir
# L704-713 def sound_clip: One recorded clip of the sound (16-bit PCM, 24 kHz), or None while none…
# L716-718 def _rms
# L721-748 def laptop_acted: The laptop voice with its sounds acted out: the words in Kokoro, each […
# L751-768 def _no_words: Whisper (the local model) hears no real words in the clip: only 'ha', '…
# L771-791 def make_sounds: Record the missing sound clips with Gemini's voice (a few of its daily…
# L794-822 def start_making_sounds: In the background, at most every 2 hours: record any missing clip. It n…
# L828-832 def use_laptop_voice: Test mode (D102): for `minutes`, speak with the free laptop voice inste…
# L835-836 def laptop_voice_forced
# L839-845 def speech_rate: How fast Jarvis talks: 1.0 is the voice's own pace. The owner found it…
# L848-885 def speed_up: Speech `rate` times faster without raising the pitch (WSOLA: overlappin…
# L888-922 class KokoroVoice: Turns a sentence into 16-bit mono audio at 24 kHz using the Kokoro mode…
#   L891-896 __init__
#   L898-911 load
#   L913-922 synthesize
# L925-955 class PyAudioOutput: One playback stream on the chosen speaker. Opened per reply and closed…
#   L928-945 __init__
#   L947-948 write
#   L950-955 close
# L958-962 def wav_bytes: Wrap 16-bit mono PCM audio in a WAV header so a browser can play it.
# L965-1003 class ClipOutput: Collects a reply as WAV clips for a browser (the phone) to play instead…
#   L977-987 __init__
#   L989-990 write
#   L992-998 flush
#   L1000-1003 close
# L1006-1017 class NullSpeechStream
#   L1007-1008 add
#   L1010-1011 end_sentence
#   L1013-1014 add_audio
#   L1016-1017 finish
# L1020-1045 class NullSpeaker: Used when spoken replies are off, and in tests that must stay silent.
#   L1026-1027 say
#   L1029-1030 begin
#   L1032-1033 say_prepared
#   L1035-1036 prepare
#   L1038-1039 stop
#   L1041-1042 is_busy
#   L1044-1045 close
# L1048-1213 class SpeechStream: One reply being spoken. Add text as it arrives, then call finish().
#   L1054-1070 __init__
#   L1072-1076 set_face: The face for this reply. If it is already playing, the face changes now.
#   L1079-1080 live
#   L1082-1109 add
#   L1111-1115 end_sentence: Make what has been added so far end like a sentence, so the next text s…
#   L1117-1120 add_audio: Play audio that is already made, such as a prepared filler.
#   L1122-1134 finish
#   L1136-1147 _speak
#   L1149-1155 prefix: Play this audio first, before the reply. Only possible while nothing of…
#   L1157-1184 next_audio: The next sentence's audio, waiting for it if needed. None when the repl…
#   L1186-1191 _future_for
#   L1193-1200 _prefetch_next: Start making the following sentence while the current one is made or pl…
#   L1202-1213 cancel_pending: Forget sentences nobody will play, so they don't hold up the next reply…
# L1216-1393 class Speaker
#   L1220-1250 __init__
# L1252 --- what callers use ---
#   L1254-1262 begin: Start a reply. Add text to the returned stream as it arrives and finish…
#   L1264-1267 say
#   L1269-1276 _started
#   L1278-1294 prepare: Make the audio for short phrases ahead of time so say_prepared() can pl…
#   L1296-1317 say_prepared: Play one of the prepared phrases of a group now. Returns whether anythi…
#   L1319-1322 stop: Cut off what is playing and drop everything waiting.
#   L1325-1327 generation: Goes up every time stop() is called. Lets an output notice that its rep…
#   L1329-1330 is_busy
#   L1332-1335 close
#   L1337-1338 submit_synthesis
# L1340 --- the playback thread ---
#   L1342-1365 _run
#   L1367-1393 _play
# L1396-1427 def create_speaker: The speaker the web console uses: real Kokoro voice, or silent when JAR…
# ==== END FILE MAP ====
"""Spoken replies for the Jarvis web console: a local Kokoro voice played through the laptop speaker, or
sent to a phone as audio clips.

A reply is spoken as a stream: text can arrive in pieces while Gemini is still writing it, each finished
sentence is turned into audio straight away, and playback starts as soon as the first sentence is ready
instead of after the whole reply. `Speaker` plays one stream at a time on its own thread, so a slow voice
never blocks the web server, and `stop()` cuts off whatever is playing or waiting.

Settings (environment variables or .env), all optional:
    JARVIS_SPEAK=0            turn spoken replies off
    JARVIS_VOICE              Kokoro voice (default am_michael)
    JARVIS_VOICE_LANG         default en-us
    JARVIS_VOICE_SPEED        default 1.08 (a little quicker than Kokoro's flat default sounds more natural)
    JARVIS_OUTPUT_DEVICE      speaker number or part of its name (default: the Windows default)
    JARVIS_OUT_CHUNKS         playback chunk size in 10 ms units (default 20, see troubleshooting.md T9)
    JARVIS_SPEECH_LEAD_MS     silence before each reply on the laptop speaker so the device wakes up (default 300)
    JARVIS_TTS                auto (Orpheus, then Gemini, then laptop), groq, gemini or local
    JARVIS_GEMINI_TTS=0       leave Gemini's voice out of the chain (D119)
    JARVIS_GEMINI_VOICE       Gemini prebuilt voice (default Charon)
    JARVIS_GEMINI_TTS_MODELS  comma-separated Gemini TTS models, tried in order
    JARVIS_GEMINI_STYLE       how Jarvis sounds on Gemini when the reply has no [direction]
"""

import json
import os
import queue
import random
import re
import struct
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path

import numpy as np

from jarvis.voice.conversation import BACKCHANNELS, WAKE_REPLIES

KOKORO_DIR = Path.home() / ".cache" / "pipecat" / "kokoro-onnx"
SAMPLE_RATE = 24000  # what Kokoro produces
MAX_SPOKEN_CHARS = 600
MIN_SENTENCE_CHARS = 14  # shorter pieces ("Well.") are joined to the next sentence so the voice sounds natural
LONG_SENTENCE_CHARS = 90  # a run-on sentence is spoken in two parts at a comma so audio can start sooner
ABBREVIATIONS = ("mr.", "mrs.", "ms.", "dr.", "st.", "vs.", "e.g.", "i.e.", "etc.", "no.")

# Short reactions played while Jarvis is still working out an answer, so there is never a long silence.
FILLERS = ("One sec.", "Let me see.", "Just a moment.")  # only after a real wait (D84); no "Hmm" or "Right"

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def _spoken_big_number(match: re.Match) -> str:
    """A number too long to read digit by digit, said the way a person would: "about 1.27 times 10 to the 73, a
    74-digit number". The screen keeps every digit."""
    digits = match.group(0)
    return f"about {digits[0]}.{digits[1:3]} times 10 to the {len(digits) - 1}, a {len(digits)}-digit number"


def _unit(word: str):
    """'32 h' -> '32 hours', '1 h' -> '1 hour': the number stays, the short unit is said in full."""
    return lambda m: f"{m.group(1)} {word}" + ("" if m.group(1) == "1" else "s")


def spoken_units(text: str) -> str:
    """Short units written for the screen, said in full (D128: the briefing's '32 h behind on DSA' was read as
    '32 H'). The screen keeps the short form."""
    text = re.sub(r"\b(\d+(?:\.\d+)?)\s?km/h\b", r"\1 kilometres per hour", text)
    text = re.sub(r"\b(\d+(?:\.\d+)?)\s?(?:h|hr|hrs)\b(?![/.]\w)", _unit("hour"), text)
    text = re.sub(r"\b(\d+(?:\.\d+)?)\s?(?:min|mins)\b(?![/.]\w)", _unit("minute"), text)
    return text


def speakable(text: str, limit: int = MAX_SPOKEN_CHARS) -> str:
    """Make text fit for reading aloud: no code blocks, links or markdown marks, short units said in full, and not
    too long."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"https?://\S+", "a link", text)
    text = re.sub(r"[`*#>|]+", "", text)
    text = re.sub(r"\d{16,}", _spoken_big_number, text)  # D117: 55! was read out as 74 digits
    text = spoken_units(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[: end + 1] if end > 0 else cut.rsplit(" ", 1)[0]).strip()


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_END.split(text) if part.strip()]


def take_sentences(buffer: str, final: bool) -> tuple[list[str], str]:
    """Pull finished sentences out of text that is still arriving. Returns (sentences, what is left over).

    With final=True everything left is returned as a last sentence. Otherwise a sentence is only released once
    the text after it has started, so "3.5" or "Mr. Stark" are not cut in the middle.
    """
    sentences: list[str] = []
    start = 0
    for match in _SENTENCE_END.finditer(buffer):
        sentence = buffer[start : match.start()]
        if len(sentence.strip()) < MIN_SENTENCE_CHARS or sentence.rstrip().lower().endswith(ABBREVIATIONS):
            continue
        sentences.append(sentence.strip())
        start = match.end()
    leftover = buffer[start:]
    if final:
        if leftover.strip():
            sentences.append(leftover.strip())
        return sentences, ""
    if len(leftover) > LONG_SENTENCE_CHARS:
        cut = max(leftover.rfind(", ", 30, LONG_SENTENCE_CHARS), leftover.rfind("; ", 30, LONG_SENTENCE_CHARS))
        if cut > 0:
            sentences.append(leftover[: cut + 1].strip())
            leftover = leftover[cut + 1 :].lstrip()
    return sentences, leftover


def _silence(milliseconds: int) -> bytes:
    return bytes(2 * SAMPLE_RATE * max(0, milliseconds) // 1000)


# --- names said properly ----------------------------------------------------------------------------------------
# The voice reads English spelling rules, so Indian names come out wrong ("an-JAH-lee" for Anjali). Words listed
# here are spoken as given: "/.../" holds exact sounds (IPA), anything else is a respelling read as English.
# Add your own in ~/.jarvis/pronunciations.json, for example {"Nachiket": "Nuh-chee-ket"}.
DEFAULT_PRONUNCIATIONS = {"anjali": "/ˈʌndʒəli/"}  # UN-juh-lee


def _pronunciations() -> dict[str, str]:
    table = dict(DEFAULT_PRONUNCIATIONS)
    path = Path(os.getenv("JARVIS_HOME") or Path.home() / ".jarvis") / "pronunciations.json"
    try:
        extra = json.loads(path.read_text(encoding="utf-8"))
        table.update({str(word).lower(): str(sound) for word, sound in extra.items() if str(word).strip() and str(sound).strip()})
    except FileNotFoundError:
        pass
    except (OSError, ValueError, AttributeError) as error:
        print(f"Jarvis: ignoring an unreadable pronunciations.json ({error}).")
    return table


def pronounce(text: str, phonemize) -> str | None:
    """The sentence as exact sounds when it contains a listed word, or None when ordinary reading is fine.

    `phonemize` turns ordinary text into sounds (the voice's own reader), used for everything around the words.
    """
    table = _pronunciations()
    pattern = re.compile(r"\b(" + "|".join(re.escape(word) for word in sorted(table, key=len, reverse=True)) + r")\b", re.IGNORECASE)
    if not table or pattern.search(text) is None:
        return None
    parts, last = [], 0
    for match in pattern.finditer(text):
        if text[last:match.start()].strip():
            parts.append(phonemize(text[last:match.start()]))
        sound = table[match.group().lower()]
        parts.append(sound.strip("/") if sound.startswith("/") and sound.endswith("/") else phonemize(sound))
        last = match.end()
    if text[last:].strip():
        parts.append(phonemize(text[last:]))
    return " ".join(part.strip() for part in parts if part.strip())


_DIRECTION = re.compile(r"\s*\[[^\[\]\n]{1,40}\]\s*")


def strip_directions(text: str) -> str:
    """Remove vocal directions such as [deadpan] or [dark chuckle]: for the screen, and for a voice that cannot act."""
    return re.sub(r"\s+", " ", _DIRECTION.sub(" ", text)).strip()


def expressive_voice_enabled() -> bool:
    """Is Jarvis speaking with an expressive voice (Orpheus on Groq, or Gemini's, D119) that acts out [directions]?
    (JARVIS_TTS=local keeps the laptop voice.)"""
    if os.getenv("JARVIS_SPEAK", "1") == "0":
        return False
    mode = os.getenv("JARVIS_TTS", "auto").lower()
    if mode == "gemini":
        return gemini_voice_enabled()
    return mode in {"groq", "orpheus"} or (mode == "auto" and (bool(os.getenv("GROQ_API_KEY")) or gemini_voice_enabled()))


def build_voice():
    """The voice chain (D119): Orpheus on Groq while it has quota, then Gemini's voice, then the laptop (Kokoro).
    JARVIS_TTS=local: laptop only; JARVIS_TTS=gemini: Gemini then laptop; JARVIS_GEMINI_TTS=0 leaves Gemini out."""
    laptop = KokoroVoice()
    mode = os.getenv("JARVIS_TTS", "auto").lower()
    if mode == "local" or not expressive_voice_enabled():
        return laptop
    second = GeminiVoice(laptop) if gemini_voice_enabled() else laptop
    if isinstance(second, GeminiVoice):
        start_making_sounds(second)  # the laptop voice's laughs and sighs, recorded once (D146)
    if mode == "gemini" or not os.getenv("GROQ_API_KEY"):
        return second
    if isinstance(second, GeminiVoice) and os.getenv("JARVIS_GEMINI_EVERY_LINE", "0") != "1":
        second.expressive_only = True  # its free tier is 10 lines a day per model: keep them for laughs (D146)
    return GroqVoice(second)


def _respell(text: str) -> str:
    """Apply the plain respellings from the pronunciation list (exact /sounds/ only work with the laptop voice)."""
    for word, sound in _pronunciations().items():
        if not (sound.startswith("/") and sound.endswith("/")):
            text = re.sub(rf"\b{re.escape(word)}\b", sound, text, flags=re.IGNORECASE)
    return text


def _pieces(text: str, limit: int) -> list[str]:
    """Cut text into pieces Groq accepts (at most `limit` characters), at sentence or clause breaks if possible."""
    pieces = []
    while len(text) > limit:
        cut = max(text.rfind(mark, 0, limit) for mark in (". ", "! ", "? ", ", ", "; ", " - "))
        cut = cut + 1 if cut > limit // 3 else text.rfind(" ", 0, limit)
        if cut <= 0:
            cut = limit
        pieces.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        pieces.append(text)
    return pieces


def groq_keys() -> list[str]:
    """The main Groq key and, if set, the backup key (GROQ_API_KEY_2), in the order to try them."""
    return [key for key in (os.getenv("GROQ_API_KEY"), os.getenv("GROQ_API_KEY_2")) if key]


def lasting_http_client():
    """An HTTP client that keeps its connection to Groq open for minutes, so a reply after a quiet spell does not
    first pay for a new secure connection (about half a second from here)."""
    import httpx

    return httpx.Client(limits=httpx.Limits(keepalive_expiry=300, max_keepalive_connections=4), timeout=httpx.Timeout(10.0))


def _trim_silence(pcm: np.ndarray, threshold: int = 350) -> np.ndarray:
    """Cut the silence Orpheus pads around each clip (up to a second), keeping a natural breath at each end.

    Untrimmed, every sentence would be followed by a long pause: the robotic gaps that make speech feel slow."""
    loud = np.flatnonzero(np.abs(pcm.astype(np.int32)) > threshold)
    if loud.size == 0:
        return pcm
    start = max(0, loud[0] - int(SAMPLE_RATE * 0.04))
    end = min(len(pcm), loud[-1] + int(SAMPLE_RATE * 0.12))
    return pcm[start:end]


_OPENING_BREAK = re.compile(r"(?:[,;:!?]|\.\.\.|\s[-\u2013\u2014])\s")


def opening_piece(text: str, longest: int = 70) -> tuple[str, str] | None:
    """Split off the first few words of a reply at a natural break ("Okay," / "[warm] Hey," / "Three days?"), so
    a voice that takes a moment per request can start talking at once. None when there is no break early enough."""
    plain_start = 0
    while True:  # breaks inside a [direction] do not count
        match = _OPENING_BREAK.search(text, plain_start)
        if match is None or match.start() > longest:
            return None
        before = text[: match.start()]
        if before.count("[") > before.count("]"):
            plain_start = match.end()
            continue
        if len(strip_directions(before)) < 3 or not text[match.end():].strip():
            return None
        return text[: match.end()].strip(), text[match.end():]


class GroqVoice:
    """Orpheus on Groq: an expressive voice that laughs, sighs and changes tone when the reply says so ([deadpan],
    [dark chuckle], ...: the language model picks these itself). Short phrases are kept on disk once made. If Groq
    fails or is busy, the laptop's Kokoro voice speaks instead (without the directions) and Groq rests a while."""

    LIMIT = 200  # characters per request
    quick_first_piece = False  # one request per reply instead (batch_chars): the free tier counts requests
    batch_chars = 195  # under the 200-character limit per request

    def __init__(self, fallback: "KokoroVoice"):
        self.fallback = fallback
        self.voice = os.getenv("JARVIS_GROQ_VOICE", "troy")
        self.model = os.getenv("JARVIS_GROQ_TTS_MODEL", "canopylabs/orpheus-v1-english")
        home = Path(os.getenv("JARVIS_HOME") or Path.home() / ".jarvis")
        self.cache = home / "voice_cache" / f"{re.sub(r'[^a-z0-9]+', '-', self.model.lower())}-{self.voice}"
        self._client = None
        self._resting_until = 0.0
        self._lock = threading.Lock()

    def load(self):
        self.fallback.load()  # the backup voice must be ready too
        with self._lock:
            if self._client is None:
                from openai import OpenAI

                self._client = OpenAI(
                    api_key=os.environ["GROQ_API_KEY"],
                    base_url="https://api.groq.com/openai/v1",
                    timeout=float(os.getenv("JARVIS_TTS_TIMEOUT_SECONDS", "8")),
                    max_retries=0,
                    http_client=lasting_http_client(),
                )
        return self._client

    def _clients(self) -> list:
        """One client per Groq key (main first, backup second), created once."""
        if not hasattr(self, "_all_clients"):
            from openai import OpenAI

            self._all_clients = [
                OpenAI(
                    api_key=key,
                    base_url="https://api.groq.com/openai/v1",
                    timeout=float(os.getenv("JARVIS_TTS_TIMEOUT_SECONDS", "8")),
                    max_retries=0,
                    http_client=lasting_http_client(),
                )
                for key in groq_keys()
            ]
        return self._all_clients

    def _cache_file(self, text: str) -> Path:
        import hashlib

        return self.cache / (hashlib.sha1(text.encode("utf-8")).hexdigest() + ".pcm")

    def _request(self, text: str) -> bytes:
        import io
        import wave

        self.load()
        error = None
        for client in self._clients():
            try:
                data = client.audio.speech.create(model=self.model, voice=self.voice, input=text, response_format="wav").read()
                break
            except Exception as failure:  # limited or not allowed on this key: try the next key
                error = failure
        else:
            raise error or RuntimeError("No Groq key.")
        with wave.open(io.BytesIO(data)) as file:
            rate, pcm = file.getframerate(), np.frombuffer(file.readframes(file.getnframes()), dtype=np.int16)
        if rate != SAMPLE_RATE:  # never seen (Groq sends 24 kHz), but resample rather than play at the wrong speed
            positions = np.arange(0, len(pcm), rate / SAMPLE_RATE)
            pcm = np.interp(positions, np.arange(len(pcm)), pcm).astype(np.int16)
        return _trim_silence(pcm).tobytes()

    def synthesize(self, text: str) -> bytes:
        """The sentence as 16-bit PCM at the owner's speaking rate (D95). The cache keeps the voice's own pace, and
        the laptop voice (Kokoro) sets its speed itself, so only Groq's audio is sped up here."""
        pcm, from_groq = self._synthesize(text)
        return speed_up(pcm, speech_rate()) if from_groq else pcm

    def _synthesize(self, text: str) -> tuple[bytes, bool]:
        spoken = _respell(text)
        short = len(spoken) <= 80
        if short and self._cache_file(spoken).exists():
            return self._cache_file(spoken).read_bytes(), True
        if time.monotonic() < self._resting_until or laptop_voice_forced():
            return self._fall_back(text)
        try:
            pcm = b"".join(self._request(piece) for piece in _pieces(spoken, self.LIMIT))
        except Exception as error:  # offline, rate limited, terms withdrawn: the next voice carries on
            self._resting_until = time.monotonic() + (60.0 if "429" in str(error) else 20.0)
            print(f"Jarvis: the Groq voice failed ({str(error)[:160]}); using the {getattr(self.fallback, 'name', 'laptop')} voice for now.")
            return self._fall_back(text)
        if short:
            try:
                self.cache.mkdir(parents=True, exist_ok=True)
                self._cache_file(spoken).write_bytes(pcm)
            except OSError:
                pass
        return pcm, True

    def _fall_back(self, text: str) -> tuple[bytes, bool]:
        """The next voice down. Gemini (D119) gets the directions and says whether its audio still needs speeding
        up; the laptop voice (Kokoro) gets plain words at its own speed."""
        chained = getattr(self.fallback, "synthesize_flagged", None)
        if chained is not None:
            return chained(text)
        return laptop_acted(self.fallback, text), False


# --- Gemini's voice (D119): expressive, between Orpheus and the laptop voice --------------------------------------
# Jarvis writes free-form directions ([deadpan], [dark chuckle]) for Orpheus. Gemini TTS reads its text word for word,
# so the directions become a natural-language style ("Delivery for this line: deadpan, then a dark chuckle"), and
# the ones that are sounds a person makes also become Gemini's inline tags (<chuckle>) at the same spot.
GEMINI_TTS_MODELS = "gemini-3.8-flash-tts,gemini-3.8-flash-lite-tts,gemini-3.1-flash-tts-preview"
GEMINI_BASE_STYLE = "Calm, confident and warm, with a dry wit; a natural conversational pace."
_VOCAL_EVENTS = (  # part of a direction -> Gemini's tag for that sound
    ("chuckl", "chuckle"), ("giggl", "giggle"), ("cackl", "cackle"), ("snicker", "snicker"), ("laugh", "laugh"),
    ("sigh", "sigh"), ("gasp", "gasp"), ("groan", "groan"), ("yawn", "yawn"), ("exhale", "exhales"),
    ("breath", "breath"), ("cough", "cough"), ("snort", "snort"), ("tsk", "tsk"), ("throat", "throat-clearing"),
    ("phew", "phew"),
)


def gemini_style(text: str, base: str | None = None) -> tuple[str, str]:
    """Split a reply written for Orpheus into (words Gemini should say, how to say them). No square bracket is ever
    left in the words; a direction that is a sound ("dark chuckle") stays as Gemini's tag (<chuckle>) where it was."""
    base = (GEMINI_BASE_STYLE if base is None else base).strip()
    directions: list[str] = []

    def replace(match: re.Match) -> str:
        direction = re.sub(r"\s+", " ", match.group().strip()[1:-1]).strip()
        if not direction:
            return " "
        directions.append(direction)
        lowered = direction.lower()
        tag = next((tag for part, tag in _VOCAL_EVENTS if part in lowered), None)
        return f" <{tag}> " if tag else " "

    words = re.sub(r"\s+", " ", _DIRECTION.sub(replace, text)).strip()
    words = re.sub(r"\s+([,.!?;:])", r"\1", words).replace("[", "").replace("]", "")  # a stray bracket is never read
    if not directions:
        return words, base
    return words, f"{base} Delivery for this line: {', then '.join(directions)}.".strip()


def gemini_key() -> str:
    return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""


def gemini_voice_enabled() -> bool:
    """Gemini's voice is used when a Gemini key is set, unless JARVIS_GEMINI_TTS=0."""
    return os.getenv("JARVIS_GEMINI_TTS", "1") != "0" and bool(gemini_key())


def _wav_or_pcm(data: bytes, mime: str) -> np.ndarray:
    """16-bit mono samples at the playback rate from Gemini's audio (a WAV file, or raw PCM with its rate in the type)."""
    import io
    import wave

    if data[:4] == b"RIFF":
        with wave.open(io.BytesIO(data)) as file:
            rate, pcm = file.getframerate(), np.frombuffer(file.readframes(file.getnframes()), dtype=np.int16)
    else:
        found = re.search(r"rate=(\d+)", mime or "")
        rate, pcm = (int(found.group(1)) if found else SAMPLE_RATE), np.frombuffer(data[: len(data) // 2 * 2], dtype=np.int16)
    if rate != SAMPLE_RATE and len(pcm):  # Gemini sends 24 kHz, but resample rather than play at the wrong speed
        positions = np.arange(0, len(pcm), rate / SAMPLE_RATE)
        pcm = np.interp(positions, np.arange(len(pcm)), pcm).astype(np.int16)
    return pcm


class GeminiVoice:
    """Gemini text-to-speech (D119): an expressive voice with no small daily cap, used when Orpheus has run out (or
    has no key) before the flat laptop voice. Models are tried newest first; one that is busy (503), out of quota
    (429) or gone (404) rests for a while and the next is tried. Test mode keeps the laptop voice (it costs nothing)."""

    name = "Gemini"
    quick_first_piece = False
    expressive_only = False  # behind Orpheus: only lines with a sound in them ([laughs]) use Gemini (D146)
    batch_chars = 195  # whole replies in as few requests as possible, like Orpheus: each request takes seconds
    URL = "https://generativelanguage.googleapis.com/v1beta/interactions"

    def __init__(self, fallback: "KokoroVoice", post: Callable | None = None):
        self.fallback = fallback
        self.voice = os.getenv("JARVIS_GEMINI_VOICE", "Charon")
        self.models = [m.strip() for m in (os.getenv("JARVIS_GEMINI_TTS_MODELS") or GEMINI_TTS_MODELS).split(",") if m.strip()]
        self.style = os.getenv("JARVIS_GEMINI_STYLE", GEMINI_BASE_STYLE)
        self.timeout = float(os.getenv("JARVIS_GEMINI_TTS_TIMEOUT_SECONDS", "15"))
        home = Path(os.getenv("JARVIS_HOME") or Path.home() / ".jarvis")
        self.cache = home / "voice_cache" / f"gemini-{self.voice.lower()}"
        self._post = post  # tests pass a fake; otherwise a lasting httpx client
        self._resting: dict[str, float] = {}  # model -> when it may be tried again
        self._lock = threading.Lock()

    def load(self):
        self.fallback.load()  # the laptop voice must be ready too
        with self._lock:
            if self._post is None:
                self._post = lasting_http_client().post
        return self

    def _cache_file(self, words: str, style: str) -> Path:
        import hashlib

        return self.cache / (hashlib.sha1(f"{style}\n{words}".encode("utf-8")).hexdigest() + ".pcm")

    def _request(self, words: str, style: str) -> bytes:
        import base64

        self.load()
        now = time.monotonic()
        ready = [model for model in self.models if self._resting.get(model, 0.0) <= now]
        if not ready:
            raise RuntimeError("every Gemini voice model is resting")
        problems = []
        for model in ready:
            body = {
                "model": model,
                "input": [{"type": "user_input", "content": [{"type": "text", "text": words,
                           "annotations": [{"type": "speech_metadata", "style": style}]}]}],
                "response_format": {"type": "audio"},
                "generation_config": {"speech_config": [{"voice": self.voice}]},
            }
            try:
                response = self._post(self.URL, params={"key": gemini_key()}, json=body, timeout=self.timeout)
                if response.status_code == 400 and "metadata" in response.text.lower():
                    # The older preview model has no speech_metadata: say the style in the text instead, so a
                    # rate-limited Orpheus no longer drops every reply to the laptop voice (T51).
                    body["input"][0]["content"] = [{"type": "text", "text": f"Say this ({style}): {words}"}]
                    response = self._post(self.URL, params={"key": gemini_key()}, json=body, timeout=self.timeout)
            except Exception as error:  # timed out or offline: this model rests, the next one is tried
                problems.append(f"{model} {type(error).__name__}")
                self._resting[model] = time.monotonic() + 120
                continue
            status = response.status_code
            if status in (404, 429) or status >= 500:
                daily = status == 429 and re.search(r"per ?day", response.text, re.I)
                self._resting[model] = time.monotonic() + (3600 if daily else 300 if status == 429 else 120)
                problems.append(f"{model} {status}")
                continue
            if status != 200:  # refused (the preview model's 400 on style, D146): set it aside, try the next model
                self._resting[model] = time.monotonic() + 3600
                problems.append(f"{model} {status}: {response.text[:120]}")
                continue
            audio = [part for step in response.json().get("steps", []) for part in step.get("content", [])
                     if part.get("type") == "audio" and part.get("data")]
            if not audio:
                problems.append(f"{model} no audio")
                continue
            pcm = np.concatenate([_wav_or_pcm(base64.b64decode(part["data"]), part.get("mime_type", "")) for part in audio])
            return _trim_silence(pcm).tobytes()
        raise RuntimeError(f"every Gemini voice model failed ({', '.join(problems)})")

    def synthesize(self, text: str) -> bytes:
        pcm, from_gemini = self.synthesize_flagged(text)
        return speed_up(pcm, speech_rate()) if from_gemini else pcm

    def synthesize_flagged(self, text: str) -> tuple[bytes, bool]:
        """(16-bit PCM at the voice's own pace, True) from Gemini, or (laptop voice audio, False). Like Orpheus, the
        cache keeps the voice's own pace and the caller speeds it up to the owner's rate (D95)."""
        words, style = gemini_style(_respell(text), self.style)
        short = len(words) <= 80
        if short and self._cache_file(words, style).exists():
            return self._cache_file(words, style).read_bytes(), True
        if not words:
            return b"", False
        if laptop_voice_forced() or not gemini_key():
            return laptop_acted(self.fallback, text), False
        if self.expressive_only and not has_sound(text):  # Orpheus is out: Gemini's few lines a day go to laughs (D146)
            return laptop_acted(self.fallback, text), False
        try:
            pcm = b"".join(self._request(piece, style) for piece in _pieces(words, 900))
        except Exception as error:  # quota spent, offline, refused: the laptop voice carries on
            print(f"Jarvis: the Gemini voice failed ({str(error)[:200]}); using the laptop voice for now.")
            return laptop_acted(self.fallback, text), False
        if short:
            try:
                self.cache.mkdir(parents=True, exist_ok=True)
                self._cache_file(words, style).write_bytes(pcm)
            except OSError:
                pass
        return pcm, True


# --- sounds for the laptop voice (D146) ---
# The laptop voice (Kokoro) can only say words, so a [laughs] used to vanish whenever Orpheus and Gemini were out of
# quota. Now a few short laughs, chuckles, sighs and gasps are recorded once with Gemini's voice, checked by Whisper
# (no words in them), kept in assets/voice_sounds, and played where the reply has them.

SOUND_CLIPS = {"laugh": "<laugh>", "chuckle": "<chuckle>", "sigh": "<sigh>", "gasp": "<gasp>"}  # clip -> Gemini tag
SOUND_VARIANTS = 2  # two of each, picked at random, so a laugh doesn't sound canned
_SOUND_OF_TAG = {"laugh": "laugh", "cackle": "laugh", "giggle": "chuckle", "chuckle": "chuckle", "snicker": "chuckle",
                 "snort": "chuckle", "sigh": "sigh", "exhales": "sigh", "breath": "sigh", "phew": "sigh",
                 "groan": "sigh", "gasp": "gasp"}
_SOUND_WORDS_OK = {"ha", "haha", "hah", "hahaha", "heh", "hehe", "hm", "hmm", "mm", "mhm", "oh", "ah", "ahh", "aah",
                   "huh", "uh", "phew", "whew", "pfft", "ugh", "hoo"}  # what Whisper may "hear" in a laugh
_sound_maker: "GeminiVoice | None" = None
_sound_lock = threading.Lock()


def sound_of(direction: str) -> str | None:
    """Which recorded sound a direction is ('[dark chuckle]' -> 'chuckle'), or None ('[deadpan]')."""
    lowered = direction.lower()
    tag = next((tag for part, tag in _VOCAL_EVENTS if part in lowered), None)
    return _SOUND_OF_TAG.get(tag) if tag else None


def has_sound(text: str) -> bool:
    return any(sound_of(match.group()) for match in _DIRECTION.finditer(text))


def sounds_dir() -> Path:
    return Path(os.getenv("JARVIS_SOUNDS_DIR") or Path(__file__).resolve().parents[2] / "assets" / "voice_sounds")


def sound_clip(sound: str) -> bytes | None:
    """One recorded clip of the sound (16-bit PCM, 24 kHz), or None while none is recorded yet."""
    import random

    clips = sorted(sounds_dir().glob(f"{sound}-*.pcm"))
    if not clips:
        if _sound_maker is not None:
            start_making_sounds(_sound_maker)
        return None
    return random.choice(clips).read_bytes()


def _rms(pcm: bytes) -> float:
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    return float(np.sqrt(np.mean(samples ** 2))) if len(samples) else 0.0


def laptop_acted(voice, text: str) -> bytes:
    """The laptop voice with its sounds acted out: the words in Kokoro, each [laughs] / [sighs]... as a recorded clip
    at its place, brought to the speech's loudness. Other directions ([deadpan]) are dropped, as before."""
    if not has_sound(text):
        return voice.synthesize(strip_directions(text))
    pieces: list[tuple[str, bytes]] = []
    last = 0
    for match in list(_DIRECTION.finditer(text)) + [None]:
        words = strip_directions(text[last: match.start() if match else len(text)])
        if re.search(r"\w", words):
            pieces.append(("words", voice.synthesize(words)))
        if match is None:
            break
        last = match.end()
        sound = sound_of(match.group())
        clip = sound_clip(sound) if sound else None
        if clip:
            pieces.append(("sound", clip))
    level = _rms(b"".join(pcm for kind, pcm in pieces if kind == "words")) or 3000.0
    out = []
    for kind, pcm in pieces:
        if kind == "sound" and _rms(pcm):
            gain = min(2.5, max(0.3, 0.85 * level / _rms(pcm)))
            pcm = np.clip(np.frombuffer(pcm, dtype=np.int16).astype(np.float32) * gain, -32768, 32767).astype(np.int16).tobytes()
        if out:
            out.append(_silence(70))
        out.append(pcm)
    return b"".join(out)


def _no_words(pcm: bytes, sound: str = "") -> bool:
    """Whisper (the local model) hears no real words in the clip: only 'ha', 'hmm', 'oh'... Whisper invents text for
    a laugh ("I'll see you in the next video.") with low confidence (avg log-prob about -0.9 to -1.2, against -0.5 for
    real speech), so only confident words count; the sound's own name ("laugh", said instead of laughing) always does."""
    from jarvis.voice import microphone

    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    positions = np.arange(0, len(samples), SAMPLE_RATE / 16000)
    audio = np.interp(positions, np.arange(len(samples)), samples).astype(np.float32)
    segments, _info = microphone._whisper_model().transcribe(audio, language="en", beam_size=1)
    for segment in segments:
        heard = re.findall(r"[a-z']+", segment.text.lower())
        if sound and any(word.startswith(sound[:4]) for word in heard):
            return False
        confident = segment.avg_logprob > -0.7 and segment.no_speech_prob < 0.6
        if confident and [word for word in heard if word not in _SOUND_WORDS_OK]:
            return False
    return True


def make_sounds(voice: "GeminiVoice") -> list[str]:
    """Record the missing sound clips with Gemini's voice (a few of its daily lines, once). Returns what was saved."""
    folder = sounds_dir()
    folder.mkdir(parents=True, exist_ok=True)
    saved = []
    for sound, tag in SOUND_CLIPS.items():
        have = len(list(folder.glob(f"{sound}-*.pcm")))
        for attempt in range(SOUND_VARIANTS - have + 1):  # one spare try for a clip Whisper rejects
            if len(list(folder.glob(f"{sound}-*.pcm"))) >= SOUND_VARIANTS:
                break
            style = (f"Only the sound of a short, natural {sound} from a calm, deep, warm male voice with a dry wit. "
                     "No words at all; under two seconds.")
            pcm = voice._request(tag, style)  # raises when Gemini is out of quota: try again another time
            seconds = len(pcm) / 2 / SAMPLE_RATE
            if not 0.25 <= seconds <= 3.5 or not _no_words(pcm, sound):
                print(f"Jarvis voice: a recorded {sound} ({seconds:.1f} s) had words in it or the wrong length; not kept.")
                continue
            path = folder / f"{sound}-{int(time.time())}-{attempt}.pcm"
            path.write_bytes(pcm)
            saved.append(path.name)
    return saved


def start_making_sounds(voice: "GeminiVoice") -> None:
    """In the background, at most every 2 hours: record any missing clip. It needs Gemini's daily allowance, which
    comes back at midnight Pacific time (1:30 PM IST); a refused try costs nothing."""
    global _sound_maker
    _sound_maker = voice
    if os.getenv("JARVIS_MAKE_SOUNDS", "1") == "0":
        return
    folder = sounds_dir()
    if all(len(list(folder.glob(f"{sound}-*.pcm"))) >= SOUND_VARIANTS for sound in SOUND_CLIPS):
        return
    marker = folder / ".last_try"
    with _sound_lock:
        try:
            if marker.exists() and time.time() - marker.stat().st_mtime < 2 * 3600:
                return
            folder.mkdir(parents=True, exist_ok=True)
            marker.write_text(time.strftime("%Y-%m-%d %H:%M"), encoding="utf-8")
        except OSError:
            return

    def run() -> None:
        time.sleep(float(os.getenv("JARVIS_SOUNDS_DELAY_SECONDS", "90")))  # after start-up's own work
        try:
            saved = make_sounds(voice)
            print(f"Jarvis voice: recorded {len(saved)} sound clip(s) for the laptop voice: {', '.join(saved) or 'none'}.")
        except Exception as error:
            print(f"Jarvis voice: could not record the laughs yet ({str(error)[:160]}); trying again later.")

    threading.Thread(target=run, name="jarvis-voice-sounds", daemon=True).start()


_laptop_voice_until = 0.0


def use_laptop_voice(minutes: float) -> None:
    """Test mode (D102): for `minutes`, speak with the free laptop voice instead of Groq's Orpheus, so testing does not
    use the 100-clips-a-day allowance. 0 ends it at once. Phrases already in the cache still play (they cost nothing)."""
    global _laptop_voice_until
    _laptop_voice_until = time.monotonic() + max(0.0, float(minutes)) * 60 if minutes else 0.0


def laptop_voice_forced() -> bool:
    return time.monotonic() < _laptop_voice_until


def speech_rate() -> float:
    """How fast Jarvis talks: 1.0 is the voice's own pace. The owner found it slow (2026-12-01, D95), so 1.2 by
    default; JARVIS_SPEECH_RATE changes it (0.8 to 1.6)."""
    try:
        return min(1.6, max(0.8, float(os.getenv("JARVIS_SPEECH_RATE", "1.2"))))
    except ValueError:
        return 1.2


def speed_up(pcm: bytes, rate: float, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Speech `rate` times faster without raising the pitch (WSOLA: overlapping 30 ms windows, each nudged to where it
    best continues the previous one, so the voice stays smooth). 16-bit mono PCM in and out."""
    if abs(rate - 1.0) < 0.02 or len(pcm) < 4:
        return pcm
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    frame = int(sample_rate * 0.03)
    hop_out = frame // 2
    hop_in = hop_out * rate
    tolerance = frame // 4
    count = int((len(samples) - frame - tolerance) / hop_in) if len(samples) > 2 * frame else 0
    if count < 2:
        return pcm
    window = np.hanning(frame).astype(np.float32)
    out = np.zeros(count * hop_out + frame, dtype=np.float32)
    weight = np.zeros_like(out)
    previous = samples[hop_out:hop_out + frame]
    position = 0
    for index in range(count):
        start = int(index * hop_in)
        if index:
            low, high = max(0, start - tolerance), min(len(samples) - frame, start + tolerance)
            if high > low:
                target = previous[:hop_out]
                spans = np.lib.stride_tricks.sliding_window_view(samples[low:high + hop_out], hop_out)
                start = low + int(np.argmax(spans @ target))
        piece = samples[start:start + frame]
        if len(piece) < frame:
            break
        out[position:position + frame] += piece * window
        weight[position:position + frame] += window
        previous = samples[start + hop_out:start + hop_out + frame]
        if len(previous) < hop_out:
            break
        position += hop_out
    end = position + frame
    weight[weight < 1e-3] = 1.0
    return np.clip(out[:end] / weight[:end], -32768, 32767).astype(np.int16).tobytes()


class KokoroVoice:
    """Turns a sentence into 16-bit mono audio at 24 kHz using the Kokoro model Pipecat already downloaded."""

    def __init__(self, voice: str | None = None, lang: str | None = None, speed: float | None = None):
        self.voice = voice or os.getenv("JARVIS_VOICE", "am_michael")
        self.lang = lang or os.getenv("JARVIS_VOICE_LANG", "en-us")
        self.speed = speed or float(os.getenv("JARVIS_VOICE_SPEED") or 1.08 * speech_rate())  # 1.08 was its old pace (D95)
        self._kokoro = None
        self._lock = threading.Lock()

    def load(self):
        with self._lock:
            if self._kokoro is None:
                model = KOKORO_DIR / "kokoro-v1.0.onnx"
                voices = KOKORO_DIR / "voices-v1.0.bin"
                if not model.exists() or not voices.exists():
                    raise RuntimeError(f"Kokoro voice files are missing from {KOKORO_DIR}. Run bot.py once to download them.")
                from kokoro_onnx import Kokoro

                kokoro = Kokoro(str(model), str(voices))
                if self.voice not in kokoro.voices:
                    raise RuntimeError(f"Kokoro has no voice named {self.voice!r}. Check JARVIS_VOICE.")
                self._kokoro = kokoro
            return self._kokoro

    def synthesize(self, text: str) -> bytes:
        kokoro = self.load()
        phonemes = pronounce(text, lambda part: kokoro.tokenizer.phonemize(part, self.lang))
        if phonemes is None:
            samples, rate = kokoro.create(text, voice=self.voice, speed=self.speed, lang=self.lang)
        else:  # a word with its own pronunciation (a name like Anjali): speak exact sounds
            samples, rate = kokoro.create(phonemes, voice=self.voice, speed=self.speed, lang=self.lang, is_phonemes=True)
        if rate != SAMPLE_RATE:
            raise RuntimeError(f"Kokoro returned {rate} Hz audio, expected {SAMPLE_RATE} Hz.")
        return (np.clip(samples, -1.0, 1.0) * 32767).astype(np.int16).tobytes()


class PyAudioOutput:
    """One playback stream on the chosen speaker. Opened per reply and closed afterwards."""

    def __init__(self):
        import pyaudio

        from jarvis.voice.devices import pick_audio_device

        device = pick_audio_device(os.getenv("JARVIS_OUTPUT_DEVICE"), output=True)
        self._audio = pyaudio.PyAudio()
        try:
            self._stream = self._audio.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=SAMPLE_RATE,
                output=True,
                output_device_index=device,
            )
        except Exception:
            self._audio.terminate()
            raise

    def write(self, data: bytes) -> None:
        self._stream.write(data)

    def close(self) -> None:
        try:
            self._stream.stop_stream()
            self._stream.close()
        finally:
            self._audio.terminate()


def wav_bytes(pcm: bytes, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Wrap 16-bit mono PCM audio in a WAV header so a browser can play it."""
    header = b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt "
    header += struct.pack("<IHHIIHH", 16, 1, 1, sample_rate, sample_rate * 2, 2, 16)
    return header + b"data" + struct.pack("<I", len(pcm)) + pcm


class ClipOutput:
    """Collects a reply as WAV clips for a browser (the phone) to play instead of the laptop speaker.

    Every `flush()` turns the audio written since the last one into a clip and publishes it immediately, so the
    phone can start playing the first sentence while later ones are still being made. `close()` publishes any
    rest and then waits for the last clip to finish playing, which keeps Jarvis "speaking" for as long as the
    phone is. No silence is added at either end: the phone has no speaker to wake up.
    """

    lead_ms = 0
    tail_ms = 0

    def __init__(
        self,
        publish: Callable[[bytes, float], str],
        wait: Callable[[str, float], None],
        aborted: Callable[[], bool],
    ):
        self._publish = publish
        self._wait = wait
        self._aborted = aborted
        self._chunks: list[bytes] = []
        self._last: tuple[str, float] | None = None

    def write(self, data: bytes) -> None:
        self._chunks.append(data)

    def flush(self) -> None:
        pcm = b"".join(self._chunks)
        self._chunks.clear()
        if not pcm or self._aborted():
            return
        seconds = len(pcm) / 2 / SAMPLE_RATE
        self._last = (self._publish(wav_bytes(pcm), seconds), seconds)

    def close(self) -> None:
        self.flush()
        if self._last is not None:
            self._wait(*self._last)  # returns at once if the reply was cut off


class NullSpeechStream:
    def add(self, text: str) -> None:
        pass

    def end_sentence(self) -> None:
        pass

    def add_audio(self, pcm: bytes) -> None:
        pass

    def finish(self) -> None:
        pass


class NullSpeaker:
    """Used when spoken replies are off, and in tests that must stay silent."""

    generation = 0
    audio_count = 0

    def say(self, text: str, face: str | None = None) -> None:
        pass

    def begin(self, face: str | None = None) -> NullSpeechStream:
        return NullSpeechStream()

    def say_prepared(self, group: str = "filler") -> bool:
        return False

    def prepare(self, phrases, group: str = "filler", volume: float = 1.0) -> None:
        pass

    def stop(self) -> None:
        pass

    def is_busy(self) -> bool:
        return False

    def close(self) -> None:
        pass


class SpeechStream:
    """One reply being spoken. Add text as it arrives, then call finish().

    Text added after the reply was cut off by `Speaker.stop()` is ignored.
    """

    def __init__(self, speaker: "Speaker", generation: int):
        self._speaker = speaker
        self.generation = generation
        self._buffer = ""
        self._chars = 0
        self._done = False
        # Sentences (text) or ready audio (bytes), then None at the end. Sentences are turned into audio only
        # just before they are needed, one ahead of playback, so a reply that is cut off wastes no work.
        self._items: queue.Queue = queue.Queue()
        self._waiting: Future | None = None  # the sentence being made for playing next
        self._prefetched: tuple[str, Future] | None = None  # the one after it, made while this one plays
        self._prefix: list[bytes] = []  # audio to play before everything else (a filler)
        self._prefix_lock = threading.Lock()
        self.started = False  # becomes True once the first audio has been handed to the speaker
        # The look Jarvis's face wears while this reply is heard (D130). Shown when it starts playing, not when it
        # was decided: a reply waiting behind another one must not change the face early.
        self.face: str | None = None

    def set_face(self, name: str | None) -> None:
        """The face for this reply. If it is already playing, the face changes now."""
        self.face = name
        if self.started:
            self._speaker._started(self)

    @property
    def live(self) -> bool:
        return not self._done and self.generation == self._speaker.generation

    def add(self, text: str) -> None:
        if not self.live or not text:
            return
        batch = getattr(self._speaker, "batch_chars", 0)
        if batch:
            # A voice with a daily request limit (Orpheus): one request per reply where possible. Text is held
            # until the reply ends, a line break asks for it to be spoken now (a holding line), or it nears the limit.
            self._buffer += text
            if chr(10) in self._buffer:  # a line break: speak what came before it now
                now, _, self._buffer = self._buffer.rpartition(chr(10))
                if now.strip():
                    self._speak(now.strip())
            while len(self._buffer) > batch:
                cut = max(self._buffer.rfind(mark, 0, batch) for mark in (". ", "! ", "? "))
                cut = cut + 1 if cut > 0 else (self._buffer.rfind(" ", 0, batch) if self._buffer.rfind(" ", 0, batch) > 0 else batch)
                self._speak(self._buffer[:cut].strip())
                self._buffer = self._buffer[cut:]
            return
        self._buffer += text
        if self._chars == 0 and getattr(self._speaker, "quick_first_piece", False):
            # Speak the opening words the moment they are written ("Okay," "[warm] Hey,"), before the sentence ends.
            split = opening_piece(self._buffer)
            if split is not None:
                self._buffer = split[1]
                self._speak(split[0])
        sentences, self._buffer = take_sentences(self._buffer, final=False)
        for sentence in sentences:
            self._speak(sentence)

    def end_sentence(self) -> None:
        """Make what has been added so far end like a sentence, so the next text starts a new one."""
        stripped = self._buffer.rstrip()
        if stripped and stripped[-1] not in ".!?":
            self._buffer = stripped + "."

    def add_audio(self, pcm: bytes) -> None:
        """Play audio that is already made, such as a prepared filler."""
        if self.live and pcm:
            self._items.put(pcm)

    def finish(self) -> None:
        if self._done:
            return
        if self.generation == self._speaker.generation and getattr(self._speaker, "batch_chars", 0):
            if self._buffer.strip():
                self._speak(self._buffer.strip())  # the rest of the reply, as one request
            self._buffer = ""
        elif self.generation == self._speaker.generation:
            sentences, self._buffer = take_sentences(self._buffer, final=True)
            for sentence in sentences:
                self._speak(sentence)
        self._done = True
        self._items.put(None)

    def _speak(self, sentence: str) -> None:
        sentence = speakable(sentence)
        if not sentence or self._chars + len(sentence) > MAX_SPOKEN_CHARS:
            return
        if self._chars == 0 and getattr(self._speaker, "quick_first_piece", False):
            split = opening_piece(sentence)  # a first sentence that arrived whole: still start with its first words
            if split is not None and split[1].strip():
                self._chars += len(split[0])
                self._items.put(split[0])
                sentence = split[1].strip()
        self._chars += len(sentence)
        self._items.put(sentence)

    def prefix(self, pcm: bytes) -> bool:
        """Play this audio first, before the reply. Only possible while nothing of the reply has played yet."""
        with self._prefix_lock:
            if self.started or not self.live:
                return False
            self._prefix.append(pcm)
            return True

    def next_audio(self) -> bytes | None:
        """The next sentence's audio, waiting for it if needed. None when the reply ended or was cut off."""
        speaker = self._speaker
        while self.generation == speaker.generation:
            with self._prefix_lock:
                if self._prefix:  # a filler goes first, even if a sentence is already being made
                    self.started = True
                    return self._prefix.pop(0)
            if self._waiting is None:
                try:
                    item = self._items.get(timeout=0.05)
                except queue.Empty:
                    continue
                if item is None:
                    return None
                if isinstance(item, bytes):
                    self.started = True
                    return item
                self._waiting = self._future_for(item)
            self._prefetch_next()
            try:
                audio = self._waiting.result(timeout=0.05)
            except FutureTimeout:
                continue
            self._waiting = None
            self.started = True
            return audio
        return None

    def _future_for(self, sentence: str) -> Future:
        if self._prefetched is not None and self._prefetched[0] is sentence:
            future = self._prefetched[1]
            self._prefetched = None
            return future
        return self._speaker.submit_synthesis(sentence)

    def _prefetch_next(self) -> None:
        """Start making the following sentence while the current one is made or played."""
        if self._prefetched is not None:
            return
        with self._items.mutex:
            following = self._items.queue[0] if self._items.queue else None
        if isinstance(following, str):
            self._prefetched = (following, self._speaker.submit_synthesis(following))

    def cancel_pending(self) -> None:
        """Forget sentences nobody will play, so they don't hold up the next reply's synthesis."""
        for future in (self._waiting, self._prefetched[1] if self._prefetched else None):
            if future is not None:
                future.cancel()  # only stops one that has not started; at most one sentence is ever wasted
        self._waiting = None
        self._prefetched = None
        while True:
            try:
                self._items.get_nowait()
            except queue.Empty:
                return


class Speaker:
    batch_chars = 0  # > 0: send a reply to the voice in as few pieces as possible (see SpeechStream.add)
    quick_first_piece = False  # set for a voice that takes a moment per request (Orpheus): see opening_piece()

    def __init__(
        self,
        synthesize: Callable[[str], bytes],
        open_output: Callable[[], object] = PyAudioOutput,
        on_error: Callable[[Exception], None] | None = None,
        *,
        lead_ms: int = 300,
        tail_ms: int = 200,
        chunk_ms: int = 200,
    ):
        self._synthesize = synthesize
        self._open_output = open_output
        self._on_error = on_error
        self._lead_ms = lead_ms
        self._tail_ms = tail_ms
        self._chunk_bytes = max(2, 2 * SAMPLE_RATE * chunk_ms // 1000)
        self._queue: queue.Queue = queue.Queue()
        self._lock = threading.Lock()
        self._pending = 0
        self._generation = 0
        self._idle = threading.Event()
        self._idle.set()
        self._prepared: dict[str, dict[str, bytes]] = {}
        self._current: SpeechStream | None = None  # the reply the playback thread is working on
        # Called with each reply as its first audio goes out (D130): the console shows that reply's face then.
        self.on_stream_start: Callable[["SpeechStream"], None] | None = None
        self.audio_count = 0  # how many replies have actually started playing; lets callers tell "still silent"
        # One synthesis thread: Kokoro is not built for parallel calls, and it lets the next
        # sentence be prepared while the current one plays.
        self._synth_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="Jarvis voice synth")
        threading.Thread(target=self._run, name="Jarvis voice", daemon=True).start()

    # --- what callers use -------------------------------------------------------------------

    def begin(self, face: str | None = None) -> SpeechStream:
        """Start a reply. Add text to the returned stream as it arrives and finish it at the end."""
        with self._lock:
            self._pending += 1
            self._idle.clear()
            stream = SpeechStream(self, self._generation)
            stream.face = face
            self._queue.put(stream)
        return stream

    def say(self, text: str, face: str | None = None) -> None:
        stream = self.begin(face)
        stream.add(text)
        stream.finish()

    def _started(self, stream: "SpeechStream") -> None:
        hook = self.on_stream_start
        if hook is None:
            return
        try:
            hook(stream)
        except Exception as error:  # the face must never stop the voice
            print(f"Jarvis voice: face update failed: {error}")

    def prepare(self, phrases, group: str = "filler", volume: float = 1.0) -> None:
        """Make the audio for short phrases ahead of time so say_prepared() can play one instantly.

        `volume` below 1 makes them quieter, which is how the little "mm-hmm" sounds are kept in the background.
        """
        made: dict[str, bytes] = {}
        for phrase in phrases:
            try:
                pcm = self.submit_synthesis(phrase).result()  # same thread as everything else
            except Exception as error:
                if self._on_error is not None:
                    self._on_error(error)
                return
            if volume != 1.0:
                pcm = (np.frombuffer(pcm, dtype=np.int16).astype(np.float32) * volume).astype(np.int16).tobytes()
            made[phrase] = pcm
        self._prepared.setdefault(group, {}).update(made)

    def say_prepared(self, group: str = "filler") -> bool:
        """Play one of the prepared phrases of a group now. Returns whether anything was played.

        "filler": if a reply is already open but has not made a sound yet, the phrase goes in front of it, so it
        is heard at once instead of after the whole reply. Any other group (such as "backchannel") only plays
        when Jarvis is not already making a sound.
        """
        options = self._prepared.get(group)
        if not options:
            return False
        pcm = random.choice(list(options.values()))
        if group == "filler":
            with self._lock:
                current = self._current
            if current is not None:
                return current.prefix(pcm)  # False once the reply is already audible: then no filler is needed
        elif self.is_busy():
            return False
        stream = self.begin()
        stream.add_audio(pcm)
        stream.finish()
        return True

    def stop(self) -> None:
        """Cut off what is playing and drop everything waiting."""
        with self._lock:
            self._generation += 1

    @property
    def generation(self) -> int:
        """Goes up every time stop() is called. Lets an output notice that its reply was cut off."""
        return self._generation

    def is_busy(self) -> bool:
        return not self._idle.is_set()

    def close(self) -> None:
        self.stop()
        self._queue.put(None)
        self._synth_pool.shutdown(wait=False, cancel_futures=True)

    def submit_synthesis(self, sentence: str) -> Future:
        return self._synth_pool.submit(self._synthesize, sentence)

    # --- the playback thread ----------------------------------------------------------------

    def _run(self) -> None:
        while True:
            stream = self._queue.get()
            if stream is None:
                return
            with self._lock:
                self._current = stream
            try:
                if stream.generation == self._generation:
                    self._play(stream)
            except Exception as error:  # a broken voice must never take the console down
                if self._on_error is not None:
                    self._on_error(error)
                else:
                    print(f"Jarvis voice failed: {error}")
            finally:
                with self._lock:
                    self._current = None
                stream.cancel_pending()
                with self._lock:
                    self._pending -= 1
                    if self._pending <= 0:
                        self._pending = 0
                        self._idle.set()

    def _play(self, stream: SpeechStream) -> None:
        # Wait for the first sentence before opening the speaker, so playback starts without a gap.
        audio = stream.next_audio()
        if audio is None:
            return
        output = self._open_output()
        try:
            self.audio_count += 1
            self._started(stream)
            lead = getattr(output, "lead_ms", self._lead_ms)
            if lead:
                output.write(_silence(lead))
            while audio is not None:
                for start in range(0, len(audio), self._chunk_bytes):
                    if stream.generation != self._generation:
                        return
                    output.write(audio[start : start + self._chunk_bytes])
                flush = getattr(output, "flush", None)
                if flush is not None:
                    flush()  # a phone can start playing this sentence now
                audio = stream.next_audio()
            if stream.generation == self._generation:
                tail = getattr(output, "tail_ms", self._tail_ms)
                if tail:
                    output.write(_silence(tail))
        finally:
            output.close()


def create_speaker(
    on_error: Callable[[Exception], None] | None = None,
    open_output: Callable[[], object] = PyAudioOutput,
):
    """The speaker the web console uses: real Kokoro voice, or silent when JARVIS_SPEAK=0."""
    if os.getenv("JARVIS_SPEAK", "1") == "0":
        return NullSpeaker()
    voice = build_voice()
    speaker = Speaker(
        voice.synthesize,
        open_output=open_output,
        on_error=on_error,
        lead_ms=int(os.getenv("JARVIS_SPEECH_LEAD_MS", "300")),
        chunk_ms=int(os.getenv("JARVIS_OUT_CHUNKS", "20")) * 10,
    )
    speaker.quick_first_piece = getattr(voice, "quick_first_piece", False)
    speaker.batch_chars = getattr(voice, "batch_chars", 0)

    def warm_up() -> None:
        try:
            voice.load()  # load the model now so the first reply is not slow
            speaker.prepare(FILLERS)
            speaker.prepare(BACKCHANNELS, group="backchannel", volume=0.5)
            speaker.prepare(WAKE_REPLIES, group="wake")  # "Yes?" the instant you say "Hey Jarvis"
        except Exception as error:
            if on_error is not None:
                on_error(error)
            else:
                print(f"Jarvis voice failed to load: {error}")

    threading.Thread(target=warm_up, name="Jarvis voice warm-up", daemon=True).start()
    return speaker
