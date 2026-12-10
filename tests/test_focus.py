# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L43-86 class FocusCase: A fresh JARVIS_HOME and fakes for Chrome, the laptop's banners and the…
# L89-127 class ParsingTests
# L130-170 class SiteListTests
# L173-267 class StartTests
# L270-309 class HoldTests
# L312-363 class EndTests
# L366-388 class StatusTests
# L391-460 class WatcherTests
# L463-502 class RegistrationTests
# L505-557 class AlertHookTests: JarvisState.moodle_alert asks focus.hold first: held alerts make no sou…
# L560 --- the extension, for real (Node) ---
# L671-751 class ExtensionBlockingTests
# L776-781 def run_blocked
# L785-815 class FocusPageTests
# ==== END FILE MAP ====
"""Focus mode (Roadmap 3.20, D156): the session, the held alerts, the site list, the watcher and the extension's blocking.

Python side: Chrome, Windows notifications and the phone are fakes, so nothing real is blocked or switched off.
Extension side: the real background.js and blocked.js run in Node against a stubbed `chrome` (skipped without Node).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from jarvis.tools import chrome_bridge, focus

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "extension"
T = 1_800_000_000.0  # a fixed "now" for sessions started with now=T
REAL_PHONE_DND = focus._phone_dnd  # the fakes below replace it while a test runs


class FocusCase(unittest.TestCase):
    """A fresh JARVIS_HOME and fakes for Chrome, the laptop's banners and the phone."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = mock.patch.dict(os.environ, {"JARVIS_HOME": str(Path(self.temp.name) / "home")})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.extension_calls: list[tuple[str, dict]] = []
        self.replies: dict[str, tuple] = {
            "focus_block": ({"blocked": 13, "tabs": 0}, ""),
            "focus_unblock": ({"hits": {}}, ""),
            "focus_state": ({"active": True}, ""),
        }
        self.notifications: list[bool] = []
        self.notifications_on = True
        self.phone: list[bool] = []
        self.session_when_changed: list[bool] = []
        for name, fake in (
            ("_extension", self.fake_extension),
            ("_laptop_notifications", self.fake_notifications),
            ("_laptop_notifications_are_on", lambda: self.notifications_on),
            ("_phone_dnd", self.phone.append),
        ):
            patch = mock.patch.object(focus, name, fake)
            patch.start()
            self.addCleanup(patch.stop)
        announced = mock.patch.object(focus, "announce", None)
        announced.start()
        self.addCleanup(announced.stop)

    def fake_extension(self, cmd, args=None):
        self.extension_calls.append((cmd, args or {}))
        return self.replies.get(cmd, (None, "unknown"))

    def fake_notifications(self, on):
        self.session_when_changed.append(focus.session() is not None)
        self.notifications.append(on)
        self.notifications_on = on
        return True

    def commands(self, name):
        return [args for cmd, args in self.extension_calls if cmd == name]


class ParsingTests(unittest.TestCase):
    def test_minutes_from_the_ways_people_say_them(self):
        for spoken, minutes in (
            (45, 45), ("45", 45), ("45 minutes", 45), ("90 min", 90), ("1.5 hours", 90), ("2h", 120), ("2 hrs", 120),
            ("an hour", 60), ("half an hour", 30), ("an hour and a half", 90), ("1 and a half hours", 90), ("one hour", 60),
            ("a quarter of an hour", 15), ("for 20 minutes please", 20),
        ):
            with self.subTest(spoken=spoken):
                self.assertEqual(focus.parse_minutes(spoken), minutes)

    def test_nothing_or_nonsense_means_the_default(self):
        for spoken in (None, "", "   ", "a while", "soon"):
            self.assertEqual(focus.parse_minutes(spoken), focus.DEFAULT_MINUTES)

    def test_minutes_stay_between_one_and_eight_hours(self):
        self.assertEqual(focus.parse_minutes("0"), 1)
        self.assertEqual(focus.parse_minutes("99999"), 480)
        self.assertEqual(focus.parse_minutes("20 hours"), 480)

    def test_site_names_are_cleaned(self):
        cases = {
            "reddit.com": "reddit.com", "https://www.Reddit.com/r/python?x=1": "reddit.com", "www.x.com": "x.com",
            "https://user:pw@news.ycombinator.com:8080/": "news.ycombinator.com", "youtube": "youtube.com",
            "Instagram": "instagram.com", "music.youtube.com": "music.youtube.com",
        }
        for text, site in cases.items():
            with self.subTest(text=text):
                self.assertEqual(focus.normalise_site(text), site)

    def test_addresses_localhost_and_free_text_are_never_sites(self):
        for text in ("127.0.0.1", "127.0.0.1:8765", "http://localhost:8765/", "localhost", "192.168.1.4", "social media",
                     "", None, "a..b", "-bad.com", "bad-.com", "my.local", "x" * 300 + ".com", "ws://127.0.0.1:8765/api"):
            with self.subTest(text=text):
                self.assertEqual(focus.normalise_site(text), "")

    def test_a_list_in_words_becomes_sites(self):
        self.assertEqual(focus._sites_from("reddit, youtube and https://www.netflix.com/browse; reddit.com"),
                         ["reddit.com", "youtube.com", "netflix.com"])
        self.assertEqual(focus._sites_from("social media, the internet"), [])


class SiteListTests(FocusCase):
    def test_the_default_list_leaves_youtube_alone(self):
        sites = focus.saved_sites()
        self.assertEqual(sites, list(focus.DEFAULT_SITES))
        self.assertNotIn("youtube.com", sites)
        self.assertIn("instagram.com", sites)

    def test_adding_and_removing_is_kept_between_sessions(self):
        self.assertIn("I'll block linkedin.com", focus.focus_sites("add", "https://www.LinkedIn.com/feed"))
        self.assertIn("linkedin.com", focus.saved_sites())
        self.assertIn("reddit.com", focus.saved_sites())
        focus.focus_sites("remove", "reddit")
        self.assertNotIn("reddit.com", focus.saved_sites())
        self.assertIn("linkedin.com", focus.saved_sites())

    def test_removing_a_site_removes_its_subdomains_too(self):
        focus.focus_sites("add", "music.youtube.com, youtube.com")
        focus.focus_sites("remove", "youtube.com")
        self.assertFalse([site for site in focus.saved_sites() if "youtube" in site])

    def test_the_list_can_be_read_and_an_empty_ask_gets_a_question(self):
        self.assertIn("reddit.com", focus.focus_sites("list"))
        self.assertIn("Which sites", focus.focus_sites("add", ""))
        self.assertIn("Which sites", focus.focus_sites("remove", "social media"))

    def test_one_session_can_add_or_allow_sites_without_changing_the_list(self):
        self.assertIn("youtube.com", focus.sites_for(block="youtube"))
        self.assertNotIn("reddit.com", focus.sites_for(allow="reddit"))
        self.assertIn("reddit.com", focus.saved_sites())
        focus.focus_sites("add", "music.youtube.com")
        self.assertNotIn("music.youtube.com", focus.sites_for(allow="youtube.com"))

    def test_an_empty_list_is_kept_empty_not_reset_to_the_default(self):
        focus.focus_sites("remove", ", ".join(focus.DEFAULT_SITES))
        self.assertEqual(focus.saved_sites(), [])

    def test_a_broken_file_falls_back_to_the_default(self):
        focus.state_path().parent.mkdir(parents=True, exist_ok=True)
        focus.state_path().write_text("{not json", encoding="utf-8")
        self.assertEqual(focus.saved_sites(), list(focus.DEFAULT_SITES))
        self.assertIsNone(focus.session())


class StartTests(FocusCase):
    def test_start_saves_the_session_before_changing_anything(self):
        focus.start(30, goal="chemistry", now=T)
        self.assertEqual(self.session_when_changed, [True])
        session = focus.session()
        self.assertEqual((session["ends"], session["minutes"], session["goal"]), (T + 1800, 30, "chemistry"))
        self.assertTrue(session["notifications_were_on"])

    def test_start_turns_banners_phone_and_sites_on(self):
        text = focus.start(30, goal="chemistry", now=T)
        self.assertEqual(self.notifications, [False])
        self.assertEqual(self.phone, [True])
        (block,) = self.commands("focus_block")
        self.assertEqual(block["until"], int((T + 1800) * 1000))
        self.assertEqual(block["sites"], list(focus.DEFAULT_SITES))
        self.assertIn("(30 minutes)", text)
        self.assertIn("for chemistry", text)
        self.assertIn("Notification banners are off", text)
        self.assertIn(f"{len(focus.DEFAULT_SITES)} sites are blocked in Chrome", text)
        self.assertIn("urgent", text)
        self.assertTrue(focus.session()["blocked"])

    def test_open_tabs_that_were_switched_are_mentioned(self):
        self.replies["focus_block"] = ({"blocked": 13, "tabs": 2}, "")
        self.assertIn("I switched 2 open tabs", focus.start(10, now=T))
        self.replies["focus_block"] = ({"blocked": 13, "tabs": 1}, "")
        focus.end(now=T)
        self.assertIn("I switched 1 open tab ", focus.start(10, now=T))

    def test_block_and_allow_apply_to_this_session_only(self):
        focus.start(20, block="youtube", allow="reddit", now=T)
        sites = self.commands("focus_block")[0]["sites"]
        self.assertIn("youtube.com", sites)
        self.assertNotIn("reddit.com", sites)
        self.assertNotIn("youtube.com", focus.saved_sites())

    def test_a_chrome_that_does_not_answer_still_starts_focus(self):
        self.replies["focus_block"] = (None, "The Chrome extension is not connected.")
        text = focus.start(30, now=T)
        self.assertIn("isn't answering", text)
        self.assertNotIn("blocked in Chrome", text)
        self.assertTrue(focus.session())
        self.assertFalse(focus.session()["blocked"])
        self.assertEqual(self.notifications, [False])

    def test_no_sites_means_nothing_to_ask_chrome(self):
        focus.focus_sites("remove", ", ".join(focus.DEFAULT_SITES))
        text = focus.start(15, now=T)
        self.assertEqual(self.commands("focus_block"), [])
        self.assertNotIn("Chrome", text)
        self.assertFalse(focus.session()["blocked"])

    def test_starting_again_moves_the_end_and_changes_nothing_else(self):
        focus.start(30, goal="maths", now=T)
        self.notifications_on = False  # as it really is now
        text = focus.start(60, now=T + 60)
        self.assertIn("now ends at", text)
        self.assertEqual(self.phone, [True])  # not twice
        session = focus.session()
        self.assertEqual((session["ends"], session["started"], session["goal"]), (T + 60 + 3600, T, "maths"))
        self.assertTrue(session["notifications_were_on"])  # what it was before the first start
        self.assertEqual(len(self.commands("focus_block")), 2)

    def test_banners_that_were_already_off_stay_off_afterwards(self):
        self.notifications_on = False
        focus.start(30, now=T)
        focus.end(now=T + 60)
        self.assertEqual(self.notifications, [False])  # never switched back on

    def test_a_session_left_over_from_before_a_restart_is_ended_first(self):
        focus.start(30, now=T)
        focus.start(30, now=T + 3 * 3600)
        self.assertEqual(self.notifications, [False, True, False])
        self.assertEqual(self.phone, [True, False, True])
        self.assertEqual(len(self.commands("focus_unblock")), 1)

    def test_the_phone_is_left_alone_when_switched_off(self):
        with mock.patch.dict(os.environ, {"JARVIS_FOCUS_PHONE": "off"}), mock.patch.object(focus.threading, "Thread") as thread:
            REAL_PHONE_DND(True)
        thread.assert_not_called()

    def test_the_phone_gets_the_do_not_disturb_command_in_the_background(self):
        with mock.patch.dict(os.environ, {"JARVIS_FOCUS_PHONE": "on"}), mock.patch.object(focus.threading, "Thread") as thread, \
                mock.patch("jarvis.tools.phone.send", return_value="") as send:
            REAL_PHONE_DND(True)
            REAL_PHONE_DND(False)
            for call in thread.call_args_list:  # the work runs in a thread: run it here
                call.kwargs["target"]()
        self.assertEqual([call.args[0] for call in send.call_args_list], ["sound_dnd_on", "sound_dnd_off"])
        self.assertTrue(all(call.kwargs["daemon"] for call in thread.call_args_list))

    def test_a_phone_that_fails_never_breaks_focus(self):
        with mock.patch.object(focus.threading, "Thread") as thread, mock.patch("jarvis.tools.phone.send", side_effect=OSError("offline")):
            REAL_PHONE_DND(True)
            thread.call_args.kwargs["target"]()  # must not raise


class HoldTests(FocusCase):
    def alert(self, **extra):
        return {"kind": "mail", "title": "Important email", "text": "Important email from Asha: Lab report.", **extra}

    def test_nothing_is_held_when_focus_is_off(self):
        self.assertFalse(focus.hold(self.alert(), now=T))

    def test_ordinary_alerts_wait_and_are_kept(self):
        focus.start(30, now=T)
        self.assertTrue(focus.hold(self.alert(), now=T + 5))
        self.assertTrue(focus.hold({"kind": "agent", "title": "Claude finished", "text": "Claude finished in jarvis.", "say": "Claude is done."}, now=T + 9))
        held = focus.session()["held"]
        self.assertEqual([item["kind"] for item in held], ["mail", "agent"])
        self.assertEqual(held[1]["text"], "Claude is done.")  # the short spoken version is what is kept
        self.assertEqual(held[0]["at"], T + 5)

    def test_urgent_ones_come_through(self):
        focus.start(30, now=T)
        for kind in ("meeting", "overdue", "focus"):
            self.assertFalse(focus.hold({"kind": kind, "title": "x", "text": "y"}, now=T + 5), kind)
        self.assertFalse(focus.hold(self.alert(urgent=True), now=T + 5))
        self.assertEqual(focus.session()["held"], [])

    def test_progress_steps_are_dropped_but_counted(self):
        focus.start(30, now=T)
        self.assertTrue(focus.hold({"kind": "task", "title": "t", "text": "Step 1 of 3 done", "push": False}, now=T + 5))
        session = focus.session()
        self.assertEqual((session["held"], session["dropped"]), ([], 1))

    def test_a_session_past_its_end_holds_nothing(self):
        focus.start(30, now=T)
        self.assertFalse(focus.hold(self.alert(), now=T + 1801))

    def test_only_the_last_two_hundred_are_kept(self):
        focus.start(30, now=T)
        for number in range(focus.HELD_LIST_LIMIT + 20):
            focus.hold(self.alert(text=f"Mail {number}."), now=T + 1)
        held = focus.session()["held"]
        self.assertEqual(len(held), focus.HELD_LIST_LIMIT)
        self.assertEqual(held[-1]["text"], f"Mail {focus.HELD_LIST_LIMIT + 19}.")


class EndTests(FocusCase):
    def test_ending_puts_everything_back_and_says_what_waited(self):
        focus.start(30, now=T)
        focus.hold({"kind": "mail", "title": "Important email", "text": "Important email from Asha: Lab report."}, now=T + 10)
        self.replies["focus_unblock"] = ({"hits": {"reddit.com": 3, "x.com": 1}}, "")
        text = focus.end(now=T + 600)
        self.assertEqual(self.notifications, [False, True])
        self.assertEqual(self.phone, [True, False])
        self.assertEqual(len(self.commands("focus_unblock")), 1)
        self.assertIn("Focus ended after 10 minutes.", text)
        self.assertIn("1 thing waited: Important email from Asha: Lab report.", text)
        self.assertIn("I stopped 4 visits to reddit.com (3), x.com (1).", text)
        self.assertIsNone(focus.session())

    def test_a_finished_session_says_it_is_over(self):
        focus.start(30, now=T)
        self.assertEqual(focus.end(finished=True, now=T + 1800), "Focus is over after 30 minutes. Nothing waited for you.")

    def test_ending_twice_does_nothing_the_second_time(self):
        focus.start(30, now=T)
        focus.end(now=T + 60)
        self.assertEqual(focus.end(now=T + 61), "")
        self.assertEqual(self.notifications, [False, True])

    def test_alerts_after_the_end_are_not_held(self):
        focus.start(30, now=T)
        focus.end(now=T + 60)
        self.assertFalse(focus.hold({"kind": "mail", "text": "x"}, now=T + 61))

    def test_chrome_gone_at_the_end_still_ends_focus(self):
        focus.start(30, now=T)
        self.replies["focus_unblock"] = (None, "The Chrome extension is not connected.")
        text = focus.end(now=T + 120)
        self.assertIn("Focus ended after 2 minutes.", text)
        self.assertNotIn("stopped", text)
        self.assertEqual(self.notifications, [False, True])

    def test_many_held_alerts_are_counted_after_the_first_few(self):
        focus.start(30, now=T)
        for number in range(9):
            focus.hold({"kind": "mail", "text": f"Mail {number}."}, now=T + 1)
        text = focus.end(now=T + 60)
        self.assertIn("9 things waited:", text)
        self.assertIn("Mail 0; Mail 1; Mail 2; Mail 3; Mail 4; Mail 5, and 3 more.", text)
        self.assertNotIn("Mail 6", text)

    def test_the_three_busiest_sites_are_named(self):
        text = focus.summary({"started": T}, {"a.com": 1, "b.com": 5, "c.com": 3, "d.com": 2}, False, T + 60)
        self.assertIn("I stopped 11 visits to b.com (5), c.com (3), d.com (2).", text)
        self.assertEqual(focus.summary({"started": T}, {"a.com": 1}, False, T + 60),
                         "Focus ended after 1 minute. Nothing waited for you. I stopped 1 visit to a.com (1).")
        self.assertTrue(focus.summary({"started": T}, {}, False, T + 20).startswith("Focus ended after less than a minute."))


class StatusTests(FocusCase):
    def test_off(self):
        self.assertEqual(focus.focus_status(), "Focus mode is off.")
        self.assertEqual(focus.focus_stop(), "Focus mode wasn't on.")

    def test_on_with_time_left_goal_and_waiting_alerts(self):
        focus.start(45, goal="the lab report", now=T)
        focus.hold({"kind": "mail", "text": "a"}, now=T + 1)
        text = focus.focus_status(now=T + 15 * 60)
        self.assertIn("Focus is on for the lab report: 30 minutes left", text)
        self.assertIn("1 alert is waiting", text)
        focus.hold({"kind": "mail", "text": "b"}, now=T + 1)
        self.assertIn("2 alerts are waiting", focus.focus_status(now=T + 15 * 60))

    def test_the_last_minute_is_never_zero(self):
        focus.start(1, now=T)
        self.assertIn("1 minute left", focus.focus_status(now=T + 40))

    def test_the_tool_ends_a_real_session(self):
        focus.focus_start("20", goal="essay")
        self.assertTrue(focus.is_active())
        self.assertIn("Focus ended after", focus.focus_stop())
        self.assertFalse(focus.is_active())


class WatcherTests(FocusCase):
    def setUp(self):
        super().setUp()
        self.told: list[dict] = []
        self.watcher = focus.FocusWatcher(on_alert=self.told.append)

    def test_no_session_nothing_happens(self):
        self.assertEqual(self.watcher.tick(now=T), "")
        self.assertEqual(self.extension_calls, [])

    def test_an_expired_session_ends_and_is_told(self):
        focus.start(30, now=T)
        focus.hold({"kind": "mail", "text": "Important email from Asha."}, now=T + 5)
        self.assertEqual(self.watcher.tick(now=T + 31 * 60), "ended")
        (alert,) = self.told
        self.assertEqual((alert["kind"], alert["title"]), ("focus", "Focus"))
        self.assertTrue(alert["text"].startswith("Focus is over after 31 minutes."))
        self.assertIn("1 thing waited: Important email from Asha.", alert["text"])
        self.assertEqual(self.notifications, [False, True])
        self.assertEqual(self.watcher.tick(now=T + 32 * 60), "")  # and only once

    def test_a_running_session_is_left_alone_between_checks(self):
        focus.start(30, now=T)
        before = len(self.extension_calls)
        self.assertEqual(self.watcher.tick(now=T + 10), "on")
        self.assertEqual(len(self.extension_calls), before)

    def test_chrome_that_lost_the_rules_is_told_again_with_the_time_left(self):
        self.replies["focus_block"] = (None, "The Chrome extension is not connected.")
        focus.start(30, now=T)
        self.assertFalse(focus.session()["blocked"])
        self.replies["focus_block"] = ({"blocked": 13, "tabs": 0}, "")
        self.replies["focus_state"] = ({"active": False}, "")
        self.assertEqual(self.watcher.tick(now=T + 90), "blocked")
        self.assertEqual(self.commands("focus_block")[-1]["until"], int((T + 1800) * 1000))
        self.assertTrue(focus.session()["blocked"])

    def test_chrome_that_still_blocks_is_not_asked_again(self):
        focus.start(30, now=T)
        self.assertEqual(self.watcher.tick(now=T + 90), "on")
        self.assertEqual(len(self.commands("focus_block")), 1)
        self.assertEqual(len(self.commands("focus_state")), 1)

    def test_chrome_that_cannot_be_asked_is_left_for_the_next_look(self):
        focus.start(30, now=T)
        self.replies["focus_state"] = (None, "The Chrome extension is not connected.")
        self.assertEqual(self.watcher.tick(now=T + 90), "on")
        self.assertEqual(len(self.commands("focus_block")), 1)
        self.assertEqual(self.watcher.tick(now=T + 100), "on")  # the check itself is rate limited
        self.assertEqual(len(self.commands("focus_state")), 1)

    def test_a_block_that_still_fails_is_reported_as_waiting(self):
        focus.start(30, now=T)
        self.replies["focus_state"] = ({"active": False}, "")
        self.replies["focus_block"] = (None, "The Chrome extension is not connected.")
        self.assertEqual(self.watcher.tick(now=T + 90), "waiting")

    def test_a_session_without_sites_is_never_checked_with_chrome(self):
        focus.focus_sites("remove", ", ".join(focus.DEFAULT_SITES))
        focus.start(30, now=T)
        self.assertEqual(self.watcher.tick(now=T + 300), "on")
        self.assertEqual(self.commands("focus_state"), [])

    def test_a_failing_announcer_does_not_stop_the_watcher(self):
        def broken(alert):
            raise RuntimeError("no screen")

        watcher = focus.FocusWatcher(on_alert=broken)
        focus.start(5, now=T)
        self.assertEqual(watcher.tick(now=T + 400), "ended")


class RegistrationTests(unittest.TestCase):
    def test_the_tools_are_registered_with_the_right_shape(self):
        from jarvis.core.tools import TOOLS

        for name in ("focus_start", "focus_stop", "focus_status", "focus_sites"):
            self.assertIn(name, TOOLS)
        self.assertEqual(set(TOOLS["focus_start"].parameters), {"minutes", "goal", "block", "allow"})
        for name in ("focus_start", "focus_stop", "focus_status", "focus_sites"):
            # a do-it tool's own text is dropped when it works; here the text (what waited, Chrome not answering) is the answer
            self.assertFalse(TOOLS[name].final, name)
        self.assertIn("focus for 45 minutes", TOOLS["focus_start"].description)

    def test_tasks_may_ask_the_status_but_never_start_or_stop_focus(self):
        from jarvis.tools import tasks

        self.assertIn("focus_status", tasks.READ_TOOLS)
        for name in ("focus_start", "focus_stop", "focus_sites"):
            self.assertNotIn(name, tasks.READ_TOOLS)
            self.assertNotIn(name, tasks.ASK_TOOLS)

    def test_the_server_loads_the_module_and_runs_the_watcher(self):
        source = (ROOT / "jarvis" / "web" / "server.py").read_text(encoding="utf-8")
        self.assertIn('"jarvis.tools.focus"', source)
        self.assertIn("FocusWatcher(on_alert=state.moodle_alert)", source)
        self.assertIn("focus.hold(alert)", source)

    def test_the_extension_files_and_permission_are_in_place(self):
        manifest = json.loads((EXTENSION / "manifest.json").read_text(encoding="utf-8"))
        self.assertIn("declarativeNetRequestWithHostAccess", manifest["permissions"])
        resources = [name for block in manifest["web_accessible_resources"] for name in block["resources"]]
        self.assertEqual(sorted(resources), ["blocked.html", "blocked.js"])
        self.assertIn('<script src="blocked.js">', (EXTENSION / "blocked.html").read_text(encoding="utf-8"))
        self.assertNotIn("<script>", (EXTENSION / "blocked.html").read_text(encoding="utf-8"))  # MV3 forbids inline scripts

    def test_a_changed_focus_page_makes_the_extension_reload(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(chrome_bridge, "EXTENSION_DIR", Path(folder)):
            (Path(folder) / "blocked.html").write_text("<p>a</p>", encoding="utf-8")
            before = chrome_bridge.extension_fingerprint()
            (Path(folder) / "blocked.html").write_text("<p>b</p>", encoding="utf-8")
            self.assertNotEqual(before, chrome_bridge.extension_fingerprint())


class AlertHookTests(FocusCase):
    """JarvisState.moodle_alert asks focus.hold first: held alerts make no sound, no banner, no push, no chat line."""

    def setUp(self):
        super().setUp()
        from jarvis.web.server import JarvisState
        from tests.test_voice_mode import FakeBrowserLoop, FakePlanner, FakeSpeaker

        self.state = JarvisState(FakePlanner(), FakeBrowserLoop(), FakeSpeaker())
        for name in ("notify_laptop", "notify_phone"):
            patch = mock.patch(f"jarvis.reminders.notify.{name}")
            setattr(self, name, patch.start())
            self.addCleanup(patch.stop)
        for target in ("jarvis.tools.proactive.is_muted", "jarvis.web.server.quiet_hours_now"):
            patch = mock.patch(target, return_value=False)
            patch.start()
            self.addCleanup(patch.stop)

    def test_a_held_alert_is_silent_and_comes_back_in_the_summary(self):
        focus.start(30)
        chat = list(self.state.messages)  # JarvisState starts with its greeting
        self.state.moodle_alert({"kind": "mail", "title": "Important email", "text": "Important email from Asha: Lab report."})
        self.notify_laptop.assert_not_called()
        self.notify_phone.assert_not_called()
        self.assertEqual(self.state.speaker.said, [])
        self.assertEqual(self.state.messages, chat)
        self.assertIn("Lab report", focus.end())

    def test_an_urgent_alert_still_gets_through(self):
        focus.start(30)
        self.state.moodle_alert({"kind": "meeting", "title": "Meeting soon", "text": "Standup starts in 10 minutes."})
        self.notify_laptop.assert_called_once()
        self.assertEqual(self.state.speaker.said, ["Standup starts in 10 minutes."])

    def test_alerts_are_normal_again_after_focus(self):
        focus.start(30)
        focus.end()
        self.state.moodle_alert({"kind": "mail", "title": "Important email", "text": "Important email from Asha."})
        self.notify_phone.assert_called_once()
        self.assertEqual(self.state.messages[-1]["text"], "Important email from Asha.")

    def test_the_watcher_says_the_summary_out_loud_at_the_end(self):
        watcher = focus.FocusWatcher(on_alert=self.state.moodle_alert)
        focus.start(5)
        self.state.moodle_alert({"kind": "mail", "title": "Important email", "text": "Important email from Asha."})
        self.assertEqual(watcher.tick(now=time.time() + 400), "ended")
        self.assertTrue(self.state.speaker.said[-1].startswith("Focus is over after"))
        self.assertIn("1 thing waited", self.state.messages[-1]["text"])

    def test_a_broken_focus_check_never_loses_an_alert(self):
        with mock.patch.object(focus, "hold", side_effect=RuntimeError("disk")):
            self.state.moodle_alert({"kind": "mail", "title": "Important email", "text": "Important email from Asha."})
        self.notify_phone.assert_called_once()


# --- the extension, for real (Node) -----------------------------------------------------------------------------

BACKGROUND_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const source = fs.readFileSync(process.argv[1], "utf8");
const tabsList = JSON.parse(process.argv[2]);
const stored = {}, alarmsMade = [], alarmsCleared = [], updated = [], listeners = {};
let rules = [];
const deep = (name) => new Proxy(function () {}, {
  get: (target, key) => (key === "then" ? undefined : deep(name + "." + String(key))),
  apply: () => undefined,
});
const copy = (value) => JSON.parse(JSON.stringify(value));
const overrides = {
  storage: { local: {
    get: async (key) => (key in stored ? { [key]: copy(stored[key]) } : {}),
    set: async (object) => { Object.assign(stored, copy(object)); },
    remove: async (key) => { delete stored[key]; },
  } },
  alarms: {
    create: (name, info) => alarmsMade.push({ name, info }), clear: (name) => alarmsCleared.push(name),
    get: (name, callback) => callback && callback(undefined), onAlarm: { addListener: (fn) => { listeners.alarm = fn; } },
  },
  runtime: {
    id: "jarvis-extension", getURL: (path) => "chrome-extension://jarvis-extension" + path, reload: () => {},
    onMessage: { addListener: (fn) => { listeners.message = fn; } }, onStartup: { addListener: () => {} }, onInstalled: { addListener: () => {} },
  },
  declarativeNetRequest: {
    getDynamicRules: async () => rules.slice(),
    updateDynamicRules: async ({ removeRuleIds = [], addRules = [] }) => { rules = rules.filter((r) => !removeRuleIds.includes(r.id)).concat(copy(addRules)); },
  },
  tabs: { query: async () => copy(tabsList), update: async (id, props) => { updated.push({ id, ...props }); } },
};
const chrome = new Proxy(overrides, { get: (target, key) => (key in target ? target[key] : deep("chrome." + String(key))) });
class FakeSocket { constructor() { this.readyState = 0; } send() {} close() {} }
FakeSocket.OPEN = 1; FakeSocket.CONNECTING = 0;
const sandbox = {
  chrome, WebSocket: FakeSocket, importScripts: () => { throw new Error("no config"); }, console: { warn() {}, log() {}, error() {} },
  setTimeout, clearTimeout, setInterval: () => 0, clearInterval, URL, URLSearchParams, TextDecoder, TextEncoder, fetch: async () => ({}),
};
sandbox.self = sandbox;
vm.createContext(sandbox);
vm.runInContext(source + "\n;globalThis.__api = { COMMANDS, focusSites, focusPage, hostMatches, focusSweep, focusGet };", sandbox);
const api = sandbox.__api;
const settle = () => new Promise((resolve) => setTimeout(resolve, 30));
const fails = async (promise) => { try { await promise; return null; } catch (error) { return String(error.message); } };
(async () => {
  const out = {};
  out.sites = api.focusSites(["Reddit.com", "127.0.0.1", "localhost", "x.com", "reddit.com", "a/b.com", "not a site", "", null, "sub.domain.example.org", "*.evil.com", "192.168.0.1"]);
  out.page = api.focusPage("reddit.com", 123, false) + " | " + api.focusPage("x.com", 5, true);
  out.matches = [api.hostMatches("https://www.reddit.com/r/x", "reddit.com"), api.hostMatches("https://notreddit.com/", "reddit.com"),
                 api.hostMatches("https://reddit.com.evil.org/", "reddit.com"), api.hostMatches("not a url", "reddit.com")];
  const until = Date.now() + 10 * 60 * 1000;
  out.errors = [
    await fails(api.COMMANDS.focus_block({ sites: [], until })),
    await fails(api.COMMANDS.focus_block({ sites: ["reddit.com"], until: Date.now() - 1000 })),
    await fails(api.COMMANDS.focus_block({ sites: ["reddit.com"], until: Date.now() + 9 * 3600 * 1000 })),
    await fails(api.COMMANDS.focus_block({ sites: ["127.0.0.1", "localhost"], until })),
  ];
  out.rulesAfterErrors = rules.length;
  out.block = await api.COMMANDS.focus_block({ sites: ["reddit.com", "x.com"], until });
  out.rules = rules.map((r) => ({ id: r.id, priority: r.priority, type: r.action.type, path: r.action.redirect.extensionPath, domains: r.condition.requestDomains, kinds: r.condition.resourceTypes }));
  out.updated = updated.map((u) => ({ id: u.id, url: u.url }));
  out.alarm = alarmsMade.filter((a) => a.name === "jarvis-focus-end").map((a) => a.info.when === until);
  out.state1 = await api.COMMANDS.focus_state({});
  listeners.message({ type: "focus_hit", site: "reddit.com" }, { id: "jarvis-extension" });
  listeners.message({ type: "focus_hit", site: "reddit.com" }, { id: "jarvis-extension" });
  listeners.message({ type: "focus_hit", site: "x.com" }, { id: "someone-else" });
  listeners.message({ type: "focus_hit", site: "unlisted.com" }, { id: "jarvis-extension" });
  listeners.message({ type: "other", site: "x.com" }, { id: "jarvis-extension" });
  listeners.message(null, { id: "jarvis-extension" });
  await settle();
  out.hits = (await api.COMMANDS.focus_state({})).hits;
  out.extend = await api.COMMANDS.focus_block({ sites: ["reddit.com"], until: until + 60000 });
  out.rulesAfterExtend = rules.map((r) => r.condition.requestDomains[0]);
  out.hitsAfterExtend = (await api.COMMANDS.focus_state({})).hits;
  // time runs out while Jarvis is gone: the rules go, the counted visits stay until collected
  const past = await api.focusGet();
  stored.jarvisFocus = { ...past, until: Date.now() - 1000 };
  await api.focusSweep();
  out.afterSweep = { rules: rules.length, state: await api.COMMANDS.focus_state({}), cleared: alarmsCleared.includes("jarvis-focus-end") };
  listeners.message({ type: "focus_hit", site: "reddit.com" }, { id: "jarvis-extension" });
  await settle();
  out.hitsAfterSweep = (await api.COMMANDS.focus_state({})).hits;
  out.unblock = await api.COMMANDS.focus_unblock({});
  out.afterUnblock = { rules: rules.length, stored: Object.keys(stored), state: await api.COMMANDS.focus_state({}) };
  // a new session after an expired one starts its count from zero
  await api.COMMANDS.focus_block({ sites: ["reddit.com"], until: Date.now() + 60000 });
  out.freshHits = (await api.COMMANDS.focus_state({})).hits;
  // a rule that is not ours must survive
  rules.push({ id: 5, priority: 1, action: { type: "block" }, condition: { urlFilter: "ads" } });
  await api.COMMANDS.focus_unblock({});
  out.otherRules = rules.map((r) => r.id);
  out.commands = ["focus_block", "focus_unblock", "focus_state"].map((name) => typeof api.COMMANDS[name]);
  console.log(JSON.stringify(out));
})().catch((error) => { console.error(error); process.exit(1); });
"""

TABS = [
    {"id": 1, "url": "https://www.reddit.com/r/python"},
    {"id": 2, "url": "https://notreddit.com/"},
    {"id": 3, "url": "chrome://extensions"},
    {"id": 4, "url": "https://old.reddit.com/"},
    {"id": 5, "url": "https://x.com/home"},
    {"id": 6, "url": "http://127.0.0.1:8765/"},
    {"id": 7},
]


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class ExtensionBlockingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run = subprocess.run(["node", "-e", BACKGROUND_HARNESS, str(EXTENSION / "background.js"), json.dumps(TABS)],
                             capture_output=True, text=True, encoding="utf-8", timeout=60)
        if run.returncode != 0:
            raise AssertionError(run.stderr)
        cls.out = json.loads(run.stdout)

    def test_only_plain_site_names_become_rules(self):
        self.assertEqual(self.out["sites"], ["reddit.com", "x.com", "sub.domain.example.org"])

    def test_bad_requests_are_refused_and_change_nothing(self):
        messages = self.out["errors"]
        self.assertIn("No site names", messages[0])
        self.assertIn("within the next 8 hours", messages[1])
        self.assertIn("within the next 8 hours", messages[2])
        self.assertIn("No site names", messages[3])  # addresses and localhost, so Jarvis's own console is never blocked
        self.assertEqual(self.out["rulesAfterErrors"], 0)

    def test_one_redirect_rule_per_site_for_whole_pages_only(self):
        rules = self.out["rules"]
        self.assertEqual([rule["id"] for rule in rules], [9001, 9002])
        for rule, site in zip(rules, ("reddit.com", "x.com")):
            self.assertEqual(rule["type"], "redirect")
            self.assertEqual(rule["domains"], [site])
            self.assertEqual(rule["kinds"], ["main_frame"])  # pages, not images or scripts
            self.assertTrue(rule["path"].startswith(f"/blocked.html?site={site}&until="))
            self.assertNotIn("moved", rule["path"])

    def test_the_end_time_is_an_alarm_and_the_state_is_kept(self):
        self.assertEqual(self.out["alarm"], [True])
        self.assertEqual(self.out["block"]["blocked"], 2)
        state = self.out["state1"]
        self.assertTrue(state["active"])
        self.assertEqual(state["sites"], ["reddit.com", "x.com"])

    def test_open_tabs_on_those_sites_are_switched_to_the_focus_page(self):
        moved = {item["id"]: item["url"] for item in self.out["updated"]}
        self.assertEqual(sorted(moved), [1, 4, 5])  # reddit, a reddit subdomain, x; not a look-alike, chrome:// or localhost
        for url in moved.values():
            self.assertTrue(url.startswith("chrome-extension://jarvis-extension/blocked.html?site="))
            self.assertTrue(url.endswith("&moved=1"))
        self.assertEqual(self.out["block"]["tabs"], 3)

    def test_look_alike_hosts_do_not_match(self):
        self.assertEqual(self.out["matches"], [True, False, False, False])

    def test_the_page_address_is_encoded(self):
        self.assertEqual(self.out["page"].split(" | ")[0], "/blocked.html?site=reddit.com&until=123")
        self.assertTrue(self.out["page"].split(" | ")[1].endswith("&moved=1"))

    def test_only_the_extensions_own_page_counts_a_stopped_visit(self):
        self.assertEqual(self.out["hits"], {"reddit.com": 2})

    def test_extending_a_session_replaces_the_rules_and_keeps_the_count(self):
        self.assertEqual(self.out["rulesAfterExtend"], ["reddit.com"])
        self.assertEqual(self.out["hitsAfterExtend"], {"reddit.com": 2})

    def test_blocking_ends_on_time_without_jarvis_but_keeps_the_count(self):
        after = self.out["afterSweep"]
        self.assertEqual(after["rules"], 0)
        self.assertFalse(after["state"]["active"])
        self.assertTrue(after["cleared"])
        self.assertEqual(after["state"]["hits"], {"reddit.com": 2})
        self.assertEqual(self.out["hitsAfterSweep"], {"reddit.com": 2})  # no new count once it is over

    def test_unblock_hands_over_the_visits_and_clears_everything(self):
        self.assertEqual(self.out["unblock"], {"hits": {"reddit.com": 2}})
        self.assertEqual(self.out["afterUnblock"]["rules"], 0)
        self.assertEqual(self.out["afterUnblock"]["stored"], [])
        self.assertFalse(self.out["afterUnblock"]["state"]["active"])

    def test_a_new_session_starts_counting_from_zero(self):
        self.assertEqual(self.out["freshHits"], {})

    def test_rules_that_are_not_ours_survive_unblocking(self):
        self.assertEqual(self.out["otherRules"], [5])

    def test_the_commands_exist(self):
        self.assertEqual(self.out["commands"], ["function", "function", "function"])


BLOCKED_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const source = fs.readFileSync(process.argv[1], "utf8");
const search = process.argv[2];
const stateUntil = Number(process.argv[3] || 0);
const makeElement = () => ({ textContent: "", hidden: false, href: "" });
const elements = Object.fromEntries(["site", "why", "left", "until", "hint", "done", "back"].map((id) => [id, makeElement()]));
elements.done.hidden = true;
const sent = [];
const timers = [];
const chrome = {
  runtime: { sendMessage: (message) => { sent.push(message); return Promise.resolve(); } },
  storage: { local: { get: (key, callback) => callback(stateUntil ? { jarvisFocus: { until: stateUntil } } : {}) } },
};
const sandbox = { document: { getElementById: (id) => elements[id] }, location: { search }, chrome, URLSearchParams, Date, console, setInterval: (fn) => timers.push(fn) };
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
console.log(JSON.stringify({ sent, texts: Object.fromEntries(Object.entries(elements).map(([k, v]) => [k, { text: v.textContent, hidden: v.hidden, href: v.href }])), timers: timers.length }));
"""


def run_blocked(search: str, state_until: int = 0) -> dict:
    run = subprocess.run(["node", "-e", BLOCKED_HARNESS, str(EXTENSION / "blocked.js"), search, str(state_until)],
                         capture_output=True, text=True, encoding="utf-8", timeout=30)
    if run.returncode != 0:
        raise AssertionError(run.stderr)
    return json.loads(run.stdout)


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class FocusPageTests(unittest.TestCase):
    def test_it_names_the_site_counts_the_visit_and_counts_down(self):
        until = int((time.time() + 600) * 1000)
        out = run_blocked(f"?site=Reddit.com&until={until}")
        self.assertEqual(out["sent"], [{"type": "focus_hit", "site": "reddit.com"}])
        self.assertEqual(out["texts"]["site"]["text"], "reddit.com")
        self.assertRegex(out["texts"]["left"]["text"], r"^(09|10):\d\d$")
        self.assertIn("Focus ends at", out["texts"]["until"]["text"])
        self.assertTrue(out["texts"]["done"]["hidden"])
        self.assertEqual(out["timers"], 1)

    def test_a_tab_jarvis_switched_itself_is_not_counted_as_a_visit(self):
        out = run_blocked(f"?site=reddit.com&until={int((time.time() + 600) * 1000)}&moved=1")
        self.assertEqual(out["sent"], [])

    def test_a_made_up_site_is_not_shown_or_counted(self):
        for search in ("?site=<script>alert(1)</script>&until=1", "?site=javascript:alert(1)&until=1", "?site=127.0.0.1&until=1", "?until=1"):
            with self.subTest(search=search):
                out = run_blocked(search)
                self.assertEqual(out["sent"], [])
                self.assertEqual(out["texts"]["site"]["text"], "")  # the page's own "This site" stays

    def test_when_focus_is_over_it_offers_a_way_back(self):
        out = run_blocked("?site=reddit.com&until=1000")
        self.assertFalse(out["texts"]["done"]["hidden"])
        self.assertTrue(out["texts"]["hint"]["hidden"])
        self.assertEqual(out["texts"]["back"]["href"], "https://reddit.com/")

    def test_without_an_end_in_the_address_it_asks_the_saved_session(self):
        out = run_blocked("?site=reddit.com", state_until=int((time.time() + 1200) * 1000))
        self.assertRegex(out["texts"]["left"]["text"], r"^(19|20):\d\d$")


if __name__ == "__main__":
    unittest.main()
