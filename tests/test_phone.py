# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L20-35 class Isolated
# L38-61 class CommandTests
# L64-76 class StatusTests
# L79-83 class SendToPhoneTests
# ==== END FILE MAP ====
"""D111: phone actions through a MacroDroid webhook, answers through a private ntfy topic."""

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

    def test_not_set_up_is_explained(self):
        with patch.object(phone, "webhook", return_value=""):
            self.assertIn("isn't connected", phone.find_my_phone())


class StatusTests(Isolated):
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
