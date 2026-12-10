# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L82-83 def _pause
# L86-88 def norm: Letters and digits only, in lower case: 'Mom ❤️' and 'mom' are the same…
# L92-96 class Screen
# L99-103 def _number
# L106-110 def _ask: One command to the phone app: (its data, "") or (None, a speakable prob…
# L113-124 def read_screen
# L127-141 def wait_for: Read the screen until `check(screen)` is true. (screen, "") or (None, w…
# L147-149 def _top
# L152-154 def _left
# L157-159 def _bottom
# L162-164 def _centre
# L167-168 def label
# L171-172 def ordered
# L175-192 def screen_lines: What is on the screen, top to bottom, one short line each, for the lang…
# L195-198 def entry_box: WhatsApp's message box: the editable field in the lower part of the scr…
# L201-204 def search_box: The editable field in the upper part of the screen (the search box).
# L207-209 def box_text: What the person typed in a box: nothing when it only shows its hint.
# L212-221 def chat_title: The name at the top of an open chat.
# L224-228 def send_button
# L231-250 def message_lines: The messages visible in an open chat, oldest first, as 'Me: ...' and 'T…
# L253-254 def _busy
# L260-262 def _is_home: WhatsApp's main list: WhatsApp in front, no message box, no search box.
# L265-282 def open_whatsapp: WhatsApp open on its main chat list, or why not.
# L285-302 def _results_for: Search results naming the chat, top first, below the search box.
# L305-313 def _names_below_search
# L316-359 def open_chat: The chat with this name open in WhatsApp on the phone. `exact` (sending…
# L373-392 def phone_whatsapp_messages
# L402-413 def phone_whatsapp_open_chat
# L423-425 def phone_open_app
# L434-439 def phone_press
# L448-450 def phone_scroll
# L458-463 def phone_read_screen
# L472-492 def phone_screenshot
# L498-539 def whatsapp_send: Send `text` to the chat named `chat` in WhatsApp on the phone, after th…
# L542-548 def tap_target: Tap the label `target` on the phone's screen (the owner approved it).
# L551-557 def type_text: Type `text` into the box on the phone that has the cursor (the owner ap…
# L560-567 def run_action
# ==== END FILE MAP ====
"""The owner's phone screen (D165): open apps, read what is on screen, scroll, press back/home, take a screenshot, and
read and answer WhatsApp on the phone.

It sits on the Jarvis Android app's Accessibility service (android/.../JarvisAccessibilityService.kt) through
jarvis/tools/phone_link.py. The app only does plain single steps: `screen` (everything visible, as a list of nodes),
`screenshot`, `open_app`, `back`/`home`/`recents`, `tap`, `type`, `scroll`. Everything that knows about WhatsApp lives
here, so fixing a selector needs a restart of Jarvis, not a new APK.

Reading is left to the language model (the quick tools hand it the screen's text). Sending is deterministic and
checked: open WhatsApp, search the chat, require the chat title to match the name asked for before AND after, refuse
to write over a draft, type exactly the approved text, tap Send, and only say "sent" when the box emptied and the
message shows up. Sending, tapping and typing are approved actions (engine.py, never trusted, D165).

The phone must be unlocked. The app itself refuses money, password and settings apps (ScreenRules.kt).
WhatsApp's screens have not been checked on a real phone yet: ids and labels below are the usual ones, and
`phone_read_screen` shows what is really there when one of them is wrong.
"""

from __future__ import annotations

import base64
import json
import re
import threading
import time
from dataclasses import dataclass, field

from jarvis.core.tools import quick_tool
from jarvis.tools import phone, phone_link

WHATSAPP = "com.whatsapp"
MAX_TEXT = 1000
LINES_SHOWN = 60
DEFAULT_SIZE = (1080, 2400)
# What the app says when it will never work on a retry (the screen is locked, the switch is off, a sensitive app is
# in front): waiting longer does not help, so these end a wait at once.
_FINAL_PROBLEMS = ("Accessibility", "locked", "money, passwords", "isn't connected", "didn't answer")
_TICKS = {"read", "delivered", "sent", "pending", "seen"}  # the content descriptions of a sent message's ticks

_phone_busy = threading.RLock()  # one flow at a time: two would fight over the same screen


def _pause(seconds: float) -> None:
    time.sleep(seconds)  # a function of its own so tests can skip the waiting


def norm(text) -> str:
    """Letters and digits only, in lower case: 'Mom ❤️' and 'mom' are the same name."""
    return re.sub(r"[\W_]+", "", str(text or "").casefold())


@dataclass
class Screen:
    package: str
    width: int
    height: int
    nodes: list[dict] = field(default_factory=list)


def _number(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _ask(cmd: str, **params) -> tuple[dict | None, str]:
    """One command to the phone app: (its data, "") or (None, a speakable problem)."""
    if not phone_link.app_online():
        return None, phone.APP_OFFLINE
    return phone._ask_app(cmd, **params)


def read_screen() -> tuple[Screen | None, str]:
    data, problem = _ask("screen")
    if data is None:
        return None, problem
    try:
        nodes = json.loads(str(data.get("nodes") or "[]"))
    except ValueError:
        return None, "The phone's screen came back garbled."
    nodes = [node for node in nodes if isinstance(node, dict)] if isinstance(nodes, list) else []
    width = _number(data.get("w"), DEFAULT_SIZE[0]) or DEFAULT_SIZE[0]
    height = _number(data.get("h"), DEFAULT_SIZE[1]) or DEFAULT_SIZE[1]
    return Screen(str(data.get("package") or ""), width, height, nodes), ""


def wait_for(check, tries: int = 6, every: float = 0.7) -> tuple[Screen | None, str]:
    """Read the screen until `check(screen)` is true. (screen, "") or (None, why not); a problem that retrying cannot
    fix comes back at once."""
    last = ""
    for attempt in range(tries):
        screen, problem = read_screen()
        if screen is None:
            last = problem
            if any(word in problem for word in _FINAL_PROBLEMS):
                return None, problem
        elif check(screen):
            return screen, ""
        if attempt < tries - 1:
            _pause(every)
    return None, last


# ---- reading a screen ----


def _top(node: dict) -> int:
    box = node.get("b") or [0, 0, 0, 0]
    return int(box[1]) if len(box) == 4 else 0


def _left(node: dict) -> int:
    box = node.get("b") or [0, 0, 0, 0]
    return int(box[0]) if len(box) == 4 else 0


def _bottom(node: dict) -> int:
    box = node.get("b") or [0, 0, 0, 0]
    return int(box[3]) if len(box) == 4 else 0


def _centre(node: dict) -> tuple[int, int]:
    box = node.get("b") or [0, 0, 0, 0]
    return (int(box[0]) + int(box[2])) // 2, (int(box[1]) + int(box[3])) // 2


def label(node: dict) -> str:
    return str(node.get("t") or node.get("d") or "").strip()


def ordered(screen: Screen) -> list[dict]:
    return sorted(screen.nodes, key=lambda node: (_top(node), _left(node)))


def screen_lines(screen: Screen, limit: int = LINES_SHOWN) -> list[str]:
    """What is on the screen, top to bottom, one short line each, for the language model to read."""
    lines: list[str] = []
    for node in ordered(screen):
        text, desc = str(node.get("t") or "").strip(), str(node.get("d") or "").strip()
        if node.get("e"):
            line = "(text box, empty)" if node.get("h") or not text else f"(text box) {text}"
        elif text:
            line = text if not desc or desc == text else f"{text} ({desc})"
        elif desc:
            line = f"[{desc}]"
        else:
            continue
        if not lines or lines[-1] != line:
            lines.append(line[:300])
        if len(lines) >= limit:
            break
    return lines


def entry_box(screen: Screen) -> dict | None:
    """WhatsApp's message box: the editable field in the lower part of the screen."""
    low = [node for node in screen.nodes if node.get("e") and _centre(node)[1] > screen.height * 0.55]
    return max(low, key=_top) if low else None


def search_box(screen: Screen) -> dict | None:
    """The editable field in the upper part of the screen (the search box)."""
    high = [node for node in screen.nodes if node.get("e") and _centre(node)[1] < screen.height * 0.3]
    return min(high, key=_top) if high else None


def box_text(node: dict | None) -> str:
    """What the person typed in a box: nothing when it only shows its hint."""
    return "" if node is None or node.get("h") else str(node.get("t") or "")


def chat_title(screen: Screen) -> str:
    """The name at the top of an open chat."""
    named = [node for node in screen.nodes if "contact_name" in str(node.get("i") or "") and label(node)]
    if named:
        return label(min(named, key=_top))
    limit = screen.height * 0.18
    for node in ordered(screen):
        if _top(node) < limit and node.get("t") and not node.get("e"):
            return str(node["t"]).strip()
    return ""


def send_button(screen: Screen) -> dict | None:
    for node in screen.nodes:
        if node.get("c") and (str(node.get("i") or "") == "send" or norm(node.get("d") or node.get("t")) == "send"):
            return node
    return None


def message_lines(screen: Screen) -> list[str]:
    """The messages visible in an open chat, oldest first, as 'Me: ...' and 'Them: ...'. A message is mine when it has
    delivery ticks next to it, else when it sits on the right of the screen."""
    nodes = ordered(screen)
    bubbles = [node for node in nodes if str(node.get("i") or "") == "message_text" and node.get("t")]
    if not bubbles:  # the usual id is not there: hand over what is on screen, without the title and the boxes
        title = chat_title(screen)
        return [line for line in screen_lines(screen) if line != title and not line.startswith("(text box")]
    ticks = [node for node in nodes if norm(node.get("d")) in _TICKS]
    senders = [node for node in nodes if "name_in_group" in str(node.get("i") or "") and node.get("t")]
    lines = []
    for bubble in bubbles:
        top, bottom = _top(bubble), _bottom(bubble)
        mine = any(top - 10 <= _top(tick) <= bottom + 90 for tick in ticks) or _left(bubble) > screen.width * 0.3
        who = "Me" if mine else "Them"
        for sender in senders:
            if not mine and 0 <= top - _bottom(sender) <= 40 and abs(_left(sender) - _left(bubble)) < 60:
                who = str(sender["t"]).strip()
        lines.append(f"{who}: {str(bubble['t']).strip()}")
    return lines


def _busy():
    return _phone_busy.acquire(timeout=40)


# ---- moving about the phone ----


def _is_home(screen: Screen) -> bool:
    """WhatsApp's main list: WhatsApp in front, no message box, no search box."""
    return screen.package == WHATSAPP and entry_box(screen) is None and search_box(screen) is None


def open_whatsapp() -> tuple[Screen | None, str]:
    """WhatsApp open on its main chat list, or why not."""
    data, problem = _ask("open_app", name="WhatsApp")
    if data is None:
        return None, problem
    if str(data.get("package") or "") != WHATSAPP:
        return None, f"WhatsApp doesn't seem to be on your phone; the nearest app was {data.get('app') or 'another one'}."
    for _ in range(5):
        screen, problem = wait_for(lambda s: s.package == WHATSAPP)
        if screen is None:
            return None, problem or "WhatsApp didn't come up on the phone."
        if _is_home(screen):
            return screen, ""
        _, problem = _ask("back")  # inside a chat or a search: back out to the list
        if problem and any(word in problem for word in _FINAL_PROBLEMS):
            return None, problem
        _pause(0.5)
    return None, "I couldn't get WhatsApp back to its chat list."


def _results_for(screen: Screen, chat: str, exact: bool) -> list[dict]:
    """Search results naming the chat, top first, below the search box."""
    box = search_box(screen)
    floor = _bottom(box) if box else 0
    wanted = norm(chat)
    found = []
    for node in ordered(screen):
        text = norm(node.get("t"))
        if not text or node.get("e") or _top(node) <= floor:
            continue
        if text == wanted:
            found.append((0, node))
        elif not exact and text.startswith(wanted):
            found.append((1, node))  # "Om" is "Om Koltay" before it is "Mom"
        elif not exact and wanted in text:
            found.append((2, node))
    found.sort(key=lambda pair: pair[0])  # a stable sort: each kind stays top to bottom
    return [node for _, node in found]


def _names_below_search(screen: Screen, limit: int = 4) -> list[str]:
    box = search_box(screen)
    floor = _bottom(box) if box else 0
    names = []
    for node in ordered(screen):
        text = str(node.get("t") or "").strip()
        if text and not node.get("e") and _top(node) > floor and len(text) <= 40 and text not in names:
            names.append(text)
    return names[:limit]


def open_chat(chat: str, exact: bool) -> tuple[Screen | None, str]:
    """The chat with this name open in WhatsApp on the phone. `exact` (sending) wants the name to match completely, in
    the search results and again in the chat's title; reading takes one match that contains it. (screen, "") or (None, why)."""
    home, problem = open_whatsapp()
    if home is None:
        return None, problem
    _, problem = _ask("tap", text="Search")
    if problem:
        return None, "I couldn't find WhatsApp's search on the phone's screen."
    searching, problem = wait_for(lambda s: search_box(s) is not None)
    if searching is None:
        return None, problem or "WhatsApp's search didn't open."
    _, problem = _ask("type", text=chat)
    if problem:
        return None, problem
    seen: list[Screen] = []

    def has_result(screen: Screen) -> bool:
        seen.append(screen)
        return bool(_results_for(screen, chat, exact))

    results, problem = wait_for(has_result)
    if results is None:
        names = _names_below_search(seen[-1]) if seen else []
        near = f" I can see: {', '.join(names)}." if names else ""
        _ask("back")
        return None, problem or f"I couldn't find a WhatsApp chat called {chat}.{near}"
    target = _results_for(results, chat, exact)[0]
    x, y = _centre(target)
    _, problem = _ask("tap", x=x, y=y)
    if problem:
        return None, problem

    def right_chat(screen: Screen) -> bool:
        if entry_box(screen) is None:
            return False
        title = norm(chat_title(screen))
        return title == norm(chat) if exact else bool(title) and (norm(chat) in title or title in norm(chat))

    opened, problem = wait_for(right_chat)
    if opened is None:
        _ask("back")
        return None, problem or f"The chat that opened wasn't {chat}, so I stopped."
    return opened, ""


# ---- what the owner can ask for ----


@quick_tool(
    "phone_whatsapp_messages",
    "Read WhatsApp on the owner's PHONE (the app there, not WhatsApp Web on the laptop): with no chat, the recent chats "
    "with their last message and unread counts; with a chat name, that chat's latest messages. Only when the owner asks "
    "to check or read their phone's WhatsApp. It opens WhatsApp on the phone. To answer someone, propose "
    "phone_whatsapp_reply.",
    {"chat": "a person's or group's name, or empty for the recent chats"},
)
def phone_whatsapp_messages(chat: str = "") -> str:
    chat = " ".join(str(chat or "").split())
    if not _busy():
        return "The phone is busy with something else right now."
    try:
        if not chat:
            screen, problem = open_whatsapp()
            if screen is None:
                return problem
            lines = screen_lines(screen, 40)
            return "WhatsApp chats on the phone, top first (name, last message, time, unread count):\n" + "\n".join(lines)
        screen, problem = open_chat(chat, exact=False)
        if screen is None:
            return problem
        lines = message_lines(screen)[-15:]
        if not lines:
            return f"The chat with {chat_title(screen) or chat} is open on the phone, but I can't see any messages in it."
        return f"WhatsApp chat with {chat_title(screen) or chat}, oldest of the latest first:\n" + "\n".join(lines)
    finally:
        _phone_busy.release()


@quick_tool(
    "phone_whatsapp_open_chat",
    "Open WhatsApp on the owner's PHONE, or one chat in it ('open WhatsApp on my phone', 'open Mom's chat on my phone'). "
    "It only opens; to send words propose phone_whatsapp_reply.",
    {"chat": "a person's or group's name, or empty for WhatsApp itself"},
    final=True,
)
def phone_whatsapp_open_chat(chat: str = "") -> str:
    chat = " ".join(str(chat or "").split())
    if not _busy():
        return "The phone is busy with something else right now."
    try:
        if not chat:
            screen, problem = open_whatsapp()
            return "WhatsApp is open on your phone." if screen else problem
        screen, problem = open_chat(chat, exact=False)
        return f"{chat_title(screen) or chat}'s chat is open on your phone." if screen else problem
    finally:
        _phone_busy.release()


@quick_tool(
    "phone_open_app",
    "Open an app on the owner's PHONE by name ('open Maps on my phone', 'open Instagram on my phone'). Not for apps on "
    "the laptop (that is the open_app action).",
    {"name": "the app's name"},
    final=True,
)
def phone_open_app(name: str) -> str:
    data, problem = _ask("open_app", name=str(name or "").strip())
    return f"Opened {data.get('app') or name} on your phone." if data is not None else problem


@quick_tool(
    "phone_press",
    "Press the phone's back, home or recents button.",
    {"button": "back, home or recents"},
    final=True,
)
def phone_press(button: str = "back") -> str:
    button = str(button or "back").strip().lower()
    if button not in {"back", "home", "recents"}:
        return "I can press back, home or recents on the phone."
    data, problem = _ask(button)
    return f"Pressed {button} on your phone." if data is not None else problem


@quick_tool(
    "phone_scroll",
    "Scroll the screen of the owner's phone up, down, left or right. 'down' shows what is lower on the page.",
    {"direction": "up, down, left or right"},
    final=True,
)
def phone_scroll(direction: str = "down") -> str:
    data, problem = _ask("scroll", direction=str(direction or "down"))
    return f"Scrolled {str(direction).strip().lower()} on your phone." if data is not None else problem


@quick_tool(
    "phone_read_screen",
    "The text on the owner's PHONE screen right now: labels, messages, buttons. Use it to see what is open on the phone, "
    "and before proposing phone_tap, to learn the exact label to tap.",
)
def phone_read_screen() -> str:
    screen, problem = read_screen()
    if screen is None:
        return problem
    lines = screen_lines(screen)
    return f"On the phone (app {screen.package or 'unknown'}):\n" + ("\n".join(lines) if lines else "(nothing readable)")


@quick_tool(
    "phone_screenshot",
    "Take a screenshot of the owner's PHONE and answer a question about it (what is open, what a message or an error "
    "says, what an app looks like). For the laptop's screen use look_at_screen.",
    {"question": "what the owner wants to know about the phone's screen"},
)
def phone_screenshot(question: str = "") -> str:
    from jarvis.tools import screen as laptop_screen

    data, problem = _ask("screenshot")
    if data is None:
        return problem
    try:
        picture = base64.b64decode(str(data.get("image") or ""), validate=False)
    except ValueError:
        picture = b""
    if not picture:
        return "The phone sent an empty screenshot."
    question = str(question or "").strip() or "Describe what is on the screen."
    prompt = (
        "This is a screenshot of the user's Android phone. Answer briefly and concretely, in plain words, for someone "
        f"who will hear it spoken. If they want text read out, copy it word for word. Question: {question}"
    )
    try:
        return laptop_screen.ask_vision(prompt, picture)[:2000] or "I couldn't make anything out."
    except laptop_screen.VisionError as error:
        return f"I couldn't look at the phone's screen: {error}"


# ---- the approved actions (engine.py: phone_whatsapp_reply, phone_tap, phone_type; always asked, never trusted) ----


def whatsapp_send(chat: str, text: str) -> str:
    """Send `text` to the chat named `chat` in WhatsApp on the phone, after the owner approved exactly this. Says "sent"
    only when the message box emptied and the message shows in the chat."""
    chat, text = " ".join(str(chat or "").split()), " ".join(str(text or "").split())
    if not chat or not text or len(text) > MAX_TEXT:
        return "I need a chat name and a message of up to 1000 characters."
    if not _busy():
        return "The phone is busy with something else right now."
    try:
        opened, problem = open_chat(chat, exact=True)
        if opened is None:
            return problem
        title = chat_title(opened) or chat
        box = entry_box(opened)
        if box is None:
            return "I couldn't find the message box in that chat."
        if box_text(box).strip():
            return f"There is already a half-written message in {title}'s chat, so I didn't send anything. Clear it first."
        _, problem = _ask("type", text=text)
        if problem:
            return problem
        typed, problem = wait_for(lambda s: norm(box_text(entry_box(s))) == norm(text))
        if typed is None:
            _ask("type", text="")  # take back whatever got typed; nothing was sent
            return problem or "The text didn't land in the message box as written, so I didn't send it."
        button = send_button(typed)
        if button is None:
            _ask("type", text="")
            return "I couldn't find WhatsApp's send button, so nothing was sent."
        x, y = _centre(button)
        _, problem = _ask("tap", x=x, y=y)
        if problem:
            return problem
        after, problem = wait_for(lambda s: entry_box(s) is not None and not box_text(entry_box(s)).strip())
        if after is None:
            return f"I tapped send, but the message is still in the box, so check {title}'s chat on your phone."
        shown = any(norm(line.split(": ", 1)[-1]) == norm(text) for line in message_lines(after)[-4:])
        if shown:
            return f"Sent to {title} on WhatsApp: {text}"
        return f"Sent to {title} on WhatsApp (the message box emptied; I couldn't see the message itself yet): {text}"
    finally:
        _phone_busy.release()


def tap_target(target: str) -> str:
    """Tap the label `target` on the phone's screen (the owner approved it)."""
    target = " ".join(str(target or "").split())
    if not target:
        return "Tell me what to tap on the phone."
    data, problem = _ask("tap", text=target)
    return f"Tapped {target} on your phone." if data is not None else problem


def type_text(text: str) -> str:
    """Type `text` into the box on the phone that has the cursor (the owner approved it)."""
    text = str(text or "").strip()
    if not text:
        return "Tell me what to type on the phone."
    data, problem = _ask("type", text=text[:MAX_TEXT])
    return "Typed it on your phone." if data is not None else problem


def run_action(name: str, arguments: dict) -> str:
    if name == "phone_whatsapp_reply":
        return whatsapp_send(arguments.get("chat", ""), arguments.get("text", ""))
    if name == "phone_tap":
        return tap_target(arguments.get("target", ""))
    if name == "phone_type":
        return type_text(arguments.get("text", ""))
    return f"I can't do {name} on the phone."
