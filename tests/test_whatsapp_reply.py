# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L30-59 class ValidationTests
# L62-95 class TrustTests
# L98-135 class BridgeTests
# L182-251 class ExtensionSendLogicTests
# L254-258 class ExtensionWiringTests
# ==== END FILE MAP ====
"""Roadmap 3.11 (D120): WhatsApp replies. Drafted by the model, approved by the owner every time, sent by the
Jarvis extension in WhatsApp Web. Nothing here talks to a real WhatsApp: the Python side uses a fake bridge, and the
extension's send logic (extension/whatsapp_send.js) runs in Node against a fake page."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from jarvis.actions import engine
from jarvis.core import activity
from jarvis.tools import chrome_bridge

ROOT = Path(__file__).resolve().parent.parent
SEND_JS = ROOT / "extension" / "whatsapp_send.js"


class ValidationTests(unittest.TestCase):
    def propose(self, arguments):
        return engine._validate_action({"name": "whatsapp_reply", "arguments": arguments}, "tell mom I'll be late")

    def test_a_named_chat_and_text_are_accepted_and_flattened_to_what_is_sent(self):
        action = self.propose({"chat": " Mom ", "text": "I'll be late,\n reaching by 8. "})
        self.assertEqual(action["arguments"], {"chat": "Mom", "text": "I'll be late, reaching by 8."})
        self.assertFalse(action["destructive"])

    def test_both_arguments_are_required(self):
        for arguments in ({"chat": "Mom"}, {"text": "hi"}, {"chat": "Mom", "text": "hi", "extra": "x"}):
            with self.assertRaises(RuntimeError):
                self.propose(arguments)

    def test_a_pronoun_or_the_open_chat_is_not_a_name(self):
        for chat in ("her", "the open chat", "This chat.", ""):
            with self.assertRaisesRegex(RuntimeError, "whatsapp_messages|invalid"):
                self.propose({"chat": chat, "text": "on my way"})

    def test_empty_or_too_long_text_is_refused(self):
        with self.assertRaises(RuntimeError):
            self.propose({"chat": "Mom", "text": "   "})
        with self.assertRaises(RuntimeError):
            self.propose({"chat": "Mom", "text": "a" * (engine.MAX_WHATSAPP_TEXT + 1)})

    def test_the_approved_action_goes_to_the_extension(self):
        with mock.patch.object(chrome_bridge, "whatsapp_send", return_value="Sent") as send:
            result = engine._sync_action("whatsapp_reply", {"chat": "Mom", "text": "hi"})
        send.assert_called_once_with("Mom", "hi")
        self.assertEqual(result, "Sent")


class TrustTests(unittest.TestCase):
    def test_always_asks_and_never_becomes_trusted(self):
        self.assertEqual(activity.action_level("whatsapp_reply"), 2)
        with mock.patch.object(activity, "approvals", return_value=50), \
                mock.patch.dict(activity.ACTION_LEVELS, {"whatsapp_reply": 1}):
            self.assertFalse(activity.is_trusted("whatsapp_reply", {"chat": "Mom", "text": "hi"}))

    def test_the_log_names_the_chat(self):
        self.assertEqual(activity.trust_target("whatsapp_reply", {"chat": "Mom", "text": "hi"}), "Mom")

    def test_a_send_is_written_to_the_activity_log(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        with mock.patch.dict(os.environ, {"JARVIS_HOME": temp.name}):
            activity._prepared.discard(str(os.path.join(temp.name, "jarvis.db")))
            from jarvis.web.server import JarvisState

            plan = SimpleNamespace(request="tell mom I'm late", source="voice")
            action = {"name": "whatsapp_reply", "arguments": {"chat": "Mom", "text": "I'm late"}}
            JarvisState._log_action(plan, action, "you", 'Sent to Mom on WhatsApp: "I\'m late"')
            rows = activity.activity_since(__import__("datetime").datetime.now()
                                           - __import__("datetime").timedelta(minutes=1))
            activity._prepared.discard(str(os.path.join(temp.name, "jarvis.db")))
        self.assertEqual(rows[-1]["name"], "whatsapp_reply")
        self.assertEqual(rows[-1]["target"], "Mom")
        self.assertIn("I'm late", rows[-1]["result"])

    def test_it_may_be_approved_by_voice(self):
        from jarvis.web.server import JarvisState

        fake = SimpleNamespace(SCREEN_ONLY_ACTIONS=JarvisState.SCREEN_ONLY_ACTIONS)
        plan = SimpleNamespace(status="pending", confirmation_phrase=None,
                               actions=[{"name": "whatsapp_reply", "arguments": {"chat": "Mom", "text": "hi"}}])
        self.assertTrue(JarvisState._voice_approvable(fake, plan))


class BridgeTests(unittest.TestCase):
    def send(self, reply):
        with mock.patch.object(chrome_bridge.BRIDGE, "call", return_value=reply) as call:
            text = chrome_bridge.whatsapp_send("Mom", "I'll be late")
        return text, call

    def test_sent_says_exactly_what_went_to_whom(self):
        text, call = self.send({"ok": True, "result": {"sent": True, "chat": "Mom ❤️", "text": "I'll be late"}})
        call.assert_called_once_with("whatsapp_send", {"chat": "Mom", "text": "I'll be late"},
                                     timeout=chrome_bridge.SEND_TIMEOUT)
        self.assertEqual(text, 'Sent to Mom ❤️ on WhatsApp: "I\'ll be late"')

    def test_a_refusal_says_nothing_was_sent_and_why(self):
        text, _ = self.send({"ok": True, "result": {"sent": False, "reason": 'more than one chat matches "Mom"'}})
        self.assertTrue(text.startswith("Nothing was sent to Mom:"))
        self.assertIn("more than one chat", text)

    def test_unconfirmed_never_claims_success(self):
        text, _ = self.send({"ok": True, "result": {"sent": "unconfirmed", "chat": "Mom", "text": "I'll be late"}})
        self.assertNotIn("Sent to", text)
        self.assertIn("Check WhatsApp", text)

    def test_whatsapp_not_open_offers_to_open_it(self):
        text, _ = self.send({"ok": False, "error": "WhatsApp Web is not open in Chrome."})
        self.assertIn("Nothing was sent", text)
        self.assertIn("web.whatsapp.com", text)

    def test_extension_missing_old_or_silent(self):
        self.assertIn("isn't connected", self.send({"ok": False, "error": "x", "connected": False})[0])
        self.assertIn("Reload it", self.send({"ok": False, "error": "Unknown command: whatsapp_send"})[0])
        silent = self.send({"ok": False, "error": "Chrome did not answer whatsapp_send within 30 seconds."})[0]
        self.assertIn("don't know whether", silent)

    def test_nothing_reaches_chrome_without_a_chat_and_text(self):
        with mock.patch.object(chrome_bridge.BRIDGE, "call") as call:
            self.assertIn("Nothing was sent", chrome_bridge.whatsapp_send("", "hi"))
            self.assertIn("Nothing was sent", chrome_bridge.whatsapp_send("Mom", " "))
        call.assert_not_called()


# The extension's decision logic against a fake WhatsApp page. Each scenario returns the result and what the fake
# page saw (typed text, clicks on send, cleared box).
HARNESS = r"""
const api = require(process.argv[1]);
function fakeDom(o) {
  const log = { searched: null, opened: null, typed: null, sent: 0, cleared: 0 };
  let open = o.open || "";
  let box = o.draft || "";
  let last = { node: "old", text: "earlier" };
  const dom = {
    sleep: async () => {},
    signedIn: () => o.signedIn !== false,
    openTitle: () => (o.titleAfterType && log.typed !== null ? o.titleAfterType : open),
    search: async (name) => { log.searched = name; return o.results || []; },
    openChat: (title) => { log.opened = title; open = o.opensInstead || title; return true; },
    boxText: () => box,
    typeText: (text) => { log.typed = text; box = o.boxShows !== undefined ? o.boxShows : text; return true; },
    clearBox: () => { log.cleared += 1; box = ""; },
    pressSend: () => { log.sent += 1; if (!o.neverAppears) last = { node: "new", text: box }; box = ""; return true; },
    lastOutgoing: () => last,
  };
  return { dom, log };
}
(async () => {
  const out = {};
  const scenarios = JSON.parse(process.argv[2]);
  for (const [name, s] of Object.entries(scenarios)) {
    const { dom, log } = fakeDom(s.page);
    const result = await api.send(dom, s.chat, s.text);
    out[name] = { result, log };
  }
  out.pick = {
    exact: api.pickChat(["Mom", "Mom's office", "Mom"], "mom"),
    words: api.pickChat(["Rishi Upadhyay", "Rishikesh trip"], "Rishi"),
    two: api.pickChat(["Rishi Upadhyay", "Rishi Kumar"], "Rishi"),
    none: api.pickChat(["Ravi"], "Mom"),
    emoji: api.pickChat(["Mom ❤️"], "mom"),
  };
  console.log(JSON.stringify(out));
})();
"""


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class ExtensionSendLogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = "I'll be late, reaching by 8."
        scenarios = {
            "ok": {"chat": "Mom", "text": text, "page": {"results": ["Mom", "Mom's office"]}},
            "open_chat": {"chat": "Ravi", "text": "On my way", "page": {"open": "Ravi"}},
            "ambiguous": {"chat": "Rishi", "text": text, "page": {"results": ["Rishi Upadhyay", "Rishi Kumar"]}},
            "missing": {"chat": "Mom", "text": text, "page": {"results": ["Ravi"]}},
            "wrong_open": {"chat": "Mom", "text": text, "page": {"results": ["Mom"], "opensInstead": "Ravi"}},
            "draft": {"chat": "Mom", "text": text, "page": {"open": "Mom", "draft": "half typed"}},
            "changed": {"chat": "Mom", "text": text, "page": {"open": "Mom", "boxShows": "I'll be late, reaching by 9."}},
            "switched": {"chat": "Mom", "text": text, "page": {"open": "Mom", "titleAfterType": "Ravi"}},
            "unconfirmed": {"chat": "Mom", "text": text, "page": {"open": "Mom", "neverAppears": True}},
            "signed_out": {"chat": "Mom", "text": text, "page": {"signedIn": False}},
        }
        run = subprocess.run(["node", "-e", HARNESS, str(SEND_JS), json.dumps(scenarios)],
                             capture_output=True, text=True, encoding="utf-8", timeout=30)
        if run.returncode != 0:
            raise AssertionError(run.stderr)
        cls.out = json.loads(run.stdout)

    def test_sends_to_the_one_matching_chat_and_confirms_the_bubble(self):
        ok = self.out["ok"]
        self.assertEqual(ok["result"], {"sent": True, "chat": "Mom", "text": "I'll be late, reaching by 8."})
        self.assertEqual(ok["log"]["opened"], "Mom")
        self.assertEqual(ok["log"]["sent"], 1)

    def test_the_chat_already_open_is_used_without_searching(self):
        result = self.out["open_chat"]
        self.assertTrue(result["result"]["sent"])
        self.assertIsNone(result["log"]["searched"])

    def test_two_matches_or_none_send_nothing(self):
        for name in ("ambiguous", "missing"):
            log = self.out[name]["log"]
            self.assertFalse(self.out[name]["result"]["sent"])
            self.assertIsNone(log["typed"])
            self.assertEqual(log["sent"], 0)
        self.assertIn("more than one chat", self.out["ambiguous"]["result"]["reason"])

    def test_a_different_chat_opening_sends_nothing(self):
        self.assertFalse(self.out["wrong_open"]["result"]["sent"])
        self.assertIsNone(self.out["wrong_open"]["log"]["typed"])

    def test_an_existing_draft_is_left_alone(self):
        self.assertFalse(self.out["draft"]["result"]["sent"])
        self.assertIsNone(self.out["draft"]["log"]["typed"])
        self.assertEqual(self.out["draft"]["log"]["cleared"], 0)

    def test_changed_text_or_a_switched_chat_is_cleared_and_not_sent(self):
        for name in ("changed", "switched"):
            self.assertFalse(self.out[name]["result"]["sent"])
            self.assertEqual(self.out[name]["log"]["sent"], 0)
            self.assertEqual(self.out[name]["log"]["cleared"], 1)

    def test_no_bubble_means_unconfirmed_not_sent(self):
        self.assertEqual(self.out["unconfirmed"]["result"]["sent"], "unconfirmed")

    def test_signed_out_sends_nothing(self):
        self.assertFalse(self.out["signed_out"]["result"]["sent"])
        self.assertIn("not signed in", self.out["signed_out"]["result"]["reason"])

    def test_name_matching(self):
        pick = self.out["pick"]
        self.assertEqual(pick["exact"], {"title": "Mom"})
        self.assertEqual(pick["words"], {"title": "Rishi Upadhyay"})
        self.assertIn("more than one chat", pick["two"]["error"])
        self.assertIn("no chat named", pick["none"]["error"])
        self.assertEqual(pick["emoji"], {"title": "Mom ❤️"})


class ExtensionWiringTests(unittest.TestCase):
    def test_background_injects_the_send_logic_for_whatsapp_send(self):
        background = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn("async whatsapp_send(args)", background)
        self.assertIn('files: ["whatsapp_send.js"]', background)


if __name__ == "__main__":
    unittest.main()
