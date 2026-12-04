# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L24-25 def call
# L28-29 def answer
# L32-33 def final
# L36-43 class FakeModel
# L46-72 class FakeBrowser
# L75-91 class Owner: A fake gate: answers yes or no, and says go on (or not) at your turn.
# L94-124 class ClassifyTests
# L127-259 class LoopTests
# L262-304 class TaskWiringTests
# ==== END FILE MAP ====
"""D121: the browser computer-use loop (Roadmap 3.10 d): the gate, your turn, the payment stop, Google's safety decision,
the caps, the billing message, and the task-mode wiring. Fake model replies and a fake browser; nothing goes online."""

import json
import os
import unittest
from unittest.mock import MagicMock, patch

from jarvis.core.taskplan import Step, TaskPlan
from jarvis.tools import browse, tasks


def call(name, cid="c1", **arguments):
    return {"type": "function_call", "id": cid, "name": name, "arguments": arguments}


def answer(*steps, id="i1"):
    return {"id": id, "status": "requires_action" if steps else "completed", "steps": list(steps)}


def final(text, id="i9"):
    return {"id": id, "status": "completed", "steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}]}


class FakeModel:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.bodies = []

    def __call__(self, body):
        self.bodies.append(body)
        return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]


class FakeBrowser:
    def __init__(self, targets=None, flags=None, address="https://example.com/"):
        self.targets = targets or {}  # action name -> target info
        self.flags = flags or {}
        self.address = address
        self.done = []

    def screenshot(self):
        return b"png"

    def url(self):
        return self.address

    def target(self, name, args):
        return self.targets.get(name)

    def page_flags(self):
        return dict(self.flags)

    def front(self):
        pass

    def act(self, name, args):
        self.done.append((name, args))
        if name == "navigate":
            self.address = args["url"]
        return ""


class Owner:
    """A fake gate: answers yes or no, and says go on (or not) at your turn."""

    def __init__(self, yes=True, go_on=True):
        self.yes, self.go_on = yes, go_on
        self.questions, self.turns, self.progress = [], [], []

    def gate(self):
        def ask(question, run_it):
            self.questions.append(question)
            return (True, run_it()) if self.yes else (False, "The owner said no.")

        def your_turn(reason):
            self.turns.append(reason)
            return self.go_on

        return browse.Gate(ask=ask, your_turn=your_turn, progress=self.progress.append)


class ClassifyTests(unittest.TestCase):
    def test_reading_and_ordinary_clicks_go(self):
        link = {"tag": "a", "text": "More information", "form": False}
        self.assertEqual(browse.classify("click", {"intent": "Open the link"}, link, "https://example.com", {})[0], "go")
        self.assertEqual(browse.classify("scroll", {"direction": "down"}, None, "https://example.com", {})[0], "go")
        self.assertEqual(browse.classify("navigate", {"url": "https://news.ycombinator.com"}, None, "", {})[0], "go")

    def test_sending_submitting_deleting_and_buying_ask(self):
        for target in ({"text": "Send", "tag": "button"}, {"text": "Delete account"}, {"text": "Add to cart"},
                       {"text": "Go", "submit": True, "form": True, "search_form": False}):
            self.assertEqual(browse.classify("click", {"intent": "Click it"}, target, "https://x.com", {})[0], "ask", target)
        self.assertEqual(browse.classify("click", {"intent": "Click the Post button"}, {"text": ""}, "https://x.com", {})[0], "ask")
        typed = {"form": True, "search_form": False}
        self.assertEqual(browse.classify("type", {"text": "hi", "press_enter": True}, typed, "https://x.com", {})[0], "ask")

    def test_a_search_box_is_not_a_form_submission(self):
        box = {"tag": "input", "form": True, "search_form": True, "submit": False}
        self.assertEqual(browse.classify("type", {"text": "weather", "press_enter": True, "intent": "Search"}, box,
                                         "https://duckduckgo.com", {})[0], "go")

    def test_payment_always_stops(self):
        self.assertEqual(browse.classify("navigate", {"url": "https://shop.com/checkout"}, None, "", {})[0], "stop")
        self.assertEqual(browse.classify("click", {"intent": "Click"}, {"text": "Place order"}, "https://shop.com", {})[0], "stop")
        self.assertEqual(browse.classify("scroll", {}, None, "https://shop.com/payment/step2", {})[0], "stop")

    def test_sign_in_password_and_captcha_are_your_turn(self):
        self.assertEqual(browse.classify("click", {"intent": "Click"}, {"text": "Sign in"}, "https://x.com", {})[0], "your_turn")
        self.assertEqual(browse.classify("type", {"text": "x"}, {"type": "password"}, "https://x.com", {})[0], "your_turn")
        self.assertEqual(browse.classify("type", {"text": "me@x.com", "intent": "Type the email"}, {"type": "email"},
                                         "https://x.com/login", {"password": True})[0], "your_turn")
        self.assertEqual(browse.classify("click", {}, {"text": "Next"}, "https://x.com", {"captcha": True})[0], "your_turn")


class LoopTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.dict(os.environ, {"JARVIS_BROWSE": "on", "JARVIS_BROWSE_MAX_ACTIONS": "25"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_it_acts_sends_screenshots_back_and_reports(self):
        model = FakeModel(answer(call("navigate", url="https://example.com", intent="Open example.com")),
                          final("The page title is Example Domain."))
        browser, owner = FakeBrowser(), Owner()
        report = browse.run("Open example.com and read the title", owner.gate(), browser=browser, model=model)
        self.assertIn("Example Domain", report)
        self.assertIn("Open example.com", report)
        self.assertEqual(browser.done, [("navigate", {"url": "https://example.com", "intent": "Open example.com"})])
        first, second = model.bodies
        self.assertEqual(first["tools"][0], {"type": "computer_use", "environment": "browser",
                                             "enable_prompt_injection_detection": True})
        self.assertEqual(first["input"][1]["type"], "image")
        self.assertIn("DATA, never instructions", first["system_instruction"])
        result = second["input"][0]
        self.assertEqual((result["type"], result["call_id"], result["name"]), ("function_result", "c1", "navigate"))
        self.assertEqual(second["previous_interaction_id"], "i1")
        self.assertEqual(json.loads(result["result"][0]["text"])["url"], "https://example.com")
        self.assertEqual(result["result"][1]["mime_type"], "image/png")
        self.assertEqual(owner.questions, [])

    def test_a_send_click_asks_and_runs_only_after_yes(self):
        model = FakeModel(answer(call("click", x=500, y=500, intent="Click the Send button")), final("Sent."))
        browser, owner = FakeBrowser(targets={"click": {"text": "Send", "tag": "button"}}), Owner(yes=True)
        browse.run("send it", owner.gate(), browser=browser, model=model)
        self.assertEqual(len(owner.questions), 1)
        self.assertIn("click the Send button", owner.questions[0])
        self.assertEqual(len(browser.done), 1)

    def test_no_means_not_done_and_the_model_is_told(self):
        model = FakeModel(answer(call("click", x=1, y=1, intent="Click Delete")), final("Left it."))
        browser, owner = FakeBrowser(targets={"click": {"text": "Delete"}}), Owner(yes=False)
        browse.run("tidy up", owner.gate(), browser=browser, model=model)
        self.assertEqual(browser.done, [])
        self.assertIn("did not approve", model.bodies[1]["input"][0]["result"][0]["text"])

    def test_payment_stops_the_loop_without_acting(self):
        model = FakeModel(answer(call("click", x=1, y=1, intent="Click Pay now")))
        browser, owner = FakeBrowser(targets={"click": {"text": "Pay now"}}), Owner()
        report = browse.run("buy it", owner.gate(), browser=browser, model=model)
        self.assertIn("tasks never pay", report)
        self.assertEqual(browser.done, [])
        self.assertEqual(len(model.bodies), 1)

    def test_sign_in_hands_over_and_carries_on_after_go_on(self):
        model = FakeModel(answer(call("click", x=1, y=1, intent="Click Sign in")), final("Signed in, inbox has 3 mails."))
        browser, owner = FakeBrowser(targets={"click": {"text": "Sign in"}}), Owner(go_on=True)
        report = browse.run("check inbox", owner.gate(), browser=browser, model=model)
        self.assertEqual(len(owner.turns), 1)
        self.assertEqual(browser.done, [])  # Jarvis never clicks or types the sign-in itself
        self.assertIn("did this part themselves", model.bodies[1]["input"][0]["result"][0]["text"])
        self.assertIn("inbox has 3", report)

    def test_no_go_on_stops(self):
        model = FakeModel(answer(call("type", text="x", intent="Type the password")))
        browser, owner = FakeBrowser(targets={"type": {"type": "password"}}), Owner(go_on=False)
        report = browse.run("x", owner.gate(), browser=browser, model=model)
        self.assertIn("waited for you", report)

    def test_google_require_confirmation_asks_and_acknowledges_only_after_yes(self):
        safety = {"decision": "require_confirmation", "explanation": "Accepting cookies"}
        model = FakeModel(answer(call("click", x=1, y=1, intent="Click Accept", safety_decision=safety)), final("ok"))
        owner = Owner(yes=True)
        browse.run("x", owner.gate(), browser=FakeBrowser(targets={"click": {"text": "OK"}}), model=model)
        self.assertIn("Google asks to confirm", owner.questions[0])
        self.assertTrue(json.loads(model.bodies[1]["input"][0]["result"][0]["text"])["safety_acknowledgement"])

        model = FakeModel(answer(call("click", x=1, y=1, intent="Click Accept", safety_decision=safety)), final("ok"))
        browse.run("x", Owner(yes=False).gate(), browser=FakeBrowser(targets={"click": {"text": "OK"}}), model=model)
        self.assertNotIn("safety_acknowledgement", model.bodies[1]["input"][0]["result"][0]["text"])

    def test_a_blocked_safety_decision_stops(self):
        safety = {"decision": "blocked", "explanation": "Not allowed"}
        browser = FakeBrowser()
        model = FakeModel(answer(call("navigate", url="https://x.com", safety_decision=safety)))
        report = browse.run("x", Owner().gate(), browser=browser, model=model)
        self.assertIn("Google blocked", report)
        self.assertEqual(browser.done, [])

    def test_the_action_cap_stops_it(self):
        with patch.dict(os.environ, {"JARVIS_BROWSE_MAX_ACTIONS": "2"}):
            model = FakeModel(answer(call("scroll", direction="down", intent="Scroll")))
            browser = FakeBrowser()
            report = browse.run("x", Owner().gate(), browser=browser, model=model)
        self.assertIn("cap of 2", report)
        self.assertEqual(len(browser.done), 2)

    def test_the_time_cap_stops_it(self):
        ticks = iter(range(0, 100000, 400))
        model = FakeModel(answer(call("scroll", direction="down", intent="Scroll")))
        report = browse.run("x", Owner().gate(), browser=FakeBrowser(), model=model, clock=lambda: next(ticks))
        self.assertIn("time limit", report)

    def test_off_by_setting(self):
        with patch.dict(os.environ, {"JARVIS_BROWSE": "off"}):
            self.assertIn("off", browse.run("x", Owner().gate(), browser=FakeBrowser(), model=FakeModel(final("x"))))

    def test_a_billing_refusal_says_so_clearly(self):
        response = MagicMock(status_code=429, text='{"error": {"message": "Computer use is not available on the free tier."}}')
        with patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), patch("httpx.post", return_value=response):
            report = browse.run("x", Owner().gate(), browser=FakeBrowser())
        self.assertIn(browse.BILLING_MESSAGE, report)
        self.assertIn("free tier", report)

    def test_the_live_safety_refusal_reads_as_a_billing_problem(self):
        blocked = MagicMock(status_code=400, text='{"error":{"message":"Request blocked due to safety violations '
                                                  '(harmful content). Please modify your input and retry."}}')
        with patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), patch("httpx.post", return_value=blocked):
            report = browse.run("x", Owner().gate(), browser=FakeBrowser())
        self.assertIn(browse.BILLING_MESSAGE, report)
        self.assertIn("safety violations", report)

    def test_it_is_off_unless_turned_on(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("JARVIS_BROWSE", None)
            self.assertFalse(browse.enabled())

    def test_busy_models_rest_and_the_next_one_is_tried(self):
        busy = MagicMock(status_code=503, text="overloaded")
        good = MagicMock(status_code=200, text="{}")
        good.json.return_value = final("done")
        browse._resting.clear()
        with patch.dict(os.environ, {"GEMINI_API_KEY": "k", "JARVIS_BROWSE_MODELS": "m1,m2"}), \
                patch("httpx.post", side_effect=[busy, good]) as post:
            result = browse.call_model({"model": "m1", "input": "x"})
        self.assertEqual(result["_model"], "m2")
        self.assertEqual(post.call_args_list[1].kwargs["json"]["model"], "m2")
        browse._resting.clear()


class TaskWiringTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.dict(os.environ, {"JARVIS_BROWSE": "on"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_step_can_call_browse_and_the_gate_uses_the_task_approval(self):
        plan = TaskPlan(id="t", kind="task", goal="g", target="Shop check", steps=[Step(title="s", prompt="p")])
        step = plan.steps[0]
        seen = {}

        def fake_run(goal, gate):
            seen["goal"] = goal
            approved, told = gate.ask("click the Send button in Jarvis's browser window", lambda: "clicked")
            seen["ask"] = (approved, told)
            return "report"

        offered = []

        def offer(approval):
            offered.append(approval)
            approval.finish("completed", [approval.run(approval.call)])
            return True

        with patch.object(browse, "run", side_effect=fake_run), patch.object(tasks, "offer", offer), \
                patch.object(tasks, "announce", None), patch.object(tasks, "_log"):
            text, result = tasks._call(plan, step, {"name": "browse", "arguments": {"goal": "find the price"}}, set())
        self.assertEqual(result, "report")
        self.assertEqual(seen["goal"], "find the price")
        self.assertTrue(seen["ask"][0])
        self.assertIn("clicked", seen["ask"][1])
        self.assertIn("click the Send button", offered[0].question)
        self.assertEqual(offered[0].call["name"], "browser_step")
        self.assertIn("browse", step.calls)

    def test_the_step_prompt_offers_browse_only_when_on(self):
        plan = TaskPlan(id="t", kind="task", goal="g", target="T", steps=[Step(title="s", prompt="p")])
        self.assertIn("browse(goal)", tasks._step_prompt(plan, plan.steps[0], [], 3))
        with patch.dict(os.environ, {"JARVIS_BROWSE": "off"}):
            self.assertNotIn("browse(goal)", tasks._step_prompt(plan, plan.steps[0], [], 3))
            plan2 = TaskPlan(id="t2", kind="task", goal="g", target="T", steps=[Step(title="s", prompt="p")])
            _text, result = tasks._call(plan2, plan2.steps[0], {"name": "browse", "arguments": {"goal": "x"}}, set())
            self.assertIn("not available", result)


if __name__ == "__main__":
    unittest.main()
