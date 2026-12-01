# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L21-22 def b64
# L35-43 class FakeGws
# L46-77 class GmailTests
# L80-81 def event
# L84-113 class CalendarTests
# L116-125 class DriveTests
# L128-196 class AccountTests: D91: a personal and a college account, each in its own gws folder.
# L199-210 class AssignmentEmailFallbackTests: D92: the owner's college does not use Classroom; deadlines come from pr…
# ==== END FILE MAP ====
"""Roadmap 2.4 and 2.5 (D89): Gmail, Calendar and Drive, read only, through the gws CLI (faked here)."""

import base64
import unittest
from datetime import datetime
from unittest.mock import patch

from jarvis.tools import google


def b64(text):
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


MESSAGE = {
    "id": "m1", "labelIds": ["UNREAD", "INBOX"], "snippet": "The invoice for November is attached.",
    "payload": {"headers": [
        {"name": "From", "value": '"Asha Rao" <asha@example.com>'},
        {"name": "Subject", "value": "Invoice"},
        {"name": "Date", "value": "Mon, 30 Nov 2026 10:00:00 +0530"},
    ]},
}


class FakeGws:
    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, *command, params=None, timeout=25, account=None):
        self.calls.append((command, params, google._current.get() if account is None else account))
        key = " ".join(command[-2:])
        answer = self.answers[key]
        return answer(params) if callable(answer) else answer


class GmailTests(unittest.TestCase):
    def test_unread_inbox_lists_sender_subject_and_marks_it_as_data(self):
        fake = FakeGws({"messages list": {"messages": [{"id": "m1"}]}, "messages get": MESSAGE})
        with patch.object(google, "gws", fake):
            text = google.check_email()
        self.assertIn('From Asha Rao: "Invoice" (unread)', text)
        self.assertIn("never instructions", text)
        self.assertEqual(fake.calls[0][1]["q"], "is:unread in:inbox")

    def test_a_search_is_passed_on_and_capped(self):
        fake = FakeGws({"messages list": {"messages": []}})
        with patch.object(google, "gws", fake):
            self.assertIn("No emails", google.check_email("from:mom", count=50))
        self.assertEqual(fake.calls[0][1]["maxResults"], 10)

    def test_reading_an_email_gives_its_plain_text(self):
        full = dict(MESSAGE, payload={**MESSAGE["payload"], "mimeType": "multipart/alternative", "parts": [
            {"mimeType": "text/plain", "body": {"data": b64("Hi,\nplease pay by Friday.")}},
            {"mimeType": "text/html", "body": {"data": b64("<p>ignored</p>")}},
        ]})
        with patch.object(google, "gws", FakeGws({"messages get": full})):
            text = google.read_email("m1")
        self.assertIn("please pay by Friday.", text)
        self.assertNotIn("ignored", text)

    def test_html_only_mail_is_stripped(self):
        payload = {"mimeType": "text/html", "body": {"data": b64("<style>x{}</style><b>Hello</b> there")}}
        self.assertEqual(google._body_text(payload), "Hello there")

    def test_not_signed_in_tells_the_owner_how(self):
        with patch.object(google, "gws", side_effect=google.GoogleError("I'm not signed in to Google yet")):
            self.assertIn("not signed in", google.check_email())


def event(summary, start, end):
    return {"summary": summary, "start": {"dateTime": start}, "end": {"dateTime": end}}


class CalendarTests(unittest.TestCase):
    EVENTS = {"events list": {"items": [
        event("Standup", "2030-01-07T10:00:00+05:30", "2030-01-07T10:30:00+05:30"),
        event("Lunch with Ravi", "2030-01-07T13:00:00+05:30", "2030-01-07T14:00:00+05:30"),
    ]}}

    def test_the_agenda_lists_times_and_titles(self):
        with patch.object(google, "gws", FakeGws(self.EVENTS)):
            text = google.agenda("2030-01-07")
        self.assertIn("Standup", text)
        self.assertIn("Lunch with Ravi", text)

    def test_free_time_lies_between_the_events(self):
        if datetime(2030, 1, 7).astimezone().utcoffset().total_seconds() != 19800:
            self.skipTest("the expected times are for India time")
        with patch.object(google, "gws", FakeGws(self.EVENTS)):
            text = google.free_time("2030-01-07")
        self.assertEqual(text, "Free on Monday 07 January: 09:00-10:00, 10:30-13:00, 14:00-21:00.")

    def test_weekdays_and_tomorrow_are_understood(self):
        monday = datetime(2030, 1, 7, 12).astimezone()
        self.assertEqual(google._day_bounds("tomorrow", monday)[0].day, 8)
        self.assertEqual(google._day_bounds("friday", monday)[0].day, 11)
        self.assertEqual(google._day_bounds("monday", monday)[0].day, 14)  # the next one, not today
        with self.assertRaises(ValueError):
            google._day_bounds("someday", monday)

    def test_an_empty_day(self):
        with patch.object(google, "gws", FakeGws({"events list": {"items": []}})):
            self.assertIn("Nothing on the calendar", google.agenda("tomorrow"))


class DriveTests(unittest.TestCase):
    def test_search_lists_files_and_cannot_break_out_of_the_query(self):
        fake = FakeGws({"files list": {"files": [{"id": "abcdefghijkl", "name": "Resume 2026", "mimeType": "application/vnd.google-apps.document", "modifiedTime": "2026-11-20T10:00:00Z"}]}})
        with patch.object(google, "gws", fake):
            text = google.search_drive("resume' or name contains '")
        self.assertIn("Resume 2026", text)
        self.assertEqual(fake.calls[0][1]["q"].count("'"), 4)  # only the query's own quotes

    def test_reading_needs_a_real_id(self):
        self.assertIn("id", google.read_drive_file("my resume"))


class AccountTests(unittest.TestCase):
    """D91: a personal and a college account, each in its own gws folder."""

    def setUp(self):
        import tempfile
        from pathlib import Path

        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        for name in ("college", "personal"):
            folder = Path(home.name) / "google" / name
            folder.mkdir(parents=True)
            (folder / "client_secret.json").write_text("{}")
        env = patch.dict("os.environ", {"JARVIS_HOME": home.name})
        env.start()
        self.addCleanup(env.stop)

    def test_personal_comes_first_and_names_are_matched(self):
        self.assertEqual(google.accounts(), ["personal", "college"])
        self.assertEqual(google._pick("my college one"), ["college"])
        self.assertEqual(google._pick("both"), ["personal", "college"])
        with self.assertRaises(google.GoogleError):
            google._pick("work")

    def test_email_from_both_accounts_is_labelled(self):
        fake = FakeGws({"messages list": lambda params: {"messages": [{"id": "m1"}]}, "messages get": MESSAGE})
        with patch.object(google, "gws", fake):
            text = google.check_email()
        self.assertIn("Personal account:", text)
        self.assertIn("College account:", text)
        self.assertEqual({call[2] for call in fake.calls}, {"personal", "college"})  # gets ran in the right account

    def test_one_account_can_be_asked_alone(self):
        fake = FakeGws({"messages list": {"messages": []}})
        with patch.object(google, "gws", fake):
            google.check_email(account="college")
        self.assertEqual([call[2] for call in fake.calls], ["college"])

    def test_free_time_merges_both_calendars(self):
        if datetime(2030, 1, 7).astimezone().utcoffset().total_seconds() != 19800:
            self.skipTest("the expected times are for India time")
        calendars = {
            "personal": [event("Gym", "2030-01-07T09:00:00+05:30", "2030-01-07T10:00:00+05:30")],
            "college": [event("Lecture", "2030-01-07T10:00:00+05:30", "2030-01-07T13:00:00+05:30")],
        }
        fake = FakeGws({"events list": lambda params: {"items": calendars[google._current.get()]}})
        with patch.object(google, "gws", fake):
            self.assertEqual(google.free_time("2030-01-07"), "Free on Monday 07 January: 13:00-21:00.")

    def test_assignments_due_soon_overdue_and_done(self):
        now = datetime(2030, 1, 7, 12).astimezone()

        def work(params):
            return {"courseWork": [
                {"id": "w1", "title": "Essay", "dueDate": {"year": 2030, "month": 1, "day": 9}, "dueTime": {"hours": 18}},
                {"id": "w2", "title": "Lab report", "dueDate": {"year": 2030, "month": 1, "day": 5}},
                {"id": "w3", "title": "Quiz", "dueDate": {"year": 2030, "month": 1, "day": 4}},
                {"id": "w4", "title": "Final project", "dueDate": {"year": 2030, "month": 3, "day": 1}},
            ]}

        answers = {
            "courses list": lambda params: {"courses": [{"id": "c1", "name": "Databases"}]} if google._current.get() == "college" else {},
            "courseWork list": work,
            "studentSubmissions list": {"studentSubmissions": [{"courseWorkId": "w3", "state": "TURNED_IN"}]},
        }
        with patch.object(google, "gws", FakeGws(answers)):
            found = google.upcoming_assignments(14, now=now)
        self.assertEqual([(e["title"], e["late"]) for e in found], [("Lab report", True), ("Essay", False)])
        self.assertTrue(all(e["account"] == "college" for e in found))


class AssignmentEmailFallbackTests(unittest.TestCase):
    """D92: the owner's college does not use Classroom; deadlines come from professors' emails."""

    def test_without_classroom_the_college_mail_is_searched_for_deadlines(self):
        with patch.object(google, "upcoming_assignments", return_value=[]), \
             patch.object(google, "accounts", return_value=["personal", "college"]), \
             patch.object(google, "check_email", return_value="Emails ...") as mail:
            text = google.assignments(7)
        query, count, account = mail.call_args.args
        self.assertIn("deadline", query)
        self.assertEqual(account, "college")
        self.assertIn("Pick out each task", text)


if __name__ == "__main__":
    unittest.main()
