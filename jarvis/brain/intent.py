# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L34-35 def _model
# L38-43 def _extra
# L46-85 def calling_jarvis: (calling, request) for one sentence, or None when the model could not b…
# ==== END FILE MAP ====
"""Is the owner calling Jarvis? A fast language model judges it when the name did not come through clearly.

Speech recognition mangles "Jarvis" in the owner's voice ("Dyrus wake up", "He's always wake up", "Hey, darling",
"... you will do Jarvis makeup"). Instead of an ever-growing list of misspellings, a model reads the sentence and
decides whether the owner is addressing the assistant. It is only asked about recordings the voice print has
confirmed as the owner's, so other people and a series in the background never reach it.
"""

from __future__ import annotations

import json
import os
import threading

PROMPT = """You decide whether a voice assistant named Jarvis is being called. You get one line of speech-to-text,
spoken by the assistant's owner (their voice is already verified). Speech recognition often mangles the name
"Jarvis": it may appear as "Dyrus", "Davis", "Travis", "Jervis", "darling", "He's always", "it's Artemis" or anything
that sounds similar, and words like "wake up" may come out as "makeup".
Decide:
- "calling": true if the owner is most likely addressing or waking the assistant (calling its name, even misheard,
  or telling it to wake up); false if they are talking about something else or to another person.
- "request": true if, besides calling it, they also ask or tell it something (a question or a task).
Answer with only JSON: {"calling": true or false, "request": true or false}"""

_client = None
_lock = threading.Lock()


def _model() -> str:
    return os.getenv("JARVIS_INTENT_MODEL", "qwen/qwen3.8-27b")


def _extra(model: str) -> dict:
    if model.startswith("openai/gpt-oss"):
        return {"reasoning_effort": "low"}
    if "qwen3" in model:
        return {"reasoning_effort": "none"}
    return {}


def calling_jarvis(text: str) -> tuple[bool, bool] | None:
    """(calling, request) for one sentence, or None when the model could not be asked (then nothing happens)."""
    global _client
    if not os.getenv("GROQ_API_KEY") or not text.strip():
        return None
    try:
        with _lock:
            if _client is None:
                from openai import OpenAI

                from jarvis.voice.speech import lasting_http_client

                _client = OpenAI(
                    api_key=os.environ["GROQ_API_KEY"],
                    base_url="https://api.groq.com/openai/v1",
                    timeout=float(os.getenv("JARVIS_INTENT_TIMEOUT_SECONDS", "3")),
                    max_retries=0,
                    http_client=lasting_http_client(),
                )
        # The small model first (it leaves the main model's per-minute budget alone), Qwen if it fails. A reasoning
        # model spends tokens thinking first, so 40 tokens cut its JSON off ("Failed to validate JSON"): allow 300.
        error = None
        for model in dict.fromkeys([_model(), "openai/gpt-oss-20b"]):
            try:
                answer = _client.chat.completions.create(
                    model=model,
                    messages=[{"role": "system", "content": PROMPT}, {"role": "user", "content": text.strip()[:400]}],
                    temperature=0,
                    max_tokens=300,
                    response_format={"type": "json_object"},
                    extra_body=_extra(model),
                )
                verdict = json.loads(answer.choices[0].message.content or "{}")
                return bool(verdict.get("calling")), bool(verdict.get("request"))
            except Exception as failure:
                error = failure
        raise error
    except Exception as error:  # offline or rate limited: stay asleep rather than guess
        print(f"Jarvis: could not judge whether I was called ({str(error)[:120]}).")
        return None
