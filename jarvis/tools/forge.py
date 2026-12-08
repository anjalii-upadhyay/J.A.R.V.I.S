# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L132-137 def home
# L140-141 def sha256
# L144 --- wall 1: reading the code before it ever runs ---
# L146-216 def check_code: Why this code may not run, one short reason each; an empty list means i…
# L219 --- walls 2 to 4: running it ---
# L221-247 def run_sandboxed: Run the skill's run(**args) in its own sandboxed Python process. Never…
# L250-280 def _check_result: Which of a test's expectations the result breaks (plus the ones every s…
# L283-285 def _fetch_line
# L288-303 def _blocked_by_service: When every failed test failed because a web service turned the skill aw…
# L306-333 def run_tests: Every test in its own sandbox, in parallel. Returns (all passed, one re…
# L336 --- what the model is told ---
# L396-403 def _judge: An independent look at the answers (fresh context, no code): tests can…
# L406-412 def _spec_prompt
# L415-417 def _spec_text
# L420-438 def _failure_text
# L441-444 def _clean_domains
# L447-465 def _clean_spec: The model's spec, checked and trimmed; (None, reason) when it is unusab…
# L468 --- one learning job ---
# L470-511 class Job: One skill being learned. `events` is the forge's story so far (for the…
#   L473-486 __init__
#   L488-498 log
#   L500-511 snapshot: What the console's workshop mode (D131) draws: the code as it stands, e…
# L521-531 def owner_context: Who the skills are for (the owner lives in India): the designer, the co…
# L534-537 def _ask
# L540-616 def _forge
# L619 --- review and install ---
# L621-646 class InstallApproval: The finished skill waiting for the owner's yes, shown through the same…
#   L624-634 __init__
#   L636-637 run
#   L639-646 finish
# L649-668 def _offer_install
# L671-672 def _code_path
# L675-676 def _manifest_path
# L679-688 def _manifest
# L691-702 def install: Save an approved skill and register it at once. The code must still pas…
# L705-715 def _register
# L722-736 def use: Run an installed skill in the sandbox, only if its code is still exactl…
# L739-755 def load_installed: At start-up: register every learned skill whose code still matches its…
# L758-760 def learned_list: The installed skills, for the console's Protocols panel (D131).
# L763-766 def snapshot: The learning job for the console, or None.
# L769 --- the quick tools ---
# L771-773 def _asked
# L784-804 def learn_skill
# L808-816 def learning_status
# L820-829 def stop_learning
# L833-842 def learned_skills
# L846-853 def show_skill_code
# L857-872 def forget_skill
# ==== END FILE MAP ====
"""The skill forge (D126): Jarvis teaches himself new skills.

"Jarvis, learn how to tell me where the ISS is." The forge then works in the background while the owner keeps talking:

1. **Design**: the model writes a spec: a tool name, what it is for, its arguments, the web domains it needs (free,
   keyless public APIs only) and 2 to 4 tests whose checks hold for any live data.
2. **Write**: the model writes one Python function, `run(...)`, that returns a short answer to be spoken.
3. **Check** (wall 1): `check_code` reads the code's syntax tree and refuses anything outside a short list of safe
   modules, any name or attribute starting with "_", open/eval/exec/getattr and friends, and module-walking attributes
   (`typing.sys`, `.modules`, `.environ`...).
4. **Test**: every test runs in the sandbox (jarvis/tools/forge_sandbox.py: its own process, trimmed builtins, an
   audit hook that stops files, programs and every network address but the declared domains, no secrets, a time
   limit), in parallel.
5. **Fix**: what failed (the checker's reasons, the exception and its line, what the code printed, the failed checks)
   goes back to the model, which rewrites the code; at most MAX_ATTEMPTS rounds.
6. **Review**: the passing code is shown in the chat and offered like any plan ("install it?"); nothing is installed
   without the owner's yes.
7. **Install**: the code and a manifest (with the code's SHA-256 as approved) go to ~/.jarvis/learned/, and the new
   quick tool is registered at once, with no restart. Every later use runs in the sandbox again. At start-up, a skill
   whose code no longer matches the approved hash is not loaded.

Learned skills can only look things up: GET requests to their own domains, nothing else.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from typing import Any, Callable

from jarvis.core import tools as tool_registry
from jarvis.core.tools import QuickTool, quick_tool

SANDBOX = Path(__file__).with_name("forge_sandbox.py")
MAX_ATTEMPTS = int(os.getenv("JARVIS_FORGE_ATTEMPTS", "4"))
TEST_TIMEOUT = 20.0
RUN_TIMEOUT = 20.0
SERVICE_WAIT = float(os.getenv("JARVIS_FORGE_SERVICE_WAIT", "30"))  # a rate-limited service gets this long once
MAX_CODE_CHARS = 12000
MAX_RESULT_CHARS = 1500
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Wired by the server (like tasks.py): the model, alerts, the chat, and the approval card.
brain = None
announce: Callable[[dict], None] | None = None
show: Callable[[str], None] | None = None
offer: Callable[[Any], bool] | None = None
withdraw: Callable[[Any], None] | None = None

ALLOWED_MODULES = frozenset({
    "base64", "bisect", "calendar", "collections", "csv", "dataclasses", "datetime", "decimal", "difflib", "enum",
    "fractions", "functools", "hashlib", "heapq", "html", "itertools", "json", "math", "operator", "random", "re",
    "statistics", "string", "textwrap", "time", "typing", "unicodedata", "urllib.parse", "xml.etree.ElementTree",
    "zoneinfo", "jarvis_skill",
})
BANNED_NAMES = frozenset({
    "eval", "exec", "compile", "open", "globals", "locals", "vars", "getattr", "setattr", "delattr", "input",
    "breakpoint", "help", "exit", "quit", "memoryview",
})
# Attributes that walk from a harmless module or object to a dangerous one (typing.sys.modules['os'], a frame's
# globals). Anything starting with "_" is refused as well.
BANNED_ATTRIBUTES = frozenset({
    "sys", "os", "modules", "builtins", "environ", "system", "popen", "subprocess", "f_globals", "f_locals",
    "f_back", "f_builtins", "gi_frame", "gi_code", "cr_frame", "ag_frame", "tb_frame", "tb_next", "mro",
    "format_map", "importlib", "socket", "ssl",
})
_NAME = re.compile(r"^[a-z][a-z0-9_]{2,40}$")
_DOMAIN = re.compile(r"^(?=.{4,100}$)([a-z0-9-]+\.)+[a-z]{2,}$")


def home() -> Path:
    from jarvis.core import store

    path = store.home() / "learned"
    path.mkdir(parents=True, exist_ok=True)
    return path


def sha256(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


# --- wall 1: reading the code before it ever runs ---------------------------------------------------------------

def check_code(code: str, parameters: dict[str, str] | None = None) -> list[str]:
    """Why this code may not run, one short reason each; an empty list means it passed. `parameters` are the
    arguments the spec promised: run() must take each of them, all with defaults, and nothing else."""
    if not isinstance(code, str) or not code.strip():
        return ["There is no code."]
    if len(code) > MAX_CODE_CHARS:
        return [f"The code is too long ({len(code)} characters; at most {MAX_CODE_CHARS})."]
    try:
        tree = ast.parse(code)
    except SyntaxError as error:
        return [f"Syntax error on line {error.lineno}: {error.msg}."]
    problems: list[str] = []

    def bad(node: ast.AST, text: str) -> None:
        line = getattr(node, "lineno", "?")
        problems.append(f"Line {line}: {text}")

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in ALLOWED_MODULES:
                    bad(node, f"importing {alias.name} is not allowed (allowed: {', '.join(sorted(ALLOWED_MODULES))}).")
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level or not (module in ALLOWED_MODULES
                                  or all(f"{module}.{a.name}" in ALLOWED_MODULES for a in node.names)):
                bad(node, f"importing from {module or 'a relative module'} is not allowed.")
            for alias in node.names:
                if alias.name == "*" or alias.name.startswith("_"):
                    bad(node, f"'from {module} import {alias.name}' is not allowed.")
        elif isinstance(node, ast.Name):
            if node.id in BANNED_NAMES:
                bad(node, f"{node.id} is not allowed in a skill.")
            elif node.id.startswith("__"):
                bad(node, f"names like {node.id} are not allowed.")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                bad(node, f"'.{node.attr}': attributes starting with _ are not allowed.")
            elif node.attr in BANNED_ATTRIBUTES:
                bad(node, f"'.{node.attr}' is not allowed in a skill.")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and "__" in node.value:
            bad(node, "text containing '__' is not allowed (it can reach Python's internals through format()).")
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            bad(node, "global and nonlocal are not needed in a skill.")
        elif isinstance(node, (ast.AsyncFunctionDef, ast.Await, ast.Yield, ast.YieldFrom)):
            bad(node, "run() must be a plain function (no async, no generators).")
    if problems:
        return problems[:12]

    runs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run"]
    if not runs:
        return ["There must be a top-level function called run()."]
    for node in tree.body:
        if not isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef, ast.Assign,
                                 ast.AnnAssign)) and not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
            bad(node, "only imports, constants, functions and classes may be at the top level (no code that runs on load).")
    run = runs[-1]
    arguments = run.args
    if arguments.vararg or arguments.kwarg or arguments.posonlyargs:
        bad(run, "run() takes only named arguments (no *args or **kwargs).")
    names = [a.arg for a in arguments.args + arguments.kwonlyargs]
    defaults = len(arguments.defaults) + sum(d is not None for d in arguments.kw_defaults)
    if defaults < len(names):
        bad(run, "every argument of run() needs a default value, so the skill works when the owner leaves it out.")
    if parameters is not None:
        promised = set(parameters)
        for name in sorted(promised - set(names)):
            bad(run, f"run() must accept the argument {name!r} from the spec.")
        for name in sorted(set(names) - promised):
            bad(run, f"run() takes {name!r}, which is not in the spec ({', '.join(sorted(promised)) or 'none'}).")
    return problems[:12]


# --- walls 2 to 4: running it -------------------------------------------------------------------------------------

def run_sandboxed(code: str, args: dict | None = None, domains: list[str] | tuple[str, ...] = (),
                  timeout: float = RUN_TIMEOUT) -> dict:
    """Run the skill's run(**args) in its own sandboxed Python process. Never raises: {"ok", "result" | "error", ...}."""
    request = json.dumps({"code": code, "args": args or {}, "domains": list(domains)})
    with tempfile.TemporaryDirectory(prefix="jarvis-skill-") as folder:
        # No secrets go in: only what Windows needs to start Python and open sockets.
        env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "NUMBER_OF_PROCESSORS",
                                                 "PROCESSOR_ARCHITECTURE") if key in os.environ}
        env.update(TEMP=folder, TMP=folder, PYTHONIOENCODING="utf-8")
        started = time.monotonic()
        try:
            done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(SANDBOX)], input=request,
                                  capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                                  cwd=folder, env=env, creationflags=_NO_WINDOW)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"It took longer than {timeout:.0f} seconds and was stopped.", "trace": "",
                    "printed": "", "seconds": round(time.monotonic() - started, 2)}
        except OSError as error:
            return {"ok": False, "error": f"The sandbox could not start: {error}", "trace": "", "printed": ""}
    try:
        answer = json.loads((done.stdout or "").strip().splitlines()[-1])
        if isinstance(answer, dict):
            return answer
    except (ValueError, IndexError):
        pass
    return {"ok": False, "error": f"The sandbox gave no answer: {(done.stderr or done.stdout or '')[-300:]}",
            "trace": "", "printed": ""}


def _check_result(result: str, expect: list) -> list[str]:
    """Which of a test's expectations the result breaks (plus the ones every skill must meet)."""
    failed = []
    if not result.strip():
        failed.append("the answer was empty")
    if len(result) > MAX_RESULT_CHARS:
        failed.append(f"the answer is {len(result)} characters; it is spoken, so keep it under {MAX_RESULT_CHARS}")
    if "Traceback" in result:
        failed.append("the answer contains a Python traceback; return a short human sentence instead")
    for check in expect if isinstance(expect, list) else []:
        if not isinstance(check, dict):
            continue
        kind, value = str(check.get("kind", "")), check.get("value")
        text = str(value)
        if kind == "contains" and text.lower() not in result.lower():
            failed.append(f"expected it to contain {text!r}")
        elif kind == "not_contains" and text.lower() in result.lower():
            failed.append(f"expected it not to contain {text!r}")
        elif kind == "regex":
            try:
                if not re.search(text, result, re.I | re.S):
                    failed.append(f"expected it to match /{text}/")
            except re.error:
                pass  # a broken check is the test's fault, not the code's
        elif kind == "max_chars":
            try:
                if len(result) > int(value):
                    failed.append(f"expected at most {int(value)} characters, got {len(result)}")
            except (TypeError, ValueError):
                pass
    return failed


def _fetch_line(fetch: dict) -> str:
    outcome = fetch.get("status") or fetch.get("error") or "no answer"
    return f"GET {fetch.get('url', '')[:140]} -> {outcome} ({fetch.get('ms', 0)} ms, {fetch.get('bytes', 0)} bytes)"


def _blocked_by_service(reports: list[dict]) -> str:
    """When every failed test failed because a web service turned the skill away (rate limit, server error,
    unreachable), the code may well be right: the service's name and its answer. "" when the code is to blame."""
    failed = [r for r in reports if not r.get("ok")]
    reasons = []
    for report in failed:
        bad = [f for f in report.get("fetches") or []
               if f.get("error") or f.get("status") in (408, 425, 429) or (f.get("status") or 0) >= 500]
        if not bad:
            return ""
        reasons.append(bad[-1])
    if not reasons:
        return ""
    last = reasons[-1]
    host = urlsplit(last.get("url", "")).hostname or "the service"
    return f"{host} ({last.get('status') or last.get('error')})"


def run_tests(code: str, tests: list[dict], domains: list[str]) -> tuple[bool, list[dict]]:
    """Every test in its own sandbox, in parallel. Returns (all passed, one report per test)."""
    tests = [t for t in tests if isinstance(t, dict)][:4]

    def one(test: dict) -> dict:
        args = test.get("args") if isinstance(test.get("args"), dict) else {}
        answer = run_sandboxed(code, args, domains, TEST_TIMEOUT)
        report = {"args": args, "ok": False, "seconds": answer.get("seconds")}
        if not answer.get("ok"):
            report["problem"] = f"it crashed: {answer.get('error')}"
            report["trace"] = answer.get("trace", "")
        else:
            report["result"] = answer["result"]
            failed = _check_result(answer["result"], test.get("expect") or [])
            report["ok"] = not failed
            if failed:
                report["problem"] = "; ".join(failed)
        if answer.get("printed"):
            report["printed"] = answer["printed"][-600:]
        if answer.get("fetches"):
            report["fetches"] = answer["fetches"]
        return report

    if not tests:
        return False, [{"args": {}, "ok": False, "problem": "there are no tests"}]
    with ThreadPoolExecutor(max_workers=len(tests)) as pool:
        reports = list(pool.map(one, tests))
    return all(r["ok"] for r in reports), reports


# --- what the model is told ---------------------------------------------------------------------------------------

SPEC_SYSTEM = """You design a new skill for Jarvis, a personal voice assistant. A skill is ONE small Python function that
looks something up on the internet (or works something out) and returns a short answer that Jarvis speaks. It can only
GET web addresses on the domains it declares; it cannot log in, use passwords or API keys, read or write files, open
programs, or change anything anywhere.

Answer with JSON only:
{"feasible": true or false,
 "why_not": "only when not feasible: one short sentence to say to the owner",
 "name": "snake_case tool name, 2 to 4 words, e.g. iss_location",
 "description": "one sentence: what it tells the owner and when to use it (the assistant reads this to choose it)",
 "parameters": {"argument_name": "short description with an example"},
 "domains": ["api.example.org"],
 "approach": "2 to 4 sentences: which endpoint(s), which fields, how the answer is worded",
 "tests": [{"args": {...}, "expect": [{"kind": "contains" | "not_contains" | "regex" | "max_chars", "value": ...}]}]}

Rules:
- 0 to 4 parameters, every one optional with a sensible default.
- 1 to 3 domains of free public APIs that need no key and no sign-up, e.g. api.open-meteo.com, wttr.in,
  api.coingecko.com, en.wikipedia.org, api.frankfurter.app, api.github.com, hacker-news.firebaseio.com,
  api.open-notify.org, api.sunrise-sunset.org, api.dictionaryapi.dev, official-joke-api.appspot.com. [] if no internet is needed.
- 2 to 4 tests. Their checks must hold for ANY live data: a regex for "a number followed by a unit", a word that is
  always in the answer, a length limit; never today's exact value. Include one test with an odd input (an unknown
  place, an empty value) that expects a polite sentence, not a crash: check it loosely (a regex like
  "couldn't|could not|not find|unknown|no "), never an exact sentence.
- Build exactly what was asked, the simplest way: no extra modes or options the owner didn't ask for. Prefer one API
  that gives everything; use two only when one can't.
- Not feasible: anything that needs a login, a key, the owner's private accounts or files, or changing something."""

CODE_SYSTEM = """You write the Python code of one Jarvis skill. Return JSON only:
{"code": "the whole module", "notes": "one short line: what you did or changed"}
The tests prove the skill works: never write code or change a test so that an apology or an error message counts
as a pass. If something fails, read the network lines in the report: they show what really happened.
Only if the code needs a web domain the spec does not list, add "domains": [the full list, at most 3 hosts].

The module:
- defines `def run(<the spec's parameters, each with a default>) -> str`, which returns ONE short spoken answer
  (1 to 3 sentences, plain words, no markdown, no lists, at most 400 characters);
- never raises: catch errors (including SkillError) and return a short sentence saying what went wrong;
- reaches the internet only through `from jarvis_skill import fetch_json, fetch_text, SkillError`:
  fetch_json(url, params=None, headers=None) -> parsed JSON; fetch_text(url, params=None, headers=None) -> str.
  Only https addresses on the spec's domains work. GET only.
- may import only: base64 bisect calendar collections csv dataclasses datetime decimal difflib enum fractions functools
  hashlib heapq html itertools json math operator random re statistics string textwrap time typing unicodedata
  urllib.parse xml.etree.ElementTree zoneinfo jarvis_skill;
- must not use: open eval exec compile getattr setattr globals locals vars input, any name or attribute starting with
  "_", text containing "__", global/nonlocal, async, generators, print-based answers, or code that runs at import time
  (only imports, constants, functions and classes at the top level).
Keep it small and readable: good names, a short docstring on run()."""


JUDGE_SYSTEM = """You check a new skill for a voice assistant before the owner is asked to install it. You see what
the owner asked for, and what the skill really answered in tests run just now with live data, with its network calls.
Decide whether it really does the job. For a normal input, an answer that apologises, reports an error, or leaves out
what was asked for means it does NOT work, even if the tests passed. For an input that is meant to be odd (an unknown
place, an empty value), a polite "couldn't find" is right.
Answer with JSON only: {"works": true or false, "why": "one short sentence; when it doesn't work, what is wrong"}"""


def _judge(job: Job) -> tuple[bool, str]:
    """An independent look at the answers (fresh context, no code): tests can be bent; the answers can't hide."""
    lines = [f"The owner asked: {job.goal}", f"The skill: {job.spec['name']}: {job.spec['description']}", "Test answers:"]
    for report in job.reports:
        lines.append(f"- input {json.dumps(report['args'], ensure_ascii=False)}: {report.get('result', '')[:400]!r}")
        lines += [f"    network: {_fetch_line(f)}" for f in report.get("fetches") or []]
    verdict = _ask(JUDGE_SYSTEM, "\n".join(lines), 600)
    return verdict.get("works") is True, str(verdict.get("why", ""))[:300]


def _spec_prompt(goal: str, existing: dict | None) -> str:
    prompt = f"The owner asked: {goal}"
    if existing:
        prompt += ("\n\nThis changes an existing learned skill; keep its name unless the job really changed.\n"
                   f"Its spec: {json.dumps({k: existing.get(k) for k in ('name', 'description', 'parameters', 'domains', 'tests')})}\n"
                   f"Its code:\n{existing.get('code', '')}")
    return prompt


def _spec_text(spec: dict) -> str:
    return json.dumps({k: spec[k] for k in ("name", "description", "parameters", "domains", "approach", "tests")},
                      ensure_ascii=False, indent=1)


def _failure_text(code: str, problems: list[str], reports: list[dict]) -> str:
    lines = [f"Your last code:\n{code}\n", "It did not pass:"]
    lines += [f"- {p}" for p in problems]
    for n, report in enumerate(reports, 1):
        if report.get("ok"):
            lines.append(f"- test {n} {json.dumps(report['args'])}: passed")
            continue
        lines.append(f"- test {n} {json.dumps(report['args'])}: {report.get('problem')}")
        if report.get("result"):
            lines.append(f"  its answer was: {report['result'][:300]!r}")
        if report.get("trace"):
            lines.append(f"  where: {report['trace'][-500:]}")
        if report.get("printed"):
            lines.append(f"  it printed: {report['printed'][-300:]}")
        for fetch in report.get("fetches") or []:  # the real network story, even when the code hid the error
            lines.append(f"  network: {_fetch_line(fetch)}")
    lines.append("Fix the code. If a test's check itself is impossible for live data, say so in notes and add "
                 "\"tests\": [the corrected tests] to your JSON (keep at least 2).")
    return "\n".join(lines)


def _clean_domains(raw) -> list[str]:
    domains = [str(d).lower().strip().removeprefix("https://").removeprefix("http://").split("/")[0]
               for d in (raw if isinstance(raw, list) else []) if isinstance(d, str)]
    return [d for d in dict.fromkeys(domains) if _DOMAIN.match(d)][:3]


def _clean_spec(raw: dict) -> tuple[dict | None, str]:
    """The model's spec, checked and trimmed; (None, reason) when it is unusable or not feasible."""
    if not isinstance(raw, dict):
        return None, "I couldn't work out a design for that."
    if raw.get("feasible") is False:
        return None, str(raw.get("why_not") or "That isn't something a look-up skill can do.")[:300]
    name = re.sub(r"[^a-z0-9_]", "_", str(raw.get("name", "")).strip().lower()).strip("_")
    if not _NAME.match(name):
        return None, f"The design had no usable name ({raw.get('name')!r})."
    parameters = raw.get("parameters") if isinstance(raw.get("parameters"), dict) else {}
    parameters = {re.sub(r"\W", "_", str(k)).lower()[:30]: str(v)[:120] for k, v in list(parameters.items())[:4]
                  if str(k).strip() and not str(k).startswith("_")}
    domains = _clean_domains(raw.get("domains"))
    tests = [t for t in raw.get("tests") or [] if isinstance(t, dict)][:4]
    if len(tests) < 2:
        return None, "The design came without enough tests."
    return {"name": name, "description": str(raw.get("description", ""))[:240] or name.replace("_", " "),
            "parameters": parameters, "domains": domains, "approach": str(raw.get("approach", ""))[:600],
            "tests": tests}, ""


# --- one learning job ---------------------------------------------------------------------------------------------

class Job:
    """One skill being learned. `events` is the forge's story so far (for the status tool and the console)."""

    def __init__(self, goal: str, improve: str = ""):
        self.goal = goal
        self.improve = improve
        self.spec: dict = {}
        self.code = ""
        self.stage = "design"  # design, write, check, test, fix, judge, review, installed, failed, stopped
        self.attempt = 0
        self.verdict: dict | None = None  # the judge's last word: {"ok": bool, "text": str}
        self.ended: float | None = None  # when it was installed, failed or stopped (the console steps back after)
        self.events: list[dict] = []
        self.reports: list[dict] = []
        self.started = time.time()
        self.stopped = threading.Event()
        self.approval: InstallApproval | None = None

    def log(self, stage: str, text: str, say: bool = False) -> None:
        self.stage = stage
        if stage in ("installed", "failed", "stopped"):
            self.ended = time.time()
        self.events.append({"stage": stage, "text": text, "at": time.time(), "attempt": self.attempt})
        print(f"Jarvis forge [{stage}]: {text}")
        if announce is not None and say:
            try:
                announce({"kind": "task", "title": "Learning a skill", "text": text, "push": False})
            except Exception as error:
                print(f"Jarvis forge: could not announce ({error}).")

    def snapshot(self) -> dict:
        """What the console's workshop mode (D131) draws: the code as it stands, each test's real answer, every
        fetch the sandbox made (refused ones too) and the judge's verdict."""
        fetches = [{"url": str(f.get("url", ""))[:200], "status": f.get("status"), "error": str(f.get("error") or "")[:80]}
                   for r in self.reports for f in r.get("fetches") or []][:8]
        return {"id": f"{self.started:.3f}", "goal": self.goal, "name": self.spec.get("name", ""), "stage": self.stage,
                "attempt": self.attempt, "max_attempts": MAX_ATTEMPTS, "events": self.events[-12:],
                "domains": self.spec.get("domains", []), "started": self.started, "ended": self.ended,
                "tests": [{"args": r.get("args"), "ok": r.get("ok"), "problem": str(r.get("problem", ""))[:200],
                           "result": str(r.get("result", ""))[:240]} for r in self.reports],
                "fetches": fetches, "verdict": self.verdict, "zone": "IST" if OWNER_ZONE == "Asia/Kolkata" else OWNER_ZONE, "code": self.code[:12000],
                "lines": self.code.count("\n") + 1 if self.code else 0}


_lock = threading.Lock()
_job: Job | None = None


OWNER_ZONE = os.getenv("JARVIS_TIMEZONE", "Asia/Kolkata")


def owner_context() -> str:
    """Who the skills are for (the owner lives in India): the designer, the coder and the judge all read it, so a
    learned skill speaks times in IST and money in rupees unless the owner asks otherwise."""
    if OWNER_ZONE == "Asia/Kolkata":
        zone, label, money = "Asia/Kolkata", "IST", "Indian rupees (₹)"
    else:
        zone, label, money = OWNER_ZONE, OWNER_ZONE, "the owner's currency"
    return (f"\n\nThe owner: lives in India. Every time the skill says is in {label} (zoneinfo '{zone}', e.g. "
            f"'7:12 AM {label}'), converted from whatever the source gives, even for places elsewhere, unless the owner "
            f"asks for another place's local time. Money is in {money} unless they ask for another currency. Dates "
            "are spoken day first ('4 December').")


def _ask(system: str, prompt: str, max_tokens: int) -> dict:
    if brain is None:
        raise RuntimeError("the language model isn't connected")
    return brain.ask_json(system + owner_context(), prompt, max_tokens)


def _forge(job: Job) -> None:
    try:
        existing = _manifest(job.improve) if job.improve else None
        if existing:
            existing["code"] = _code_path(existing["name"]).read_text(encoding="utf-8")
        spec, why = _clean_spec(_ask(SPEC_SYSTEM, _spec_prompt(job.goal, existing), 2500))
        if spec is None:
            job.log("failed", f"I can't learn that one: {why}", say=True)
            return
        builtin = spec["name"] in tool_registry.TOOLS and _manifest(spec["name"]) is None
        if builtin:
            spec["name"] = f"{spec['name']}_learned"
        job.spec = spec
        designed = [dict(t) for t in spec["tests"]]  # the designer's tests, before any coder's corrections
        reach = ", ".join(spec["domains"]) or "no internet"
        job.log("write", f"Designed {spec['name']}: {spec['description']} It will use {reach}. Writing the code.", say=True)
        prompt = f"The spec:\n{_spec_text(spec)}"
        if existing:
            prompt += f"\n\nThe current code, to change rather than start over:\n{existing['code']}"
        for job.attempt in range(1, MAX_ATTEMPTS + 1):
            if job.stopped.is_set():
                job.log("stopped", "Stopped learning, as you asked.")
                return
            answer = _ask(CODE_SYSTEM, prompt, 5000)
            job.code = str(answer.get("code", "")).strip()
            domains = _clean_domains(answer.get("domains")) if isinstance(answer.get("domains"), list) else []
            if domains and domains != spec["domains"]:  # the owner sees the final list on the approval card
                added = ", ".join(d for d in domains if d not in spec["domains"]) or "none"
                spec["domains"] = domains
                job.log("fix", f"It needs another web address; the skill may now read from {', '.join(domains)} (new: {added}).")
            # A corrected test must still check something: the model may fix an impossible check, not delete checks
            # until anything passes.
            corrected = [t for t in answer.get("tests") or [] if isinstance(t, dict) and t.get("expect")]
            if len(corrected) >= 2 and isinstance(answer.get("tests"), list):
                spec["tests"] = corrected[:4]
                job.log("fix", f"Corrected the tests: {str(answer.get('notes', ''))[:160]}")
            job.log("check", f"Attempt {job.attempt}: {job.code.count(chr(10)) + 1} lines. Checking the code.")
            problems = check_code(job.code, spec["parameters"])
            job.reports = []
            if not problems:
                job.log("test", f"Attempt {job.attempt}: the code is clean; running {len(spec['tests'])} tests in the sandbox.")
                passed, job.reports = run_tests(job.code, spec["tests"], spec["domains"])
                service = "" if passed else _blocked_by_service(job.reports)
                if service:  # their side, not the code: wait once and run the same code again
                    job.log("test", f"{service} turned me away, not my code's fault. Waiting {SERVICE_WAIT:.0f} s, "
                                    "then the same tests again.")
                    if job.stopped.wait(SERVICE_WAIT):
                        job.log("stopped", "Stopped learning, as you asked.")
                        return
                    passed, job.reports = run_tests(job.code, spec["tests"], spec["domains"])
                    service = "" if passed else _blocked_by_service(job.reports)
                    if service:
                        job.log("failed", f"{service.split(' ')[0]} keeps turning me away ({service.split(' ', 1)[-1]}), "
                                          "so I can't test the skill now. The code looks right; ask me again in a "
                                          "few minutes.", say=True)
                        return
                if passed:
                    job.log("judge", "Every test passed; a second model is reading the real answers.")
                    works, why = _judge(job)
                    job.verdict = {"ok": works, "text": (why or ("it does the job" if works else "it doesn't do the job"))[:300]}
                    if works:
                        job.log("judge", f"A second look at the real answers agrees: {why or 'it does the job'}")
                        _offer_install(job)
                        return
                    problems = [f"The tests passed, but a reviewer read the real answers and says it does not do "
                                f"the job: {why}"]
                    if spec["tests"] != designed:  # tests bent to pass don't survive a failed review
                        spec["tests"] = [dict(t) for t in designed]
                        problems.append("Your test corrections were undone; the original tests apply again.")
            failed = problems or [f"test {n}: {r.get('problem')}" for n, r in enumerate(job.reports, 1) if not r["ok"]]
            if job.attempt < MAX_ATTEMPTS:
                job.log("fix", f"Attempt {job.attempt} failed ({failed[0][:140]}). Fixing it.", say=job.attempt == 1)
            prompt = f"The spec:\n{_spec_text(spec)}\n\n{_failure_text(job.code, problems, job.reports)}"
        job.log("failed", f"I couldn't get {spec['name']} working after {MAX_ATTEMPTS} tries. Last problem: "
                          f"{failed[0][:200]}", say=True)
    except Exception as error:  # the forge failing must never touch the rest of Jarvis
        job.log("failed", f"Learning stopped: {str(error)[:200]}", say=True)


# --- review and install -------------------------------------------------------------------------------------------

class InstallApproval:
    """The finished skill waiting for the owner's yes, shown through the same approval card as any plan."""

    def __init__(self, job: Job):
        self.job = job
        spec = job.spec
        self.call = {"name": "install_skill", "destructive": False,
                     "arguments": {"name": spec["name"], "domains": ", ".join(spec["domains"]) or "none",
                                   "lines": job.code.count("\n") + 1}}
        reach = ", ".join(spec["domains"]) or "nothing on the internet"
        self.question = (f"I've learned {spec['name'].replace('_', ' ')}: it passed all {len(spec['tests'])} tests in "
                         f"the sandbox. It can only read from {reach}. The code is in the chat. Install it?")
        self.request = f"learn: {job.goal}"[:500]
        self.done = threading.Event()

    def run(self, _action: dict) -> str:
        return install(self.job.spec, self.job.code, self.job.goal)

    def finish(self, status: str, results: list[str]) -> None:
        if status == "completed":
            self.job.log("installed", " ".join(results)[:300] or "Installed.")
        elif status == "cancelled":
            self.job.log("stopped", "You said no, so I didn't install it. The draft is kept until I learn something else.")
        else:
            self.job.log("failed", f"Installing failed: {' '.join(results)[:200]}")
        self.done.set()


def _offer_install(job: Job) -> None:
    spec = job.spec
    tests = "\n".join(f"  ✓ {json.dumps(r['args'], ensure_ascii=False)} → {str(r.get('result', ''))[:140]}"
                      for r in job.reports)
    if show is not None:
        show(f"New skill: {spec['name']} ({job.code.count(chr(10)) + 1} lines, attempt {job.attempt}, "
             f"reads from {', '.join(spec['domains']) or 'no internet'})\n\nTests in the sandbox:\n{tests}\n\n"
             f"```python\n{job.code}\n```")
    job.log("review", f"{spec['name']} passed every test on attempt {job.attempt}. It's on screen for you to approve.",
            say=True)
    job.approval = InstallApproval(job)
    if offer is None:
        return
    deadline = time.time() + 15 * 60
    while time.time() < deadline and not job.stopped.is_set():  # the card is busy with another plan: wait our turn
        if offer(job.approval):
            return
        time.sleep(3)
    if job.stage == "review":
        job.log("stopped", "Nobody approved the new skill in time; say 'install the skill' to see it again.")


def _code_path(name: str) -> Path:
    return home() / f"{name}.py"


def _manifest_path(name: str) -> Path:
    return home() / f"{name}.json"


def _manifest(name: str) -> dict | None:
    name = re.sub(r"[^a-z0-9_]", "_", str(name or "").strip().lower().replace(" ", "_"))
    path = _manifest_path(name)
    if not name or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def install(spec: dict, code: str, goal: str = "") -> str:
    """Save an approved skill and register it at once. The code must still pass the checker."""
    problems = check_code(code, spec["parameters"])
    if problems:
        return f"Not installed: {problems[0]}"
    name = spec["name"]
    _code_path(name).write_text(code, encoding="utf-8")
    manifest = {**{k: spec[k] for k in ("name", "description", "parameters", "domains", "tests")}, "goal": goal,
                "sha256": sha256(code), "installed": time.time(), "version": (_manifest(name) or {}).get("version", 0) + 1}
    _manifest_path(name).write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    _register(manifest)
    return f"Installed {name}. You can use it right away, no restart needed."


def _register(manifest: dict) -> None:
    name = manifest["name"]

    def call(**arguments) -> str:
        return use(name, arguments)

    tool_registry.TOOLS[name] = QuickTool(name, f"(learned skill) {manifest['description']}",
                                          dict(manifest.get("parameters") or {}), call, level=0)
    tool_registry._tool_vectors.pop(name, None)  # the meaning-based tool choice re-reads its description
    _learned.add(name)
    _descriptions[name] = str(manifest.get("description", ""))[:160]


_learned: set[str] = set()
_descriptions: dict[str, str] = {}  # name -> what it does, for the console's protocol buttons (D131)


def use(name: str, arguments: dict) -> str:
    """Run an installed skill in the sandbox, only if its code is still exactly what the owner approved."""
    manifest = _manifest(name)
    if manifest is None:
        return f"{name} isn't installed any more."
    try:
        code = _code_path(name).read_text(encoding="utf-8")
    except OSError as error:
        return f"{name}: its code can't be read ({error})."
    if sha256(code) != manifest.get("sha256"):
        return f"{name} was changed after you approved it, so I won't run it. Ask me to learn it again."
    answer = run_sandboxed(code, arguments, manifest.get("domains") or [], RUN_TIMEOUT)
    if not answer.get("ok"):
        return f"{name} failed: {answer.get('error')}"
    return answer["result"][:MAX_RESULT_CHARS]


def load_installed() -> list[str]:
    """At start-up: register every learned skill whose code still matches its approved hash."""
    loaded = []
    for path in sorted(home().glob("*.json")):
        manifest = _manifest(path.stem)
        if not manifest or not _NAME.match(str(manifest.get("name", ""))):
            continue
        try:
            code = _code_path(manifest["name"]).read_text(encoding="utf-8")
        except OSError:
            continue
        if sha256(code) != manifest.get("sha256"):
            print(f"Jarvis forge: {manifest['name']} changed after it was approved; not loaded.")
            continue
        _register(manifest)
        loaded.append(manifest["name"])
    return loaded


def learned_list() -> list[dict]:
    """The installed skills, for the console's Protocols panel (D131)."""
    return [{"name": name, "description": _descriptions.get(name, "")} for name in sorted(_learned)]


def snapshot() -> dict | None:
    """The learning job for the console, or None."""
    with _lock:
        return _job.snapshot() if _job is not None else None


# --- the quick tools ----------------------------------------------------------------------------------------------

def _asked(pattern: str) -> bool:
    said = tool_registry.current_message.lower()
    return not said or bool(re.search(pattern, said))


@quick_tool(
    "learn_skill",
    "Teach yourself a new skill you don't have yet, when the owner asks Jarvis to learn how to do something ('learn "
    "how to tell me where the ISS is', 'teach yourself to check crypto prices') or to change a learned one ('make "
    "your ISS skill also say the speed'). Jarvis designs it, writes the code, tests and fixes it in a sandbox in the "
    "background, then asks before installing. Learned skills can only look things up.",
    {"goal": "what the skill should do, in the owner's words", "improve": "name of a learned skill to change, if any"},
)
def learn_skill(goal: str = "", improve: str = "") -> str:
    global _job
    goal = " ".join(str(goal or "").split())[:500]
    if not goal:
        return "What should I learn? I need the job first."
    if not _asked(r"\b(learn|teach|figure out|skill|upgrade|improve|change your|make your|build yourself|write yourself)"):
        return "Not started: the owner's words don't ask Jarvis to learn something. Ask what they meant."
    if brain is None:
        return "I can't learn right now: the language model isn't connected."
    improve = str(improve or "").strip()
    if improve and _manifest(improve) is None:
        return f"I don't have a learned skill called {improve}. " + learned_skills()
    with _lock:
        if _job is not None and _job.stage in {"design", "write", "check", "test", "fix"}:
            return f"I'm still learning {_job.spec.get('name') or _job.goal}. One at a time."
        _job = Job(goal, _manifest(improve)["name"] if improve else "")
        job = _job
    job.log("design", f"Learning: {goal}")
    threading.Thread(target=_forge, args=(job,), name="Jarvis forge", daemon=True).start()
    return ("Started learning in the background: I design it, write the code, test and fix it in a sandbox, then "
            "show it for approval. Tell the owner in one short sentence; progress comes as alerts.")


@quick_tool("learning_status", "How the skill Jarvis is learning is going: the stage, the attempt and the last test results.")
def learning_status() -> str:
    with _lock:
        job = _job
    if job is None:
        return "I'm not learning anything right now."
    last = job.events[-1]["text"] if job.events else ""
    passed = sum(1 for r in job.reports if r.get("ok"))
    tests = f" Tests passing: {passed} of {len(job.reports)}." if job.reports else ""
    return f"Learning {job.spec.get('name') or job.goal}: {job.stage}, attempt {job.attempt or 1} of {MAX_ATTEMPTS}.{tests} Latest: {last}"


@quick_tool("stop_learning", "Stop the skill Jarvis is learning now.")
def stop_learning() -> str:
    with _lock:
        job = _job
    if job is None or job.stage not in {"design", "write", "check", "test", "fix", "review"}:
        return "I'm not learning anything right now."
    job.stopped.set()
    if job.approval is not None and withdraw is not None:
        withdraw(job.approval)
    job.log("stopped", "Stopped learning, as you asked.")
    return "Stopped."


@quick_tool("learned_skills", "The skills Jarvis taught himself (the forge): their names, what each does and where it reads from.")
def learned_skills() -> str:
    names = sorted(_learned)
    if not names:
        return "I haven't learned any skills yet. Ask me to learn one: 'learn how to ...'."
    lines = []
    for name in names:
        manifest = _manifest(name) or {}
        lines.append(f"{name} (v{manifest.get('version', 1)}): {manifest.get('description', '')} "
                     f"[reads {', '.join(manifest.get('domains') or []) or 'nothing online'}]")
    return f"{len(names)} learned skill(s): " + " | ".join(lines)


@quick_tool("show_skill_code", "Show the code of a skill Jarvis learned, in the chat.", {"name": "the learned skill's name"})
def show_skill_code(name: str = "") -> str:
    manifest = _manifest(name)
    if manifest is None:
        return f"I don't have a learned skill called {name}. " + learned_skills()
    code = _code_path(manifest["name"]).read_text(encoding="utf-8")
    if show is not None:
        show(f"{manifest['name']} (v{manifest.get('version', 1)}):\n```python\n{code}\n```")
    return f"The code of {manifest['name']} ({code.count(chr(10)) + 1} lines) is in the chat."


@quick_tool("forget_skill", "Remove a skill Jarvis learned, when the owner says to forget or delete it.", {"name": "the learned skill's name"})
def forget_skill(name: str = "") -> str:
    if not _asked(r"\b(forget|remove|delete|unlearn|uninstall|drop|get rid)"):
        return "Not removed: the owner's words don't ask for that. Ask what they meant."
    manifest = _manifest(name)
    if manifest is None:
        return f"I don't have a learned skill called {name}. " + learned_skills()
    name = manifest["name"]
    for path in (_code_path(name), _manifest_path(name)):
        try:
            path.unlink()
        except OSError:
            pass
    tool_registry.TOOLS.pop(name, None)
    _learned.discard(name)
    _descriptions.pop(name, None)
    return f"Forgot {name}."


try:
    load_installed()
except Exception as error:  # a broken learned skill must not stop Jarvis from starting
    print(f"Jarvis forge: learned skills not loaded ({error}).")
