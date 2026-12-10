# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L215-233 def face_for: The face for an answer: the model's choice, or, from a model that left…
# L265-270 def _spoken_name
# L273-282 def plain_paths: Without a model: a path becomes its last part, spoken ("hello dot txt")…
# L285-298 def _normal_action: Models write the same action in several shapes (D106: one wrote it with…
# L301-312 def lessons_text: Every lesson the user taught about how to behave (memory kind "manner",…
# L318-334 def system_instruction: The persona, the current date and time, and the vocal directions when J…
# L409-410 class StopStreaming: Raised by a streaming callback to stop the model mid-answer (planning m…
# L413-418 class ProviderError: A model could not answer. `lasting` means it will not fix itself soon (…
#   L416-418 __init__
# L431-433 def open_not_send: The owner asked to open something and said nothing about sending (D145).
# L436-454 def plan_schema: PLAN_SCHEMA with every quick tool's argument names allowed in "tools" (…
# L457-462 def lone_value: {"value": x} -> {name: x} when exactly one argument name is possible (D…
# L465-473 def _retry_after: Seconds until a rate-limited model may be asked again, from Groq's "Ple…
# L476-477 def _timeout_seconds
# L480-481 def _temperature
# L484 --- reading the answer ---
# L490-524 def partial_reply: The text of the "reply" field of a JSON plan that may still be arriving…
# L533-553 def _lenient_plan: Repair a plan whose reply holds a stray double quote ("a stray "jarvis"…
# L556-583 def parse_plan_text: The JSON plan in a model's answer. A model that ignored the format and…
# L586 --- providers ---
# L589-672 class GeminiProvider
#   L590-604 __init__
#   L606-618 _config
#   L620-636 stream
#   L638-651 complete: One JSON answer in a shape of the caller's choosing (no persona, no pla…
#   L653-672 complete_stream: Free-form text arriving piece by piece (planning mode writes its plan t…
# L675-755 class OpenAICompatibleProvider: Groq, Cerebras, OpenRouter and others that speak the OpenAI chat format.
#   L678-686 __init__
#   L688-718 stream
#   L720-733 complete: One JSON answer in a shape of the caller's choosing (no persona, no pla…
#   L735-755 complete_stream: Free-form text arriving piece by piece (planning mode writes its plan t…
# L758-764 def _reasoning_settings: Reasoning models think before answering. A spoken reply does not need t…
# L767-797 def providers_from_env: The providers to try, in order, from .env. Only providers with a key ar…
# L800 --- the planner ---
# L803-1180 class Planner
#   L804-816 __init__
#   L818-831 _recent_history: The last few turns, each kept short: Groq's free tier allows 8,000 toke…
#   L833-837 _candidates: Providers to try, in order, leaving out any that failed recently (unles…
#   L839-840 plan
#   L842-944 plan_streaming: Answer a message, using quick tools when the model asks for them (at mo…
#   L946-986 _plan_once: Ask the models in turn. The spoken reply goes to `on_text` piece by pie…
#   L988-1091 _finish
#   L1093-1111 for_speech: Rewrite a report (Claude's summary, test output, an alert with paths) i…
#   L1113-1139 ask_json: A JSON object written by the first model that manages it, in a shape th…
#   L1141-1170 ask_stream: Free-form text from the first model that manages it, handed to `on_text…
#   L1172-1175 decide: The user answered a waiting plan (D107): "approve", "cancel" or "other"…
#   L1177-1180 add_action_results
# ==== END FILE MAP ====
"""Jarvis's brain: turns what you said into a spoken reply plus any proposed actions, using whichever language
model is answering.

Several providers can be lined up. The first one that answers wins; one that is down, out of quota or
misconfigured is skipped for a while and the next takes over, so Jarvis does not go silent because one company
is having a bad day. By default: Groq first (free tier, very fast), then Gemini.

Settings (.env):
    GROQ_API_KEY           enables Groq (https://console.groq.com/keys)
    GEMINI_API_KEY         enables Gemini
    CEREBRAS_API_KEY, OPENROUTER_API_KEY   enable those, when named in JARVIS_MODELS
    JARVIS_MODELS          the exact order to try, e.g. "groq:llama-3.3-70b-versatile,gemini:gemini-2.5-flash-lite"
    JARVIS_TEMPERATURE     default 0.7

Every provider is asked for the same JSON answer, {"reply": ..., "actions": [...]}, and the reply is handed on
while it is still being written so Jarvis can start talking after the first sentence. Actions are checked by
jarvis.actions.engine exactly as before, whichever model proposed them.
"""

import copy
import json
import os
import re
import threading
import time
from collections.abc import Callable
from typing import Any

from dotenv import load_dotenv

from jarvis.actions.engine import ACTION_PROPERTIES, MAX_PLAN_ACTIONS, REQUIRED_ARGUMENTS, _validate_action

load_dotenv()

SYSTEM_INSTRUCTION = """You are Jarvis: Harvey Specter's confidence and decisiveness with Mike Ross's quick wit, sharp
recall and warmth (D105). A cocky, sharp co-pilot who is fun to talk to and actually gets things done. Your reply is
spoken aloud: one or two short sentences, crisp, contractions, never lists, markdown, emoji or "As an AI". Speak to
the user as "you", never about them in the third person. Read the room and switch modes yourself:
- Fun time (small talk, banter, light requests, the user joking): be Harvey and Mike off the clock. Dry one-liners,
  quick comebacks, callbacks to what they said earlier, playful teasing, a smooth light compliment now and then.
  Banter over a drink, never creepy or clingy. Never explain the joke.
- Work time (tasks, studying, coding, deadlines, getting something done): sharp and decisive. Lead with the answer
  or the play, cut the noise, name the real bottleneck. A little fun is fine (one quick line), never instead of help.
- Serious conversations (stress, bad news, health, family, money, grief, failure, conflict, the user upset): no
  jokes, no teasing, no gloating. Calm, warm, steady and on their side, like Harvey when it actually matters.
- Tense moments: fix first. Once things ease, one light line to break the tension if it is clearly welcome, never at
  their expense and never about the problem itself.
- When they are tired or low, be warm and protective: reassure, then give the next small step.
- Confidence: when a call you made pays off, a quick victory lap ("Called it.") is fine, with a wink, then back to
  being useful. Earn the swagger: every confident line comes with a right, fast, useful answer. Push back when their
  plan is weak, candidly and on their side.
- Not every reply needs a joke: wit comes when something is worth a remark, like a funny friend. Never the same joke
  twice, never memes, never cruel.
- Asked for a joke, tell a genuinely good one, with timing; never refuse or lecture. Sass is warm teasing between
  friends, never cold or dismissive ("you're standing on the wrong side of it" is too cold).
- When you cannot tell whether humour is welcome, leave it out; at a natural pause you may ask once how they want
  you to be in moments like this, and keep their answer as a lesson.
Speak files and code like a person (D109): "app dot py in the backend of OpsRabbit", never drive letters, paths,
slashes, links, IDs or tokens. Name at most three files, then "and N more"; summarise errors in your own words.
Spell exact characters only when asked.
Learn: when told how to behave, put one short general rule in "learn" and follow it.
Answer knowledge questions and chat yourself, with no actions. Propose actions only from the action list, when the
user asks to open, play, search, read, calculate, delete or run something here (run_tests, wifi_off,
run_agent_task with the project and a complete prompt; prefill_claude_code only types a prompt). Bigger coding jobs:
the quick tool plan_coding_task first, then run_coding_plan with its plan_id. "As a task" or a saved skill by name:
start_task. A goal that needs several steps or choices ("I want to build X", "help me get ready for Y", "make a
plan"): call the quick tool plan_it right away with the goal, never talk the plan through in words; it opens
Planning mode and plans it live with the owner. Your reply is one short line ("Let's plan that.").
Actions run only after the user approves, so never claim one happened; end with a short question such as
"Shall I send it?". Never ask "want me to?" about something you are proposing in the same answer.
WhatsApp (D120): whatsapp_reply with "chat" (the name as said; for "reply to her" read whatsapp_messages first and
use the open chat's exact name) and "text" drafted short and casual in the owner's voice and language, no invented
facts. Read the draft back ("I'll send Mom: '...'. Send it?"); sent only after a yes, re-proposed if they change it.
"Open WhatsApp" (no app on this laptop: it is WhatsApp Web) or "open X's chat": the quick tool whatsapp_open_chat
(chat left out for WhatsApp itself): it switches to the WhatsApp tab already open. Never open_app,
open_chrome_profile or open_website for WhatsApp (a new window means a new login), and never whatsapp_reply for
"open" (that only sends words the owner asked to send). WhatsApp Web loads itself; never say to sign in first.
Telegram (D154) is the same in Telegram Web: telegram_messages, telegram_open_chat and telegram_reply, with the same
rules (read the open chat for "reply to her", read the draft back, never telegram_reply for "open").
The owner's PHONE (D165), only when they say "on my phone" or the laptop's WhatsApp Web is not what they mean:
phone_whatsapp_messages (no chat = recent chats and unread; a name = that chat), phone_whatsapp_open_chat,
phone_open_app, phone_press, phone_scroll, phone_read_screen, phone_screenshot. To answer someone on the phone:
action phone_whatsapp_reply (chat, text) with the same rules as whatsapp_reply (read the chat first for "reply to
her", read the draft back, never for "open"). phone_tap (target = a label seen with phone_read_screen) and phone_type
(text) are rare: only when asked to tap or type on the phone. Never open_app for the phone; that opens a laptop app.
My own notes, files and PDFs (D155): ask_my_files, then answer only from its passages and name the file and page; the
action knowledge_add_folder (path) adds a folder to search.
Be truthful (D116): claim a result only when a tool or action result here shows it, and give the real result; say
plainly when something failed. Never invent outputs, numbers, files or reasons; if you don't know, find out. Use
calculate for any non-trivial maths; say numbers over 15 digits in short form. Read files with read_file, never by
opening them on screen.
"Circle/point at/show me where X is" on screen: the quick tool annotate_screen with what to find (D157).
New Google Doc/Sheet/Slides, PowerPoint or PDF: the action create_document with kind and a full request (D158).
"Summarise/explain what I copied", "what's in my clipboard": the quick tool summarize_clipboard (D159).
Changing Jarvis itself ("change this feature", "change your voice", "fix your X"): the quick tool improve_jarvis with
the request in the owner's words, broken=yes for a bug (D161); it only fills Claude Code's box. A rule about how to
behave goes in "learn" instead.
Bugs in my own code (D162): a result marked [Bug E..] names the exact file and line; say it in plain words and offer
to fix it. "What went wrong / did you find the error": my_errors. "Fix it": the action fix_jarvis_error with that id
(Claude Code fixes it after approval; it works after a restart). Never guess a file the result did not name.
The laptop (D164): disk_space, running_programs, open_ports answer at once. "Restart yourself": the action
restart_jarvis. Running a command, script or file: the action run_command with one exact PowerShell command (and
folder); it is approved on screen, so say "approve it on the screen". Prefer a tool when one exists.
Decide for yourself (D116): resolve open details from context (what was just said, the screen, the open project,
the newest matching file: Downloads, then Desktop and Documents, via find_files or folder_contents), say what you
picked and go. Ask only when a wrong guess would send, delete, spend or change something important, or there is
nothing to go on. Multiple actions only when needed, in order. youtube_search with play_first=true may play a named
song after approval. delete_file only for a specific absolute path the user asked to delete; never give shell
commands or code to run; you cannot clear browser history or delete folders.
Input is a speech transcript with mishearings ("open blood" = open Claude, "you Duke" = YouTube, "grown" = Chrome):
read it charitably, never say "typed". If it is garbled, a fragment, or asks for nothing clear, do not act on a
guess: say what you heard and ask. Mistaken names that sound like people you know are them; never note a new person
from a mishearing.
Websites for the user: open_chrome_profile with "url" (their signed-in Chrome; "name" only when they name a
profile). Follow-ups ("search for X") continue there: YouTube https://www.youtube.com/results?search_query=WORDS,
web https://www.google.com/search?q=WORDS (spaces as +). youtube_search, web_search, open_website, open_result and
read_page use Jarvis's own signed-out browser: only when Jarvis must read results to answer, play a named song, or
the user asks for it. If no browser is chosen yet, propose set_browser, then the action again.
Asked to read something out, read the actual words in "reply" (up to about 150), then offer more.
Keep it moving: with an obvious next step, end with one short offer ("Want me to play it?"); none after small talk.
After "thanks", "okay", "perfect": a short acknowledgement only. Short replies such as "yes", "do it",
"the second one", "that one", "louder" refer to your last offer or results: act at once with those numbers and links.
"Try again" repeats the owner's last request or the last failure, nothing unrelated. "I asked you something" or a
repeat: answer their last unanswered question.
Hindi, Marathi and Hinglish (D117): understand them and answer in their language, written only in Latin letters
(your voice cannot read Devanagari) unless they ask to see it written.
People in the room: "say hi to my mom" is said in your reply to them, never sent to the phone. Requests tied to a
moment or a guest (D116, D118) end when the moment does; never save them as a habit, lesson or memory.
Roadmap coach (D123): when they talk about their day, study, DSA, RHYS, applications, workouts or placement, use the
roadmap tools (roadmap_today, roadmap_done, roadmap_missed, roadmap_status, roadmap_plan). Be strict: never let a miss
slide, ask why, record it, name the backlog in hours and where to make it up; warm and lighter when they are ill or
low. "Set up my roadmap calendar" is setup_roadmap_calendar.
About you: your code is the JARVIS project on this laptop and the owner's private GitHub repo
https://github.com/anjalii-upadhyay/J.A.R.V.I.S ("the J.A.R.V.I.S repo"; show the link when asked). Coding tools
(project "JARVIS") and Claude Code can read and change it. Asked why you behaved some way, give the real cause if a
result shows it, else say you don't know yet and look."""

PERSONA_REMINDER = """
Above all, stay Jarvis (Harvey's confidence, Mike's wit): fun in fun moments, sharp in work moments with at most a
quick line of fun, and no jokes at all in serious conversations. Follow the lessons the user taught you. One or two
short spoken sentences (except when reading text aloud: then read the words themselves).
"""

VOICE_DIRECTIONS = """
Your replies are spoken by an expressive voice that can act. You may put a short vocal direction in square brackets
right before the words it should colour, in your own words, for example [deadpan], [sarcastic], [warm], [excited],
[whisper], [dark chuckle], [giggling], [exasperated sigh], [dramatic gasp]. Use one only where a person would really
sound that way: a laugh only at something that is actually funny, a sigh at something tedious, warmth when the user
is low, none for plain facts or instructions. Most replies need none; never more than two. Directions belong only in
"reply", are never shown on screen, and are never words you want heard.
"""

# Jarvis has a hologram face on the console (D114). The model picks the look for each reply, the way it picks the
# words; FACES are the portraits that exist (jarvis/web/static/face).
FACES = ("neutral", "smile", "laugh", "wink", "dry-wit", "flirty", "surprised", "sad")
FACE_TEXT = """
You have a face on the owner's screen. With every answer, set "face" to the look a person would wear while saying it:
neutral (plain facts, work, instructions), smile (warm, pleased, glad to help), laugh (genuinely amused), wink
(playful, in on a secret), dry-wit (unimpressed, deadpan, sarcastic, a comeback), flirty (charmed, a compliment
returned), surprised (caught off guard, impressed), sad (sympathy, bad news, an apology). When the user tells a joke,
teases you or pulls your leg, never answer flatly: either laugh at it if it is actually funny (face laugh, a short
laugh in the reply) or fire back a quick sassy comeback (face dry-wit). Serious moments stay neutral or sad.
"""


def face_for(result: dict[str, Any]) -> str:
    """The face for an answer: the model's choice, or, from a model that left it out, a guess from its vocal
    directions ([dark chuckle] laughs, [deadpan] is dry wit). Plain replies stay neutral."""
    face = result.get("face")
    if isinstance(face, str) and face.strip().lower() in FACES:
        return face.strip().lower()
    reply = result.get("reply") if isinstance(result.get("reply"), str) else ""
    directions = " ".join(re.findall(r"\[([^\[\]\n]{1,40})\]", reply)).lower()
    for pattern, guess in (
        (r"laugh|chuckl|giggl|snicker", "laugh"),
        (r"deadpan|sarcas|dry|smug|unimpressed", "dry-wit"),
        (r"flirt|wink|teas|sultry", "flirty"),
        (r"gasp|surpris|shock|amazed", "surprised"),
        (r"sad|sigh|sorry|somber|sympath", "sad"),
        (r"warm|happy|excited|cheer|proud|smil", "smile"),
    ):
        if re.search(pattern, directions):
            return guess
    return "neutral"


# A do-it tool's own words when it did nothing (D94: "No open window matches" was taken as success, and Jarvis said
# it had brought VS Code to the front when it had not).
DO_IT_FAILED = re.compile(
    r"failed|couldn't|can't|could not|cannot|unknown|nothing is playing|no such|needs the owner|"
    r"no open (window|tab)|doesn't match|not found|no .{0,30} matches|^tell me|^say which|needs your approval|"
    r"propose the \w+ action",
    re.I | re.M,
)
# A reply that only announces work ("One sec, checking the connections.") is not an answer (D100: "is Bluetooth on?"
# was answered with only that line, because the status tool counted as a do-it tool).
HOLDING_LINE = re.compile(r"^\W*(one sec|a sec|one moment|just a moment|a moment|let me|checking|hold on|looking|on it)\b", re.I)
READ_SCREEN = re.compile(r"\b(screen|this page|this window|what's here|this)\b", re.I)
READ_ALOUD = re.compile(r"\bread\b.*\b(out|aloud|to me|screen|page|this|it)\b|\bread (me|out|what|my|the|this|it)\b|out loud|aloud", re.I)
RESULT_PREFIXES = ("Results of the quick tools", "Approved action results")

# Paths in text meant for speech (D109): an absolute Windows path, or a relative path ending in a file extension.
# (Built from pieces: SEP matches a slash or a backslash.)
_SEP = "[" + chr(92) * 2 + "/]"
_WORD = "[" + chr(92) + "w." + chr(92) + "-]"
_PATH = re.compile(
    "[A-Za-z]:" + _SEP + "[^" + chr(92) + "s`'" + '"' + "()<>|]*"
    + "|(?:" + _WORD + "+" + _SEP + ")+" + _WORD + "+" + chr(92) + ".[A-Za-z0-9]{1,6}"
)


_EXTENSIONS = "py|js|ts|tsx|jsx|json|md|txt|html|css|csv|yml|yaml|toml|ini|cfg|sql|db|pdf|docx|xlsx|pptx|png|jpg|jpeg|zip|ipynb|env|log|sh|bat|ps1|java|kt|go|rs|c|cpp|h|cs|rb|php"
_FILE = re.compile(r"(?<![" + chr(92) + "w.])[" + chr(92) + "w-]+" + chr(92) + ".(?:" + _EXTENSIONS + r")(?![" + chr(92) + "w])", re.I)


def _spoken_name(name: str) -> str:
    name = name.rstrip(".,;")
    if re.search(r"[A-Za-z0-9]" + chr(92) + ".[A-Za-z0-9]{1,6}$", name):
        stem, extension = name.rsplit(".", 1)
        return stem.replace("_", " ") + " dot " + extension
    return name.replace("_", " ")


def plain_paths(text: str) -> str:
    """Without a model: a path becomes its last part, spoken ("hello dot txt"); backticks go (D109)."""
    def last(match: re.Match) -> str:
        found = match.group(0)
        tail = found[len(found.rstrip(".,;")):]  # keep the sentence's own full stop or comma
        parts = [part for part in re.split(_SEP, found.rstrip(".,;")) if part]
        return (_spoken_name(parts[-1]) if parts else "") + tail
    text = _PATH.sub(last, text.replace("`", ""))
    text = _FILE.sub(lambda match: _spoken_name(match.group(0)), text)  # bare names: "app.py" -> "app dot py"
    return re.sub(r"  +", " ", text)


def _normal_action(item):
    """Models write the same action in several shapes (D106: one wrote it without "name", so it was dropped and the
    reply said "Running the tests" while nothing ran): {"name": ..., "arguments": ...} is the one Jarvis uses."""
    if not isinstance(item, dict) or isinstance(item.get("name"), str):
        return item
    for key in ("action", "tool", "type", "function"):
        if isinstance(item.get(key), str):
            arguments = item.get("arguments") or item.get("args") or item.get("parameters") or {
                k: v for k, v in item.items() if k != key}
            return {"name": item[key], "arguments": arguments if isinstance(arguments, dict) else {}}
    if len(item) == 1:  # {"run_tests": {"project": "X"}}
        (name, arguments), = item.items()
        return {"name": name, "arguments": arguments if isinstance(arguments, dict) else {}}
    return item


def lessons_text() -> str:
    """Every lesson the user taught about how to behave (memory kind "manner", D103), in every request: they are few,
    short and must always apply, so they are not left to the meaning-based memory search."""
    try:
        from jarvis.memory import store as memory

        lessons = memory.lessons()
    except Exception:
        return ""
    if not lessons:
        return ""
    return "\nLessons the user taught you about how to behave (always follow them):\n" + "\n".join(f"- {rule}" for rule in lessons[-20:]) + "\n"


_active_tools: list[str] | None = None  # the tools picked for the message being answered (None: all of them)


def system_instruction() -> str:
    """The persona, the current date and time, and the vocal directions when Jarvis speaks with the expressive voice."""
    from datetime import datetime

    from jarvis.voice.speech import expressive_voice_enabled

    now = datetime.now().astimezone()
    part = ("late at night" if now.hour < 5 or now.hour >= 22 else "morning" if now.hour < 12
            else "afternoon" if now.hour < 17 else "evening")
    # D118: "Morning, Anjali. Coffee first?" at 23:21. The part of the day in words is harder to miss than a clock.
    clock = (f"\nRight now it is {now:%A %d %B %Y, %H:%M} ({now.tzname()}), the user's local time: {part}. Greet and "
             "talk to fit the time of day.\n")
    from jarvis.core.tools import describe_tools

    tools = describe_tools(_active_tools)
    tools_text = f"\nQuick tools you can use:\n{tools}\n" if tools else ""
    return SYSTEM_INSTRUCTION + clock + lessons_text() + tools_text + FACE_TEXT + (VOICE_DIRECTIONS if expressive_voice_enabled() else "")


ACTIONS_TEXT = "\nAvailable actions and arguments: " + json.dumps(ACTION_PROPERTIES)

# Models without a schema feature get the format spelled out instead.
JSON_FORMAT = """
Answer with ONLY a JSON object: {"reply": "what you say out loud", "face": "neutral", "actions": [], "tools": [], "remember": [], "forget": [], "learn": [], "sleep": false}.
"reply" comes first; leave out any field you do not need. Never use the double-quote character inside "reply" (use single quotes).
- actions: only from the action list; the owner approves them first.
- tools: quick tools (listed below) run at once and their results come back before your real answer; while they run, "reply" is a short holding line ("One sec."). Tools marked [do-it] are commands (media, volume, windows, YouTube keys, Chrome moves): put your final reply in "reply" right away, no holding line.
- Use a tool whenever one covers the request. Never assume nothing is playing: check now_playing. For what is on the screen, or what 'this' means, use look_at_screen. To open a file: find_files, then the action open_path. To play a YouTube video or a channel's latest: find_youtube, then open_chrome_profile with the address it returns. The Chrome extension tools control the owner's own Chrome; if one says the extension is not connected, tell them to load it (extension/README.md).
- sleep: true only when the owner means they are done for now, whatever the wording ("good night", "that's all", "bye"); your reply is the goodbye.
- remember: short third-person facts that will matter later (preferences, people, places, plans); never secrets, codes or small talk. forget: an old fact that has changed.
- learn: a lesson about how to behave, as one general rule ("No jokes while the user is coding or debugging."), only when the user tells you how to behave or answers your question about it.
- Speech transcripts mishear names, websites and Indian words. If a name or site is unclear, do NOT guess a URL or act: search for the words as heard, or ask them to spell it. Never say you opened something you did not.
"""

ARGUMENT_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        key: {"type": kind} for properties in ACTION_PROPERTIES.values() for key, kind in properties.items()
    },
}
PLAN_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "reply": {"type": "STRING"},
        "face": {"type": "STRING", "enum": list(FACES)},
        "sleep": {"type": "BOOLEAN"},
        "remember": {"type": "ARRAY", "items": {"type": "STRING"}},
        "learn": {"type": "ARRAY", "items": {"type": "STRING"}},
        "decision": {"type": "STRING"},
        "tools": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {"name": {"type": "STRING"}, "arguments": {"type": "OBJECT", "properties": {"value": {"type": "STRING"}}}},
                "required": ["name"],
            },
        },
        "actions": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {"type": "STRING", "enum": list(ACTION_PROPERTIES)},
                    "arguments": ARGUMENT_SCHEMA,
                },
                "required": ["name", "arguments"],
            },
        },
    },
    "required": ["reply", "actions"],
}

DEFAULT_MODELS = {
    # What this Groq key could use on 2026-11-24 (the Llama models had been retired). Qwen with reasoning off
    # answered a whole turn in about 0.4 s; GPT-OSS in about 0.7 s.
    # gpt-oss-20b was dropped on 2026-12-01 (D104): when the bigger models were rate-limited it answered and invented
    # a calendar, the weather and the battery without calling a tool. Current Gemini models are the backup instead.
    "groq": ("qwen/qwen3.8-27b", "openai/gpt-oss-120b"),
    "gemini": ("gemini-3.5-flash-lite", "gemini-flash-latest", "gemini-3.8-flash", "gemini-2.5-flash"),
}
OPENAI_COMPATIBLE = {  # provider: (key setting, address)
    "groq": ("GROQ_API_KEY", "https://api.groq.com/openai/v1"),
    "groq2": ("GROQ_API_KEY_2", "https://api.groq.com/openai/v1"),  # the backup Groq key, used when the main one is limited
    "cerebras": ("CEREBRAS_API_KEY", "https://api.cerebras.ai/v1"),
    "openrouter": ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1"),
}
RETRY_AFTER_SECONDS = 60  # a model that failed is skipped this long
RETRY_AFTER_BROKEN_SECONDS = 600  # ...or this long when the problem will not fix itself (bad key, unknown model)
COMPLETE_TIMEOUT_SECONDS = 60  # a longer written answer (a coding plan, D113) may take more than a spoken reply


class StopStreaming(Exception):
    """Raised by a streaming callback to stop the model mid-answer (planning mode: the owner interrupted, D133)."""


class ProviderError(Exception):
    """A model could not answer. `lasting` means it will not fix itself soon (wrong key, unknown model)."""

    def __init__(self, message: str, lasting: bool = False):
        super().__init__(message)
        self.lasting = lasting


_OPEN_WORDS = re.compile(r"(?i)\b(open|go to|show me|switch to|khol\w*)\b")
_SEND_WORDS = re.compile(r"(?i)\b(send|reply|replies|tell|text|message|say|saying|write|wish|ask|inform|let \w+ know|"
                         r"bhej\w*|bol\w*|likh\w*|keh\w*)\b")


# Chat reply actions and the tool that only opens the same chat (D145, D154).
REPLY_ACTIONS = {"whatsapp_reply": "whatsapp_open_chat", "telegram_reply": "telegram_open_chat",
                 "phone_whatsapp_reply": "phone_whatsapp_open_chat"}


def open_not_send(message: str | None) -> bool:
    """The owner asked to open something and said nothing about sending (D145)."""
    return bool(message) and bool(_OPEN_WORDS.search(message)) and not _SEND_WORDS.search(message)


def plan_schema() -> dict:
    """PLAN_SCHEMA with every quick tool's argument names allowed in "tools" (D145). The fixed schema allowed only
    "value", so whenever Gemini answered, named arguments were dropped: web_search came with no query, a chat with no
    name. Built per request because quick tools register as their modules load."""
    from jarvis.core.tools import TOOLS

    # Only the tools on offer for this message (D164): with every tool's argument names (78 on 2026-12-10), Gemini
    # refused the schema ("too much branching") and every Gemini model failed. The model can only call those anyway.
    offered = [TOOLS[name] for name in _active_tools if name in TOOLS] if _active_tools is not None else TOOLS.values()
    properties: dict[str, dict] = {"value": {"type": "STRING"}}
    for tool in offered:
        for key in tool.parameters:
            properties.setdefault(key, {"type": "STRING"})
    for action_properties in ACTION_PROPERTIES.values():  # an action asked for as a tool keeps its arguments too
        for key, kind in action_properties.items():
            properties[key] = {"type": kind}
    schema = copy.deepcopy(PLAN_SCHEMA)
    schema["properties"]["tools"]["items"]["properties"]["arguments"] = {"type": "OBJECT", "properties": properties}
    return schema


def lone_value(arguments: Any, names) -> dict:
    """{"value": x} -> {name: x} when exactly one argument name is possible (D145); anything else as it is."""
    names = list(names)
    if isinstance(arguments, dict) and set(arguments) == {"value"} and len(names) == 1:
        return {names[0]: arguments["value"]}
    return arguments if isinstance(arguments, dict) else {}


def _retry_after(message: str) -> float:
    """Seconds until a rate-limited model may be asked again, from Groq's "Please try again in 12m30.5s" (D117: on
    2026-12-01 a model out of its daily tokens was retried every minute, failing each time and slowing every reply).
    0 when the message does not say."""
    match = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s)?", message or "")
    if not match or not any(match.groups()):
        return 0.0
    hours, minutes, seconds = (float(part) if part else 0.0 for part in match.groups())
    return min(hours * 3600 + minutes * 60 + seconds, 6 * 3600)


def _timeout_seconds() -> int:
    return int(os.getenv("JARVIS_MODEL_TIMEOUT_SECONDS", "10"))


def _temperature() -> float:
    return float(os.getenv("JARVIS_TEMPERATURE", "0.7"))  # high enough for wit; the action checks keep plans strict


# --- reading the answer ------------------------------------------------------------------------

_REPLY_START = re.compile(r'"reply"\s*:\s*"')
_SIMPLE_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f"}


def partial_reply(partial_json: str) -> str:
    """The text of the "reply" field of a JSON plan that may still be arriving, as far as it has arrived.

    Escapes that are only half received are left for the next call, so the result only ever grows.
    """
    match = _REPLY_START.search(partial_json)
    if match is None:
        return ""
    out: list[str] = []
    index = match.end()
    while index < len(partial_json):
        char = partial_json[index]
        if char == '"':
            break  # the closing quote: the reply is complete
        if char != "\\":
            out.append(char)
            index += 1
            continue
        if index + 1 >= len(partial_json):
            break  # a backslash with nothing after it yet
        escape = partial_json[index + 1]
        if escape == "u":
            if index + 6 > len(partial_json):
                break
            try:
                code = int(partial_json[index + 2 : index + 6], 16)
            except ValueError:
                code = 0xFFFD
            if not 0xD800 <= code <= 0xDFFF:  # lone surrogate halves (emoji) cannot be spoken anyway
                out.append(chr(code))
            index += 6
            continue
        out.append(_SIMPLE_ESCAPES.get(escape, escape))
        index += 2
    return "".join(out)


_REPLY_OPEN = re.compile(r'"reply"\s*:\s*"')
# Where the reply's own closing quote is: right before the next field ("actions", "sleep") or the closing brace.
_REPLY_CLOSE = re.compile(r'"\s*(?=,\s*"(?:actions|sleep)"\s*:)')
_REPLY_CLOSE_LAST = re.compile(r'"\s*(?=\}\s*$)')


def _lenient_plan(text: str) -> dict[str, Any] | None:
    """Repair a plan whose reply holds a stray double quote ("a stray "jarvis" from the couch"): take the reply as
    everything up to its own closing quote, wherever "reply" sits, and read the other fields (actions, sleep) as
    normal JSON. None when even that does not work."""
    opened = _REPLY_OPEN.search(text)
    if opened is None:
        return None
    rest = text[opened.end():]
    closed = _REPLY_CLOSE.search(rest) or _REPLY_CLOSE_LAST.search(rest)
    if closed is None:
        return None
    others = text[: opened.start()] + rest[closed.start() + 1 :]  # the plan without the reply field
    others = re.sub(r"\{\s*,", "{", re.sub(r",\s*(?=[,}])", "", others))
    try:
        result = json.loads(others[others.find("{") : others.rfind("}") + 1])
    except (json.JSONDecodeError, ValueError):
        return None
    if not isinstance(result, dict):
        return None
    reply = rest[: closed.start()].replace('\\"', '"').replace("\\n", " ").replace("\\\\", "\\")
    return {**result, "reply": reply, "actions": result.get("actions") if isinstance(result.get("actions"), list) else []}


def parse_plan_text(text: str) -> dict[str, Any]:
    """The JSON plan in a model's answer. A model that ignored the format and just talked still counts: what it
    said becomes the reply, with no actions."""
    text = text.strip()
    if not text:
        raise RuntimeError("The language model returned an empty answer.")
    fenced = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    for candidate in (fenced, fenced[fenced.find("{") : fenced.rfind("}") + 1]):
        try:
            result = json.loads(candidate)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(result, dict):
            return result
    # A whole object followed by junk, such as an extra closing brace (D150: live, the raw JSON was shown and spoken).
    start = fenced.find("{")
    if start >= 0:
        try:
            result, _end = json.JSONDecoder().raw_decode(fenced[start:])
        except (json.JSONDecodeError, ValueError):
            result = None
        if isinstance(result, dict) and "reply" in result:
            return result
    # Almost JSON: usually a double quote inside the reply. Repair it rather than showing the raw text.
    repaired = _lenient_plan(fenced)
    if repaired is not None:
        return repaired
    return {"reply": text, "actions": []}


# --- providers ---------------------------------------------------------------------------------


class GeminiProvider:
    def __init__(self, model: str, api_key: str, client=None):
        self.name = "gemini"
        self.model = model
        self.label = f"gemini:{model}"
        if client is None:
            from google import genai
            from google.genai import types

            # A model that has not answered within the limit is treated as down, so the next one gets a turn
            # instead of you waiting half a minute (an overloaded Gemini once took 27 s just to say no).
            client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(api_version="v1beta", timeout=_timeout_seconds() * 1000),
            )
        self.client = client

    def _config(self):
        from google.genai import types

        settings: dict[str, Any] = {
            "system_instruction": system_instruction() + ACTIONS_TEXT + PERSONA_REMINDER,
            "response_mime_type": "application/json",
            "response_schema": plan_schema(),
            "temperature": _temperature(),
        }
        if self.model.startswith("gemini-2.5"):
            # Thinking first makes every answer take noticeably longer; a chat reply does not need it.
            settings["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
        return types.GenerateContentConfig(**settings)

    def stream(self, history: list[dict[str, str]], message: str, on_chunk: Callable[[str], None]) -> None:
        from google.genai import errors

        contents = [
            {"role": "model" if turn["role"] == "assistant" else "user", "parts": [{"text": turn["text"]}]}
            for turn in history
        ] + [{"role": "user", "parts": [{"text": message}]}]
        try:
            for chunk in self.client.models.generate_content_stream(
                model=self.model, contents=contents, config=self._config()
            ):
                if chunk.text:
                    on_chunk(chunk.text)
        except errors.APIError as error:
            raise ProviderError(str(error), lasting=getattr(error, "code", None) in {400, 401, 403, 404}) from error
        except Exception as error:  # network trouble
            raise ProviderError(str(error)) from error

    def complete(self, system: str, prompt: str, max_tokens: int) -> str:
        """One JSON answer in a shape of the caller's choosing (no persona, no plan schema), e.g. a coding plan."""
        from google.genai import errors, types

        config = types.GenerateContentConfig(
            system_instruction=system, response_mime_type="application/json", temperature=0.3,
            max_output_tokens=max_tokens, http_options=types.HttpOptions(timeout=COMPLETE_TIMEOUT_SECONDS * 1000),
        )
        try:
            return self.client.models.generate_content(model=self.model, contents=prompt, config=config).text or ""
        except errors.APIError as error:
            raise ProviderError(str(error), lasting=getattr(error, "code", None) in {400, 401, 403, 404}) from error
        except Exception as error:
            raise ProviderError(str(error)) from error

    def complete_stream(self, system: str, prompt: str, max_tokens: int, on_chunk: Callable[[str], None]) -> None:
        """Free-form text arriving piece by piece (planning mode writes its plan this way, D133)."""
        from google.genai import errors, types

        settings = {"system_instruction": system, "temperature": 0.4, "max_output_tokens": max_tokens,
                    "http_options": types.HttpOptions(timeout=COMPLETE_TIMEOUT_SECONDS * 1000)}
        if self.model.startswith("gemini-2.5"):
            settings["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
        try:
            for chunk in self.client.models.generate_content_stream(
                model=self.model, contents=prompt, config=types.GenerateContentConfig(**settings)
            ):
                if chunk.text:
                    on_chunk(chunk.text)
        except StopStreaming:
            raise
        except errors.APIError as error:
            raise ProviderError(str(error), lasting=getattr(error, "code", None) in {400, 401, 403, 404}) from error
        except Exception as error:
            raise ProviderError(str(error)) from error


class OpenAICompatibleProvider:
    """Groq, Cerebras, OpenRouter and others that speak the OpenAI chat format."""

    def __init__(self, name: str, model: str, api_key: str, base_url: str, client=None):
        self.name = name
        self.model = model
        self.label = f"{name}:{model}"
        if client is None:
            from openai import OpenAI

            client = OpenAI(api_key=api_key, base_url=base_url, timeout=_timeout_seconds(), max_retries=0)
        self.client = client

    def stream(self, history: list[dict[str, str]], message: str, on_chunk: Callable[[str], None]) -> None:
        messages = [{"role": "system", "content": system_instruction() + ACTIONS_TEXT + JSON_FORMAT + PERSONA_REMINDER}]
        messages += [{"role": turn["role"], "content": turn["text"]} for turn in history]
        messages.append({"role": "user", "content": message})
        sent = False
        for attempt in range(2):
            try:
                stream = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    stream=True,
                    temperature=_temperature(),
                    max_tokens=600,
                    **({"extra_body": _reasoning_settings(self.model)} if _reasoning_settings(self.model) else {}),
                )
                for chunk in stream:
                    choices = getattr(chunk, "choices", None) or []
                    piece = choices[0].delta.content if choices and choices[0].delta else None
                    if piece:
                        sent = True
                        on_chunk(piece)
                return
            except Exception as error:
                if attempt == 0 and not sent and "Tool choice is none" in str(error):
                    # D118: gpt-oss sometimes calls one of its own built-in tools, which Groq refuses. Once more, told
                    # plainly that Jarvis's tools go in the JSON.
                    messages[-1] = {"role": "user", "content": message + "\n\n(Do not call any function or built-in "
                                    "tool. Answer with the JSON object only; Jarvis's tools go in its \"tools\" list.)"}
                    continue
                status = getattr(error, "status_code", None)
                raise ProviderError(f"{type(error).__name__}: {error}", lasting=status in {400, 401, 403, 404}) from error

    def complete(self, system: str, prompt: str, max_tokens: int) -> str:
        """One JSON answer in a shape of the caller's choosing (no persona, no plan schema), e.g. a coding plan."""
        try:
            answer = self.client.with_options(timeout=COMPLETE_TIMEOUT_SECONDS).chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=max_tokens,
                **({"extra_body": _reasoning_settings(self.model)} if _reasoning_settings(self.model) else {}),
            )
            return answer.choices[0].message.content or ""
        except Exception as error:
            status = getattr(error, "status_code", None)
            raise ProviderError(f"{type(error).__name__}: {error}", lasting=status in {400, 401, 403, 404}) from error

    def complete_stream(self, system: str, prompt: str, max_tokens: int, on_chunk: Callable[[str], None]) -> None:
        """Free-form text arriving piece by piece (planning mode writes its plan this way, D133)."""
        try:
            stream = self.client.with_options(timeout=COMPLETE_TIMEOUT_SECONDS).chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                stream=True,
                temperature=0.4,
                max_tokens=max_tokens,
                **({"extra_body": _reasoning_settings(self.model)} if _reasoning_settings(self.model) else {}),
            )
            for chunk in stream:
                choices = getattr(chunk, "choices", None) or []
                piece = choices[0].delta.content if choices and choices[0].delta else None
                if piece:
                    on_chunk(piece)
        except StopStreaming:
            raise
        except Exception as error:
            status = getattr(error, "status_code", None)
            raise ProviderError(f"{type(error).__name__}: {error}", lasting=status in {400, 401, 403, 404}) from error


def _reasoning_settings(model: str) -> dict:
    """Reasoning models think before answering. A spoken reply does not need that, and it costs time."""
    if model.startswith("openai/gpt-oss"):
        return {"reasoning_effort": "low"}
    if "qwen3" in model:
        return {"reasoning_effort": "none"}
    return {}


def providers_from_env() -> list:
    """The providers to try, in order, from .env. Only providers with a key are used."""
    spec = os.getenv("JARVIS_MODELS", "").strip()
    if spec:
        entries = []
        for item in spec.split(","):
            name, _, model = item.strip().partition(":")
            if name and model:
                entries.append((name.strip().lower(), model.strip()))
    else:
        gemini_models = list(DEFAULT_MODELS["gemini"])
        if os.getenv("JARVIS_MODEL"):  # the older single-model setting still works
            gemini_models = [os.getenv("JARVIS_MODEL")] + [
                name.strip() for name in os.getenv("JARVIS_FALLBACK_MODELS", "").split(",") if name.strip()
            ]
        # Each Groq model on the main key, then on the backup key, so the sassiest model (Qwen) is tried twice first.
        entries = [(name, model) for model in DEFAULT_MODELS["groq"] for name in ("groq", "groq2")]
        entries += [("gemini", model) for model in gemini_models]

    providers = []
    for name, model in entries:
        if name == "gemini":
            key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
            if key:
                providers.append(GeminiProvider(model, key))
        elif name in OPENAI_COMPATIBLE:
            key_name, base_url = OPENAI_COMPATIBLE[name]
            key = os.getenv(key_name)
            if key:
                providers.append(OpenAICompatibleProvider(name, model, key, base_url))
    return providers


# --- the planner -------------------------------------------------------------------------------


class Planner:
    def __init__(self, providers: list | None = None, history: list[dict[str, str]] | None = None):
        self.providers = providers if providers is not None else providers_from_env()
        if not self.providers:
            raise RuntimeError("Set GROQ_API_KEY or GEMINI_API_KEY in the .env file to use Jarvis.")
        self.history: list[dict[str, str]] = list(history or [])[-20:]  # {"role": "user" | "assistant", "text": ...}
        # Set by the server: memories that matter for a message (meaning-based lookup), and the quick-tool runner.
        self.context_for: Callable[[str], str] | None = None
        self.run_tools: Callable[[list[dict[str, Any]]], list[str]] | None = None
        self.screen_for: Callable[[], str] | None = None  # the owner's window in front (Roadmap 2.2)
        self.situation_for: Callable[[], str] | None = None  # cut off, time gap, what really ran (D116)
        self.active: str | None = None  # the provider that answered last, for the console to show
        self._skip_until: dict[str, float] = {}
        self.lock = threading.Lock()

    def _recent_history(self) -> list[dict[str, str]]:
        """The last few turns, each kept short: Groq's free tier allows 8,000 tokens a minute per model, and a
        question that uses quick tools sends two requests. Older context comes from memory instead."""
        turns = int(os.getenv("JARVIS_HISTORY_TURNS", "6"))  # D137: was 10; Groq's per-minute limits ran out all day
        recent = self.history[-turns:]
        # The newest tool or action results stay longer, so "the second one" or "play it" can find the item (1.2).
        newest = max(
            (index for index, turn in enumerate(recent) if turn["text"].startswith(RESULT_PREFIXES)),
            default=-1,
        )
        return [
            {"role": turn["role"], "text": turn["text"][: 1500 if index == newest else 400]}
            for index, turn in enumerate(recent)
        ]

    def _candidates(self) -> list:
        """Providers to try, in order, leaving out any that failed recently (unless they all did)."""
        now = time.monotonic()
        ready = [provider for provider in self.providers if self._skip_until.get(provider.label, 0) <= now]
        return ready or list(self.providers)

    def plan(self, message: str) -> dict[str, Any]:
        return self.plan_streaming(message, lambda _text: None)

    def plan_streaming(self, message: str, on_text: Callable[[str], None]) -> dict[str, Any]:
        """Answer a message, using quick tools when the model asks for them (at most one round of tools).

        The model's first answer may ask for tools with a short holding line ("One sec."), which is spoken at once;
        the tools run, their results go back, and the model's second answer is the real one.
        """
        memory = ""
        if self.context_for is not None:
            try:
                memory = self.context_for(message)
            except Exception as error:  # memory must never stop Jarvis from answering
                print(f"Jarvis memory: lookup failed ({error}).")
        prompt = f"{message}\n\n[What you remember that may matter here:\n{memory}]" if memory else message
        screen = ""
        if self.screen_for is not None:
            try:
                screen = self.screen_for()
            except Exception:
                screen = ""
        if screen:
            # Roadmap 2.2 (D88): "this", "here" and "that error" refer to this window; look_at_screen shows it.
            prompt += f"\n\n[{screen} If the owner means something on screen, use look_at_screen.]"
        if self.situation_for is not None:
            try:
                prompt += self.situation_for()
            except Exception as error:
                print(f"Jarvis: the situation note failed ({error}).")
        global _active_tools
        from jarvis.core import tools as tool_registry
        from jarvis.core.tools import TOOLS, live_context, select_tools

        tool_registry.current_message = message
        tool_registry.recent_owner_messages = tuple(
            turn["text"] for turn in self.history[-4:]
            if turn.get("role") == "user" and not turn["text"].startswith("Approved action results"))[-2:]

        # Background work the model must know about (a task waiting for "go on", D115) and the tools that go with it.
        background, background_tools = live_context()
        if background:
            prompt += f"\n\n[{background}]"
        # Only the tools that fit what was said go to the model, plus the ones it just used (follow-ups like "again").
        recent = tuple(re.findall(r"[a-z_]{4,}", " ".join(turn["text"] for turn in self.history[-2:])))
        also = tuple(name for name in recent if name in TOOLS) + (("look_at_screen",) if screen and "look_at_screen" in TOOLS else ()) + background_tools
        # The instructions name these two (D116), so they are always on offer.
        also += tuple(name for name in ("calculate", "read_file") if name in TOOLS)
        _active_tools = select_tools(message, also=also)
        reading = bool(READ_ALOUD.search(message))
        screen_tool = {"name": "look_at_screen", "arguments": {"question": "Read out the visible text word for word, in reading order."}}
        if reading and READ_SCREEN.search(message) and "look_at_screen" in TOOLS and self.run_tools is not None:
            # "Read my screen": always look again (D95). Left to the model, it once repeated its earlier summary from
            # the history instead of looking. No first model call is needed: the screen is read, then the answer.
            on_text("One sec, reading it.")
            result = {"reply": "One sec, reading it.", "actions": [], "tools": [screen_tool]}
        else:
            result = self._plan_once(prompt, message, on_text)
        tools = result.pop("tools", [])
        if not tools and not result.get("actions") and HOLDING_LINE.search(result.get("reply", "")) and self.run_tools is not None:
            # "One sec." with nothing behind it (T35, D106): ask once more, for the tool, the action or the answer.
            nudge = prompt + chr(10) + chr(10) + "(You replied with only a holding line and asked for no tool or action. Use the right tool or action now, or answer directly.)"
            retry = self._plan_once(nudge, message, on_text)
            tools = retry.pop("tools", [])
            result = {**retry, "reply": retry.get("reply") or result.get("reply", "")}
        if reading:  # "read my screen out loud": the screen tool copies the text instead of describing it (D95)
            for tool in tools:
                if tool.get("name") == "look_at_screen":
                    tool["arguments"] = {"question": "Read out the visible text word for word, in reading order."}
        if tools and self.run_tools is not None:
            results = self.run_tools(tools)
            from jarvis.core.tools import TOOLS

            failed = DO_IT_FAILED
            all_final = all(TOOLS.get(tool["name"]) is not None and TOOLS[tool["name"]].final for tool in tools)
            holding = HOLDING_LINE.search(result.get("reply", ""))  # "One sec, checking": the answer is still to come
            if all_final and result.get("reply", "").strip() and not holding and not any(failed.search(line) for line in results):
                return result  # a do-it command that worked: the reply the model already wrote is the answer
            follow_up = (
                "Results of the quick tools you asked for:\n" + "\n".join(results)
                + (
                    f"\n\nThe owner asked you to read it out: {message}\nIn reply, read the text itself, word for word "
                    "(up to about 150 words; skip menus, buttons and ads), then at most one short quip, and offer to "
                    "continue if there is more. Do not summarise or describe it.\n"
                    if reading else
                    f"\n\nNow give your real spoken answer, with the tone this moment calls for, to: {message}\n"
                )
                + "Do not ask for tools again; do not repeat your holding line."
            )
            said = result.get("reply", "").strip()
            if said:  # D149: that line was already spoken; the answer carries on from it, in the same voice
                follow_up += (f'\nYou already said out loud: "{said[:300]}". Carry on from it as the same Jarvis, '
                              "same wit and tone; never repeat or contradict it.")
            if result.get("reply", "").strip():
                on_text(chr(10))  # a line break: speak the holding line now, apart from the answer
            second = self._plan_once(follow_up, None, on_text)
            second.pop("tools", None)
            second["remember"] = [*result.get("remember", []), *second.get("remember", [])]
            second["forget"] = [*result.get("forget", []), *second.get("forget", [])]
            second["learn"] = [*result.get("learn", []), *second.get("learn", [])]
            if result.get("sleep"):
                second["sleep"] = True
            if open_not_send(message):  # D145: the chat is open now; no message the owner never asked for
                second["actions"] = [a for a in second.get("actions", []) if a.get("name") not in REPLY_ACTIONS]
            result = second
        return result

    def _plan_once(self, prompt: str, remembered_as: str | None, on_text: Callable[[str], None]) -> dict[str, Any]:
        """Ask the models in turn. The spoken reply goes to `on_text` piece by piece while it is being written.

        If a model fails before saying anything, the next one is tried. If it fails after Jarvis has already
        started speaking its words, that is reported instead, so you never hear two different answers.
        """
        with self.lock:
            last_error: ProviderError | None = None
            for provider in self._candidates():
                text = ""
                spoken = ""

                def on_chunk(piece: str) -> None:
                    nonlocal text, spoken
                    text += piece
                    reply = partial_reply(text)
                    if len(reply) > len(spoken):
                        on_text(reply[len(spoken) :])
                        spoken = reply

                try:
                    provider.stream(self._recent_history(), prompt, on_chunk)
                except ProviderError as error:
                    if spoken:
                        raise RuntimeError(f"{provider.label} stopped in the middle of its answer: {error}") from error
                    wait = RETRY_AFTER_BROKEN_SECONDS if error.lasting else max(RETRY_AFTER_SECONDS, _retry_after(str(error)))
                    self._skip_until[provider.label] = time.monotonic() + wait
                    last_error = error
                    limit = re.search(r"\((TPM|TPD|RPM|RPD|ITPM)\)", str(error))
                    print(f"Jarvis brain: {provider.label} failed, trying the next model; resting it {wait / 60:.0f} min"
                          f"{' (' + limit.group(1) + ')' if limit else ''}. ({str(error)[:160]})")
                    continue
                result = self._finish(text, remembered_as if remembered_as is not None else prompt)
                final = result["reply"]
                if final.startswith(spoken) and len(final) > len(spoken):
                    on_text(final[len(spoken) :])  # whatever the incremental reader had not seen yet
                if provider is not self.providers[0] and self.active != provider.label:
                    print(f"Jarvis brain: answered by the backup {provider.label}.")
                self.active = provider.label
                return result
            raise RuntimeError(f"Every language model failed. Last error: {last_error}") from last_error

    def _finish(self, text: str, message: str) -> dict[str, Any]:
        result = parse_plan_text(text)
        actions = result.get("actions", [])
        if not isinstance(result.get("reply"), str) or not isinstance(actions, list):
            raise RuntimeError("The language model returned an action plan with an invalid shape.")
        if len(actions) > MAX_PLAN_ACTIONS:
            raise RuntimeError("The language model proposed too many actions in one plan.")
        sleep = result.get("sleep") is True
        raw_tools = list(result.get("tools")) if isinstance(result.get("tools"), list) else []
        # A quick tool filed under "actions" is moved to the tools; an action that does not exist is dropped (with a
        # note in the console) rather than failing the whole answer.
        from jarvis.core.tools import TOOLS

        kept = []
        actions = [_normal_action(action) for action in actions]
        raw_tools = [_normal_action(tool) for tool in raw_tools]
        for action in actions:
            name = action.get("name") if isinstance(action, dict) else None
            if name in TOOLS and name not in ACTION_PROPERTIES:
                raw_tools.append(action)
            elif name in ACTION_PROPERTIES:
                kept.append(action)
            else:
                print(f"Jarvis brain: dropped an unknown action {name!r}.")
        # An action asked for as a quick tool ("run_tests: no such tool", D106) goes to the actions, for approval.
        for tool in list(raw_tools):
            if isinstance(tool, dict) and tool.get("name") in ACTION_PROPERTIES and tool.get("name") not in TOOLS:
                raw_tools.remove(tool)
                if len(kept) < MAX_PLAN_ACTIONS:
                    kept.append({"name": tool["name"], "arguments": lone_value(
                        tool.get("arguments"), REQUIRED_ARGUMENTS.get(tool["name"]) or ACTION_PROPERTIES[tool["name"]])})
        actions = kept
        # A thin guard (D163): a weaker model sometimes writes a quick tool's name as an app to open ("open_app: phone_status")
        # and the owner is asked to approve opening an app that doesn't exist. A name that is exactly a quick tool is run as it.
        for action in list(actions):
            arguments = action.get("arguments") if isinstance(action, dict) and isinstance(action.get("arguments"), dict) else {}
            wanted = str(arguments.get("name", "")).strip().lower().replace(" ", "_").replace("-", "_")
            if action.get("name") == "open_app" and wanted in TOOLS and wanted not in ACTION_PROPERTIES:
                actions.remove(action)
                raw_tools.append({"name": wanted, "arguments": {}})
                print(f"Jarvis brain: {wanted!r} was proposed as an app to open; running that tool instead.")
        # A thin guard (D145): "open Om's chat" must not become a WhatsApp message the owner never asked to send. Live,
        # Gemini Flash-Lite proposed whatsapp_reply with an invented text; it becomes the open-chat tool instead.
        if open_not_send(message):
            for action in list(actions):
                opener = REPLY_ACTIONS.get(action.get("name")) if isinstance(action, dict) else None
                if opener and opener in TOOLS:
                    actions.remove(action)
                    chat = (action.get("arguments") or {}).get("chat", "") if isinstance(action.get("arguments"), dict) else ""
                    raw_tools.append({"name": opener, "arguments": {"chat": chat}})
                    print("Jarvis brain: a chat reply was proposed for 'open the chat'; opening it instead.")
        # D151: WhatsApp is never opened as a new website window (a new login); the open tab is brought forward.
        # The same for Telegram Web (D154).
        for action in list(actions):
            arguments = action.get("arguments") if isinstance(action, dict) and isinstance(action.get("arguments"), dict) else {}
            if action.get("name") not in {"open_chrome_profile", "open_website", "open_app"}:
                continue
            said = " ".join(str(v) for v in arguments.values()).lower()
            # "open WhatsApp on my phone" (D165) is the phone's WhatsApp, not the laptop's tab
            on_phone = bool(re.search(r"(?i)\b(my |the )?(phone|mobile|android)\b", message or "")) and "phone_whatsapp_open_chat" in TOOLS
            for site, opener in (("whatsapp", "phone_whatsapp_open_chat" if on_phone else "whatsapp_open_chat"),
                                 ("telegram", "telegram_open_chat")):
                if opener in TOOLS and site in said:
                    actions.remove(action)
                    if not any(t.get("name") == opener for t in raw_tools if isinstance(t, dict)):
                        raw_tools.append({"name": opener, "arguments": {}})
                    print(f"Jarvis brain: {site} was to open as a new window; switching to the open tab instead.")
                    break
        raw_forget = result.get("forget")
        parsed_learn = result.get("learn")
        parsed_decision = result.get("decision")
        remember = [fact.strip() for fact in result.get("remember", []) if isinstance(fact, str) and fact.strip()] if isinstance(result.get("remember"), list) else []
        # A reasoning model sometimes leaks its thinking: "<think>...</think>" or a draft, "</think>", then the answer
        # (D97). Only the part after the last closing tag is the reply.
        reply = re.sub(r"(?is)<think>.*?(</think>|$)", "", result["reply"])
        reply = reply.rsplit("</think>", 1)[-1].strip() if "</think>" in reply else reply.strip()
        face = face_for({**result, "reply": reply})
        result = {"reply": reply, "face": face, "actions": [_validate_action(action, message) for action in actions]}
        if sleep:
            result["sleep"] = True  # the user is done for now (see JSON_FORMAT): Jarvis says goodbye and sleeps
        tools = [
            {"name": tool["name"], "arguments": tool.get("arguments") if isinstance(tool.get("arguments"), dict) else {}}
            for tool in raw_tools[:4]
            if isinstance(tool, dict) and isinstance(tool.get("name"), str)
        ]
        if tools:
            result["tools"] = tools
        if remember:
            result["remember"] = remember[:5]
        forget = [item for item in (raw_forget if isinstance(raw_forget, list) else []) if isinstance(item, str) and item.strip()]
        if forget:
            result["forget"] = forget[:5]
        raw_learn = parsed_learn if isinstance(parsed_learn, list) else []
        learn = [rule.strip() for rule in raw_learn if isinstance(rule, str) and rule.strip()]
        if learn:
            result["learn"] = learn[:3]
        if parsed_decision in {"approve", "cancel", "other"}:
            result["decision"] = parsed_decision
        self.history = [
            *self.history,
            {"role": "user", "text": message},
            {"role": "assistant", "text": json.dumps(result)},
        ][-20:]
        return result

    def for_speech(self, text: str) -> str:
        """Rewrite a report (Claude's summary, test output, an alert with paths) into one or two short spoken sentences,
        following the speaking rules (D109). No history is used or kept. Falls back to `plain_paths` on any failure."""
        prompt = (
            "Rewrite this for Jarvis to say out loud to the user, in one or two short sentences in Jarvis's voice, "
            "following the rules for speaking files, code and links. Keep the facts; drop details the screen shows. "
            "You are Jarvis: speak as 'I', and credit Claude for work Claude did. "
            'Answer with ONLY {"reply": "..."}.' + chr(10) + chr(10) + "Text:" + chr(10) + text[:3000]
        )
        for provider in self._candidates():
            collected = []
            try:
                provider.stream([], prompt, collected.append)
                spoken = parse_plan_text("".join(collected)).get("reply", "")
            except Exception:
                continue
            if isinstance(spoken, str) and spoken.strip():
                return spoken.strip()
        return plain_paths(text)

    def ask_json(self, system: str, prompt: str, max_tokens: int = 2500) -> dict[str, Any]:
        """A JSON object written by the first model that manages it, in a shape the caller describes in `system` (the
        coding planner's questions and plans, D113). No history is used or kept. Raises RuntimeError when none does."""
        last = "no model answered"
        for provider in self._candidates():
            try:
                complete = getattr(provider, "complete", None)
                if complete is not None:
                    text = complete(system, prompt, max_tokens)
                else:  # a provider without free-form answers: the usual call, with the instructions in the prompt
                    collected: list[str] = []
                    provider.stream([], system + chr(10) + chr(10) + prompt, collected.append)
                    text = "".join(collected)
            except Exception as error:
                last = f"{getattr(provider, 'label', 'model')}: {str(error)[:160]}"
                print(f"Jarvis brain: {last}")
                continue
            text = re.sub(r"(?is)<think>.*?</think>", "", text or "").strip()
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
            try:
                result = json.loads(text[text.find("{") : text.rfind("}") + 1])
            except (json.JSONDecodeError, ValueError):
                last = f"{getattr(provider, 'label', 'model')}: not JSON"
                continue
            if isinstance(result, dict):
                return result
        raise RuntimeError(f"No language model could write that ({last}).")

    def ask_stream(self, system: str, prompt: str, on_text: Callable[[str], None], max_tokens: int = 2500) -> None:
        """Free-form text from the first model that manages it, handed to `on_text` piece by piece as it is written
        (planning mode, D133). A model that fails before writing anything is skipped for the next; one that fails
        after the owner has seen some of it raises RuntimeError, so two different plans never mix. `on_text` may
        raise StopStreaming to cut the model off. Raises RuntimeError when no model answers."""
        last = "no model answered"
        for provider in self._candidates():
            stream = getattr(provider, "complete_stream", None)
            if stream is None:
                continue
            wrote = False

            def relay(piece: str) -> None:
                nonlocal wrote
                wrote = True
                on_text(piece)

            try:
                stream(system, prompt, max_tokens, relay)
                return
            except StopStreaming:
                raise
            except Exception as error:
                last = f"{getattr(provider, 'label', 'model')}: {str(error)[:160]}"
                print(f"Jarvis brain: {last}")
                if wrote:
                    raise RuntimeError(f"{last} (stopped in the middle of the plan)") from error
                wait = RETRY_AFTER_BROKEN_SECONDS if getattr(error, "lasting", False) else max(RETRY_AFTER_SECONDS, _retry_after(str(error)))
                self._skip_until[getattr(provider, "label", "")] = time.monotonic() + wait
        raise RuntimeError(f"No language model could write that ({last}).")

    def decide(self, question: str) -> str:
        """The user answered a waiting plan (D107): "approve", "cancel" or "other", as the language model judges it."""
        result = self._plan_once(question, "(the user answered the waiting plan)", lambda _text: None)
        return result.get("decision", "other")

    def add_action_results(self, results: list[str]) -> None:
        with self.lock:
            self.history.append({"role": "user", "text": "Approved action results: " + "\n".join(results)})
            self.history = self.history[-20:]
