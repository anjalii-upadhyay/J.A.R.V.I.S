# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L22-37 class Isolated
# L40-71 class CommandTests
# L74-123 class AppFirstTests
# L126-144 class StatusTests
# L147-151 class SendToPhoneTests
# ==== END FILE MAP ====
"""D111, D147: phone actions run in the Jarvis app first; the MacroDroid webhook (answers through a private ntfy topic)
is the fallback when the app is not connected."""

import json
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from jarvis.tools import phone

HOOK = "https://trigger.macrodroid.com/abcd-1234/jarvis"


class Isolated(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        env = patch.dict(os.environ, {"JARVIS_HOME": home.name, "USERPROFILE": home.name, "HOME": home.name})
        env.start()
        self.addCleanup(env.stop)
        self.profile = MagicMock()
        path = os.path.join(home.name, "profile.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"macrodroid_webhook": HOOK}, handle)
        from pathlib import Path

        patcher = patch("jarvis.reminders.notify._profile_path", return_value=Path(path))
        patcher.start()
        self.addCleanup(patcher.stop)


class CommandTests(Isolated):
    def setUp(self):
        super().setUp()
        online = patch.object(phone.phone_link, "app_online", return_value=False)
        online.start()
        self.addCleanup(online.stop)

    def called(self, function, *args):
        response = MagicMock(status_code=200)
        with patch.object(phone.httpx, "get", return_value=response) as get:
            text = function(*args)
        return text, get.call_args.args[0] if get.called else ""

    def test_each_command_calls_the_webhook_with_its_parameters(self):
        self.assertEqual(self.called(phone.find_my_phone)[1], HOOK + "?cmd=ring")
        text, url = self.called(phone.phone_alarm, "6:30 pm", "gym")
        self.assertEqual(url, HOOK + "?cmd=alarm&hour=18&minute=30&label=gym")
        self.assertIn("18:30", text)
        self.assertIn("seconds=600", self.called(phone.phone_timer, "10")[1])
        self.assertEqual(self.called(phone.phone_sound, "do not disturb")[1], HOOK + "?cmd=sound_dnd_on")
        self.assertIn("level=100", self.called(phone.phone_volume, "150")[1])
        self.assertEqual(self.called(phone.phone_flashlight, "off")[1], HOOK + "?cmd=torch_off")

    def test_unclear_requests_ask_instead_of_calling(self):
        self.assertEqual(self.called(phone.phone_alarm, "sometime")[1], "")
        self.assertEqual(self.called(phone.phone_sound, "party")[1], "")

    def test_without_the_app_or_a_webhook_it_says_to_open_the_app(self):
        with patch.object(phone, "webhook", return_value=""), patch.object(phone.httpx, "get") as get:
            self.assertEqual(phone.find_my_phone(), phone.APP_OFFLINE)
        self.assertIn("open the Jarvis app", phone.APP_OFFLINE)
        get.assert_not_called()


class AppFirstTests(Isolated):
    def setUp(self):
        super().setUp()
        online = patch.object(phone.phone_link, "app_online", return_value=True)
        online.start()
        self.addCleanup(online.stop)

    def asked(self, function, *args, result=None):
        result = result or {"ok": True, "data": {}, "error": ""}
        with patch.object(phone.phone_link, "request", return_value=result) as request,              patch.object(phone.httpx, "get") as get:
            text = function(*args)
        get.assert_not_called()  # the webhook is not touched while the app is connected
        return text, request.call_args.args if request.called else ()

    def test_each_command_goes_to_the_app_with_its_arguments(self):
        self.assertEqual(self.asked(phone.find_my_phone)[1], ("ring", {"seconds": 20}))
        text, call = self.asked(phone.phone_alarm, "6:30 pm", "gym")
        self.assertEqual(call, ("alarm", {"hour": 18, "minute": 30, "label": "gym"}))
        self.assertIn("18:30", text)
        self.assertEqual(self.asked(phone.phone_timer, "10")[1], ("timer", {"seconds": 600}))
        self.assertEqual(self.asked(phone.phone_sound, "do not disturb")[1], ("sound_dnd_on", {}))
        self.assertEqual(self.asked(phone.phone_volume, "150")[1], ("volume", {"level": 100}))
        self.assertEqual(self.asked(phone.phone_flashlight, "off")[1], ("torch_off", {}))

    def test_the_apps_own_error_is_spoken(self):
        error = "Do Not Disturb access isn't allowed for the Jarvis app yet."
        text, _ = self.asked(phone.phone_sound, "dnd on", result={"ok": False, "data": {}, "error": error})
        self.assertEqual(text, error)

    def test_a_silent_app_is_said(self):
        with patch.object(phone.phone_link, "request", return_value=None):
            self.assertEqual(phone.phone_flashlight("on"), phone.APP_SILENT)

    def test_status_reads_the_answer_directly(self):
        data = {"battery": 62, "charging": True, "lat": 18.52, "lon": 73.85, "acc": 12}
        with patch.object(phone.phone_link, "request", return_value={"ok": True, "data": data, "error": ""}),              patch.object(phone, "wait_for_reply") as wait, patch.object(phone, "_place", return_value="FC Road, Pune"):
            text = phone.phone_status()
        wait.assert_not_called()
        self.assertIn("battery is at 62 percent and charging", text)
        self.assertIn("near FC Road, Pune, within about 12 metres", text)
        self.assertIn("maps.google.com/?q=18.52,73.85", text)

    def test_status_without_location_gives_the_battery_only(self):
        with patch.object(phone.phone_link, "request", return_value={"ok": True, "data": {"battery": 40, "charging": False}, "error": ""}):
            text = phone.phone_status()
        self.assertEqual(text, "Your phone's battery is at 40 percent.")

    def test_status_error_is_spoken(self):
        with patch.object(phone.phone_link, "request", return_value={"ok": False, "data": {}, "error": "Location is off."}):
            self.assertEqual(phone.phone_status(), "Location is off.")


class StatusTests(Isolated):
    def setUp(self):
        super().setUp()
        online = patch.object(phone.phone_link, "app_online", return_value=False)
        online.start()
        self.addCleanup(online.stop)

    def test_battery_and_place_come_back_from_the_reply_topic(self):
        answer = MagicMock(text=json.dumps({"message": "battery=62;charging=on;lat=18.52;lon=73.85;acc=12"}))
        with patch.object(phone, "send", return_value=""), patch.object(phone.httpx, "get", return_value=answer), \
             patch.object(phone, "_place", return_value="FC Road, Pune"):
            text = phone.phone_status()
        self.assertIn("battery is at 62 percent and charging", text)
        self.assertIn("near FC Road, Pune", text)
        self.assertIn("maps.google.com/?q=18.52,73.85", text)

    def test_no_answer_is_said(self):
        with patch.object(phone, "send", return_value=""), patch.object(phone, "wait_for_reply", return_value=None):
            self.assertIn("didn't answer", phone.phone_status())


class SendToPhoneTests(Isolated):
    def test_a_link_opens_when_tapped(self):
        with patch("jarvis.reminders.notify.notify_phone_message", return_value=True) as push:
            self.assertIn("tap it to open the link", phone.send_to_phone("look at https://example.com/a now"))
        self.assertEqual(push.call_args.kwargs["click"], "https://example.com/a")


if __name__ == "__main__":
    unittest.main()
