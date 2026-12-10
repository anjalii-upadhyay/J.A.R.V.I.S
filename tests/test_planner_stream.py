# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L45-46 def split
# L49-64 class FakeProvider
# L67-89 class PartialReplyTests
# L92-105 class ParsePlanTextTests
# L108-205 class PlannerTests
# L208-253 class SleepFlagTests: "sleep": true in the model's plan means the user is done for now; _fini…
# L256-263 class SystemInstructionTests
# L266-307 class OpenAICompatibleProviderTests
# L310-336 class GeminiProviderTests
# L339-369 class ProvidersFromEnvTests
# L374-397 class FollowUpTests: Roadmap 1.2: offers of the next step, and short follow-ups that find th…
# L400-447 class GeminiArgumentsTests: D145: Gemini's answer format allowed only "value" as a quick tool's arg…
# L450-475 class OneVoiceTests: D149: the first answer was spoken, then the answer after the tools came…
# L478-481 class ExtraBraceTests
# L484-507 class NoNewWhatsAppWindowTests
# L510-529 class ToolNameAsAppTests
# ==== END FILE MAP ====
import json
import os
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

from google.genai import errors

from jarvis.brain.planner import (
    parse_plan_text,
    JSON_FORMAT,
    PLAN_SCHEMA,
    GeminiProvider,
    OpenAICompatibleProvider,
    Planner,
    ProviderError,
    parse_plan_text,
    partial_reply,
    providers_from_env,
    system_instruction,
)

PLAN = json.dumps({"reply": 'Paris, darling. "Obviously." Next question?', "actions": []})


def split(text, size):
    return [text[i : i + size] for i in range(0, len(text), size)]


class FakeProvider:
    def __init__(self, label, chunks=None, error=None, fail_after=None):
        self.label = label
        self.chunks = chunks or []
        self.error = error
        self.fail_after = fail_after
        self.calls = 0

    def stream(self, history, message, on_chunk):
        self.calls += 1
        if self.error is not None and self.fail_after is None:
            raise self.error
        for index, chunk in enumerate(self.chunks):
            if self.fail_after is not None and index == self.fail_after:
                raise self.error
            on_chunk(chunk)


class PartialReplyTests(unittest.TestCase):
    def test_it_reads_the_reply_as_it_grows(self):
        self.assertEqual(partial_reply(""), "")
        self.assertEqual(partial_reply('{"rep'), "")
        self.assertEqual(partial_reply('{"reply": "Hel'), "Hel")
        self.assertEqual(partial_reply('{"reply": "Hello there", "actions": []}'), "Hello there")

    def test_escapes_are_decoded_and_half_escapes_wait(self):
        self.assertEqual(partial_reply('{"reply": "She said \\"hi\\"\\nok'), 'She said "hi"\nok')
        self.assertEqual(partial_reply('{"reply": "tab\\'), "tab")
        self.assertEqual(partial_reply('{"reply": "caf\\u00e9'), "café")
        self.assertEqual(partial_reply('{"reply": "caf\\u00'), "caf")

    def test_emoji_halves_are_dropped_not_spoken(self):
        self.assertEqual(partial_reply('{"reply": "Nice \\ud83d\\ude00 one"}'), "Nice  one")

    def test_it_only_ever_grows_as_text_arrives(self):
        previous = ""
        for end in range(1, len(PLAN) + 1):
            current = partial_reply(PLAN[:end])
            self.assertTrue(current.startswith(previous))
            previous = current
        self.assertEqual(previous, json.loads(PLAN)["reply"])


class ParsePlanTextTests(unittest.TestCase):
    def test_plain_json(self):
        self.assertEqual(parse_plan_text(PLAN)["reply"], json.loads(PLAN)["reply"])

    def test_json_inside_a_code_fence_or_surrounded_by_chatter(self):
        self.assertEqual(parse_plan_text(f"```json\n{PLAN}\n```")["actions"], [])
        self.assertEqual(parse_plan_text(f"Sure! {PLAN} Hope that helps.")["actions"], [])

    def test_a_model_that_just_talked_still_gives_a_reply(self):
        self.assertEqual(parse_plan_text("Paris, obviously."), {"reply": "Paris, obviously.", "actions": []})

    def test_an_empty_answer_is_an_error(self):
        with self.assertRaises(RuntimeError):
            parse_plan_text("   ")


class PlannerTests(unittest.TestCase):
    def test_the_reply_is_passed_on_piece_by_piece_and_adds_up_to_the_whole_reply(self):
        planner = Planner([FakeProvider("groq:fast", split(PLAN, 7))])
        pieces = []

        result = planner.plan_streaming("Capital of France?", pieces.append)

        self.assertGreater(len(pieces), 1)
        self.assertEqual("".join(pieces), result["reply"])
        self.assertEqual(planner.active, "groq:fast")

    def test_a_plain_text_answer_is_still_spoken_whole_at_the_end(self):
        planner = Planner([FakeProvider("groq:fast", ["Paris, ", "obviously."])])
        pieces = []

        result = planner.plan_streaming("Capital of France?", pieces.append)

        self.assertEqual(result, {"reply": "Paris, obviously.", "face": "neutral", "actions": []})
        self.assertEqual("".join(pieces), "Paris, obviously.")

    def test_a_failing_provider_hands_over_to_the_next(self):
        down = FakeProvider("groq:fast", error=ProviderError("503 busy"))
        backup = FakeProvider("gemini:lite", split(PLAN, 10))
        planner = Planner([down, backup])
        pieces = []

        result = planner.plan_streaming("Hi", pieces.append)

        self.assertEqual("".join(pieces), result["reply"])
        self.assertEqual(planner.active, "gemini:lite")

    def test_a_failed_provider_is_skipped_on_the_next_turn(self):
        down = FakeProvider("groq:fast", error=ProviderError("429 quota"))
        backup = FakeProvider("gemini:lite", [PLAN])
        planner = Planner([down, backup])
        planner.plan("One")

        planner.plan("Two")

        self.assertEqual(down.calls, 1)
        self.assertEqual(backup.calls, 2)

    def test_if_every_provider_failed_recently_they_are_all_tried_again(self):
        first = FakeProvider("groq:fast", error=ProviderError("busy"))
        second = FakeProvider("gemini:lite", error=ProviderError("busy"))
        planner = Planner([first, second])
        with self.assertRaises(RuntimeError):
            planner.plan("One")

        with self.assertRaisesRegex(RuntimeError, "Every language model failed"):
            planner.plan("Two")

        self.assertEqual((first.calls, second.calls), (2, 2))

    def test_a_provider_failing_after_it_started_talking_is_not_replaced(self):
        broken = FakeProvider("groq:fast", split(PLAN, 5), error=ProviderError("connection lost"), fail_after=6)
        backup = FakeProvider("gemini:lite", [PLAN])
        planner = Planner([broken, backup])

        with self.assertRaisesRegex(RuntimeError, "middle of its answer"):
            planner.plan_streaming("Hi", lambda _text: None)

        self.assertEqual(backup.calls, 0)  # a second, different answer must never follow the first one

    def test_actions_are_still_validated_and_history_kept(self):
        plan = json.dumps({"reply": "Opening it now.", "actions": [{"name": "calculator", "arguments": {"expression": "2+2"}}]})
        planner = Planner([FakeProvider("groq:fast", split(plan, 9))])

        result = planner.plan("Calculate 2 + 2")

        self.assertEqual(result["actions"][0]["name"], "calculator")
        self.assertEqual([turn["role"] for turn in planner.history], ["user", "assistant"])

    def test_an_unknown_action_is_dropped_never_run(self):
        # Since 2026-11-26 an unknown action no longer fails the whole answer; it is dropped and never runs.
        plan = json.dumps({"reply": "Sure.", "actions": [{"name": "format_disk", "arguments": {}}]})
        planner = Planner([FakeProvider("groq:fast", [plan])])

        result = planner.plan("Wipe everything")

        self.assertEqual(result["actions"], [])

    def test_an_invalid_plan_shape_is_refused(self):
        planner = Planner([FakeProvider("groq:fast", ['{"reply": "Hi", "actions": "nope"}'])])

        with self.assertRaisesRegex(RuntimeError, "invalid shape"):
            planner.plan("Hi")

    def test_action_results_are_remembered(self):
        planner = Planner([FakeProvider("groq:fast", [PLAN])])

        planner.add_action_results(["2 + 2 = 4"])

        self.assertEqual(planner.history[-1], {"role": "user", "text": "Approved action results: 2 + 2 = 4"})

    def test_without_any_provider_it_explains_what_to_set(self):
        with self.assertRaisesRegex(RuntimeError, "GROQ_API_KEY or GEMINI_API_KEY"):
            Planner([])


class SleepFlagTests(unittest.TestCase):
    """"sleep": true in the model's plan means the user is done for now; _finish keeps it only when it is exactly true."""

    def plan_with(self, text):
        planner = Planner([FakeProvider("groq:fast", split(text, 6))])
        return planner.plan_streaming("Good night, Jarvis", lambda _text: None)

    def test_the_models_sleep_flag_is_kept(self):
        result = self.plan_with(json.dumps({"reply": "Good night.", "actions": [], "sleep": True}))

        self.assertIs(result["sleep"], True)
        self.assertEqual(result["reply"], "Good night.")

    def test_the_flag_survives_a_code_fence(self):
        text = '```json\n{"reply": "Good night.", "actions": [], "sleep": true}\n```'

        self.assertIs(parse_plan_text(text)["sleep"], True)
        self.assertIs(self.plan_with(text)["sleep"], True)

    def test_anything_but_true_leaves_the_key_out(self):
        for value in (False, None, "true", 1, 0):
            with self.subTest(value=value):
                result = self.plan_with(json.dumps({"reply": "Sure.", "actions": [], "sleep": value}))

                self.assertNotIn("sleep", result)
        self.assertNotIn("sleep", self.plan_with(json.dumps({"reply": "Sure.", "actions": []})))
        self.assertNotIn("sleep", self.plan_with("Just talking, no JSON."))

    def test_the_model_is_told_about_the_flag(self):
        self.assertIn("sleep: true", JSON_FORMAT)
        self.assertEqual(PLAN_SCHEMA["properties"]["sleep"], {"type": "BOOLEAN"})

    def test_a_goodbye_with_a_stray_double_quote_keeps_its_flag_and_reply(self):
        # BUG (jarvis/brain/planner.py:199-202, 221-231): the lenient repair for a stray double quote in the reply
        # (which JSON_FORMAT warns models about) only matches plans that end right after "actions". With the new
        # "sleep" key after (or before) "actions", the repair fails: the raw JSON is shown as the reply and the
        # goodbye does not put Jarvis to sleep.
        for text in (
            '{"reply": "Good night, "boss".", "actions": [], "sleep": true}',
            '{"reply": "Good night, "boss".", "sleep": true, "actions": []}',
        ):
            with self.subTest(text=text):
                result = self.plan_with(text)

                self.assertEqual(result["reply"], 'Good night, "boss".')
                self.assertIs(result.get("sleep"), True)


class SystemInstructionTests(unittest.TestCase):
    def test_it_carries_todays_date(self):
        before = datetime.now().astimezone()
        text = system_instruction()
        after = datetime.now().astimezone()

        self.assertIn(str(before.year), text)
        self.assertTrue(any(f"{moment:%d %B %Y}" in text for moment in (before, after)), text[-200:])


class OpenAICompatibleProviderTests(unittest.TestCase):
    def make(self, chunks=None, error=None):
        sent = {}

        def create(**kwargs):
            sent.update(kwargs)
            if error is not None:
                raise error
            return iter(SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=c))]) for c in chunks)

        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        return OpenAICompatibleProvider("groq", "llama-test", "key", "https://example", client=client), sent

    def test_it_streams_the_answer_and_sends_the_conversation(self):
        provider, sent = self.make(["{\"reply\": ", "\"Hi\"", ", \"actions\": []}", None])
        pieces = []

        provider.stream([{"role": "user", "text": "Earlier"}, {"role": "assistant", "text": "{}"}], "Hello", pieces.append)

        self.assertEqual("".join(pieces), '{"reply": "Hi", "actions": []}')
        self.assertEqual(sent["model"], "llama-test")
        self.assertTrue(sent["stream"])
        self.assertEqual([m["role"] for m in sent["messages"]], ["system", "user", "assistant", "user"])
        self.assertIn("ONLY a JSON object", sent["messages"][0]["content"])
        self.assertEqual(provider.label, "groq:llama-test")

    def test_errors_become_provider_errors_and_a_bad_key_counts_as_lasting(self):
        class Unauthorized(Exception):
            status_code = 401

        provider, _ = self.make(error=Unauthorized("invalid key"))
        with self.assertRaises(ProviderError) as caught:
            provider.stream([], "Hello", lambda _piece: None)
        self.assertTrue(caught.exception.lasting)

        class Busy(Exception):
            status_code = 503

        provider, _ = self.make(error=Busy("over capacity"))
        with self.assertRaises(ProviderError) as caught:
            provider.stream([], "Hello", lambda _piece: None)
        self.assertFalse(caught.exception.lasting)


class GeminiProviderTests(unittest.TestCase):
    def test_it_streams_and_maps_the_roles(self):
        seen = {}

        def generate_content_stream(model, contents, config):
            seen["contents"] = contents
            return iter([SimpleNamespace(text='{"reply": "Hi"'), SimpleNamespace(text=', "actions": []}')])

        client = SimpleNamespace(models=SimpleNamespace(generate_content_stream=generate_content_stream))
        provider = GeminiProvider("gemini-2.5-flash-lite", "key", client=client)
        pieces = []

        provider.stream([{"role": "assistant", "text": "{}"}], "Hello", pieces.append)

        self.assertEqual("".join(pieces), '{"reply": "Hi", "actions": []}')
        self.assertEqual([c["role"] for c in seen["contents"]], ["model", "user"])

    def test_an_overloaded_gemini_becomes_a_provider_error(self):
        def generate_content_stream(**_kwargs):
            raise errors.APIError(503, {"error": {"code": 503, "message": "busy", "status": "UNAVAILABLE"}})

        client = SimpleNamespace(models=SimpleNamespace(generate_content_stream=generate_content_stream))
        provider = GeminiProvider("gemini-2.5-flash-lite", "key", client=client)

        with self.assertRaises(ProviderError) as caught:
            provider.stream([], "Hello", lambda _piece: None)
        self.assertFalse(caught.exception.lasting)


class ProvidersFromEnvTests(unittest.TestCase):
    def labels(self, **env):
        clean = {key: "" for key in ("GROQ_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "JARVIS_MODELS", "JARVIS_MODEL", "JARVIS_FALLBACK_MODELS", "CEREBRAS_API_KEY")}
        with patch.dict(os.environ, {**clean, **env}):
            return [provider.label for provider in providers_from_env()]

    def test_groq_comes_first_when_both_keys_are_set(self):
        labels = self.labels(GROQ_API_KEY="g", GEMINI_API_KEY="m")

        self.assertTrue(labels[0].startswith("groq:"))
        self.assertTrue(labels[-1].startswith("gemini:"))

    def test_only_providers_with_a_key_are_used(self):
        self.assertTrue(all(label.startswith("gemini:") for label in self.labels(GEMINI_API_KEY="m")))
        self.assertTrue(all(label.startswith("groq:") for label in self.labels(GROQ_API_KEY="g")))
        self.assertEqual(self.labels(), [])

    def test_the_exact_order_can_be_chosen(self):
        labels = self.labels(
            GROQ_API_KEY="g",
            GEMINI_API_KEY="m",
            CEREBRAS_API_KEY="c",
            JARVIS_MODELS="gemini:gemini-2.5-flash, cerebras:gpt-oss-120b, groq:llama-3.1-8b-instant, openrouter:x",
        )

        self.assertEqual(labels, ["gemini:gemini-2.5-flash", "cerebras:gpt-oss-120b", "groq:llama-3.1-8b-instant"])

    def test_the_older_single_gemini_setting_still_works(self):
        labels = self.labels(GEMINI_API_KEY="m", JARVIS_MODEL="my-model", JARVIS_FALLBACK_MODELS="backup")

        self.assertEqual(labels, ["gemini:my-model", "gemini:backup"])




class FollowUpTests(unittest.TestCase):
    """Roadmap 1.2: offers of the next step, and short follow-ups that find the last results."""

    def planner_with(self, history):
        return Planner([FakeProvider("groq:fast", ["ok"])], history=history)

    def test_the_newest_results_are_kept_long_enough_to_pick_the_second_one(self):
        results = "Results of the quick tools you asked for:\n" + "\n".join(f"{n}. Video number {n} " + "x" * 120 for n in range(1, 9))
        planner = self.planner_with([
            {"role": "user", "text": "Results of the quick tools you asked for: old " + "y" * 900},
            {"role": "assistant", "text": "z" * 900},
            {"role": "user", "text": results},
            {"role": "assistant", "text": "Found eight. Want me to play the first one?"},
        ])
        recent = planner._recent_history()
        self.assertIn("8. Video number 8", recent[2]["text"])
        self.assertEqual(len(recent[0]["text"]), 400)  # older results stay short (token budget, D137)
        self.assertEqual(len(recent[1]["text"]), 400)

    def test_the_instructions_ask_for_one_offer_and_to_act_on_short_replies(self):
        from jarvis.brain.planner import SYSTEM_INSTRUCTION

        self.assertIn("one short offer", SYSTEM_INSTRUCTION)
        self.assertIn('"the second one"', SYSTEM_INSTRUCTION)


class GeminiArgumentsTests(unittest.TestCase):
    """D145: Gemini's answer format allowed only "value" as a quick tool's argument, so whenever Gemini answered,
    web_search came with no query; and "open Om's chat" became a WhatsApp reply with invented words."""

    def test_every_quick_tool_argument_is_allowed(self):
        import jarvis.tools.chrome_bridge  # noqa: F401  (registers whatsapp_open_chat)
        from jarvis.brain.planner import PLAN_SCHEMA, plan_schema

        props = plan_schema()["properties"]["tools"]["items"]["properties"]["arguments"]["properties"]
        for key in ("value", "chat", "query", "limit"):
            self.assertIn(key, props)
        self.assertEqual(props["count"], {"type": "INTEGER"})  # actions keep their types
        self.assertEqual(set(PLAN_SCHEMA["properties"]["tools"]["items"]["properties"]["arguments"]["properties"]),
                         {"value"})  # the shared constant is not changed in place

    def test_a_lone_value_fills_the_only_argument(self):
        from jarvis.brain.planner import lone_value
        from jarvis.core.tools import run_tool

        self.assertEqual(lone_value({"value": "AI agents"}, {"query"}), {"query": "AI agents"})
        self.assertEqual(lone_value({"value": "x"}, ["a", "b"]), {"value": "x"})
        import jarvis.tools.chrome_bridge  # noqa: F401
        with patch("jarvis.tools.chrome_bridge.BRIDGE.call", return_value={"ok": True, "result": {"opened": True, "chat": "Om"}}):
            self.assertIn("Opened the WhatsApp chat with Om", run_tool("whatsapp_open_chat", {"value": "Om"}))

    def test_web_search_asked_as_a_tool_keeps_its_query(self):
        answer = json.dumps({"reply": "Searching.", "actions": [],
                             "tools": [{"name": "web_search", "arguments": {"value": "AI agent abilities"}}]})
        result = Planner([FakeProvider("gemini:lite", [answer])]).plan("search the web for AI agent abilities")
        self.assertEqual(result["actions"][0]["arguments"], {"query": "AI agent abilities"})

    def test_open_the_chat_never_becomes_a_message(self):
        import jarvis.tools.chrome_bridge  # noqa: F401

        reply = {"name": "whatsapp_reply", "arguments": {"chat": "Om Koltay", "text": "Hey, what's up?"}}
        answer = json.dumps({"reply": "Opening it.", "actions": [reply]})
        planner = Planner([FakeProvider("gemini:lite", [answer])])
        ran = []
        planner.run_tools = lambda tools: ran.extend(tools) or ["whatsapp_open_chat: Opened the WhatsApp chat with Om Koltay."]
        result = planner.plan("Can you open the Om Koltay chat?")
        self.assertEqual(ran, [{"name": "whatsapp_open_chat", "arguments": {"chat": "Om Koltay"}}])
        self.assertEqual(result["actions"], [])  # the second answer's invented reply is dropped too

    def test_a_real_send_request_is_left_alone(self):
        reply = {"name": "whatsapp_reply", "arguments": {"chat": "Om", "text": "I'll call at 9."}}
        answer = json.dumps({"reply": "I'll send Om: 'I'll call at 9.' Send it?", "actions": [reply]})
        result = Planner([FakeProvider("gemini:lite", [answer])]).plan("Open WhatsApp and tell Om I'll call at 9")
        self.assertEqual(result["actions"][0]["name"], "whatsapp_reply")


class OneVoiceTests(unittest.TestCase):
    """D149: the first answer was spoken, then the answer after the tools came from another model that did not know
    what was said: two different-sounding replies. The second now hears the first; and the full persona is back."""

    def test_the_answer_after_the_tools_knows_what_was_already_said(self):
        first = json.dumps({"reply": "Oh, you want the gossip. One sec.", "actions": [],
                            "tools": [{"name": "list_tabs", "arguments": {}}]})
        second = json.dumps({"reply": "Three tabs, all YouTube. Shocking.", "actions": []})
        messages = []

        class Recording(FakeProvider):
            def stream(self, history, message, on_chunk):
                messages.append(message)
                on_chunk([first, second][len(messages) - 1])

        planner = Planner([Recording("groq:fast")])
        planner.run_tools = lambda tools: ["list_tabs: 3 tabs"]
        result = planner.plan("what tabs do I have open")
        self.assertIn('You already said out loud: "Oh, you want the gossip. One sec."', messages[1])
        self.assertEqual(result["reply"], "Three tabs, all YouTube. Shocking.")

    def test_the_full_persona_is_back(self):
        from jarvis.brain.planner import SYSTEM_INSTRUCTION

        for words in ("quick comebacks", "Banter over a drink", "Sass is warm teasing", "Called it."):
            self.assertIn(words, SYSTEM_INSTRUCTION)


class ExtraBraceTests(unittest.TestCase):
    def test_an_extra_closing_brace_still_parses(self):  # D150: live, the raw JSON was shown and spoken
        text = '{"reply": "Switching to it.", "face": "neutral", "actions": [], "tools": []}}'
        self.assertEqual(parse_plan_text(text)["reply"], "Switching to it.")


class NoNewWhatsAppWindowTests(unittest.TestCase):
    def test_opening_whatsapp_as_a_website_switches_to_the_open_tab(self):  # D151: a new window meant a new login
        import jarvis.tools.chrome_bridge  # noqa: F401

        action = {"name": "open_chrome_profile", "arguments": {"url": "https://web.whatsapp.com"}}
        answer = json.dumps({"reply": "Opening WhatsApp.", "actions": [action]})
        planner = Planner([FakeProvider("groq:fast", [answer])])
        ran = []
        planner.run_tools = lambda tools: ran.extend(tools) or ["whatsapp_open_chat: WhatsApp Web is open and in front."]
        result = planner.plan("open Om Kolte's WhatsApp chat")
        self.assertEqual(ran, [{"name": "whatsapp_open_chat", "arguments": {}}])
        self.assertEqual(result["actions"], [])

    def test_open_whatsapp_on_my_phone_opens_the_phones_not_the_laptops(self):  # D165
        import jarvis.tools.phone_screen  # noqa: F401  (registers phone_whatsapp_open_chat)

        action = {"name": "open_app", "arguments": {"name": "WhatsApp"}}
        answer = json.dumps({"reply": "Opening WhatsApp on your phone.", "actions": [action]})
        planner = Planner([FakeProvider("groq:fast", [answer])])
        ran = []
        planner.run_tools = lambda tools: ran.extend(tools) or ["phone_whatsapp_open_chat: WhatsApp is open on your phone."]
        result = planner.plan("open WhatsApp on my phone")
        self.assertEqual(ran, [{"name": "phone_whatsapp_open_chat", "arguments": {}}])
        self.assertEqual(result["actions"], [])


class ToolNameAsAppTests(unittest.TestCase):
    def test_a_quick_tool_named_as_an_app_runs_as_the_tool(self):  # D163: live, "open_app: phone_status" asked for approval
        import jarvis.tools.phone  # noqa: F401

        action = {"name": "open_app", "arguments": {"name": "phone_status"}}
        answer = json.dumps({"reply": "Let me check where your phone is.", "actions": [action]})
        planner = Planner([FakeProvider("groq:fast", [answer])])
        ran = []
        planner.run_tools = lambda tools: ran.extend(tools) or ["phone_status: Your phone's battery is at 40 percent."]
        result = planner.plan("check my phone")
        self.assertEqual(ran, [{"name": "phone_status", "arguments": {}}])
        self.assertEqual(result["actions"], [])

    def test_a_real_app_is_still_opened(self):
        action = {"name": "open_app", "arguments": {"name": "notepad"}}
        answer = json.dumps({"reply": "Opening Notepad.", "actions": [action]})
        planner = Planner([FakeProvider("groq:fast", [answer])])
        planner.run_tools = lambda tools: self.fail("no tool should run for a real app")
        result = planner.plan("open notepad")
        self.assertEqual([a["name"] for a in result["actions"]], ["open_app"])


if __name__ == "__main__":
    unittest.main()
