# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L13-116 class ActivityTests
# ==== END FILE MAP ====
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from jarvis.core import activity, store


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"JARVIS_HOME": self.temp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        activity._prepared.discard(str(os.path.join(self.temp.name, "jarvis.db")))
        self.temp.cleanup()

    def approve(self, name, arguments, times):
        target = activity.trust_target(name, arguments)
        for _ in range(times):
            activity.log_activity("do it", "action", name, target, approval="you")

    def test_logging_redacts_secrets_and_cuts_length(self):
        activity.log_activity("my key is sk-abcdefghijklmnopqrstuvwx", "tool", "web_search", result="x" * 900)
        row = activity.activity_since(datetime.now() - timedelta(minutes=1))[0]
        self.assertNotIn("sk-abcdefghijklmnopqrstuvwx", row["request"])
        self.assertIn("[hidden]", row["request"])
        self.assertEqual(len(row["result"]), 500)
        self.assertEqual(row["source"], "voice")

    def test_level_table(self):
        self.assertEqual(activity.action_level("calculator"), 0)
        self.assertEqual(activity.action_level("read_page"), 0)
        self.assertEqual(activity.action_level("open_app"), 1)
        self.assertEqual(activity.action_level("set_browser"), 1)
        self.assertEqual(activity.action_level("delete_file"), 2)
        self.assertEqual(activity.action_level("format_disk"), 2)
        self.assertTrue(activity.is_trusted("calculator", {"expression": "1+1"}))
        self.assertFalse(activity.is_trusted("format_disk", {}))

    def test_target_extraction(self):
        self.assertEqual(activity.trust_target("open_app", {"name": "  Spotify "}), "spotify")
        self.assertEqual(activity.trust_target("open_project", {"name": "JARVIS"}), "jarvis")
        self.assertEqual(
            activity.trust_target("open_website", {"url": "https://WWW.GitHub.com/anything?x=1"}), "github.com"
        )
        self.assertEqual(activity.trust_target("open_website", {"url": "youtube.com/watch"}), "youtube.com")
        self.assertEqual(
            activity.trust_target("open_chrome_profile", {"name": "Work", "url": "http://www.mail.google.com"}),
            "mail.google.com",
        )
        self.assertEqual(activity.trust_target("open_chrome_profile", {"name": "Work"}), "profile:work")
        self.assertEqual(activity.trust_target("prefill_claude_code", {"prompt": "hi", "project": "Jarvis"}), "jarvis")
        self.assertEqual(activity.trust_target("prefill_claude_code", {"prompt": "hi"}), "")
        self.assertEqual(activity.trust_target("web_search", {"query": "Cats"}), "")

    def test_only_your_approvals_count(self):
        activity.log_activity("open spotify", "action", "open_app", "spotify", approval="auto")
        activity.log_activity("open spotify", "action", "open_app", "spotify", approval="refused")
        activity.log_activity("open spotify", "action", "open_app", "spotify", approval="instant")
        activity.log_activity("open slack", "action", "open_app", "slack", approval="you")
        self.assertEqual(activity.approvals("open_app", "spotify"), 0)
        self.assertEqual(activity.approvals("open_app", "slack"), 1)

    def test_trusted_from_the_fourth_time(self):
        spotify = {"name": "Spotify"}
        for _ in range(3):
            self.assertFalse(activity.is_trusted("open_app", spotify))
            self.approve("open_app", spotify, 1)
        self.assertTrue(activity.is_trusted("open_app", {"name": "spotify "}))
        self.assertFalse(activity.is_trusted("open_app", {"name": "slack"}))
        self.assertEqual(activity.trusted_list(), [("open_app", "spotify", 3)])

    def test_reset_by_name_and_global(self):
        self.approve("open_app", {"name": "spotify"}, 3)
        self.approve("web_search", {}, 3)
        activity.reset_trust("open_app")
        self.assertFalse(activity.is_trusted("open_app", {"name": "spotify"}))
        self.assertTrue(activity.is_trusted("web_search", {"query": "x"}))
        self.approve("open_app", {"name": "spotify"}, 3)
        self.assertTrue(activity.is_trusted("open_app", {"name": "spotify"}))
        activity.reset_trust()
        self.assertFalse(activity.is_trusted("open_app", {"name": "spotify"}))
        self.assertFalse(activity.is_trusted("web_search", {"query": "x"}))
        self.assertEqual(activity.trusted_list(), [])

    def test_level_two_never_trusted(self):
        self.approve("delete_file", {"path": "C:/x.txt"}, 10)
        self.assertFalse(activity.is_trusted("delete_file", {"path": "C:/x.txt"}))
        self.assertEqual(activity.trusted_list(), [])

    def test_summary_text(self):
        activity.log_activity("open spotify", "action", "open_app", "spotify", approval="auto")
        activity.log_activity("delete it", "action", "delete_file", approval="refused")
        text = activity.summary_text(datetime.now() - timedelta(minutes=1))
        lines = text.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertRegex(lines[0], r"^\d\d:\d\d opened app spotify \(auto\)$")
        self.assertIn("refused", lines[1])
        self.assertEqual(activity.summary_text(datetime.now() + timedelta(hours=1)), "")

    def test_old_rows_pruned_on_first_open(self):
        activity.log_activity("x", "action", "open_app", "spotify", approval="you")
        old = (datetime.now() - timedelta(days=91)).isoformat(timespec="seconds")
        connection = store.connect()
        with connection:
            connection.execute("UPDATE activity SET at = ?", (old,))
        connection.close()
        activity._prepared.clear()
        self.assertEqual(activity.approvals("open_app", "spotify"), 0)


if __name__ == "__main__":
    unittest.main()
