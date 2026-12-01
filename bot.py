"""Launch the standalone Pipecat voice bot (laptop microphone and speaker, wake phrase "Hey Jarvis").

Run with: .venv\\Scripts\\python.exe bot.py        (add --devices to list microphones and speakers)
"""

import asyncio
import sys


if __name__ == "__main__":
    if "--devices" in sys.argv:
        from jarvis.voice.devices import list_audio_devices

        list_audio_devices()
    else:
        from jarvis.voice.bot import main

        asyncio.run(main())
