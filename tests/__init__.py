"""Tests never send audio to Groq: transcription stays on the local model unless a test says otherwise."""

import os

os.environ.setdefault("JARVIS_STT", "local")
os.environ.setdefault("JARVIS_LOG_IGNORED", "off")  # ignored voices are not transcribed in tests
os.environ.setdefault("JARVIS_TTS", "local")  # tests never call the Groq voice
import tempfile

# Tests never touch the owner's real ~/.jarvis (memory, reminders, activity log, voice print).
os.environ.setdefault("JARVIS_HOME", tempfile.mkdtemp(prefix="jarvis-tests-"))
os.environ.setdefault("JARVIS_MEMORY", "off")  # server tests: no memory writes unless a test turns it on
os.environ.setdefault("JARVIS_AUTO_APPROVE", "off")  # server tests approve by hand unless a test turns it on
os.environ["GROQ_API_KEY_2"] = ""  # empty, not removed: load_dotenv would put the real backup key back
os.environ["JARVIS_DUCKING"] = "off"  # tests never touch the real volume mixer
os.environ["JARVIS_TOOL_SELECTION"] = "off"  # tests never load the embedding model for tool choice
os.environ["JARVIS_VOCAB_HINT"] = "off"  # the owner's real vocabulary must not leak into tests
