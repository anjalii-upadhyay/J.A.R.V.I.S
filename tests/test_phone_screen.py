# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L25-126 class FakePhone: WhatsApp on a phone: a chat list, a search, and chats. Records what was…
# L129-139 class PhoneTestCase
# L142-184 class ReadingTests
# L187-254 class SendingTests
# L257-284 class TapAndTypeTests
# L287-311 class ScreenshotTests
# L314-349 class LinkTests
# L352-395 class ActionRulesTests
# ==== END FILE MAP ====
"""D165: the phone's screen. A scripted fake WhatsApp stands in for the app's Accessibility service: it answers the same
commands (screen, open_app, tap, type, back ...) with the same kind of node lists, so reading and sending can be tested
without a phone. The real WhatsApp screens still need one live run."""

import base64
import json
import unittest
from unittest.mock import patch

from jarvis.tools import phone, phone_link, phone_screen

LOCKED = "The phone is locked. Unlock it and ask again."


class FakePhone:
    """WhatsApp on a phone: a chat list, a search, and chats. Records what was typed and sent."""

    def __init__(self, chats=None, entry="", stuck=False, wrong_chat=None, locked=False, send_label="Send"):
        self.chats = chats or {
            "Mom": [("Them", "Are you coming for dinner?"), ("Me", "Yes, at 8"), ("Them", "Bring the cake")],
            "Mom's Sister": [("Them", "Hello beta")],
            "Om Koltay": [("Them", "Did you see the match?")],
        }
        self.state = "other"
        self.query = ""
        self.chat = ""
        self.entry = entry
        self.stuck = stuck  # Send is tapped but the text stays in the box
        self.wrong_chat = wrong_chat  # tapping a result opens this chat instead
        self.locked = locked
        self.send_label = send_label
        self.calls: list[tuple[str, dict]] = []
        self.typed: list[str] = []
        self.sent: list[tuple[str, str]] = []

    # the screens
    def nodes(self):
        if self.state == "home":
            rows = []
            for index, (name, messages) in enumerate(self.chats.items()):
                top = 400 + index * 200
                rows.append({"i": "conversations_row_contact_name", "t": name, "b": [180, top, 700, top + 60]})
                rows.append({"t": messages[-1][1], "b": [180, top + 70, 900, top + 130]})
            return [{"t": "WhatsApp", "b": [40, 60, 400, 160]}, {"d": "Search", "c": 1, "b": [880, 60, 980, 160]},
                    {"t": "Chats", "c": 1, "b": [40, 2250, 300, 2350]}, *rows]
        if self.state == "search":
            nodes = [{"e": 1, "i": "search_input", "t": self.query, "h": 0 if self.query else 1, "b": [100, 60, 900, 160]}]
            top = 300
            for name in self.chats:
                if self.query and self.query.lower() in name.lower():
                    nodes.append({"i": "conversations_row_contact_name", "t": name, "b": [180, top, 700, top + 60]})
                    top += 200
            return nodes
        if self.state == "chat":
            nodes = [{"i": "conversation_contact_name", "t": self.chat, "b": [150, 60, 600, 160]}]
            top = 400
            for who, text in self.chats.get(self.chat, []):
                left = 600 if who == "Me" else 40
                nodes.append({"i": "message_text", "t": text, "b": [left, top, left + 300, top + 60]})
                if who == "Me":
                    nodes.append({"d": "Read", "b": [left + 250, top + 40, left + 300, top + 80]})
                top += 150
            nodes.append({"e": 1, "i": "entry", "t": self.entry, "h": 0 if self.entry else 1, "b": [100, 2200, 900, 2300]})
            sending = bool(self.entry) and self.send_label == "Send"
            nodes.append({"d": self.send_label if self.entry else "Voice message", "i": "send" if sending else "other_button",
                          "c": 1, "b": [920, 2200, 1040, 2300]})
            return nodes
        return [{"t": "Home screen", "b": [0, 0, 500, 100]}]

    def request(self, cmd, args=None, timeout=20):
        args = args or {}
        self.calls.append((cmd, dict(args)))
        if self.locked:
            return {"ok": False, "data": {}, "error": LOCKED}
        fail = lambda text: {"ok": False, "data": {}, "error": text}  # noqa: E731
        ok = lambda **data: {"ok": True, "data": data, "error": ""}  # noqa: E731
        if cmd == "open_app":
            if self.state == "other":
                self.state = "home"
            return ok(app="WhatsApp", package="com.whatsapp")
        if cmd == "screen":
            package = "com.whatsapp" if self.state != "other" else "com.android.launcher"
            return ok(package=package, w=1080, h=2400, nodes=json.dumps(self.nodes()))
        if cmd == "back":
            self.state = "home" if self.state in {"chat", "search"} else "other"
            return ok(pressed="back")
        if cmd == "tap" and args.get("text") == "Search" and self.state == "home":
            self.state, self.query = "search", ""
            return ok(tapped=True)
        if cmd == "tap" and "x" in args and self.state == "search":
            rows = [n for n in self.nodes() if n.get("i") == "conversations_row_contact_name"]
            hit = [n for n in rows if n["b"][1] <= args["y"] <= n["b"][3]]
            if not hit:
                return fail("I couldn't find that on the phone's screen.")
            self.chat = self.wrong_chat or hit[0]["t"]
            self.state, self.entry = "chat", ""
            return ok(tapped=True)
        if cmd == "tap" and self.state == "chat":
            on_button = "x" in args and 920 <= args["x"] <= 1040 and 2200 <= args["y"] <= 2300
            if self.entry and self.send_label == "Send" and (on_button or args.get("text") == "Send"):
                self.sent.append((self.chat, self.entry))
                if not self.stuck:
                    self.chats[self.chat].append(("Me", self.entry))
                    self.entry = ""
                return ok(tapped=True)
            return ok(tapped=True) if on_button else fail("I couldn't find that on the phone's screen.")
        if cmd == "type":
            self.typed.append(args.get("text", ""))
            if self.state == "search":
                self.query = args.get("text", "")
            elif self.state == "chat":
                self.entry = args.get("text", "")
            else:
                return fail("There is no text box on the phone's screen to type in.")
            return ok(typed=len(args.get("text", "")))
        return fail("I couldn't find that on the phone's screen.")


class PhoneTestCase(unittest.TestCase):
    def use(self, fake):
        self.fake = fake
        for patcher in (
            patch.object(phone_link, "app_online", return_value=True),
            patch.object(phone_link, "request", side_effect=fake.request),
            patch.object(phone_screen, "_pause", lambda seconds: None),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        return fake


class ReadingTests(PhoneTestCase):
    def test_the_chat_list_is_read_with_names_and_last_messages(self):
        self.use(FakePhone())
        text = phone_screen.phone_whatsapp_messages("")
        self.assertIn("Mom", text)
        self.assertIn("Bring the cake", text)
        self.assertIn("Om Koltay", text)

    def test_a_chat_is_read_as_me_and_them(self):
        self.use(FakePhone())
        text = phone_screen.phone_whatsapp_messages("Mom")
        self.assertIn("WhatsApp chat with Mom", text)
        self.assertIn("Them: Are you coming for dinner?", text)
        self.assertIn("Me: Yes, at 8", text)
        self.assertLess(text.index("dinner"), text.index("Bring the cake"))  # oldest first

    def test_reading_takes_one_chat_that_contains_the_name(self):
        self.use(FakePhone())
        self.assertIn("Om Koltay", phone_screen.phone_whatsapp_messages("Om"))

    def test_an_unknown_chat_is_said_and_nothing_is_typed_but_the_search(self):
        fake = self.use(FakePhone())
        text = phone_screen.phone_whatsapp_messages("Dad")
        self.assertIn("couldn't find a WhatsApp chat called Dad", text)
        self.assertEqual(fake.typed, ["Dad"])

    def test_a_locked_phone_is_said_at_once_without_retrying(self):
        fake = self.use(FakePhone(locked=True))
        self.assertEqual(phone_screen.phone_whatsapp_messages("Mom"), LOCKED)
        self.assertLessEqual(len(fake.calls), 3)

    def test_an_offline_app_is_said(self):
        with patch.object(phone_link, "app_online", return_value=False):
            self.assertEqual(phone_screen.phone_whatsapp_messages("Mom"), phone.APP_OFFLINE)
            self.assertEqual(phone_screen.phone_read_screen(), phone.APP_OFFLINE)

    def test_a_group_members_name_comes_with_the_message(self):
        fake = FakePhone()
        fake.state, fake.chat = "chat", "Mom"
        nodes = fake.nodes()
        nodes.insert(1, {"i": "name_in_group_tv", "t": "Aunty", "b": [40, 360, 200, 400]})
        screen = phone_screen.Screen("com.whatsapp", 1080, 2400, nodes)
        self.assertIn("Aunty: Are you coming for dinner?", phone_screen.message_lines(screen))


class SendingTests(PhoneTestCase):
    def test_a_message_is_typed_exactly_and_sent(self):
        fake = self.use(FakePhone())
        text = phone_screen.whatsapp_send("Mom", "On my way, 10 minutes")
        self.assertEqual(text, "Sent to Mom on WhatsApp: On my way, 10 minutes")
        self.assertEqual(fake.sent, [("Mom", "On my way, 10 minutes")])
        self.assertEqual(fake.typed, ["Mom", "On my way, 10 minutes"])  # the search, then the message

    def test_the_name_must_match_completely(self):
        fake = self.use(FakePhone())
        text = phone_screen.whatsapp_send("Mo", "hi")  # "Mom" and "Mom's Sister" contain it; neither is "Mo"
        self.assertIn("couldn't find a WhatsApp chat called Mo", text)
        self.assertIn("Mom", text)  # what it could see, so the owner can say which
        self.assertEqual(fake.sent, [])

    def test_a_longer_chat_name_is_not_the_shorter_one(self):
        fake = self.use(FakePhone())
        phone_screen.whatsapp_send("Mom's Sister", "hi")
        self.assertEqual(fake.sent, [("Mom's Sister", "hi")])

    def test_the_chat_that_opened_must_be_the_chat_asked_for(self):
        fake = self.use(FakePhone(wrong_chat="Om Koltay"))
        text = phone_screen.whatsapp_send("Mom", "hi")
        self.assertIn("wasn't Mom", text)
        self.assertEqual(fake.sent, [])
        self.assertEqual(fake.typed, ["Mom"])  # only the search was typed; the message never was

    def test_a_half_written_message_is_never_written_over(self):
        fake = self.use(FakePhone())
        original = fake.request

        def with_draft(cmd, args=None, timeout=20):
            result = original(cmd, args, timeout)
            if cmd == "tap" and fake.state == "chat":
                fake.entry = "I was typing this"
            return result

        with patch.object(phone_link, "request", side_effect=with_draft):
            text = phone_screen.whatsapp_send("Mom", "hi")
        self.assertIn("half-written message", text)
        self.assertEqual(fake.sent, [])
        self.assertNotIn("hi", fake.typed)

    def test_a_message_that_stays_in_the_box_is_not_reported_as_sent(self):
        fake = self.use(FakePhone(stuck=True))
        text = phone_screen.whatsapp_send("Mom", "hi")
        self.assertIn("still in the box", text)
        self.assertNotIn("Sent to", text)

    def test_a_missing_send_button_means_nothing_is_sent_and_the_box_is_cleared(self):
        fake = self.use(FakePhone(send_label="Attach"))
        text = phone_screen.whatsapp_send("Mom", "hi")
        self.assertIn("couldn't find WhatsApp's send button", text)
        self.assertEqual(fake.sent, [])
        self.assertEqual(fake.typed[-1], "")  # the typed text was taken back out

    def test_blank_or_huge_messages_are_refused_before_touching_the_phone(self):
        fake = self.use(FakePhone())
        self.assertIn("chat name and a message", phone_screen.whatsapp_send("Mom", "   "))
        self.assertIn("chat name and a message", phone_screen.whatsapp_send("", "hi"))
        self.assertIn("chat name and a message", phone_screen.whatsapp_send("Mom", "x" * 1001))
        self.assertEqual(fake.calls, [])

    def test_the_approved_action_runs_the_same_send(self):
        fake = self.use(FakePhone())
        text = phone_screen.run_action("phone_whatsapp_reply", {"chat": "Mom", "text": "Coming"})
        self.assertTrue(text.startswith("Sent to Mom"))
        self.assertEqual(fake.sent, [("Mom", "Coming")])


class TapAndTypeTests(PhoneTestCase):
    def test_tap_and_type_pass_the_exact_words(self):
        fake = self.use(FakePhone())
        fake.state = "chat"
        fake.chat = "Mom"
        self.assertEqual(phone_screen.run_action("phone_type", {"text": "hello there"}), "Typed it on your phone.")
        self.assertEqual(fake.entry, "hello there")
        self.assertEqual(phone_screen.run_action("phone_tap", {"target": "Send"}), "Tapped Send on your phone.")
        self.assertEqual(fake.calls[-1], ("tap", {"text": "Send"}))

    def test_a_problem_from_the_phone_is_spoken(self):
        self.use(FakePhone(locked=True))
        self.assertEqual(phone_screen.run_action("phone_tap", {"target": "Send"}), LOCKED)

    def test_the_screen_is_readable(self):
        fake = self.use(FakePhone())
        fake.state = "home"
        text = phone_screen.phone_read_screen()
        self.assertIn("com.whatsapp", text)
        self.assertIn("[Search]", text)
        self.assertIn("Mom", text)

    def test_simple_phone_tools_say_what_they_did(self):
        fake = self.use(FakePhone())
        self.assertEqual(phone_screen.phone_open_app("WhatsApp"), "Opened WhatsApp on your phone.")
        self.assertEqual(phone_screen.phone_press("sideways"), "I can press back, home or recents on the phone.")
        self.assertEqual(phone_screen.phone_press("back"), "Pressed back on your phone.")
        self.assertEqual([c[0] for c in fake.calls], ["open_app", "back"])


class ScreenshotTests(PhoneTestCase):
    def test_the_picture_goes_to_the_vision_model_with_the_question(self):
        from jarvis.tools import screen as laptop_screen

        picture = b"\xff\xd8 jpeg bytes"
        answer = {"ok": True, "data": {"w": 720, "h": 1600, "image": base64.b64encode(picture).decode()}, "error": ""}
        seen = {}

        def vision(prompt, data, **kwargs):
            seen["prompt"], seen["data"] = prompt, data
            return "WhatsApp is open on the Mom chat."

        with patch.object(phone_link, "app_online", return_value=True), \
                patch.object(phone_link, "request", return_value=answer), \
                patch.object(laptop_screen, "ask_vision", side_effect=vision):
            text = phone_screen.phone_screenshot("what is open?")
        self.assertEqual(text, "WhatsApp is open on the Mom chat.")
        self.assertEqual(seen["data"], picture)
        self.assertIn("what is open?", seen["prompt"])
        self.assertIn("phone", seen["prompt"])

    def test_an_empty_picture_is_said(self):
        answer = {"ok": True, "data": {"w": 1, "h": 1, "image": ""}, "error": ""}
        with patch.object(phone_link, "app_online", return_value=True), patch.object(phone_link, "request", return_value=answer):
            self.assertEqual(phone_screen.phone_screenshot(), "The phone sent an empty screenshot.")


class LinkTests(unittest.TestCase):
    def test_the_screen_commands_are_allowed_and_checked(self):
        for cmd in ("screen", "screenshot", "back", "home", "recents"):
            self.assertEqual(phone_link.clean_args(cmd, {"junk": 1}), ({}, ""))
        self.assertEqual(phone_link.clean_args("open_app", {"name": "  WhatsApp "}), ({"name": "WhatsApp"}, ""))
        self.assertIsNone(phone_link.clean_args("open_app", {})[0])
        self.assertEqual(phone_link.clean_args("scroll", {"direction": " Down "}), ({"direction": "down"}, ""))
        self.assertIsNone(phone_link.clean_args("scroll", {"direction": "sideways"})[0])
        self.assertIsNone(phone_link.clean_args("scroll", {})[0])

    def test_tap_needs_a_target_and_both_coordinates(self):
        self.assertEqual(phone_link.clean_args("tap", {"text": "Send"}), ({"text": "Send"}, ""))
        self.assertEqual(phone_link.clean_args("tap", {"x": 10.4, "y": 99999}), ({"x": 10, "y": 10000}, ""))
        self.assertEqual(phone_link.clean_args("tap", {"id": "send", "index": 2}), ({"id": "send", "index": 2}, ""))
        self.assertIsNone(phone_link.clean_args("tap", {})[0])
        self.assertIsNone(phone_link.clean_args("tap", {"x": 10})[0])
        self.assertIsNone(phone_link.clean_args("tap", {"text": "   "})[0])

    def test_typed_text_is_kept_exactly_and_may_be_empty(self):
        self.assertEqual(phone_link.clean_args("type", {"text": " hi  there "}), ({"text": " hi  there "}, ""))
        self.assertEqual(phone_link.clean_args("type", {"text": ""}), ({"text": ""}, ""))
        self.assertEqual(len(phone_link.clean_args("type", {"text": "x" * 5000})[0]["text"]), 2000)
        self.assertIsNone(phone_link.clean_args("type", {})[0])
        self.assertIsNone(phone_link.clean_args("type", {"text": 5})[0])

    def test_unknown_commands_are_still_refused(self):
        for cmd in ("shell", "install", "uninstall", "delete"):
            self.assertIsNone(phone_link.clean_args(cmd, {})[0])

    def test_the_screen_and_the_picture_may_be_long_but_other_text_is_cut(self):
        long_nodes, long_image = "n" * 50_000, "i" * 400_000
        clean = phone_link._clean_data({"nodes": long_nodes, "image": long_image, "note": "x" * 1000})
        self.assertEqual(len(clean["nodes"]), 50_000)
        self.assertEqual(len(clean["image"]), 400_000)
        self.assertEqual(len(clean["note"]), 300)
        self.assertEqual(len(phone_link._clean_data({"nodes": "n" * 500_000})["nodes"]), phone_link.BIG_DATA["nodes"])


class ActionRulesTests(unittest.TestCase):
    def test_the_phone_actions_always_ask_and_are_never_trusted(self):
        from jarvis.core import activity

        for name in ("phone_whatsapp_reply", "phone_tap", "phone_type"):
            self.assertEqual(activity.ACTION_LEVELS[name], 2, name)
            self.assertIn(name, activity.NEVER_TRUSTED, name)
        self.assertEqual(activity.trust_target("phone_whatsapp_reply", {"chat": " Mom "}), "Mom")
        self.assertEqual(activity.trust_target("phone_tap", {"target": "Send"}), "Send")

    def test_a_phone_reply_is_checked_like_a_whatsapp_reply(self):
        from jarvis.actions import engine

        good = engine._validate_action({"name": "phone_whatsapp_reply", "arguments": {"chat": " Mom ", "text": "on  my\nway"}}, "text mom")
        self.assertEqual(good["arguments"], {"chat": "Mom", "text": "on my way"})
        for chat in ("her", "this chat", ""):
            with self.assertRaises(RuntimeError):
                engine._validate_action({"name": "phone_whatsapp_reply", "arguments": {"chat": chat, "text": "hi"}}, "x")
        with self.assertRaises(RuntimeError):
            engine._validate_action({"name": "phone_whatsapp_reply", "arguments": {"chat": "Mom", "text": " "}}, "x")
        with self.assertRaises(RuntimeError):
            engine._validate_action({"name": "phone_whatsapp_reply", "arguments": {"chat": "Mom", "text": "x" * 1001}}, "x")

    def test_tap_and_type_arguments_are_checked(self):
        from jarvis.actions import engine

        tap = engine._validate_action({"name": "phone_tap", "arguments": {"target": "  Send "}}, "tap send")
        self.assertEqual(tap["arguments"], {"target": "Send"})
        with self.assertRaises(RuntimeError):
            engine._validate_action({"name": "phone_tap", "arguments": {"target": " "}}, "x")
        with self.assertRaises(RuntimeError):
            engine._validate_action({"name": "phone_tap", "arguments": {"target": "x" * 121}}, "x")
        with self.assertRaises(RuntimeError):
            engine._validate_action({"name": "phone_type", "arguments": {"text": ""}}, "x")
        with self.assertRaises(RuntimeError):
            engine._validate_action({"name": "phone_tap", "arguments": {"target": "Send", "extra": "x"}}, "x")

    def test_approving_runs_the_phone_module(self):
        from jarvis.actions import engine

        with patch.object(phone_screen, "run_action", return_value="Sent to Mom on WhatsApp: hi") as run:
            result = engine.execute_action({"name": "phone_whatsapp_reply", "arguments": {"chat": "Mom", "text": "hi"}}, object())
        run.assert_called_once_with("phone_whatsapp_reply", {"chat": "Mom", "text": "hi"})
        self.assertIn("Sent to Mom", result)


if __name__ == "__main__":
    unittest.main()
