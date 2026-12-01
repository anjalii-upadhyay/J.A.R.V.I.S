# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L21-22 def brief
# L25-39 class BriefingTests
# L42-57 class MeetingTests
# L60-68 class MailTests
# L71-84 class PauseTests
# ==== END FILE MAP ====
"""D99: the morning briefing, meetings soon, important mail, and pausing alerts."""

import os
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from jarvis.tools import proactive

MORNING = datetime(2030, 1, 7, 8, 45).astimezone()


def brief(now):
    return "Good morning."


class BriefingTests(unittest.TestCase):
    def test_once_a_day_after_the_briefing_time_and_before_noon(self):
        state = {}
        early = MORNING.replace(hour=8, minute=0)
        self.assertEqual(proactive.check(state, early, briefing=brief, events=lambda now: [], mail=lambda: []), [])
        alerts = proactive.check(state, MORNING, briefing=brief, events=lambda now: [], mail=lambda: [])
        self.assertEqual([a["kind"] for a in alerts], ["briefing"])
        later = MORNING + timedelta(hours=1)
        self.assertEqual(proactive.check(state, later, briefing=brief, events=lambda now: [], mail=lambda: []), [])

    def test_no_briefing_when_jarvis_starts_in_the_afternoon(self):
        state = {}
        afternoon = MORNING.replace(hour=14)
        kinds = [a["kind"] for a in proactive.check(state, afternoon, briefing=brief, events=lambda now: [], mail=lambda: [])]
        self.assertNotIn("briefing", kinds)


class MeetingTests(unittest.TestCase):
    def test_a_meeting_in_ten_minutes_is_announced_once(self):
        state = {"briefed": MORNING.date().isoformat()}
        meeting = [{"id": "e1", "title": "Standup", "start": MORNING + timedelta(minutes=10)}]
        alerts = proactive.check(state, MORNING, briefing=brief, events=lambda now: meeting, mail=lambda: [])
        self.assertEqual([a["text"] for a in alerts], ["Standup starts in 10 minutes, at 08:55."])
        state["meetings_checked"] = 0  # the next 5-minute look
        again = proactive.check(state, MORNING + timedelta(minutes=5), briefing=brief, events=lambda now: meeting, mail=lambda: [])
        self.assertEqual(again, [])

    def test_meetings_are_looked_at_every_five_minutes_only(self):
        state = {"briefed": MORNING.date().isoformat()}
        calls = []
        proactive.check(state, MORNING, briefing=brief, events=lambda now: calls.append(1) or [], mail=lambda: [])
        proactive.check(state, MORNING + timedelta(minutes=1), briefing=brief, events=lambda now: calls.append(1) or [], mail=lambda: [])
        self.assertEqual(len(calls), 1)


class MailTests(unittest.TestCase):
    def test_the_first_look_learns_then_new_important_mail_is_announced(self):
        state = {"briefed": MORNING.date().isoformat()}
        old = [{"id": "m1", "sender": "TPO", "subject": "Old"}]
        self.assertEqual(proactive.check(state, MORNING, briefing=brief, events=lambda now: [], mail=lambda: old), [])
        state["mail_checked"] = 0
        new = old + [{"id": "m2", "sender": "Dr. Mane", "subject": "IA marks"}]
        alerts = proactive.check(state, MORNING + timedelta(minutes=30), briefing=brief, events=lambda now: [], mail=lambda: new)
        self.assertEqual([a["text"] for a in alerts], ["Important email from Dr. Mane: IA marks."])


class PauseTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        env = patch.dict(os.environ, {"JARVIS_HOME": home.name})
        env.start()
        self.addCleanup(env.stop)

    def test_pausing_and_resuming(self):
        self.assertFalse(proactive.is_muted())
        self.assertIn("paused until", proactive.pause_alerts(30))
        self.assertTrue(proactive.is_muted())
        self.assertEqual(proactive.pause_alerts(0), "Alerts are back on.")
        self.assertFalse(proactive.is_muted())


if __name__ == "__main__":
    unittest.main()
