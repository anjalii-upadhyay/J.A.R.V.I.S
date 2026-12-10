# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L116-128 class PendingPlan
# L131-207 def _validate_action
# L210-224 def _validate_whatsapp_reply: The chat must be a real name and the text one non-empty paragraph. The…
# L227-237 def _resolve_file_target
# L240-264 def _validate_explicit_file_deletion
# L276-352 def _calculate
# L355-379 def _move_to_recycle_bin
# L382-454 def _sync_action
# L457-502 class BrowserActionLoop
#   L458-463 __init__
#   L465-468 _run
#   L470-489 run
#   L491-502 close
# L505-516 def execute_action
# L519-523 def validate_confirmation
# L526-533 def confirmation_for
# ==== END FILE MAP ====
"""The actions Jarvis can take: their definitions, the safety checks on a proposed plan, approval, and running them.

The planning itself (asking a language model) is in jarvis/brain/planner.py."""

import asyncio
import ctypes
import json
import os
import re
import shutil
import threading
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote

from dotenv import load_dotenv

from jarvis.actions import chat_commands
from jarvis.actions import laptop_tools
from jarvis.actions.web_tools import (
    close_browser,
    open_result,
    open_website,
    read_page,
    set_browser,
    web_search,
    youtube_search,
)

load_dotenv()

MAX_PLAN_ACTIONS = 5
MAX_INPUT_LENGTH = 4000
MAX_ACTION_TEXT_LENGTH = 4000
ACTION_PROPERTIES = {
    "open_app": {"name": "STRING"},
    "open_project": {"name": "STRING"},
    "open_chrome_profile": {"name": "STRING", "url": "STRING"},
    "open_claude_code": {},
    "prefill_claude_code": {"prompt": "STRING", "project": "STRING"},
    "youtube_search": {"query": "STRING", "play_first": "BOOLEAN", "count": "INTEGER"},
    "web_search": {"query": "STRING", "count": "INTEGER"},
    "open_website": {"url": "STRING"},
    "open_result": {"number": "INTEGER"},
    "read_page": {"max_chars": "INTEGER"},
    "close_browser": {},
    "set_browser": {"browser": "STRING"},
    "calculator": {"expression": "STRING"},
    "delete_file": {"path": "STRING"},
    "open_path": {"path": "STRING"},
    "wifi_off": {},
    "run_tests": {"project": "STRING"},
    "run_agent_task": {"project": "STRING", "prompt": "STRING"},  # Claude Code edits a project; always asks (D107)  # runs code, so it always asks (D66, D106)  # always asks (D100): with Wi-Fi off Jarvis cannot hear "turn it back on"
    "run_coding_plan": {"plan_id": "STRING", "project": "STRING"},  # Claude Code runs a planned job step by step; always asks (D113)
    "whatsapp_reply": {"chat": "STRING", "text": "STRING"},  # sends a WhatsApp message for the owner; always asks (D120)
    "telegram_reply": {"chat": "STRING", "text": "STRING"},  # sends a Telegram message for the owner; always asks (D154)
    "phone_whatsapp_reply": {"chat": "STRING", "text": "STRING"},  # sends a WhatsApp message from the PHONE; always asks (D165)
    "phone_tap": {"target": "STRING"},  # taps a label on the phone's screen; always asks (D165)
    "phone_type": {"text": "STRING"},  # types into the phone's open text box; always asks (D165)
    "setup_roadmap_calendar": {},  # writes a few hundred events to Jarvis's own Roadmap calendar; always asks (D123)
    "fix_jarvis_error": {"error_id": "STRING"},
    "restart_jarvis": {},  # Jarvis restarts itself; asks the first three times (D164)
    "run_command": {"command": "STRING", "folder": "STRING"},  # one PowerShell command; always asks, on screen only (D164)  # Claude Code fixes a bug Jarvis caught in itself; always asks (D162)
    "create_document": {"kind": "STRING", "request": "STRING"},  # a new Google Doc/Sheet/Slides, .pptx or PDF (D158)
    "knowledge_add_folder": {"path": "STRING"},  # adds a folder to the knowledge base and indexes it (D155)
}
REQUIRED_ARGUMENTS = {
    "open_app": {"name"},
    "open_project": {"name"},
    "prefill_claude_code": {"prompt"},
    "youtube_search": {"query"},
    "web_search": {"query"},
    "open_website": {"url"},
    "open_result": {"number"},
    "calculator": {"expression"},
    "delete_file": {"path"},
    "set_browser": {"browser"},
    "open_path": {"path"},
    "whatsapp_reply": {"chat", "text"},
    "telegram_reply": {"chat", "text"},
    "phone_whatsapp_reply": {"chat", "text"},
    "phone_tap": {"target"},
    "phone_type": {"text"},
    "create_document": {"kind", "request"},
    "fix_jarvis_error": {"error_id"},
    "run_command": {"command"},
    "knowledge_add_folder": {"path"},
}
MAX_WHATSAPP_TEXT = 1000
# Not a chat's name: "reply to her" must first read the open chat (whatsapp_messages) to learn who it is (D120).
_UNNAMED_CHATS = {"her", "him", "them", "they", "she", "he", "it", "this", "that", "chat", "open chat", "the open chat",
                  "this chat", "current chat", "the chat", "whatsapp", "telegram", "same chat", "same person"}
DESTRUCTIVE_ACTIONS = {"delete_file"}

@dataclass
class PendingPlan:
    id: str
    request: str
    reply: str
    actions: list[dict[str, Any]]
    status: str = "pending"
    confirmation_phrase: str | None = None
    results: list[str] = field(default_factory=list)
    # Task mode (D115): a background task's step waiting for the owner's OK. `run` carries out each approved action
    # (a quick tool or an action) instead of execute_action, and `on_done(status, results)` tells the task the answer.
    run: Any = field(default=None, repr=False, compare=False)
    on_done: Any = field(default=None, repr=False, compare=False)
    source: str = "voice"


def _validate_action(action: Any, user_request: str) -> dict[str, Any]:
    if not isinstance(action, dict):
        raise RuntimeError("Gemini proposed an action with an invalid shape.")
    name = action.get("name")
    arguments = action.get("arguments")
    if not isinstance(name, str) or name not in ACTION_PROPERTIES or not isinstance(arguments, dict):
        raise RuntimeError("Gemini proposed an action that is not available.")
    allowed = ACTION_PROPERTIES[name]
    required = REQUIRED_ARGUMENTS.get(name, set())
    if name == "calculator" and "expression" not in arguments and len(arguments) == 1:
        # D116: live, the model named the one argument differently and "55 factorial" failed as "invalid arguments".
        arguments = {"expression": str(next(iter(arguments.values())))}
        action = {**action, "arguments": arguments}
    if not required.issubset(arguments) or set(arguments) - set(allowed):
        print(f"Jarvis: {name} was proposed with arguments {sorted(arguments)}; it takes {sorted(allowed)}.")
        raise RuntimeError(f"Gemini proposed invalid arguments for {name}.")
    for key, value in arguments.items():
        kind = allowed[key]
        if kind == "STRING" and (not isinstance(value, str) or len(value) > MAX_ACTION_TEXT_LENGTH):
            raise RuntimeError(f"Gemini proposed an invalid {key} value.")
        if kind == "BOOLEAN" and not isinstance(value, bool):
            raise RuntimeError(f"Gemini proposed an invalid {key} value.")
        if kind == "INTEGER" and (not isinstance(value, int) or isinstance(value, bool)):
            raise RuntimeError(f"Gemini proposed an invalid {key} value.")

    if name == "delete_file":
        _validate_explicit_file_deletion(arguments["path"], user_request)
    if name == "whatsapp_reply":
        arguments = _validate_whatsapp_reply(arguments)
        action = {**action, "arguments": arguments}
    if name == "telegram_reply":
        arguments = _validate_whatsapp_reply(arguments, app="Telegram", reader="telegram_messages")
        action = {**action, "arguments": arguments}
    if name == "phone_whatsapp_reply":
        arguments = _validate_whatsapp_reply(arguments, app="WhatsApp on the phone", reader="phone_whatsapp_messages")
        action = {**action, "arguments": arguments}
    if name in {"phone_tap", "phone_type"}:
        key = "target" if name == "phone_tap" else "text"
        value = " ".join(arguments[key].split())
        if not value:
            raise RuntimeError(f"Say what to {'tap' if name == 'phone_tap' else 'type'} on the phone.")
        if len(value) > (120 if name == "phone_tap" else MAX_WHATSAPP_TEXT):
            raise RuntimeError(f"That is too long to {'tap' if name == 'phone_tap' else 'type'} on the phone.")
        arguments = {key: value}
        action = {**action, "arguments": arguments}
    if name == "knowledge_add_folder":
        from jarvis.tools.knowledge import validate_folder

        arguments = {"path": validate_folder(arguments["path"])}
        action = {**action, "arguments": arguments}
    if name == "create_document":
        from jarvis.tools.documents import validate

        arguments = validate(arguments)
        action = {**action, "arguments": arguments}
    if name == "fix_jarvis_error":
        from jarvis.tools import self_fix

        arguments = self_fix.validate(arguments)
        action = {**action, "arguments": arguments}
    if name == "run_command":
        from jarvis.tools import system_control

        arguments = system_control.validate(arguments)
        action = {**action, "arguments": arguments}
    if name == "prefill_claude_code":
        link = laptop_tools.CLAUDE_CODE_LINK + quote(arguments["prompt"], safe="")
        if len(link) > laptop_tools.MAX_LINK_LENGTH:
            raise RuntimeError(
                "That prompt is too long for the VS Code link. Shorten it and try again; "
                "Jarvis won't write it to a project file."
            )
    return {
        "name": name,
        "arguments": arguments,
        "destructive": name in DESTRUCTIVE_ACTIONS,
    }


def _validate_whatsapp_reply(arguments: dict[str, Any], app: str = "WhatsApp", reader: str = "whatsapp_messages") -> dict[str, Any]:
    """The chat must be a real name and the text one non-empty paragraph. The cleaned text is what the owner sees
    and approves, and exactly what is sent (WhatsApp sends on Enter, so a line break could not be typed safely).
    Telegram (D154) goes through the same check."""
    chat = " ".join(arguments["chat"].split())
    text = " ".join(arguments["text"].split())
    if not chat or chat.casefold().strip(".!?'\" ") in _UNNAMED_CHATS:
        raise RuntimeError(f"Name the {app} chat: read the open chat with {reader} first to learn its name.")
    if len(chat) > 120:
        raise RuntimeError(f"That {app} chat name is too long.")
    if not text:
        raise RuntimeError(f"The {app} message is empty.")
    if len(text) > MAX_WHATSAPP_TEXT:
        raise RuntimeError(f"That {app} message is too long (at most {MAX_WHATSAPP_TEXT} characters).")
    return {"chat": chat, "text": text}


def _resolve_file_target(path_text: str) -> Path:
    target = Path(path_text).expanduser()
    if not target.is_absolute():
        raise RuntimeError("For safety, a deletion request must name the file by its full path.")
    try:
        resolved = target.resolve(strict=True)
    except OSError as error:
        raise RuntimeError(f"The requested file cannot be found: {path_text}") from error
    if target.is_symlink() or not resolved.is_file():
        raise RuntimeError("Jarvis can only move one regular file to the Recycle Bin.")
    return resolved


def _validate_explicit_file_deletion(path_text: str, user_request: str) -> Path:
    target = Path(path_text).expanduser()
    resolved = _resolve_file_target(path_text)
    request_path = user_request.replace("/", "\\").casefold()
    target_path = str(target).replace("/", "\\").casefold()
    path_match = re.search(
        r"(?<![\w/\\.-])" + re.escape(target_path) + r"(?![\w/\\-]|\.[\w-])",
        request_path,
    )
    if path_match is None:
        raise RuntimeError("The exact file path must appear in the original delete request.")
    before_path = request_path[:path_match.start()]
    deletion_request = re.search(
        r"\b(delete|remove|erase|trash)\b[^.!?\r\n]{0,100}$",
        before_path,
        re.IGNORECASE,
    )
    negated_request = re.search(
        r"\b(not|never|don't|dont|keep|retain)\b",
        before_path,
        re.IGNORECASE,
    )
    if deletion_request is None or negated_request is not None:
        raise RuntimeError("A file deletion can only be proposed after a direct delete request.")
    return resolved


_MATH_FUNCTIONS = {  # D116: "55 factorial" failed live, and Jarvis then made a number up
    "factorial": "factorial", "fact": "factorial", "sqrt": "sqrt", "cbrt": "cbrt", "log": "log", "ln": "log",
    "log10": "log10", "log2": "log2", "exp": "exp", "sin": "sin", "cos": "cos", "tan": "tan", "asin": "asin",
    "acos": "acos", "atan": "atan", "degrees": "degrees", "radians": "radians", "abs": "fabs", "floor": "floor",
    "ceil": "ceil", "comb": "comb", "ncr": "comb", "perm": "perm", "npr": "perm", "gcd": "gcd", "lcm": "lcm",
}
_BIG = 10**3000  # whole numbers this size are fine (1000! has 2568 digits); the answer is still exact


def _calculate(expression: str) -> str:
    import ast
    import math
    import operator

    if len(expression) > 160:
        raise ValueError("That calculation is too long.")
    expression = expression.replace("^", "**").replace("×", "*").replace("÷", "/")
    expression = re.sub(r"(\d+|\))\s*!", r"factorial(\1)", expression)  # 55! -> factorial(55)
    expression = re.sub(r"(\d+)\s+factorial\b", r"factorial(\1)", expression, flags=re.I)  # "55 factorial"
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as error:
        raise ValueError("That is not a valid arithmetic expression.") from error
    operations = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }
    unary = {ast.UAdd: operator.pos, ast.USub: operator.neg}

    def evaluate(node):
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, (int, float))
            and not isinstance(node.value, bool)
        ):
            if abs(node.value) > _BIG:
                raise ValueError("That number is too large.")
            return node.value
        if isinstance(node, ast.Name) and node.id in {"pi", "e", "tau"}:
            return getattr(math, node.id)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id.lower() in _MATH_FUNCTIONS and not node.keywords:
            arguments = [evaluate(argument) for argument in node.args]
            name = _MATH_FUNCTIONS[node.func.id.lower()]
            if name in {"factorial", "comb", "perm"}:
                if any(not float(a).is_integer() or a < 0 for a in arguments) or max(arguments, default=0) > 1000:
                    raise ValueError("Factorials work on whole numbers from 0 to 1000.")
                arguments = [int(a) for a in arguments]
            try:
                return getattr(math, name)(*arguments)
            except (ValueError, TypeError, OverflowError) as error:
                raise ValueError(f"{node.func.id} can't take that: {error}") from error
        if isinstance(node, ast.BinOp) and type(node.op) in operations:
            left = evaluate(node.left)
            right = evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 10000:
                raise ValueError("That exponent is too large.")
            if isinstance(node.op, ast.Pow) and isinstance(left, int) and isinstance(right, int) and right > 0 \
                    and abs(left) > 1 and right * math.log10(abs(left)) > 3000:
                raise ValueError("That result is too large.")
            try:
                result = operations[type(node.op)](left, right)
            except (OverflowError, ZeroDivisionError) as error:
                raise ValueError("That calculation is undefined or too large.") from error
            if abs(result) > _BIG:
                raise ValueError("That result is too large.")
            return result
        if isinstance(node, ast.UnaryOp) and type(node.op) in unary:
            return unary[type(node.op)](evaluate(node.operand))
        raise ValueError("I can only calculate arithmetic and math functions (factorial, sqrt, log, sin...).")

    result = evaluate(tree)
    if isinstance(result, float) and result.is_integer() and abs(result) < 1e15:
        result = int(result)
    text = str(result)
    if isinstance(result, int) and len(text.lstrip("-")) > 15:
        digits = len(text.lstrip("-"))
        # The short form first: live, the model retyped all 74 digits of 55! and dropped one (D116).
        return f"about {text[0]}.{text[1:4]} × 10^{digits - 1}, a {digits}-digit number (say it this way). Exact value: {text}"
    return text


def _move_to_recycle_bin(path_text: str) -> str:
    path = _resolve_file_target(path_text)
    if os.name != "nt":
        raise RuntimeError("Moving files to the Recycle Bin is supported on Windows only.")

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", ctypes.c_void_p),
            ("wFunc", ctypes.c_uint),
            ("pFrom", ctypes.c_wchar_p),
            ("pTo", ctypes.c_wchar_p),
            ("fFlags", ctypes.c_ushort),
            ("fAnyOperationsAborted", ctypes.c_int),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", ctypes.c_wchar_p),
        ]

    operation = SHFILEOPSTRUCTW()
    operation.wFunc = 3  # FO_DELETE
    operation.pFrom = str(path) + "\0\0"
    operation.fFlags = 0x0040 | 0x0010 | 0x0004 | 0x0400  # undo, quiet, no prompt, no error UI
    result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(operation))
    if result != 0 or operation.fAnyOperationsAborted:
        raise RuntimeError(f"Windows could not move {path} to the Recycle Bin (error {result}).")
    return f"Moved {path} to the Recycle Bin."


def _sync_action(name: str, arguments: dict[str, Any]) -> str:
    if name == "open_app":
        return chat_commands.handle_message(f"open {arguments['name']}")
    if name == "open_project":
        return laptop_tools.open_project(arguments["name"])
    if name == "open_chrome_profile":
        return chat_commands.open_chrome_profile(arguments.get("name"), url=arguments.get("url"))
    if name == "open_claude_code":
        return laptop_tools.open_claude_code()
    if name == "prefill_claude_code":
        return laptop_tools.prefill_claude_code(
            arguments["prompt"],
            project=arguments.get("project"),
        )
    if name == "calculator":
        return f"{arguments['expression']} = {_calculate(arguments['expression'])}"
    if name == "delete_file":
        return _move_to_recycle_bin(arguments["path"])
    if name == "open_path":
        from jarvis.tools.desktop import open_path

        return open_path(arguments["path"])
    if name == "run_agent_task":
        from jarvis.tools.agents import run_agent_task

        return run_agent_task(arguments.get("project", ""), arguments.get("prompt", ""))
    if name == "run_coding_plan":
        from jarvis.tools.coding_plan import run_coding_plan

        return run_coding_plan(arguments.get("plan_id", ""), arguments.get("project", ""))
    if name == "whatsapp_reply":
        from jarvis.tools.chrome_bridge import whatsapp_send

        return whatsapp_send(arguments.get("chat", ""), arguments.get("text", ""))
    if name == "telegram_reply":
        from jarvis.tools.chrome_bridge import telegram_send

        return telegram_send(arguments.get("chat", ""), arguments.get("text", ""))
    if name in {"phone_whatsapp_reply", "phone_tap", "phone_type"}:
        from jarvis.tools import phone_screen

        return phone_screen.run_action(name, arguments)
    if name == "setup_roadmap_calendar":
        from jarvis.tools.roadmap_calendar import start_setup

        return start_setup()
    if name == "knowledge_add_folder":
        from jarvis.tools.knowledge import add_folder

        return add_folder(arguments.get("path", ""))
    if name in {"restart_jarvis", "run_command"}:
        from jarvis.tools import system_control

        if name == "restart_jarvis":
            return system_control.restart_jarvis()
        return system_control.run_command(arguments.get("command", ""), arguments.get("folder", ""))
    if name == "fix_jarvis_error":
        from jarvis.tools.self_fix import fix_jarvis_error

        return fix_jarvis_error(arguments.get("error_id", ""))
    if name == "create_document":
        from jarvis.tools.documents import create_document

        return create_document(arguments.get("kind", ""), arguments.get("request", ""))
    if name == "run_tests":
        from jarvis.tools.coding import run_tests

        return run_tests(arguments.get("project", ""))
    if name == "wifi_off":
        from jarvis.tools.system_settings import wifi_off

        return wifi_off()
    raise RuntimeError(f"Action {name} has no local handler.")


class BrowserActionLoop:
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._run, name="Jarvis browser actions", daemon=True)
        self.thread.start()
        self.ready.wait()

    def _run(self):
        asyncio.set_event_loop(self.loop)
        self.ready.set()
        self.loop.run_forever()

    def run(self, action):
        name, arguments = action["name"], action["arguments"]
        handlers = {
            "youtube_search": youtube_search,
            "web_search": web_search,
            "open_website": open_website,
            "open_result": open_result,
            "read_page": read_page,
            "close_browser": close_browser,
            "set_browser": set_browser,
        }
        handler = handlers.get(name)
        if handler is None:
            raise RuntimeError(f"Browser action {name} has no handler.")
        future = asyncio.run_coroutine_threadsafe(handler(**arguments), self.loop)
        try:
            return future.result(timeout=65)
        except FutureTimeout as error:
            future.cancel()
            raise RuntimeError(f"Browser action {name} exceeded its time limit.") from error

    def close(self):
        if self.thread.is_alive():
            future = asyncio.run_coroutine_threadsafe(close_browser(), self.loop)
            try:
                future.result(timeout=5)
            except FutureTimeout:
                future.cancel()
            finally:
                self.loop.call_soon_threadsafe(self.loop.stop)
                self.thread.join(timeout=2)
                if not self.thread.is_alive():
                    self.loop.close()


def execute_action(action: dict[str, Any], browser_loop: BrowserActionLoop) -> str:
    if action["name"] in {
        "youtube_search",
        "web_search",
        "open_website",
        "open_result",
        "read_page",
        "close_browser",
        "set_browser",
    }:
        return browser_loop.run(action)
    return _sync_action(action["name"], action["arguments"])


def validate_confirmation(plan: PendingPlan, phrase: str) -> None:
    if not any(action["destructive"] for action in plan.actions):
        raise RuntimeError("This plan does not contain a destructive action.")
    if plan.confirmation_phrase is None or phrase != plan.confirmation_phrase:
        raise RuntimeError("Confirmation text must exactly match the displayed file target.")


def confirmation_for(actions: list[dict[str, Any]]) -> str | None:
    destructive = [action for action in actions if action["destructive"]]
    if not destructive:
        return None
    if len(actions) != 1 or len(destructive) != 1:
        raise RuntimeError("Destructive actions must be requested and confirmed one at a time.")
    target = _resolve_file_target(destructive[0]["arguments"]["path"])
    return f"DELETE {target}"
