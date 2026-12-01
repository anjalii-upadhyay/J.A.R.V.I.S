# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L24-61 class MoodleTests
# ==== END FILE MAP ====
"""D92: college deadlines from Moodle's calendar export."""

import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from jarvis.tools import google, moodle

ICS = (
    "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Moodle Pty Ltd//NONSGML Moodle Version 2024100700//EN\r\n"
    "BEGIN:VEVENT\r\nUID:1@moodle.mitaoe.ac.in\r\nSUMMARY:Generative AI CA-2 submission is due\r\n"
    "DESCRIPTION:Upload the notebook\\, report and slides <b>as one PDF</b>\r\nCLASS:PUBLIC\r\n"
    "DTSTART:20300108T183000Z\r\nDTEND:20300108T183000Z\r\nCATEGORIES:GenAI-TY\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nUID:2@moodle.mitaoe.ac.in\r\nSUMMARY:Computer Graphics practical\r\n  exam opens\r\n"
    "DTSTART:20300107T040000Z\r\nCATEGORIES:CG-TY\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nUID:3@moodle.mitaoe.ac.in\r\nSUMMARY:Old quiz closes\r\nDTSTART:20291201T040000Z\r\nEND:VEVENT\r\n"
    "END:VCALENDAR\r\n"
)


class MoodleTests(unittest.TestCase):
    def test_events_are_read_with_course_time_and_folded_lines(self):
        events = moodle.parse_events(ICS)
        self.assertEqual([e["title"] for e in events], ["Old quiz closes", "Computer Graphics practical exam opens", "Generative AI CA-2 submission is due"])
        self.assertEqual(events[2]["course"], "GenAI-TY")
        self.assertEqual(events[2]["when"], datetime(2030, 1, 8, 18, 30, tzinfo=timezone.utc))
        self.assertIn("report and slides as one PDF", events[2]["details"])

    def test_deadlines_keep_the_coming_days_only(self):
        now = datetime(2030, 1, 7, 0, 0, tzinfo=timezone.utc)
        found = moodle.deadlines(14, now=now, events=moodle.parse_events(ICS))
        self.assertEqual(len(found), 2)
        self.assertIn("GenAI-TY: Generative AI CA-2 submission is due", moodle.describe(found, now=now))

    def test_only_a_moodle_export_link_is_accepted(self):
        with patch.object(moodle, "url_path") as path:
            path.return_value.read_text.return_value = "https://evil.example.com/x"
            self.assertEqual(moodle.calendar_url(), "")
            path.return_value.read_text.return_value = "https://moodle.mitaoe.ac.in/calendar/export_execute.php?userid=1&authtoken=x"
            self.assertTrue(moodle.calendar_url())

    def test_the_assignments_tool_uses_moodle_before_email(self):
        event = moodle.parse_events(ICS)[2]
        with patch.object(google, "upcoming_assignments", return_value=[]), \
             patch.object(moodle, "calendar_url", return_value="https://m/calendar/export_execute.php"), \
             patch.object(moodle, "deadlines", return_value=[event]), \
             patch.object(google, "check_email") as mail:
            text = google.assignments(14)
        self.assertIn("College deadlines from Moodle", text)
        self.assertIn("Generative AI CA-2", text)
        mail.assert_not_called()

    def test_without_moodle_the_email_fallback_says_so(self):
        with patch.object(google, "upcoming_assignments", return_value=[]), \
             patch.object(moodle, "calendar_url", return_value=""), \
             patch.object(google, "accounts", return_value=["college"]), \
             patch.object(google, "check_email", return_value="Emails ..."):
            self.assertIn("Moodle is not connected yet", google.assignments(14))


if __name__ == "__main__":
    unittest.main()
