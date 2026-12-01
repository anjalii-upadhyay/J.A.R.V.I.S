"""D94: fixes from the owner's first full test run (2026-12-01)."""

import os
import re
import tempfile
import time
import unittest
from pathlib import Path

from jarvis.tools import desktop


class FolderContentsTests(unittest.TestCase):
    def test_only_todays_files_newest_first(self):
        with tempfile.TemporaryDirectory() as folder:
            old, new = Path(folder, "old.pdf"), Path(folder, "new.zip")
            old.write_text("x")
            new.write_text("y")
            yesterday = time.time() - 2 * 86400
            os.utime(old, (yesterday, yesterday))
            text = desktop.folder_contents(folder, "today")
        self.assertIn("new.zip", text)
        self.assertNotIn("old.pdf", text)

    def test_a_missing_folder_is_said(self):
        self.assertIn("can't find", desktop.folder_contents("Z:\nowhere"))


class DoItFailureTests(unittest.TestCase):
    """A do-it tool that did nothing must not be reported as done."""

    def test_the_failure_words_are_recognised(self):
        from jarvis.brain.planner import DO_IT_FAILED as failed

        for text in ('No open window matches "".', "Tell me which file.", "Couldn't scroll: the page doesn't scroll.",
                     'Chrome could not do that: No open tab matches "x".', "Could not look at the windows: CoInitialize has not been called"):
            self.assertTrue(failed.search(text), text)
        for text in ("Focused Code - JARVIS - Visual Studio Code.", "Scrolled down 1 screen.", "Paused the video."):
            self.assertFalse(failed.search(text), text)


if __name__ == "__main__":
    unittest.main()
