# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L12-193 class ChatCommandTests
# ==== END FILE MAP ====
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from jarvis.actions import chat_commands


class ChatCommandTests(unittest.TestCase):
    def test_lists_apps_from_discovered_shortcuts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Calculator.lnk").touch()
            (root / "Notepad.lnk").touch()

            response = chat_commands.handle_message("list apps", app_roots=[root])

        self.assertIn("Calculator", response)
        self.assertIn("Notepad", response)

    def test_opens_only_a_matched_start_menu_shortcut(self):
        with tempfile.TemporaryDirectory() as temporary:
            shortcut = Path(temporary) / "Tools" / "Calculator.lnk"
            shortcut.parent.mkdir()
            shortcut.touch()
            launched = []

            response = chat_commands.handle_message(
                "please open the calculator app",
                app_roots=[Path(temporary)],
                launch=launched.append,
            )

        self.assertEqual(response, "Opened Calculator.")
        self.assertEqual(launched, [shortcut.resolve()])

    def test_handles_polite_app_requests(self):
        with tempfile.TemporaryDirectory() as temporary:
            shortcut = Path(temporary) / "Calculator.lnk"
            shortcut.touch()
            launched = []

            response = chat_commands.try_handle_message(
                "Could you open Calculator?",
                app_roots=[Path(temporary)],
                launch=launched.append,
            )

        self.assertEqual(response, "Opened Calculator.")
        self.assertEqual(launched, [shortcut.resolve()])

    def test_routes_claude_request_to_the_installed_cli_handler(self):
        with patch("jarvis.actions.chat_commands.laptop_tools.open_claude_code", return_value="Opened Claude Code.") as opened:
            response = chat_commands.try_handle_message("Could you open Claude?")

        self.assertEqual(response, "Opened Claude Code.")
        opened.assert_called_once_with()

    def make_profiles(self, root, names):
        import json

        cache = {}
        for number, name in enumerate(names, start=1):
            (root / f"Profile {number}").mkdir()
            cache[f"Profile {number}"] = {"name": name}
        (root / "Local State").write_text(json.dumps({"profile": {"info_cache": cache}}), encoding="utf-8")

    def open_profile(self, root, name, url=None):
        launched = []
        response = chat_commands.open_chrome_profile(
            name,
            url=url,
            user_data_dir=root,
            browser_path="chrome.exe",
            launch=lambda args, **kwargs: launched.append(args),
        )
        return response, launched

    def test_the_closest_profile_name_wins_over_a_shorter_one_it_contains(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict("os.environ", {"JARVIS_HOME": temporary}):
            root = Path(temporary) / "chrome"
            root.mkdir()
            self.make_profiles(root, ["Anjali", "Anjali Upadhyay", "Nachiket"])

            response, launched = self.open_profile(root, "Anjali Upathya")  # misheard by speech recognition

        self.assertEqual(response, "Opened Chrome profile 'Anjali Upadhyay'.")
        self.assertIn("--profile-directory=Profile 2", launched[0])

    def test_a_website_opens_in_the_profile_and_the_profile_is_remembered(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict("os.environ", {"JARVIS_HOME": temporary}):
            root = Path(temporary) / "chrome"
            root.mkdir()
            self.make_profiles(root, ["Anjali", "Anjali Upadhyay"])

            first, _ = self.open_profile(root, "Anjali Upadhyay")
            response, launched = self.open_profile(root, None, url="youtube.com")  # no name: the last one

        self.assertIn("Anjali Upadhyay", first)
        self.assertEqual(response, "Opened https://youtube.com in your Chrome profile 'Anjali Upadhyay'.")
        self.assertEqual(launched[0][-1], "https://youtube.com")
        self.assertIn("--profile-directory=Profile 2", launched[0])

    def test_without_a_name_or_a_remembered_profile_it_asks(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict("os.environ", {"JARVIS_HOME": temporary}):
            root = Path(temporary) / "chrome"
            root.mkdir()
            self.make_profiles(root, ["Anjali", "Nachiket"])

            response, launched = self.open_profile(root, None, url="youtube.com")

        self.assertTrue(response.startswith("Which Chrome profile should I use?"))
        self.assertEqual(launched, [])

    def test_only_web_addresses_are_opened(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict("os.environ", {"JARVIS_HOME": temporary}):
            root = Path(temporary) / "chrome"
            root.mkdir()
            self.make_profiles(root, ["Anjali"])

            response, launched = self.open_profile(root, "Anjali", url="file:///C:/Windows/system32")

        self.assertIn("not a web address", response)
        self.assertEqual(launched, [])

    def test_opens_a_named_chrome_profile(self):
        import json

        with tempfile.TemporaryDirectory() as temporary, patch.dict("os.environ", {"JARVIS_HOME": temporary}):
            root = Path(temporary)
            (root / "Profile 1").mkdir()
            (root / "Local State").write_text(
                json.dumps({"profile": {"info_cache": {"Profile 1": {"name": "Anjali Upadhyay"}}}}),
                encoding="utf-8",
            )
            launched = []

            response = chat_commands.open_chrome_profile(
                "Anjali Upadhyay",
                user_data_dir=root,
                browser_path="chrome.exe",
                launch=lambda args, **kwargs: launched.append((args, kwargs)),
            )

        self.assertEqual(response, "Opened Chrome profile 'Anjali Upadhyay'.")
        self.assertIn("--profile-directory=Profile 1", launched[0][0])

    def test_parses_chrome_profile_selection_phrase(self):
        with patch(
            "jarvis.actions.chat_commands.open_chrome_profile",
            return_value="Opened Chrome profile 'Anjali Upadhyay'.",
        ) as opened:
            response = chat_commands.try_handle_message(
                "open the Anjali Upadhyay profile (2nd one from left)"
            )

        self.assertEqual(response, "Opened Chrome profile 'Anjali Upadhyay'.")
        opened.assert_called_once_with("Anjali Upadhyay")

    def test_asks_to_disambiguate_multiple_shortcuts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Visual Studio Code.lnk").touch()
            (root / "Code Runner.lnk").touch()

            response = chat_commands.handle_message("open code", app_roots=[root])

        self.assertIn("More than one app matches", response)

    def test_unrecognized_requests_do_not_launch_anything(self):
        launched = []

        response = chat_commands.handle_message(
            "delete everything",
            app_roots=[],
            launch=launched.append,
        )

        self.assertIn("didn't recognize", response)
        self.assertEqual(launched, [])

    def test_ordinary_chat_is_left_for_gemini(self):
        self.assertIsNone(chat_commands.try_handle_message("How are you?"))

    def test_project_requests_use_existing_project_guard(self):
        with patch("jarvis.actions.chat_commands.laptop_tools.open_project", return_value="Opened JARVIS in VS Code.") as opened:
            response = chat_commands.handle_message("open project JARVIS")

        self.assertEqual(response, "Opened JARVIS in VS Code.")
        opened.assert_called_once_with("JARVIS")


if __name__ == "__main__":
    unittest.main()
