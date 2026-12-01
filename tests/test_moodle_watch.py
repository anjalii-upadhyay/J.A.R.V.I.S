# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L21-22 def item
# L25-65 class AlertRuleTests
# L68-90 class WatcherTests
# L93-102 class ReadOnlyTests
# L107-131 class DailyCheckTests: Assignments come once or twice a month: Moodle is read once a day, afte…
# L136-154 class SourceSwitchTests: Connecting the Moodle app changes every key: no flood of "new", but rea…
# ==== END FILE MAP ====
"""D93: alerts for new Moodle assignments, one reminder before the deadline, and overdue work."""

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from jarvis.tools import moodle, moodle_watch

NOW = datetime(2030, 1, 7, 12, 0, tzinfo=timezone.utc)


def item(key, hours, submitted=None, course="GenAI", title="Essay"):
    return {"key": key, "course": course, "title": title, "due": NOW + timedelta(hours=hours), "submitted": submitted}


class AlertRuleTests(unittest.TestCase):
    def test_the_first_check_only_learns_what_is_there(self):
        state = {}
        sent = moodle_watch.alerts([item("a", 72), item("b", -30, submitted=False)], state, NOW)
        self.assertEqual(sent, [])  # no flood of "new" or old overdue alerts
        self.assertTrue(state["initialised"])

    def test_a_new_assignment_is_announced_once(self):
        state = {"initialised": True, "seen": ["a"]}
        first = moodle_watch.alerts([item("a", 72), item("b", 72, title="Lab report")], state, NOW)
        self.assertEqual([a["kind"] for a in first], ["new"])
        self.assertIn("New on Moodle: GenAI: Lab report", first[0]["text"])
        self.assertEqual(moodle_watch.alerts([item("a", 72), item("b", 72)], state, NOW), [])

    def test_one_reminder_within_a_day_unless_submitted(self):
        state = {"initialised": True, "seen": ["a", "b"]}
        sent = moodle_watch.alerts([item("a", 5, submitted=False), item("b", 5, submitted=True)], state, NOW)
        self.assertEqual([(a["kind"], a["key"]) for a in sent], [("reminder", "a")])
        self.assertIn("in 5 hours", sent[0]["text"])
        self.assertEqual(moodle_watch.alerts([item("a", 4, submitted=False)], state, NOW), [])  # only once

    def test_the_first_check_still_reminds_about_work_due_soon(self):
        sent = moodle_watch.alerts([item("a", 3)], {}, NOW)
        self.assertEqual([a["kind"] for a in sent], ["reminder"])
        self.assertIn("if you haven't submitted", sent[0]["text"])

    def test_overdue_when_not_submitted_and_nothing_when_submitted(self):
        state = {"initialised": True, "seen": ["a", "b"]}
        sent = moodle_watch.alerts([item("a", -2, submitted=False), item("b", -2, submitted=True)], state, NOW)
        self.assertEqual([(a["kind"], a["key"]) for a in sent], [("overdue", "a")])
        self.assertEqual(moodle_watch.alerts([item("a", -3, submitted=False)], state, NOW), [])  # only once

    def test_without_status_a_passed_deadline_gets_one_gentle_note(self):
        state = {"initialised": True, "seen": ["a"]}
        sent = moodle_watch.alerts([item("a", -1)], state, NOW)
        self.assertEqual(sent[0]["kind"], "passed")
        self.assertIn("If you didn't submit it", sent[0]["text"])

    def test_long_overdue_work_is_not_announced(self):
        state = {"initialised": True, "seen": ["a"]}
        self.assertEqual(moodle_watch.alerts([item("a", -24 * 10, submitted=False)], state, NOW), [])


class WatcherTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        env = patch.dict("os.environ", {"JARVIS_HOME": home.name})
        env.start()
        self.addCleanup(env.stop)

    def test_state_survives_between_checks_and_alerts_reach_the_owner(self):
        got = []
        watcher = moodle_watch.MoodleWatcher(on_alert=got.append)
        with patch.object(moodle, "items", return_value=[item("a", 72)]):
            watcher.check(NOW)
        with patch.object(moodle, "items", return_value=[item("a", 72), item("b", 48)]):
            watcher.check(NOW)
        self.assertEqual([a["key"] for a in got], ["b"])

    def test_a_failing_moodle_is_reported_once_and_never_raises(self):
        watcher = moodle_watch.MoodleWatcher(on_alert=lambda alert: None)
        with patch.object(moodle, "items", side_effect=LookupError("offline")), patch("builtins.print") as shown:
            self.assertEqual(watcher.check(NOW), [])
            watcher.check(NOW)
        self.assertEqual(shown.call_count, 1)


class ReadOnlyTests(unittest.TestCase):
    def test_only_read_functions_can_be_called(self):
        with self.assertRaises(PermissionError):
            moodle.call("mod_assign_save_submission")

    def test_submission_status_is_read(self):
        with patch.object(moodle, "call", return_value={"lastattempt": {"submission": {"status": "submitted"}}}):
            self.assertTrue(moodle._submitted(5))
        with patch.object(moodle, "call", return_value={"lastattempt": {"submission": {"status": "new"}}}):
            self.assertFalse(moodle._submitted(5))




class DailyCheckTests(unittest.TestCase):
    """Assignments come once or twice a month: Moodle is read once a day, after 8:00 (D93)."""

    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        env = patch.dict("os.environ", {"JARVIS_HOME": home.name})
        env.start()
        self.addCleanup(env.stop)

    def test_once_a_day_after_the_check_hour(self):
        watcher = moodle_watch.MoodleWatcher(on_alert=lambda alert: None)
        morning = datetime(2030, 1, 7, 7, 30).astimezone()
        self.assertFalse(watcher.due_today(morning))  # before 8:00
        later = datetime(2030, 1, 7, 9, 0).astimezone()
        self.assertTrue(watcher.due_today(later))
        with patch.object(moodle, "items", return_value=[]):
            watcher.check(later)
        self.assertFalse(watcher.due_today(later.replace(hour=18)))  # done for today
        self.assertTrue(watcher.due_today(later + timedelta(days=1)))

    def test_work_due_early_tomorrow_is_mentioned_this_morning(self):
        state = {"initialised": True, "seen": ["a"]}
        sent = moodle_watch.alerts([item("a", 30, submitted=False)], state, NOW)
        self.assertEqual([a["kind"] for a in sent], ["reminder"])




class SourceSwitchTests(unittest.TestCase):
    """Connecting the Moodle app changes every key: no flood of "new", but real overdue alerts (D93)."""

    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        env = patch.dict("os.environ", {"JARVIS_HOME": home.name})
        env.start()
        self.addCleanup(env.stop)

    def test_switching_to_the_app_learns_quietly_but_reports_overdue_work(self):
        got = []
        watcher = moodle_watch.MoodleWatcher(on_alert=got.append)
        with patch.object(moodle, "token", return_value=""), patch.object(moodle, "items", return_value=[item("event:1", -30)]):
            watcher.check(NOW)
        app_items = [item("assign:1", -30, submitted=False), item("assign:2", 200, submitted=False), item("assign:3", -40, submitted=True)]
        with patch.object(moodle, "token", return_value="x" * 32), patch.object(moodle, "items", return_value=app_items):
            watcher.check(NOW + timedelta(days=1))
        self.assertEqual([(a["kind"], a["key"]) for a in got], [("overdue", "assign:1")])


if __name__ == "__main__":
    unittest.main()
