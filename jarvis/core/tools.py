# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L25-31 class QuickTool
# L47-58 def live_context: The notes and extra tool names from every context hook; a broken hook i…
# L61-68 def quick_tool: Register a function as a quick tool. It is called with the arguments th…
# L71-82 def describe_tools: The tool list as the language model sees it, kept short: it is sent wit…
# L88-111 def select_tools: The tools whose meaning is closest to what the owner said (by embedding…
# L114-133 def run_tool: Run one quick tool and return its result text (errors come back as text…
# ==== END FILE MAP ====
"""Quick tools: things Jarvis can look up or do at once and then talk about (weather, battery, clipboard, ...).

Unlike planned actions (approved on screen first), a quick tool runs as soon as the language model asks for it, and
its result goes back to the model, which answers in its own words. Each tool has a trust level (D65):
0 = instant, 1 = trusted after three approvals, 2 = always ask. Modules register their tools with @quick_tool.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class QuickTool:
    name: str
    description: str  # what the language model reads to decide when to use it
    parameters: dict[str, str]  # argument name -> short description ("" for none)
    run: Callable[..., str]  # returns a short plain-text result for the model
    level: int = 0
    final: bool = False  # do-it tool: the model writes its spoken reply up front and no second call is made


TOOLS: dict[str, QuickTool] = {}
# What the owner just said, for the few tools that must check the request really asked for them (D118: a misheard
# "you are seeing overwriting" started a project check). Set by the planner for each message.
current_message = ""
# The owner's previous message or two (not the current one), oldest first: a follow-up like "it's not on, switch it
# on" still counts as asking for what the message before it named (D136).
recent_owner_messages: tuple[str, ...] = ()

# Things going on in the background that the model should know about for every message (task mode, D115: "go on"
# must reach the task waiting for the owner). Each hook returns (a short note, tool names to always offer).
context_hooks: list[Callable[[], tuple[str, tuple[str, ...]]]] = []


def live_context() -> tuple[str, tuple[str, ...]]:
    """The notes and extra tool names from every context hook; a broken hook is skipped."""
    notes, names = [], []
    for hook in list(context_hooks):
        try:
            note, tools = hook()
        except Exception:
            continue
        if note:
            notes.append(note)
        names += [name for name in tools if name in TOOLS]
    return " ".join(notes), tuple(dict.fromkeys(names))


def quick_tool(name: str, description: str, parameters: dict[str, str] | None = None, level: int = 0, final: bool = False):
    """Register a function as a quick tool. It is called with the arguments the model gave, as keywords."""

    def register(function: Callable[..., str]) -> Callable[..., str]:
        TOOLS[name] = QuickTool(name, description, parameters or {}, function, level, final)
        return function

    return register


def describe_tools(names: list[str] | None = None) -> str:
    """The tool list as the language model sees it, kept short: it is sent with every request, and the free model
    tiers allow only a few thousand tokens a minute (D81). `names` limits it to those tools."""
    lines = []
    for tool in TOOLS.values():
        if names is not None and tool.name not in names:
            continue
        first = tool.description.split(". ")[0].rstrip(".")[:110]
        arguments = ", ".join(f"{key}: {text[:45]}" for key, text in tool.parameters.items())
        mark = " [do-it]" if tool.final else ""
        lines.append(f"- {tool.name}({arguments}): {first}{mark}")
    return "\n".join(lines)


_tool_vectors: dict[str, object] = {}


def select_tools(message: str, keep: int = 12, also: tuple[str, ...] = ()) -> list[str] | None:
    """The tools whose meaning is closest to what the owner said (by embeddings, the same model as memory), so the
    instructions carry about a dozen tools instead of all of them (D81). None means: show every tool (no embedder,
    or too few tools to bother)."""
    if len(TOOLS) <= keep + 4 or os.getenv("JARVIS_TOOL_SELECTION", "on").lower() in {"0", "off", "no", "false"}:
        return None
    try:
        import numpy as np

        from jarvis.memory.store import embed

        missing = [name for name in TOOLS if name not in _tool_vectors]
        if missing:
            vectors = embed([f"{name.replace('_', ' ')}: {TOOLS[name].description}" for name in missing])
            for name, vector in zip(missing, vectors):
                _tool_vectors[name] = vector
        query = embed([message])[0]
        names = list(TOOLS)
        scores = np.array([float(np.dot(query, _tool_vectors[name])) for name in names])
        chosen = [names[i] for i in np.argsort(-scores)[:keep]]
    except Exception as error:  # never let tool selection stop an answer: fall back to all tools
        print(f"Jarvis: tool selection unavailable ({error}).")
        return None
    return list(dict.fromkeys([*chosen, *also]))


def run_tool(name: str, arguments: dict[str, Any] | None) -> str:
    """Run one quick tool and return its result text (errors come back as text too, never raise)."""
    tool = TOOLS.get(name)
    if tool is None:
        return f"{name}: no such tool."
    if not isinstance(arguments, dict):
        arguments = {}
    if set(arguments) == {"value"} and len(tool.parameters) == 1:  # one unnamed argument fits the only one (D145)
        arguments = {next(iter(tool.parameters)): arguments["value"]}
    known = {key: value for key, value in arguments.items() if key in tool.parameters}
    try:
        result = tool.run(**known)
    except Exception as error:  # a tool failing must not break the conversation
        from jarvis.core import errors

        entry = errors.record(f"tool {name}", error)  # where exactly, so a bug of mine can be named and fixed (D162)
        return f"{name} failed: {error}" + errors.tool_note(entry)
    if not isinstance(result, str):
        result = json.dumps(result, ensure_ascii=False, default=str)
    return result[:2000]
