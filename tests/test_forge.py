# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L43-52 class FakeBrain: Answers the forge's model calls from a script: the spec first, then eac…
# L55-308 class ForgeTests
# L75 --- wall 1 ---
# L104 --- walls 2 to 4 (wall 1 skipped on purpose, as a model's bad code would meet them) ---
# L157 --- the loop ---
# L276 --- installed skills ---
# ==== END FILE MAP ====
"""The skill forge (D126): the code checker, the sandbox, the learn-fix loop with a fake model, install and loading."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from jarvis.core import tools as tool_registry
from jarvis.tools import forge

GOOD = '''
import math


def run(number: str = "16") -> str:
    """The square root of a number, spoken."""
    try:
        value = float(number)
    except ValueError:
        return f"{number} isn't a number I can work with."
    if value < 0:
        return "Negative numbers have no real square root."
    return f"The square root of {number} is {math.sqrt(value):.2f}."
'''
SPEC = {"feasible": True, "name": "square_root", "description": "Says the square root of a number.",
        "parameters": {"number": "the number, e.g. 16"}, "domains": [], "approach": "math.sqrt",
        "tests": [{"args": {"number": "16"}, "expect": [{"kind": "contains", "value": "4.00"}]},
                  {"args": {"number": "banana"}, "expect": [{"kind": "regex", "value": "isn't|not"}]}]}


WORKS = {"works": True, "why": "it gives the square root"}


class FakeBrain:
    """Answers the forge's model calls from a script: the spec first, then each attempt's code."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.prompts = []

    def ask_json(self, system, prompt, max_tokens=2500):
        self.prompts.append(prompt)
        return self.answers.pop(0)


class ForgeTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"JARVIS_HOME": self.folder.name})
        self.env.start()
        self.saved = (forge.brain, forge.announce, forge.show, forge.offer, forge.withdraw, forge._job)
        self.offered, self.shown = [], []
        forge.announce = None
        forge.show = self.shown.append
        forge.offer = lambda approval: self.offered.append(approval) or True
        tool_registry.current_message = ""

    def tearDown(self):
        for name in list(forge._learned):
            tool_registry.TOOLS.pop(name, None)
        forge._learned.clear()
        forge.brain, forge.announce, forge.show, forge.offer, forge.withdraw, forge._job = self.saved
        self.env.stop()
        self.folder.cleanup()

    # --- wall 1 ---

    def test_a_clean_skill_passes_the_checker(self):
        self.assertEqual(forge.check_code(GOOD, {"number": ""}), [])

    def test_the_checker_refuses_every_way_out(self):
        cases = {
            "import os\ndef run():\n    return 'x'": "importing os",
            "def run():\n    return open('a').read()": "open is not allowed",
            "def run():\n    return getattr(1, 'real')": "getattr",
            "def run():\n    return str(().__class__)": "starting with _",
            "import typing\ndef run():\n    return str(typing.sys)": "'.sys'",
            "def run():\n    return '{0.__class__}'.format(1)": "'__'",
            "import math\nmath.sqrt(4)\ndef run():\n    return 'x'": "top level",
            "def run(x):\n    return x": "default",
            "def run(**kw):\n    return 'x'": "named arguments",
            "def helper():\n    return 1": "function called run",
            "from jarvis_skill import *\ndef run():\n    return 'x'": "import *",
            "def run(:\n": "Syntax error",
        }
        for code, reason in cases.items():
            problems = " ".join(forge.check_code(code))
            self.assertIn(reason, problems, code)

    def test_run_must_match_the_spec_arguments(self):
        problems = " ".join(forge.check_code("def run(city='x'):\n    return city", {"place": ""}))
        self.assertIn("must accept the argument 'place'", problems)
        self.assertIn("not in the spec", problems)

    # --- walls 2 to 4 (wall 1 skipped on purpose, as a model's bad code would meet them) ---

    def test_the_sandbox_runs_a_skill(self):
        answer = forge.run_sandboxed(GOOD, {"number": "9"})
        self.assertTrue(answer["ok"], answer)
        self.assertIn("3.00", answer["result"])

    def test_the_sandbox_stops_files_programs_and_the_network(self):
        walk = "import typing\nM = typing.sys.modules\n"
        cases = {
            walk + "def run():\n    return M['builtins'].open(r'" + __file__ + "').read()": "reading files",
            walk + "def run():\n    M['builtins'].open('x.txt', 'w')\n    return 'x'": "writing files",
            walk + "def run():\n    return str(M['os'].system('echo hi'))": "os.system",
            walk + "def run():\n    return str(M['os'].listdir('.'))": "os.listdir",
            walk + "def run():\n    return str(M['socket'].getaddrinfo('example.com', 443))": "connecting to example.com",
            "import subprocess\ndef run():\n    return 'x'": "importing subprocess",
            "def run():\n    return open('x').read()": "NameError",
            "from jarvis_skill import fetch_text\ndef run():\n    return fetch_text('https://example.com')": "not one of this skill's domains",
        }
        for code, reason in cases.items():
            answer = forge.run_sandboxed(code, {}, ["wikipedia.org"], timeout=20)
            self.assertFalse(answer["ok"], code)
            self.assertIn(reason, answer["error"], code)

    def test_times_convert_to_ist_inside_the_sandbox(self):
        # strptime imports _strptime on first use, and zoneinfo lists tzdata's folders: both must work in the sandbox.
        code = ('import datetime\nfrom zoneinfo import ZoneInfo\n\n\ndef run(when: str = "2026-12-04T01:47:00") -> str:\n'
                '    t = datetime.datetime.strptime(when, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc)\n'
                '    return t.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%I:%M %p IST")\n')
        self.assertEqual(forge.check_code(code, {"when": ""}), [])
        answer = forge.run_sandboxed(code)
        self.assertTrue(answer["ok"], answer)
        self.assertEqual(answer["result"], "07:17 AM IST")

    def test_no_secrets_reach_the_sandbox(self):
        code = "import typing\ndef run():\n    return ','.join(sorted(typing.sys.modules['os'].environ))"
        with patch.dict(os.environ, {"GROQ_API_KEY": "secret-value"}):
            answer = forge.run_sandboxed(code)
        self.assertTrue(answer["ok"], answer)
        self.assertNotIn("GROQ", answer["result"])

    def test_a_runaway_skill_is_stopped(self):
        answer = forge.run_sandboxed("def run():\n    while True:\n        pass", timeout=3)
        self.assertFalse(answer["ok"])
        self.assertIn("longer than 3 seconds", answer["error"])

    def test_tests_report_what_failed(self):
        passed, reports = forge.run_tests(GOOD, SPEC["tests"] + [
            {"args": {"number": "4"}, "expect": [{"kind": "contains", "value": "nine"}]}], [])
        self.assertFalse(passed)
        self.assertEqual([r["ok"] for r in reports], [True, True, False])
        self.assertIn("contain 'nine'", reports[2]["problem"])

    # --- the loop ---

    def _learn(self, brain, goal="learn how to do square roots"):
        forge.brain = brain
        job = forge.Job(goal)
        forge._job = job
        forge._forge(job)
        return job

    def test_it_fixes_its_own_mistakes_then_asks_to_install(self):
        unsafe = {"code": "def run(number='1'):\n    return open(number).read()"}
        wrong = {"code": "def run(number='1'):\n    return 'The answer is ' + number"}
        brain = FakeBrain(SPEC, unsafe, wrong, {"code": GOOD, "notes": "used math.sqrt"}, WORKS)
        job = self._learn(brain)
        self.assertEqual(job.stage, "review", job.events)
        self.assertEqual(job.attempt, 3)
        self.assertIn("open is not allowed", brain.prompts[2])  # attempt 2 was told why attempt 1 was refused
        self.assertIn("expected it to contain '4.00'", brain.prompts[3])  # attempt 3 saw the failed test
        self.assertEqual(len(self.offered), 1)
        self.assertIn("```python", self.shown[0])
        self.assertNotIn("square_root", tool_registry.TOOLS)  # nothing is installed before the owner's yes

        approval = self.offered[0]
        result = approval.run(approval.call)
        approval.finish("completed", [result])
        self.assertIn("Installed square_root", result)
        self.assertEqual(job.stage, "installed")
        self.assertIn("square_root", tool_registry.TOOLS)
        self.assertIn("5.00", tool_registry.run_tool("square_root", {"number": "25"}))

    def test_the_console_snapshot_tells_the_whole_story(self):
        # Workshop mode (D131) draws the code, each test's real answer, the judge's verdict and when it ended.
        job = self._learn(FakeBrain(SPEC, {"code": GOOD}, WORKS))
        snap = forge.snapshot()
        self.assertEqual(snap["stage"], "review")
        self.assertEqual(snap["code"], GOOD.strip())
        self.assertTrue(snap["verdict"]["ok"])
        self.assertIn("judge", [e["stage"] for e in snap["events"]])
        self.assertTrue(all(t["ok"] and t["result"] for t in snap["tests"]))
        self.assertIsNone(snap["ended"])
        self.assertEqual(snap["id"], f"{job.started:.3f}")
        json.dumps(snap)  # it travels to the page as JSON
        approval = self.offered[0]
        approval.finish("completed", [approval.run(approval.call)])
        self.assertIsNotNone(job.snapshot()["ended"])
        self.assertIn({"name": "square_root", "description": SPEC["description"][:160]}, forge.learned_list())

    def test_it_gives_up_after_the_last_attempt(self):
        wrong = {"code": "def run(number='1'):\n    return 'no idea'"}
        job = self._learn(FakeBrain(SPEC, *[wrong] * forge.MAX_ATTEMPTS))
        self.assertEqual(job.stage, "failed")
        self.assertEqual(self.offered, [])

    def test_a_job_it_cannot_do_is_declined(self):
        job = self._learn(FakeBrain({"feasible": False, "why_not": "That needs your bank login."}), "learn my balance")
        self.assertEqual(job.stage, "failed")
        self.assertIn("bank login", job.events[-1]["text"])

    def test_a_name_clash_with_a_builtin_tool_is_renamed(self):
        tool_registry.TOOLS["square_root"] = tool_registry.QuickTool("square_root", "built in", {}, lambda: "")
        try:
            job = self._learn(FakeBrain(SPEC, {"code": GOOD}, WORKS))
        finally:
            tool_registry.TOOLS.pop("square_root", None)
        self.assertEqual(job.spec["name"], "square_root_learned")

    def test_a_rate_limited_service_is_not_blamed_on_the_code(self):
        limited = [{"ok": False, "fetches": [{"url": "https://api.coingecko.com/x", "status": 429}]},
                   {"ok": True}]
        self.assertEqual(forge._blocked_by_service(limited), "api.coingecko.com (429)")
        self.assertEqual(forge._blocked_by_service([{"ok": False, "fetches": [{"url": "https://a.org", "status": 200}]}]), "")
        self.assertEqual(forge._blocked_by_service([{"ok": False}]), "")  # no fetch: the code's fault

        blocked = (False, limited)
        with patch.object(forge, "run_tests", return_value=blocked) as tests, patch.object(forge, "SERVICE_WAIT", 0):
            job = self._learn(FakeBrain(SPEC, {"code": GOOD}))
        self.assertEqual(tests.call_count, 2)  # the same code tested once more after the wait, never rewritten
        self.assertEqual(job.stage, "failed")
        self.assertIn("keeps turning me away", job.events[-1]["text"])

    def test_the_judge_catches_tests_bent_to_accept_failure(self):
        apology = "def run(number='1'):\n    return 'Sorry, the service had an error.'"
        bent = {"code": apology, "tests": [{"args": {"number": "16"}, "expect": [{"kind": "contains", "value": "Sorry"}]},
                                           {"args": {"number": "x"}, "expect": [{"kind": "contains", "value": "Sorry"}]}]}
        brain = FakeBrain(SPEC, bent, {"works": False, "why": "it only apologises for a normal number"},
                          {"code": GOOD}, WORKS)
        job = self._learn(brain)
        self.assertEqual(job.stage, "review")
        self.assertEqual(job.attempt, 2)
        self.assertIn("Sorry, the service had an error", brain.prompts[2])  # the judge saw the real answers
        self.assertIn("it only apologises for a normal number", brain.prompts[3])  # and the coder saw its reason

    def test_corrections_cannot_delete_the_checks(self):
        empty_tests = {"code": "def run(number='1'):\n    return 'x'", "tests": [{"args": {}}, {"args": {}, "expect": []}]}
        job = self._learn(FakeBrain(SPEC, empty_tests, {"code": GOOD}, WORKS))
        self.assertEqual(job.stage, "review")
        self.assertEqual(job.spec["tests"], SPEC["tests"])

    def test_the_sandbox_writes_down_every_fetch(self):
        code = "from jarvis_skill import fetch_text\ndef run():\n    try:\n        fetch_text('https://localhost.invalid/x')\n    except Exception:\n        return 'hidden'\n    return 'y'"
        answer = forge.run_sandboxed(code, {}, ["localhost.invalid"])
        self.assertEqual(answer["result"], "hidden")
        self.assertEqual(answer["fetches"][0]["url"], "https://localhost.invalid/x")
        self.assertIn("error", answer["fetches"][0])

    def test_every_model_call_knows_the_owner_wants_ist(self):
        systems = []

        class Recording(FakeBrain):
            def ask_json(self, system, prompt, max_tokens=2500):
                systems.append(system)
                return super().ask_json(system, prompt, max_tokens)

        self._learn(Recording(SPEC, {"code": GOOD}, WORKS))
        self.assertEqual(len(systems), 3)  # designer, coder, judge
        for system in systems:
            self.assertIn("IST", system)
            self.assertIn("Asia/Kolkata", system)

    # --- installed skills ---

    def test_changed_code_is_never_run_or_loaded(self):
        forge.install(forge._clean_spec(SPEC)[0], GOOD)
        path = forge.home() / "square_root.py"
        path.write_text(GOOD.replace("square root", "SQUARE ROOT"), encoding="utf-8")
        self.assertIn("changed after you approved", tool_registry.run_tool("square_root", {"number": "4"}))
        forge._learned.clear()
        tool_registry.TOOLS.pop("square_root", None)
        self.assertEqual(forge.load_installed(), [])

    def test_installed_skills_load_at_start(self):
        forge.install(forge._clean_spec(SPEC)[0], GOOD)
        manifest = json.loads((forge.home() / "square_root.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["sha256"], forge.sha256(GOOD))
        forge._learned.clear()
        tool_registry.TOOLS.pop("square_root", None)
        self.assertEqual(forge.load_installed(), ["square_root"])
        self.assertIn("square_root", forge.learned_skills())

    def test_forget_needs_the_owner_to_ask(self):
        forge.install(forge._clean_spec(SPEC)[0], GOOD)
        tool_registry.current_message = "what's the square root of 9"
        self.assertIn("Not removed", forge.forget_skill("square_root"))
        tool_registry.current_message = "forget the square root skill"
        self.assertEqual(forge.forget_skill("square_root"), "Forgot square_root.")
        self.assertNotIn("square_root", tool_registry.TOOLS)
        self.assertFalse(Path(forge.home() / "square_root.py").exists())

    def test_learning_starts_only_when_asked(self):
        forge.brain = FakeBrain()
        tool_registry.current_message = "the ISS is cool"
        self.assertIn("Not started", forge.learn_skill("where the ISS is"))


if __name__ == "__main__":
    unittest.main()
