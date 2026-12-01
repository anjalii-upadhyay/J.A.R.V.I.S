# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L23-24 def at
# L27-35 class TempHome
# L38-79 class StoreTests
# L82-100 class ToolTests
# L103-181 class SchedulerTests
# L184-232 class NotifyTests
# ==== END FILE MAP ====
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from jarvis.core.tools import run_tool
from jarvis.reminders import notify, store
from jarvis.reminders.scheduler import ReminderScheduler

TZ = timezone(timedelta(hours=5, minutes=30))


def at(*args):
    return datetime(*args, tzinfo=TZ)


class TempHome(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"JARVIS_HOME": self.tmp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()


class StoreTests(TempHome):
    def test_add_list_cancel_done(self):
        a = store.add("call mom", at(2026, 11, 26, 18, 0))
        b = store.add("water plants", at(2026, 11, 26, 9, 0))
        self.assertEqual([r["id"] for r in store.list_pending()], [b, a])
        self.assertTrue(store.cancel(a))
        self.assertTrue(store.done(b))
        self.assertEqual(store.list_pending(), [])
        self.assertEqual(store.get(a)["status"], "cancelled")
        self.assertEqual(store.get(b)["status"], "done")
        self.assertIn("+05:30", store.get(a)["due"])

    def test_repeat_rules(self):
        nxt = store.next_occurrence
        self.assertEqual(nxt(at(2026, 11, 26, 8, 0), "daily"), at(2026, 11, 27, 8, 0))
        self.assertEqual(nxt(at(2026, 11, 27, 8, 0), "weekdays"), at(2026, 11, 30, 8, 0))  # Fri -> Mon
        self.assertEqual(nxt(at(2026, 11, 26, 8, 0), "weekly"), at(2026, 12, 3, 8, 0))
        self.assertEqual(nxt(at(2026, 1, 31, 8, 0), "monthly"), at(2026, 2, 28, 8, 0))
        self.assertEqual(nxt(at(2026, 12, 15, 8, 0), "monthly"), at(2027, 1, 15, 8, 0))

    def test_done_advances_repeating(self):
        rid = store.add("standup", at(2026, 11, 27, 9, 0), "weekdays")
        store.done(rid, now=at(2026, 11, 27, 9, 0, 5))
        item = store.get(rid)
        self.assertEqual(item["status"], "pending")
        self.assertEqual(item["due_dt"], at(2026, 11, 30, 9, 0))
        # long offline: skips to the first occurrence after now
        store.done(rid, now=at(2026, 12, 9, 12, 0))
        self.assertEqual(store.get(rid)["due_dt"], at(2026, 12, 10, 9, 0))

    def test_snooze_and_due_now_and_find(self):
        rid = store.add("take medicine", at(2026, 11, 26, 8, 0))
        other = store.add("call the plumber", at(2026, 11, 26, 20, 0))
        now = at(2026, 11, 26, 8, 1)
        self.assertEqual([r["id"] for r in store.due_now(now)], [rid])
        store.snooze(rid, 10, now=now)
        self.assertEqual(store.get(rid)["due_dt"], at(2026, 11, 26, 8, 11))
        self.assertEqual(store.due_now(now), [])
        self.assertEqual(store.find("plumber")["id"], other)
        self.assertEqual(store.find(str(rid))["id"], rid)
        self.assertEqual(store.find("#%d" % other)["id"], other)
        self.assertIsNone(store.find("nothing matches"))


class ToolTests(TempHome):
    def test_set_list_cancel_snooze_text(self):
        with patch.object(store, "_now", return_value=at(2026, 11, 26, 12, 0)):
            text = run_tool("set_reminder", {"when": "2026-11-26T18:00+05:30", "text": "call mom"})
            self.assertRegex(text, r"^Reminder \d+ set for Thu 26 Nov 18:00: call mom\.$")
            self.assertIn("call mom", run_tool("list_reminders", {}))
            self.assertIn("snoozed", run_tool("snooze_reminder", {"which": "mom", "minutes": 15}))
            self.assertIn("cancelled", run_tool("cancel_reminder", {"which": "call mom"}))
            self.assertEqual(run_tool("list_reminders", {}), "No pending reminders.")
            self.assertIn("No pending reminder", run_tool("cancel_reminder", {"which": "99"}))

    def test_past_and_bad_times(self):
        with patch.object(store, "_now", return_value=at(2026, 11, 26, 12, 0)):
            self.assertIn("in the past", run_tool("set_reminder", {"when": "2026-11-26T09:00+05:30", "text": "x"}))
            self.assertTrue(run_tool("set_reminder", {"when": "tomorrow", "text": "x"}).startswith("Error"))
            self.assertTrue(
                run_tool("set_reminder", {"when": "2026-11-27T09:00+05:30", "text": "x", "repeat": "hourly"}).startswith("Error")
            )
        self.assertEqual(store.list_pending(), [])


class SchedulerTests(TempHome):
    def make(self, now):
        self.now = now
        self.laptop, self.phone, self.spoken = [], [], []

        def laptop(title, text, on_snooze=None, on_done=None):
            self.laptop.append((title, text, on_snooze, on_done))
            return True

        sched = ReminderScheduler(
            self.spoken.append,
            clock=lambda: self.now,
            notify_laptop=laptop,
            notify_phone=lambda title, text: self.phone.append((title, text)) or True,
        )
        sched._started_at = now
        return sched

    def test_fires_when_due_and_marks_done(self):
        rid = store.add("call mom", at(2026, 11, 26, 18, 0))
        sched = self.make(at(2026, 11, 26, 17, 59))
        self.assertEqual(sched.tick(), [])
        self.now = at(2026, 11, 26, 18, 0, 3)
        delivered = sched.tick()
        self.assertEqual([r["id"] for r in delivered], [rid])
        self.assertEqual(self.laptop[0][1], "call mom")
        self.assertEqual(self.phone, [("Jarvis reminder", "call mom")])
        self.assertEqual(self.spoken[0]["message"], "call mom")
        self.assertFalse(self.spoken[0]["missed"])
        self.assertEqual(store.get(rid)["status"], "done")
        self.assertEqual(sched.tick(), [])  # only once

    def test_toast_snooze_button(self):
        rid = store.add("stretch", at(2026, 11, 26, 18, 0))
        sched = self.make(at(2026, 11, 26, 18, 0))
        sched.tick()
        self.laptop[0][2]()  # press Snooze
        item = store.get(rid)
        self.assertEqual((item["status"], item["due_dt"]), ("pending", at(2026, 11, 26, 18, 10)))

    def test_repeating_advances_and_snooze_makes_copy(self):
        rid = store.add("standup", at(2026, 11, 26, 9, 0), "daily")
        sched = self.make(at(2026, 11, 26, 9, 0))
        sched.tick()
        self.assertEqual(store.get(rid)["due_dt"], at(2026, 11, 27, 9, 0))
        self.laptop[0][2]()
        self.laptop[0][3]()  # Done must not skip another day
        texts = {(r["text"], r["due_dt"]) for r in store.list_pending()}
        self.assertEqual(texts, {("standup", at(2026, 11, 27, 9, 0)), ("standup", at(2026, 11, 26, 9, 10))})

    def test_missed_on_start(self):
        store.add("pay rent", at(2026, 11, 26, 7, 30))
        sched = self.make(at(2026, 11, 26, 10, 0))
        sched.tick()
        self.assertEqual(self.spoken[0]["message"], "pay rent (missed at 07:30)")
        self.assertIn("(missed at 07:30)", self.phone[0][1])
        self.assertEqual(sched.tick(), [])

    def test_notifier_failure_does_not_block(self):
        rid = store.add("x", at(2026, 11, 26, 9, 0))
        sched = self.make(at(2026, 11, 26, 9, 0))
        sched.notify_phone = MagicMock(side_effect=RuntimeError("offline"))
        sched.tick()
        self.assertEqual(len(self.spoken), 1)
        self.assertEqual(store.get(rid)["status"], "done")

    def test_thread_start_stop(self):
        store.add("x", at(2026, 11, 26, 9, 0))
        sched = self.make(at(2026, 11, 26, 9, 0))
        sched.interval = 0.05
        sched.start()
        for _ in range(100):
            if self.spoken:
                break
            import time

            time.sleep(0.02)
        sched.stop()
        self.assertEqual(len(self.spoken), 1)


class NotifyTests(TempHome):
    def test_topic_created_and_reused(self):
        topic = notify.phone_topic()
        self.assertTrue(topic.startswith("jarvis-"))
        self.assertGreater(len(topic), 25)
        self.assertEqual(notify.phone_topic(), topic)
        saved = json.loads((notify.home() / "profile.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["ntfy_topic"], topic)

    def test_topic_keeps_other_profile_fields(self):
        (notify.home() / "profile.json").write_text('{"name": "Tony"}', encoding="utf-8")
        notify.phone_topic()
        saved = json.loads((notify.home() / "profile.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["name"], "Tony")

    def test_ntfy_request_shape(self):
        (notify.home() / "profile.json").write_text('{"ntfy_topic": "jarvis-abc"}', encoding="utf-8")
        with patch.object(notify.httpx, "post", return_value=MagicMock(status_code=200)) as post, patch.dict(
            os.environ, {"NTFY_SERVER": "https://push.example/"}
        ):
            self.assertTrue(notify.notify_phone("Jarvis reminder", "call mom"))
        url = post.call_args.args[0]
        kwargs = post.call_args.kwargs
        self.assertEqual(url, "https://push.example/jarvis-abc")
        self.assertEqual(kwargs["content"], b"call mom")
        self.assertEqual(kwargs["headers"], {"Title": "Jarvis reminder", "Priority": "high", "Tags": "alarm_clock"})

    def test_ntfy_never_raises(self):
        with patch.object(notify.httpx, "post", side_effect=OSError("no network")):
            self.assertFalse(notify.notify_phone("t", "x"))
        with patch.object(notify.httpx, "post", return_value=MagicMock(status_code=500)):
            self.assertFalse(notify.notify_phone("t", "x"))

    def test_laptop_toast_buttons_dispatch(self):
        shown = []
        fake_toaster = MagicMock()
        fake_toaster.show_toast.side_effect = shown.append
        snoozed, finished = [], []
        with patch.object(notify, "_get_toaster", return_value=fake_toaster):
            self.assertTrue(notify.notify_laptop("T", "x", on_snooze=lambda: snoozed.append(1), on_done=lambda: finished.append(1)))
        toast = shown[0]
        self.assertEqual([a.arguments for a in toast.actions], ["snooze", "done"])
        toast.on_activated(MagicMock(arguments="snooze"))
        toast.on_activated(MagicMock(arguments="done"))
        self.assertEqual((snoozed, finished), ([1], [1]))

    def test_laptop_toast_never_raises(self):
        with patch.object(notify, "_get_toaster", side_effect=OSError("no WinRT")):
            self.assertFalse(notify.notify_laptop("T", "x"))


if __name__ == "__main__":
    unittest.main()
