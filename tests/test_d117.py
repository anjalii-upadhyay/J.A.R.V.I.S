# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L24-28 class SpokenNumberTests
# L31-36 class RetryAfterTests
# L39-43 class AppTests
# L46-62 class ChromePageTests
# L65-89 class HindiTranscriptionTests
# ==== END FILE MAP ====
"""D117: the remaining fixes after D116 (long numbers spoken, rate-limit rests, the duplicate app, Chrome pages,
Hindi transcription)."""

import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from jarvis.actions.chat_commands import AppShortcut, _find_app
from jarvis.brain.planner import _retry_after
from jarvis.voice import microphone
from jarvis.voice.speech import speakable


class SpokenNumberTests(unittest.TestCase):
    def test_a_huge_number_is_said_in_short(self):
        spoken = speakable("55 factorial is 12696403353658275925965100847566516959580321051449436762275840000000000000.")
        self.assertIn("about 1.26 times 10 to the 73, a 74-digit number", spoken)
        self.assertIn("1024", speakable("2 to the 10 is 1024."))


class RetryAfterTests(unittest.TestCase):
    def test_groq_wait_times_are_read(self):
        self.assertEqual(_retry_after("Rate limit reached ... (TPD) ... Please try again in 12m30.5s. Need more"), 750.5)
        self.assertEqual(_retry_after("Please try again in 2.4s."), 2.4)
        self.assertEqual(_retry_after("Please try again in 1h2m3s."), 3723)
        self.assertEqual(_retry_after("overloaded"), 0.0)


class AppTests(unittest.TestCase):
    def test_two_shortcuts_with_the_same_name_are_one_app(self):
        apps = [AppShortcut("Visual Studio Code", Path("a.lnk")), AppShortcut("Visual Studio Code", Path("b.lnk"))]
        app, matches = _find_app("Visual Studio Code", apps)
        self.assertEqual((app.path, matches), (Path("a.lnk"), []))


class ChromePageTests(unittest.TestCase):
    def test_chrome_downloads_opens_but_other_chrome_pages_do_not(self):
        from jarvis.actions import chat_commands

        launched = []
        from jarvis.actions import web_tools

        profile = chat_commands.ChromeProfile(directory="Default", name="Anjali")
        with patch.object(chat_commands, "_load_chrome_profiles", return_value=([profile], "")), \
             patch.object(chat_commands, "_chrome_user_data_dir", return_value=Path(".")), \
             patch.object(web_tools, "_save_prefs"), patch.object(web_tools, "_load_prefs", return_value={}):
            reply = chat_commands.open_chrome_profile("Anjali", url="chrome://downloads", browser_path="chrome.exe",
                                                      launch=lambda args, cwd: launched.append(args))
            self.assertIn("chrome://downloads", reply)
            self.assertIn("not a web address", chat_commands.open_chrome_profile(
                "Anjali", url="chrome://flags", browser_path="chrome.exe", launch=lambda args, cwd: None))
        self.assertIn("chrome://downloads", launched[0])


class HindiTranscriptionTests(unittest.TestCase):
    def transcribe(self, answers, prompt=None):
        calls = []

        class Client:
            class audio:
                class transcriptions:
                    @staticmethod
                    def create(**options):
                        calls.append(dict(options))
                        return answers[len(calls) - 1]

        with patch.object(microphone, "_cloud_client", Client()), patch.object(microphone, "_cloud_resting_until", 0.0), \
             patch.dict("os.environ", {"GROQ_API_KEY": "x"}):
            heard = microphone._transcribe_with_groq(np.zeros(16000, dtype=np.float32), prompt)
        return str(heard), calls

    def test_hindi_is_kept_and_a_misdetection_is_redone_in_english(self):
        said, calls = self.transcribe([SimpleNamespace(language="hindi", text="Hindi mein bolo", segments=[])])
        self.assertEqual((said, "language" in calls[0]), ("Hindi mein bolo", False))
        said, calls = self.transcribe([SimpleNamespace(language="welsh", text="??", segments=[]),
                                       SimpleNamespace(language="english", text="Open YouTube", segments=[])])
        self.assertEqual((said, calls[1]["language"]), ("Open YouTube", "en"))
        _said, calls = self.transcribe([SimpleNamespace(language="english", text="Jarvis wake up", segments=[])], prompt="Jarvis")
        self.assertEqual(calls[0]["language"], "en")  # asleep: the name must come out in Latin letters


if __name__ == "__main__":
    unittest.main()
