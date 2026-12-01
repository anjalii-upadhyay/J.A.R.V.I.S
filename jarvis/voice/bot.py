# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L64-84 class JarvisWakePhraseStrategy: Wake-word strategy that can also be explicitly put back to sleep.
#   L67-72 __init__
#   L74-76 _transition_to_awake
#   L78-80 _transition_to_idle
#   L82-84 sleep
# L87-104 def is_negative_checkin_response: Recognize clear, short refusals without treating phrases like "I don't…
# L110-175 def make_pipeline: Wire the pieces together. Takes any transport that has input() and outp…
# L178-261 def main
# ==== END FILE MAP ====
"""Jarvis, step 1: a wake-word voice loop with interruption handling.

Mic -> voice detection -> speech-to-text -> Gemini -> text-to-speech -> speakers.
Say "Hey Jarvis" or "Wake up Jarvis" to start talking. You can cut in at any time.

Run:  python bot.py
Keys: put GEMINI_API_KEY in a .env file next to this script.
Tip:  use headphones, otherwise Jarvis hears itself and interrupts itself.
"""

import asyncio
import os
import re

from dotenv import load_dotenv
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import TTSSpeakFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMAssistantAggregator,
    LLMContextAggregatorPair,
    LLMUserAggregator,
    LLMUserAggregatorParams,
)
from pipecat.services.google.llm import GoogleLLMService
from pipecat.services.kokoro.tts import KokoroTTSService
from pipecat.services.whisper.stt import WhisperSTTService
from pipecat.turns.user_start.wake_phrase_user_turn_start_strategy import (
    WakePhraseUserTurnStartStrategy,
)
from pipecat.turns.user_stop import SpeechTimeoutUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.workers.runner import WorkerRunner

load_dotenv()

IDLE_CHECKIN_SECONDS = 3 * 60

# Spoken replies only: no markdown, lists or emoji, because they get read aloud.
SYSTEM_PROMPT = """You are Jarvis, a voice assistant for a software engineer who is building things.
You are being heard, not read. Reply in one or two short sentences unless asked for more.
Never use bullet points, markdown, emoji or code blocks. Say numbers and symbols the way a person would.
Be direct and a little dry. If the user's plan has a flaw, say so plainly.
Ask at most one question at a time.
When the user says there is no further work after your inactivity check-in, briefly acknowledge that you are going to sleep.
You cannot open apps, touch files or use the internet yet. If asked to, say so instead of pretending."""


class JarvisWakePhraseStrategy(WakePhraseUserTurnStartStrategy):
    """Wake-word strategy that can also be explicitly put back to sleep."""

    def __init__(self):
        super().__init__(
            phrases=["hey jarvis", "wake up jarvis"],
            timeout=10 * 365 * 24 * 60 * 60,
        )
        self.is_awake = False

    def _transition_to_awake(self, phrase: str):
        super()._transition_to_awake(phrase)
        self.is_awake = True

    def _transition_to_idle(self):
        super()._transition_to_idle()
        self.is_awake = False

    def sleep(self):
        if self.is_awake:
            self._transition_to_idle()


def is_negative_checkin_response(text: str | None) -> bool:
    """Recognize clear, short refusals without treating phrases like "I don't know" as no."""
    normalized = " ".join(re.sub(r"[^\w\s']", " ", (text or "").lower()).split())
    return normalized in {
        "no",
        "no thanks",
        "no thank you",
        "nope",
        "no i'm good",
        "no im good",
        "nothing",
        "nothing else",
        "that's all",
        "that is all",
        "no further work",
        "not now",
        "not right now",
    }


from jarvis.voice.devices import list_audio_devices, pick_audio_device  # noqa: E402,F401


def make_pipeline(
    transport,
) -> tuple[
    Pipeline,
    LLMContext,
    LLMUserAggregator,
    LLMAssistantAggregator,
    JarvisWakePhraseStrategy,
]:
    """Wire the pieces together. Takes any transport that has input() and output()."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("Set GEMINI_API_KEY in your .env file.")

    # Speech-to-text runs on your own machine. CPU is the safe default.
    # Set JARVIS_WHISPER_DEVICE=cuda once your GPU setup for Whisper works.
    stt = WhisperSTTService(
        device=os.getenv("JARVIS_WHISPER_DEVICE", "cpu"),
        compute_type=os.getenv("JARVIS_WHISPER_COMPUTE", "int8"),
        settings=WhisperSTTService.Settings(model=os.getenv("JARVIS_WHISPER_MODEL", "small.en")),
    )

    # gemini-2.5-flash is a stable model that kept answering when Pipecat's default (gemini-3.6-flash)
    # and the newer 3.5, 3.7 and 3.8 Flash models were returning "503 high demand" (see troubleshooting.md, T8).
    # Set JARVIS_MODEL in .env to use another model.
    llm_settings = {
        "system_instruction": SYSTEM_PROMPT,
        "model": os.getenv("JARVIS_MODEL", "gemini-2.5-flash"),
    }
    llm = GoogleLLMService(api_key=api_key, settings=GoogleLLMService.Settings(**llm_settings))

    # Text-to-speech also runs locally. The voice model downloads on first run.
    tts = KokoroTTSService(settings=KokoroTTSService.Settings(voice=os.getenv("JARVIS_VOICE", "am_michael")))

    context = LLMContext()
    wake_strategy = JarvisWakePhraseStrategy()
    user_agg, assistant_agg = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            # Detects when you start talking. Starting to talk also interrupts Jarvis.
            # Pipecat's default also demands a minimum loudness of 0.6 (about -50 LUFS), which a quiet
            # laptop mic never reaches (see troubleshooting.md, T7). We lower it so the voice model alone
            # decides what is speech. Raise JARVIS_VAD_MIN_VOLUME if background noise triggers it.
            vad_analyzer=SileroVADAnalyzer(
                params=VADParams(min_volume=float(os.getenv("JARVIS_VAD_MIN_VOLUME", "0.2")))
            ),
            # You are "done" after 0.6 seconds of silence. Simple and needs no extra downloads.
            user_turn_strategies=UserTurnStrategies(
                start=[wake_strategy],
                stop=[SpeechTimeoutUserTurnStopStrategy(user_speech_timeout=0.6)],
            ),
        ),
    )

    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            user_agg,
            llm,
            tts,
            transport.output(),
            assistant_agg,
        ]
    )
    return pipeline, context, user_agg, assistant_agg, wake_strategy


async def main():
    # Imported here so the rest of the file can be checked on a machine without audio drivers.
    from pipecat.transports.local.audio import LocalAudioTransportParams

    from jarvis.voice.audio_io import KeepAliveAudioTransport

    # Microphone and speaker. Empty means the Windows default. Set these in .env to pick another one.
    in_dev = pick_audio_device(os.getenv("JARVIS_INPUT_DEVICE"), output=False)
    out_dev = pick_audio_device(os.getenv("JARVIS_OUTPUT_DEVICE"), output=True)
    logger.info(f"Audio devices: input={in_dev if in_dev is not None else 'Windows default'}, output={out_dev if out_dev is not None else 'Windows default'}")

    transport = KeepAliveAudioTransport(
        LocalAudioTransportParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            input_device_index=in_dev,
            output_device_index=out_dev,
            # Speech is written to the speakers in chunks of this many 10 ms pieces. Pipecat's default of 4
            # (40 ms) made replies choppy through the FxSound output (see troubleshooting.md, T9), while 20
            # (200 ms) played cleanly. Larger is smoother but starts speaking slightly later.
            audio_out_10ms_chunks=int(os.getenv("JARVIS_OUT_CHUNKS", "20")),
        )
    )
    pipeline, _context, user_agg, assistant_agg, wake_strategy = make_pipeline(transport)

    # Interruptions are on by default: if you speak while Jarvis is talking, it stops.
    worker = PipelineWorker(pipeline, params=PipelineParams())

    loop = asyncio.get_running_loop()
    last_activity = loop.time()
    activity_changed = asyncio.Event()
    awaiting_checkin = False

    @user_agg.event_handler("on_user_turn_started")
    async def on_user_turn_started(_aggregator, _strategy):
        nonlocal last_activity
        last_activity = loop.time()
        activity_changed.set()

    @user_agg.event_handler("on_user_turn_stopped")
    async def on_user_turn_stopped(_aggregator, _strategy, message):
        nonlocal awaiting_checkin
        if awaiting_checkin:
            awaiting_checkin = False
            if is_negative_checkin_response(message.content):
                wake_strategy.sleep()
                logger.info("Jarvis is asleep. Say 'Hey Jarvis' or 'Wake up Jarvis' to wake him.")
        activity_changed.set()

    @assistant_agg.event_handler("on_assistant_turn_stopped")
    async def on_assistant_turn_stopped(_aggregator, _message):
        nonlocal last_activity
        last_activity = loop.time()
        activity_changed.set()

    async def idle_checkin_loop():
        nonlocal awaiting_checkin
        while True:
            activity_changed.clear()
            if not wake_strategy.is_awake or awaiting_checkin:
                await activity_changed.wait()
                continue

            remaining = IDLE_CHECKIN_SECONDS - (loop.time() - last_activity)
            if remaining <= 0:
                awaiting_checkin = True
                await worker.queue_frames(
                    [TTSSpeakFrame(text="Do you have any further work for me?")]
                )
                continue

            try:
                await asyncio.wait_for(activity_changed.wait(), timeout=remaining)
            except TimeoutError:
                pass

    checkin_task = asyncio.create_task(idle_checkin_loop(), name="jarvis-idle-checkin")

    logger.info("Jarvis is asleep. Say 'Hey Jarvis' or 'Wake up Jarvis' to wake him. Press Ctrl+C to stop.")
    try:
        await WorkerRunner().run(worker)
    finally:
        checkin_task.cancel()
        await asyncio.gather(checkin_task, return_exceptions=True)
