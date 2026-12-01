# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L109-112 def guest_system_prompt
# L115-118 def strip_directions
# L123-132 def _safe_url
# L135-157 def validate_action: A clean copy of a page action the guest's page may run, or None.
# L160-187 def resolve_youtube: Turn a search into {"type": "youtube", "video_id", "title"}; on failure…
# L192-198 def _guest_weather
# L201-204 def _guest_news
# L207-210 def _guest_currency
# L218-222 class _Session
#   L219-222 __init__
# L225-229 def _status_of
# L232-468 class GuestBrain
#   L233-249 __init__
#   L253-263 _groq
#   L267-275 _session
#   L277-292 _over_limit: Count this message if allowed; otherwise say why not.
#   L296-320 _complete
#   L322-338 _run_tools
#   L340-350 _actions
#   L352-380 chat
#   L384-408 transcribe
#   L412-422 _voices
#   L424-432 _take_clip
#   L435-442 _cap
#   L444-468 speak
# ==== END FILE MAP ====
"""Guest mode: friends of the owner talk to Jarvis through a shared link.

Guests never reach the owner's laptop, memory, files, clipboard, activity log or reminders. They get chat, three
safe look-up tools (weather, news, currency) and actions that run only on their own web page (open a link, play a
YouTube video there, control that player). Conversation history lives in memory only and is never written to disk.

Map:
  GUEST_PROMPT / guest_system_prompt   the Jarvis persona for guests, the clock, tools, page actions, JSON shape
  GuestBrain.chat                      limits -> LLM (JSON) -> tools round trip -> validated page actions
  GuestBrain._complete                 Groq chat completions, models tried in order (429/5xx -> next model)
  validate_action / resolve_youtube    keep only safe page actions; turn a YouTube query into a video id
  GuestBrain.transcribe                Groq Whisper for the guest's recorded audio (max 2 MB), "" on failure
  GuestBrain.speak                     troy (Groq Orpheus) while today's guest clip budget lasts, then Kokoro
"""

from __future__ import annotations

import io
import json
import os
import re
import threading
import time
import wave
from collections import deque
from datetime import date, datetime
from urllib.parse import quote_plus, urlparse

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_MODELS = ["qwen/qwen3.8-27b", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]
HISTORY_TURNS = 10
TURN_CHARS = 500
SESSION_IDLE_SECONDS = 2 * 3600
SESSION_HOURLY_LIMIT = 30
SESSION_DAILY_LIMIT = 120
MAX_AUDIO_BYTES = 2 * 1024 * 1024
SPOKEN_CAP = 200
PLAYER_COMMANDS = {"play", "pause", "rewind", "forward", "replay", "louder", "quieter", "mute", "unmute", "stop"}
AUDIO_TYPES = {"webm": "webm", "ogg": "ogg", "mp4": "mp4", "m4a": "mp4", "mpeg": "mp3", "mp3": "mp3", "wav": "wav",
               "x-wav": "wav", "wave": "wav"}
BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/124.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}
_VIDEO_ID = re.compile(r'"videoId":"([A-Za-z0-9_-]{11})"')
_HOME_WORDS = {"home", "my home", "here", "near me", "my place", "house", "my house", "current location"}

GUEST_PROMPT = """You are Jarvis, an assistant with a real personality: quick-witted, dry, a little sassy, confident,
and warm underneath. You talk like a clever friend, not a manual. Your reply is spoken aloud, so keep it to one or two
short sentences, lead with the answer or the quip, use contractions, and never use lists, markdown, emoji or phrases
like "As an AI". Speak directly to the person as "you". Tease gently when it is earned, never be cruel. Every reply
carries at least a small quip or bit of attitude, including answers built from tool results.
You are chatting with a friend of your owner Anjali through a shared link. Mention Anjali only if asked who made you. Answer only in English, or in Hinglish written in Roman letters when the friend speaks Hindi or Hinglish. Never answer in any other language or script (no Arabic, Persian, Urdu or Devanagari), whatever the transcript looks like: speech recognition sometimes writes Hindi in the wrong script, so read it as Hindi or English and reply in Roman letters.
You cannot touch this person's computer, files or apps, and you have nothing of Anjali's to share: you can only chat,
look things up with the tools below, and do things on this person's own browser page with page actions. If asked for
anything else on their computer, say with a wink that you only live in this page. Never mention other features.
What you get is usually a speech transcript that can contain mishearings: read it charitably, ask briefly if unclear.
{clock}
Tools (results come back to you, then you answer for real; while calling a tool, "reply" is a short holding line
like "One sec."; with no tools, "reply" is your real answer):
- weather(place): current weather and forecast for a named town. Ask which town if they did not say.
- news(topic): top headlines, or about a topic (empty topic for top headlines).
- currency(amount, from_currency, to_currency): convert money at today's rate, codes like USD, INR.
Page actions (they happen on the person's page; never claim more than that):
- {{"type": "open_url", "url": "https://...", "label": "short name"}}: open a website in a new tab (http/https only).
  YouTube is https://www.youtube.com, Google Maps https://www.google.com/maps, Gmail https://mail.google.com,
  "search google for X" is https://www.google.com/search?q=X.
- {{"type": "youtube", "query": "what to search"}}: play a video right on the page (songs, music, clips).
- {{"type": "player", "command": "play|pause|rewind|forward|replay|louder|quieter|mute|unmute|stop"}}: control the
  video playing on the page ("pause it", "turn it up", "skip ahead").
{voice}
Answer with JSON only, exactly this shape:
{{"reply": "what you say", "tools": [{{"name": "weather", "arguments": {{"place": "Mumbai"}}}}], "actions": []}}
Use empty lists when there are no tools or actions."""

GUEST_VOICE = """You may put a short vocal direction in square brackets right before the words it should colour, for
example [deadpan], [sarcastic], [warm], [excited], [whisper], [dark chuckle], [exasperated sigh]. Use one only where a
person would really sound that way; most replies need none; never more than two. Directions belong only in "reply"."""


def guest_system_prompt(now: datetime | None = None) -> str:
    now = (now or datetime.now()).astimezone()
    clock = f"Right now it is {now:%A %d %B %Y, %H:%M} ({now.tzname()}), Anjali's local time."
    return GUEST_PROMPT.format(clock=clock, voice=GUEST_VOICE)


def strip_directions(text: str) -> str:
    from jarvis.voice.speech import strip_directions as strip

    return strip(text)


# ---------------------------------------------------------------- page actions

def _safe_url(url) -> str | None:
    if not isinstance(url, str):
        return None
    url = url.strip()
    if len(url) > 2000 or any(ch in url for ch in "\r\n\t "):
        return None
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return None
    return url


def validate_action(action) -> dict | None:
    """A clean copy of a page action the guest's page may run, or None."""
    if not isinstance(action, dict):
        return None
    kind = action.get("type")
    if kind == "open_url":
        url = _safe_url(action.get("url"))
        if not url:
            return None
        label = str(action.get("label") or urlparse(url).netloc)[:80]
        return {"type": "open_url", "url": url, "label": label}
    if kind == "youtube":
        video_id = action.get("video_id")
        if isinstance(video_id, str) and re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            return {"type": "youtube", "video_id": video_id, "title": str(action.get("title") or "")[:200]}
        query = action.get("query")
        if isinstance(query, str) and query.strip():
            return {"type": "youtube", "query": query.strip()[:200]}
        return None
    if kind == "player":
        command = str(action.get("command") or "").strip().lower()
        return {"type": "player", "command": command} if command in PLAYER_COMMANDS else None
    return None


def resolve_youtube(query: str, http=None) -> dict:
    """Turn a search into {"type": "youtube", "video_id", "title"}; on failure, open the results page instead."""
    results = "https://www.youtube.com/results?search_query=" + quote_plus(query)
    fallback = {"type": "open_url", "url": results, "label": f"YouTube: {query}"[:80]}
    try:
        if http is None:
            import httpx

            http = httpx
        response = http.get(results, headers=BROWSER_HEADERS, timeout=6.0, follow_redirects=True)
        if getattr(response, "status_code", 200) >= 400:
            return fallback
        page = response.text
        match = _VIDEO_ID.search(page)
        if not match:
            return fallback
        title = ""
        following = next((m for m in _VIDEO_ID.finditer(page, match.end()) if m.group(1) != match.group(1)), None)
        nearby = page[match.end(): min(match.end() + 8000, following.start() if following else len(page))]
        found = re.search(r'"title":\{(?:"runs":\[\{"text"|"simpleText"|"content"):"((?:[^"\\]|\\.)*)"', nearby)
        if found:
            try:
                title = json.loads(f'"{found.group(1)}"')
            except ValueError:
                title = found.group(1)
        return {"type": "youtube", "video_id": match.group(1), "title": title[:200]}
    except Exception:
        return fallback


# ---------------------------------------------------------------- tools

def _guest_weather(place="") -> str:
    place = str(place or "").strip()
    if not place or place.lower() in _HOME_WORDS:  # empty would mean the owner's home: never for guests
        return "No place given: ask which town they mean."
    from jarvis.tools import info

    return info.weather(place)


def _guest_news(topic="") -> str:
    from jarvis.tools import info

    return info.news(str(topic or ""))


def _guest_currency(amount=1, from_currency="USD", to_currency="INR") -> str:
    from jarvis.tools import info

    return info.currency(amount, from_currency, to_currency)


GUEST_TOOLS = {"weather": _guest_weather, "news": _guest_news, "currency": _guest_currency}


# ---------------------------------------------------------------- the brain

class _Session:
    def __init__(self):
        self.history: deque = deque(maxlen=HISTORY_TURNS * 2)
        self.stamps: deque = deque()
        self.last_seen = time.monotonic()


def _status_of(error) -> int | None:
    status = getattr(error, "status_code", None)
    if status is None:
        status = getattr(getattr(error, "response", None), "status_code", None)
    return status if isinstance(status, int) else None


class GuestBrain:
    def __init__(self, client=None, http=None, troy=None, kokoro=None, tools=None, clock=time.monotonic,
                 today=date.today):
        self._client = client
        self._http = http
        self._troy = troy
        self._kokoro = kokoro
        self.tools = dict(tools or GUEST_TOOLS)
        self._clock = clock
        self._today = today
        self._sessions: dict[str, _Session] = {}
        self._lock = threading.Lock()
        self._global_day, self._global_count = None, 0
        self._clip_day, self._clip_count = None, 0
        env_models = [m.strip() for m in os.getenv("JARVIS_GUEST_MODELS", "").split(",") if m.strip()]
        self.models = env_models or list(DEFAULT_MODELS)
        self.daily_limit = int(os.getenv("JARVIS_GUEST_DAILY_LIMIT", "400"))
        self.clip_limit = int(os.getenv("JARVIS_GUEST_VOICE_CLIPS", "25"))

    # ---- clients

    def _groq(self):
        if self._client is None:
            from openai import OpenAI

            from jarvis.voice.speech import lasting_http_client

            # Guests use the backup Groq key when there is one, so friends never use up the owner's main key.
            key = os.getenv("GROQ_API_KEY_2") or os.environ["GROQ_API_KEY"]
            self._client = OpenAI(api_key=key, base_url=GROQ_BASE_URL, max_retries=0,
                                  timeout=20.0, http_client=lasting_http_client())
        return self._client

    # ---- sessions and limits

    def _session(self, session_id: str) -> _Session:
        now = self._clock()
        for key in [k for k, s in self._sessions.items() if now - s.last_seen > SESSION_IDLE_SECONDS]:
            del self._sessions[key]
        session = self._sessions.get(session_id)
        if session is None:
            session = self._sessions[session_id] = _Session()
        session.last_seen = now
        return session

    def _over_limit(self, session: _Session) -> str | None:
        """Count this message if allowed; otherwise say why not."""
        now, today = self._clock(), self._today()
        if self._global_day != today:
            self._global_day, self._global_count = today, 0
        while session.stamps and now - session.stamps[0] > 24 * 3600:
            session.stamps.popleft()
        if self._global_count >= self.daily_limit:
            return "[sigh] I've talked myself hoarse with Anjali's friends today. Come back tomorrow and I'll be charming again."
        if len(session.stamps) >= SESSION_DAILY_LIMIT:
            return "That's my whole day's worth of chat with you. Flattering, really, but come back tomorrow."
        if sum(1 for stamp in session.stamps if now - stamp < 3600) >= SESSION_HOURLY_LIMIT:
            return "Easy there, chatterbox. You've hit my hourly limit; give me a little while and try again."
        session.stamps.append(now)
        self._global_count += 1
        return None

    # ---- the language model

    def _complete(self, messages: list[dict]) -> dict:
        last_error = None
        for model in self.models:
            reasoning = {"reasoning_effort": "low"} if "gpt-oss" in model else \
                ({"reasoning_effort": "none"} if "qwen3" in model else {})
            try:
                response = self._groq().chat.completions.create(
                    model=model, messages=messages, response_format={"type": "json_object"}, temperature=0.8,
                    max_tokens=400, extra_body=reasoning or None)
            except Exception as error:
                status = _status_of(error)
                last_error = error
                if status is not None and (status == 429 or status >= 500 or status == 404 or (status == 400 and "generat" in str(error).lower())):
                    continue  # busy, broken or retired model: try the next one
                if status is None and "connection" in type(error).__name__.lower():
                    continue
                raise
            content = response.choices[0].message.content or ""
            try:
                data = json.loads(content)
            except ValueError:
                match = re.search(r"\{.*\}", content, re.S)
                data = json.loads(match.group(0)) if match else {"reply": content}
            return data if isinstance(data, dict) else {"reply": str(data)}
        raise last_error or RuntimeError("no guest model configured")

    def _run_tools(self, calls) -> list[str]:
        results = []
        for call in (calls if isinstance(calls, list) else [])[:3]:
            if not isinstance(call, dict):
                continue
            name, arguments = call.get("name"), call.get("arguments") or {}
            tool = self.tools.get(name)
            if tool is None or not isinstance(arguments, dict):
                results.append(f"{name}: not a tool you have.")
                continue
            try:
                results.append(f"{name}: {tool(**{k: v for k, v in arguments.items() if isinstance(k, str)})}")
            except TypeError:
                results.append(f"{name}: wrong arguments.")
            except Exception as error:
                results.append(f"{name} failed: {str(error)[:200]}")
        return results

    def _actions(self, raw) -> list[dict]:
        actions = []
        for item in (raw if isinstance(raw, list) else [])[:12]:
            if len(actions) >= 4:
                break
            action = validate_action(item)
            if action and action["type"] == "youtube" and "query" in action:
                action = validate_action(resolve_youtube(action["query"], self._http))
            if action:
                actions.append(action)
        return actions

    def chat(self, session_id: str, text: str) -> dict:
        text = str(text or "").strip()[:TURN_CHARS]
        with self._lock:
            session = self._session(str(session_id))
            refusal = self._over_limit(session) if text else "Say something, I'm all ears. Metaphorically."
            history = list(session.history)
        if refusal:
            return {"reply": strip_directions(refusal), "spoken": refusal, "actions": []}
        messages = [{"role": "system", "content": guest_system_prompt()}, *history, {"role": "user", "content": text}]
        try:
            data = self._complete(messages)
            results = self._run_tools(data.get("tools"))
            if results:
                messages += [{"role": "assistant", "content": json.dumps(data)},
                             {"role": "user", "content": "Tool results:\n" + "\n".join(results)
                              + "\nNow answer for real, in character, as the same JSON shape with no tools."}]
                second = self._complete(messages)
                second["actions"] = list(data.get("actions") or []) + list(second.get("actions") or [])
                data = second
        except Exception as error:
            spoken = "[sigh] My brain just hiccuped. Try that again in a moment?"
            return {"reply": strip_directions(spoken), "spoken": spoken, "actions": [],
                    "error": f"{type(error).__name__}: {str(error)[:200]}"}
        spoken = str(data.get("reply") or "").strip() or "Hmm, I've got nothing. Try me again?"
        actions = self._actions(data.get("actions"))
        with self._lock:
            session.history.append({"role": "user", "content": text[:TURN_CHARS]})
            session.history.append({"role": "assistant", "content": spoken[:TURN_CHARS]})
        return {"reply": strip_directions(spoken), "spoken": spoken, "actions": actions}

    # ---- speech in

    def transcribe(self, audio: bytes, content_type: str) -> str:
        if not audio or len(audio) > MAX_AUDIO_BYTES:
            return ""
        subtype = (content_type or "").split(";")[0].strip().lower().split("/")[-1]
        extension = AUDIO_TYPES.get(subtype)
        if extension is None:
            return ""
        options = {"model": os.getenv("JARVIS_STT_MODEL", "whisper-large-v3"),
                   "file": (f"speech.{extension}", bytes(audio)), "response_format": "json", "temperature": 0}
        # No forced language: friends speak English, Hindi and Hinglish, and an English-only recogniser turns Hindi
        # into nothing (Om: "meri aawaj hi nhi lera"). JARVIS_GUEST_STT_LANGUAGE can pin one again.
        if os.getenv("JARVIS_GUEST_STT_LANGUAGE"):
            options["language"] = os.getenv("JARVIS_GUEST_STT_LANGUAGE")
        try:
            result = self._groq().audio.transcriptions.create(**options)
            text = result.get("text") if isinstance(result, dict) else getattr(result, "text", "")
            text = str(text or "").strip()
            if re.search(r"[؀-ۿ]", text) and "language" not in options:
                # Hindi heard as Urdu or Arabic script: the same audio read as Hindi comes out right.
                options["language"] = "hi"
                again = self._groq().audio.transcriptions.create(**options)
                text = str(getattr(again, "text", "") or "").strip()
            return text
        except Exception:
            return ""

    # ---- speech out

    def _voices(self):
        if self._kokoro is None:
            from jarvis.voice.speech import KokoroVoice

            self._kokoro = KokoroVoice()
        if self._troy is None and os.getenv("GROQ_API_KEY"):
            from jarvis.voice.speech import GroqVoice

            self._troy = GroqVoice(self._kokoro)
            self._troy.voice = "troy"
        return self._troy, self._kokoro

    def _take_clip(self) -> bool:
        with self._lock:
            today = self._today()
            if self._clip_day != today:
                self._clip_day, self._clip_count = today, 0
            if self._clip_count >= self.clip_limit:
                return False
            self._clip_count += 1
            return True

    @staticmethod
    def _cap(text: str, limit: int = SPOKEN_CAP) -> str:
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) <= limit:
            return text
        cut = max(text.rfind(mark, 0, limit) for mark in (". ", "! ", "? "))
        if cut <= 0:
            cut = max(text.rfind(mark, 0, limit) for mark in (", ", "; ", " "))
        return text[: cut + 1].strip() if cut > 0 else text[:limit]

    def speak(self, text: str) -> tuple[bytes, str]:
        from jarvis.voice.speech import SAMPLE_RATE, wav_bytes

        troy, kokoro = self._voices()
        pcm, name = b"", "kokoro"
        if troy is not None and self._take_clip():
            try:
                request = getattr(troy, "_request", None) or troy.synthesize  # one request, nothing cached on disk
                pcm, name = request(self._cap(text)), "troy"
            except Exception:
                pcm = b""
        if not pcm:
            plain = strip_directions(text)
            pcm = kokoro.synthesize(plain) if plain else b""
            name = "kokoro"
        try:
            return wav_bytes(pcm, SAMPLE_RATE), name
        except Exception:
            buffer = io.BytesIO()
            with wave.open(buffer, "wb") as file:
                file.setnchannels(1)
                file.setsampwidth(2)
                file.setframerate(SAMPLE_RATE)
                file.writeframes(pcm)
            return buffer.getvalue(), name
