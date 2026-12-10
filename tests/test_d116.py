# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L22-32 class CalculatorTests
# L35-43 class FileNameTests
# L46-53 class CalculateToolTests
# L56-83 class ReadFileTests
# L86-95 class WordTests
# L98-107 class StrayYesTests
# L110-128 class SituationTests
# ==== END FILE MAP ====
"""D116: fixes from the 2026-12-01 evening session (cut-offs, made-up results, a stray voice yes, file names)."""

import unittest
from unittest.mock import patch

from jarvis.actions.engine import _calculate
from jarvis.tools.desktop import _name_matches, _words_of
from jarvis.web.server import SAYS_YES, STOP_WORDS, JarvisState
from tests.test_agents import plan
from tests.test_voice_mode import FakeBrowserLoop, FakePlanner, FakeSpeaker


class CalculatorTests(unittest.TestCase):
    def test_factorials_and_functions_are_exact(self):
        self.assertIn("12696403353658275925965100847566516959580321051449436762275840000000000000", _calculate("55 factorial"))
        self.assertEqual(_calculate("55!"), _calculate("factorial(55)"))
        self.assertTrue(_calculate("55!").startswith("about 1.269 × 10^73, a 74-digit number"))  # short form first
        self.assertEqual(_calculate("2^10"), "1024")
        self.assertEqual(_calculate("log10(1000)"), "3")
        with self.assertRaises(ValueError):
            _calculate("factorial(-1)")
        with self.assertRaises(ValueError):
            _calculate("__import__('os')")


class FileNameTests(unittest.TestCase):
    def test_a_name_said_from_memory_matches_the_real_file(self):
        def matches(query, name):
            words = [w for w in _words_of(query) if w not in {"the", "pdf", "file"}]
            return _name_matches(query.lower(), words, name)

        self.assertTrue(matches("voiced first agri assistant problem statement", "Voice_First_Agri_Assistant_Problem_Statement (2).pdf"))
        self.assertTrue(matches("agri problem statement", "Voice_First_Agri_Assistant_Problem_Statement.pdf"))
        self.assertFalse(matches("cardiac twin report", "Voice_First_Agri_Assistant_Problem_Statement.pdf"))


class CalculateToolTests(unittest.TestCase):
    def test_the_quick_tool_gives_the_short_form_and_the_exact_value(self):
        from jarvis.tools.info import calculate

        answer = calculate("55!")
        self.assertIn("about 1.269 × 10^73", answer)
        self.assertIn("12696403353658275925965100847566516959580321051449436762275840000000000000", answer)
        self.assertIn("Couldn't calculate", calculate("factorial(-3)"))


class ReadFileTests(unittest.TestCase):
    def test_text_and_word_files_are_read_by_path(self):
        import tempfile
        import zipfile
        from pathlib import Path

        from jarvis.tools.files import read_file

        with tempfile.TemporaryDirectory() as folder:
            text = Path(folder) / "brief.md"
            text.write_text("Build a voice assistant for farmers.", encoding="utf-8")
            self.assertIn("voice assistant for farmers", read_file(str(text)))
            word = Path(folder) / "brief.docx"
            with zipfile.ZipFile(word, "w") as archive:
                archive.writestr("word/document.xml", "<w:document><w:p><w:t>Hindi and Marathi</w:t></w:p></w:document>")
            self.assertIn("Hindi and Marathi", read_file(str(word)))
            self.assertIn("Which file", read_file(""))

    def test_words_open_lock_file_is_skipped(self):
        """Live 2026-12-10: with the guide open in Word, "~$b_Security_Learning_Guide.docx" was read instead of it."""
        from pathlib import Path
        from unittest import mock

        from jarvis.tools import desktop, files

        found = [(r"C:\\Downloads\\~$b_Security_Guide.docx",), (r"C:\\Downloads\\Web_Security_Guide.docx",)]
        with mock.patch.object(desktop, "_search_walk", return_value=found), mock.patch.object(Path, "is_file", return_value=True):
            self.assertEqual(files._find("Web_Security_Guide.docx").name, "Web_Security_Guide.docx")


class WordTests(unittest.TestCase):
    def test_stop_words_and_spoken_yes(self):
        for said in ("Stop.", "Wait, wait", "Jarvis, no", "ruko"):
            self.assertTrue(STOP_WORDS.search(said), said)
        for said in ("Yeah.", "Hmm.", "Hindi mein bolo", "haha nice"):
            self.assertFalse(STOP_WORDS.search(said), said)
        for said in ("yes, send it", "go ahead", "haan bhejo", "okay"):
            self.assertTrue(SAYS_YES.search(said), said)
        for said in ("Video created.", "What happened?", "no"):
            self.assertFalse(SAYS_YES.search(said), said)


class StrayYesTests(unittest.TestCase):
    def test_a_mishearing_judged_a_yes_does_not_approve(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        state.pending_plan = plan("run_agent_task")
        state.planner.decide = lambda question: "approve"
        with patch.object(state, "approve_plan", return_value={}) as approve:
            state.submit_message("Video created.")
            self.assertFalse(approve.called)
            state.submit_message("yes, send it")
            self.assertTrue(approve.called)


class SituationTests(unittest.TestCase):
    def test_the_model_is_told_it_was_cut_off_once(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        state.messages.append({"speaker": "Jarvis", "text": "The problem statement asks for a voice-first assistant"})
        with patch("jarvis.core.activity.activity_since", return_value=[]):
            state._interrupt([])
            first = state._situation_note()
            second = state._situation_note()
        self.assertIn("cut off", first)
        self.assertIn("voice-first assistant", first)
        self.assertNotIn("cut off", second)

    def test_what_really_ran_is_in_the_note(self):
        state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        rows = [{"kind": "action", "name": "run_agent_task", "approval": "you", "result": "I could not find a project called 'temp'."}]
        with patch("jarvis.core.activity.activity_since", return_value=rows):
            note = state._situation_note()
        self.assertIn("could not find a project called 'temp'", note)
        self.assertIn("anything else did not happen", note)


if __name__ == "__main__":
    unittest.main()
