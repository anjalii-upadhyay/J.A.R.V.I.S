"""3.7 / D122: the changing ngrok link is brought up and sent to the phone once per new address."""

import os
import tempfile
import unittest
from unittest.mock import patch

from jarvis.web import tunnel


class TunnelTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ, {"JARVIS_HOME": folder.name, "JARVIS_REMOTE_PIN": "123456", "JARVIS_TUNNEL": "on"})
        env.start()
        self.addCleanup(env.stop)
        tunnel._state.update(url="", sent="", process=None)
        self.sent = []
        sender = patch("jarvis.reminders.notify.notify_phone_message",
                       side_effect=lambda title, text, click=None, **_buttons: self.sent.append(click) or True)
        sender.start()
        self.addCleanup(sender.stop)

    def test_a_running_tunnel_is_reused_and_its_link_sent_once(self):
        with patch.object(tunnel, "current_url", return_value="https://abc.ngrok-free.app"), \
             patch.object(tunnel, "_start_ngrok") as start:
            self.assertEqual(tunnel.ensure(), "https://abc.ngrok-free.app")
            tunnel._state["sent"] = ""  # as after a restart: the address on disk still counts
            tunnel.ensure()
        self.assertFalse(start.called)
        self.assertEqual(self.sent, ["https://abc.ngrok-free.app"])

    def test_no_tunnel_starts_ngrok_and_waits_for_the_address(self):
        answers = iter(["", "", "https://new.ngrok-free.app"])
        with patch.object(tunnel, "current_url", side_effect=lambda *a, **k: next(answers)), \
             patch.object(tunnel, "_start_ngrok", return_value=True), patch("time.sleep"):
            self.assertEqual(tunnel.ensure(), "https://new.ngrok-free.app")
        self.assertEqual(self.sent, ["https://new.ngrok-free.app"])

    def test_asking_sends_it_again_and_off_means_off(self):
        with patch.object(tunnel, "current_url", return_value="https://abc.ngrok-free.app"):
            tunnel.ensure()
            self.assertIn("sent it to your phone", tunnel.phone_link())
        self.assertEqual(len(self.sent), 2)
        with patch.dict(os.environ, {"JARVIS_REMOTE_PIN": ""}):
            self.assertIn("Phone access is off", tunnel.phone_link())


if __name__ == "__main__":
    unittest.main()
