# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L31-69 class KeepAliveOutputTransport
#   L32-36 __init__
#   L38-41 start
#   L43-52 cleanup
#   L54-57 write_audio_frame
#   L59-69 _keep_stream_busy
# L72-80 class KeepAliveAudioTransport: LocalAudioTransport whose speaker side keeps the stream fed with silenc…
#   L75-80 output
# ==== END FILE MAP ====
"""Local audio transport that keeps the speaker stream busy between replies.

Why: Pipecat's local output only writes to the speakers while Jarvis is talking. In between, the
stream sits empty, and some Windows audio setups (here: the FxSound virtual output) go to sleep and
swallow the first moments of the next reply. This transport writes a few milliseconds of silence
whenever nothing else is being played, so the device never goes idle. See troubleshooting.md, T9.

Cost: a reply can start up to one silence chunk later (40 ms by default).
Set JARVIS_KEEPALIVE_MS=0 in .env to turn it off.
"""

import asyncio
import os
import time

from pipecat.frames.frames import OutputAudioRawFrame, StartFrame
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.transports.local.audio import LocalAudioOutputTransport, LocalAudioTransport


class KeepAliveOutputTransport(LocalAudioOutputTransport):
    def __init__(self, py_audio, params, keepalive_ms: int = 40):
        super().__init__(py_audio, params)
        self._keepalive_secs = keepalive_ms / 1000
        self._keepalive_task: asyncio.Task | None = None
        self._last_write = 0.0

    async def start(self, frame: StartFrame):
        await super().start(frame)
        if self._out_stream and self._keepalive_secs > 0 and not self._keepalive_task:
            self._keepalive_task = asyncio.create_task(self._keep_stream_busy())

    async def cleanup(self):
        if self._keepalive_task:
            self._keepalive_task.cancel()
            try:
                await self._keepalive_task
            except asyncio.CancelledError:
                pass
            self._keepalive_task = None
            await asyncio.sleep(self._keepalive_secs * 2)  # let a silence write that is already running finish
        await super().cleanup()

    async def write_audio_frame(self, frame: OutputAudioRawFrame) -> bool:
        written = await super().write_audio_frame(frame)
        self._last_write = time.monotonic()
        return written

    async def _keep_stream_busy(self):
        loop = asyncio.get_running_loop()
        frames = int(self.sample_rate * self._keepalive_secs)
        silence = bytes(2 * self._params.audio_out_channels * frames)
        while True:
            if self._out_stream and time.monotonic() - self._last_write >= self._keepalive_secs:
                # Same single-thread executor as speech, so silence and speech never write at the same time.
                await loop.run_in_executor(self._executor, self._out_stream.write, silence)
                self._last_write = time.monotonic()
            else:
                await asyncio.sleep(0.01)


class KeepAliveAudioTransport(LocalAudioTransport):
    """LocalAudioTransport whose speaker side keeps the stream fed with silence."""

    def output(self) -> FrameProcessor:
        if not self._output:
            self._output = KeepAliveOutputTransport(
                self._pyaudio, self._params, keepalive_ms=int(os.getenv("JARVIS_KEEPALIVE_MS", "40"))
            )
        return self._output
