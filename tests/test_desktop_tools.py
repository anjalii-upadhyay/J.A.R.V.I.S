# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L26-47 class FakeWindow
# L50-54 def fake_win32com
# L57-129 class SearchTests
# L132-151 class RecentTests
# L154-171 class OpenPathTests
# L174-243 class WindowTests
# L246-272 class KeyTests: Since D78: media goes through Windows media controls; volume presses th…
# L275-283 class RegistrationTests
# ==== END FILE MAP ====
"""Desktop quick tools: everything Windows-specific is mocked (no real windows, keys, COM or files outside a temp dir)."""

import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from jarvis.core.tools import TOOLS
from jarvis.tools import desktop


class FakeWindow:
    def __init__(self, title, pid=1, visible=True):
        self.title, self.pid, self.visible = title, pid, visible
        self.calls = []

    def window_text(self):
        return self.title

    def is_visible(self):
        return self.visible

    def process_id(self):
        return self.pid

    def set_focus(self):
        self.calls.append("focus")

    def minimize(self):
        self.calls.append("minimize")

    def maximize(self):
        self.calls.append("maximize")


def fake_win32com(dispatch):
    client = types.SimpleNamespace(Dispatch=dispatch)
    package = types.ModuleType("win32com")
    package.client = client
    return {"win32com": package, "win32com.client": client}


class SearchTests(unittest.TestCase):
    def test_sql_shape_and_escaping(self):
        sql = desktop.build_search_sql('Bob\'s "cv"*', "pdf", Path("C:/Users/me"))
        self.assertIn("SELECT TOP 8 System.ItemPathDisplay, System.DateModified FROM SystemIndex", sql)
        self.assertIn("CONTAINS(System.FileName, '\"Bob''s cv*\"')", sql)
        self.assertIn("SCOPE='file:C:/Users/me'", sql)
        self.assertIn("System.FileExtension = '.pdf'", sql)
        self.assertTrue(sql.endswith("ORDER BY System.DateModified DESC"))
        self.assertIn("System.Kind = 'picture'", desktop.build_search_sql("x", "images", Path("C:/u")))
        self.assertNotIn("System.Kind", desktop.build_search_sql("x", "", Path("C:/u")))

    def test_index_results_via_adodb(self):
        rows = [("C:/Users/me/resume.pdf", time.time())]

        class Records:
            def __init__(self):
                self.i = 0
                self.sql = None

            @property
            def EOF(self):
                return self.i >= len(rows)

            def Open(self, sql, connection):
                self.sql = sql

            @property
            def Fields(self):
                row = rows[self.i]
                values = {"System.ItemPathDisplay": row[0], "System.DateModified": row[1]}
                return types.SimpleNamespace(Item=lambda name: types.SimpleNamespace(Value=values[name]))

            def MoveNext(self):
                self.i += 1

            def Close(self):
                pass

        records, connection = Records(), mock.MagicMock()
        dispatch = lambda name: connection if name == "ADODB.Connection" else records
        with mock.patch.dict(sys.modules, fake_win32com(dispatch)):
            text = desktop.find_files("resume")
        self.assertIn("Provider=Search.CollatorDSO", connection.Open.call_args[0][0])
        self.assertIn("resume*", records.sql)
        self.assertIn("1. C:/Users/me/resume.pdf (modified ", text)

    def test_fallback_walk_when_index_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / "Documents" / "a" / "b").mkdir(parents=True)
            (home / "Documents" / "a" / "b" / "My_Resume.docx").write_text("x")
            (home / "Downloads").mkdir()
            (home / "Downloads" / "other.txt").write_text("x")
            (home / "Downloads" / "resume-old.pdf").write_text("x")
            deep = home / "Desktop" / "1" / "2" / "3" / "4" / "5"
            deep.mkdir(parents=True)
            (deep / "resume-deep.txt").write_text("x")
            with mock.patch.object(desktop, "_home", return_value=home), mock.patch.object(
                desktop, "_search_index", side_effect=RuntimeError("no index")
            ):
                text = desktop.find_files("RESUME")
        self.assertIn("My_Resume.docx", text)
        self.assertIn("resume-old.pdf", text)
        self.assertNotIn("other.txt", text)
        self.assertNotIn("resume-deep", text)
        self.assertIn("unavailable", text)

    def test_nothing_found_and_empty_query(self):
        with mock.patch.object(desktop, "_search_index", return_value=[]), mock.patch.object(
            desktop, "_search_walk", return_value=[]
        ):
            self.assertIn("No files", desktop.find_files("zzz"))
        self.assertIn("Tell me", desktop.find_files(""))


class RecentTests(unittest.TestCase):
    def test_resolves_newest_and_skips_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            recent, real = Path(temp) / "Recent", Path(temp) / "real.txt"
            recent.mkdir()
            real.write_text("x")
            for index, name in enumerate(["old.lnk", "missing.lnk", "new.lnk"]):
                link = recent / name
                link.write_text("")
                os.utime(link, (1000 + index, 1000 + index))
            targets = {"old.lnk": str(real), "missing.lnk": str(Path(temp) / "gone.txt"), "new.lnk": str(real)}
            shell = mock.MagicMock()
            shell.CreateShortcut.side_effect = lambda path: types.SimpleNamespace(TargetPath=targets[Path(path).name])
            with mock.patch.object(desktop, "_recent_folder", return_value=recent), mock.patch.dict(
                sys.modules, fake_win32com(lambda name: shell)
            ):
                text = desktop.recent_files()
        self.assertIn("1. " + str(real), text)
        self.assertNotIn("gone.txt", text)
        self.assertEqual(text.count(str(real)), 1)  # duplicates collapse


class OpenPathTests(unittest.TestCase):
    def test_checks_existence_and_maps_folder_words(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / "Downloads").mkdir()
            started = []
            with mock.patch.object(desktop, "_home", return_value=home), mock.patch.object(
                desktop, "_start", side_effect=started.append
            ):
                self.assertIn("Opened", desktop.open_path("Downloads"))
                self.assertIn("can't find", desktop.open_path(str(home / "nope.txt")))
                self.assertIn("Tell me", desktop.open_path(""))
        self.assertEqual(started, [str(home / "Downloads")])

    def test_uses_os_startfile(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(desktop.os, "startfile", create=True) as start:
            desktop.open_path(temp)
        start.assert_called_once_with(str(Path(temp)))


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.chrome = FakeWindow("Inbox - Gmail - Google Chrome", pid=1)
        self.code = FakeWindow("desktop.py - JARVIS - Visual Studio Code", pid=2)
        self.hidden = FakeWindow("Hidden", pid=3, visible=False)
        self.youtube = FakeWindow("Lo-fi beats - YouTube - Google Chrome", pid=1)
        names = {1: "chrome", 2: "Code", 3: "x"}
        self.patches = [
            mock.patch.object(desktop, "_top_windows", return_value=[self.chrome, self.code, self.hidden, self.youtube]),
            mock.patch.object(desktop, "_app_name", side_effect=lambda pid: names[pid]),
            mock.patch.object(desktop, "_send_keys"),
        ]
        for patch in self.patches:
            patch.start()
        self.keys = desktop._send_keys

    def tearDown(self):
        for patch in self.patches:
            patch.stop()

    def test_list_windows(self):
        text = desktop.list_windows()
        self.assertIn("1. chrome — Inbox - Gmail - Google Chrome", text)
        self.assertNotIn("Hidden", text)

    def test_matching_prefers_best(self):
        self.assertIs(desktop.find_window("code")[0], self.code)
        self.assertIs(desktop.find_window("youtube chrome")[0], self.youtube)
        self.assertIs(desktop.find_window("gmail")[0], self.chrome)
        self.assertIsNone(desktop.find_window("spotify"))
        self.assertIn("No open window", desktop.focus_window("spotify"))

    def test_focus_minimize_maximize(self):
        self.assertIn("Focused", desktop.focus_window("vs code"))
        desktop.minimize_window("gmail")
        desktop.maximize_window("gmail")
        self.assertEqual(self.code.calls, ["focus"])
        self.assertEqual(self.chrome.calls, ["minimize", "maximize"])

    def test_snap_key_sequence(self):
        text = desktop.snap_window("code", "right")
        self.assertEqual(self.code.calls, ["focus"])
        self.keys.assert_called_once_with("{VK_LWIN down}{RIGHT}{VK_LWIN up}")
        self.assertIn("to the right", text)
        desktop.snap_window("gmail", "left")
        self.keys.assert_called_with("{VK_LWIN down}{LEFT}{VK_LWIN up}")
        self.assertIn("Side must be", desktop.snap_window("gmail", "up"))

    def test_youtube_keys(self):
        expected = {
            "faster": "{VK_SHIFT down}.{VK_SHIFT up}", "slower": "{VK_SHIFT down},{VK_SHIFT up}",
            "captions": "c", "fullscreen": "f",
        }
        for command, keys in expected.items():
            desktop.youtube_key(command)
            self.keys.assert_called_with(keys)
        self.assertIn("focus", self.youtube.calls)
        self.assertEqual(self.chrome.calls, [])
        self.assertIn("must be", desktop.youtube_key("dance"))

    def test_play_controls_use_windows_media_controls_not_keys(self):
        with mock.patch("jarvis.tools.media_session.control", return_value="Paused it.") as control:
            self.assertEqual(desktop.youtube_key("pause"), "Paused it.")
        control.assert_called_once()
        self.keys.assert_not_called()

    def test_youtube_missing(self):
        with mock.patch.object(desktop, "_top_windows", return_value=[self.code]):
            self.assertIn("No YouTube window", desktop.youtube_key("captions"))
        self.keys.assert_not_called()


class KeyTests(unittest.TestCase):
    """Since D78: media goes through Windows media controls; volume presses the real volume keys."""

    def test_media_commands_go_to_windows_media_controls(self):
        with mock.patch("jarvis.tools.media_session.control", return_value="ok") as control:
            desktop.media("play_pause")
            control.assert_called_with("play_pause", 10.0, prefer="")
            desktop.media("resume")
            control.assert_called_with("play", 10.0, prefer="")
            desktop.media("rewind", "30")
            control.assert_called_with("rewind", 30.0, prefer="chrome")
            desktop.media("replay")
            control.assert_called_with("restart", 10.0, prefer="chrome")

    def test_volume_presses_real_volume_keys(self):
        with mock.patch("jarvis.tools.media_session.press_volume") as press:
            self.assertIn("by 10 %", desktop.volume("up"))
            press.assert_called_with("up", 5)
            desktop.volume("down", "3")
            press.assert_called_with("down", 3)
            desktop.volume("mute")
            press.assert_called_with("mute", 5)
            self.assertIn("must be", desktop.volume("loud"))

    def test_errors_become_text(self):
        with mock.patch("jarvis.tools.media_session.press_volume", side_effect=RuntimeError("boom")):
            self.assertIn("boom", desktop.volume("up"))


class RegistrationTests(unittest.TestCase):
    def test_levels(self):
        names = ["find_files", "recent_files", "list_windows", "focus_window", "minimize_window",
                 "maximize_window", "snap_window", "media", "volume", "youtube_key"]
        for name in names:
            self.assertEqual(TOOLS[name].level, 0, name)
        # Opening a file is a planned action (asks until trusted), not a quick tool.
        self.assertNotIn("open_path", TOOLS)
        self.assertNotIn("close_window", TOOLS)


if __name__ == "__main__":
    unittest.main()
