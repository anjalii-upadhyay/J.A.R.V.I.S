"""Gemini chat client used by the local chat interface."""

import os

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()

SYSTEM_INSTRUCTION = """You are Jarvis, a concise and helpful assistant for a software engineer.
You can answer questions and discuss the user's project. You have no shell access and cannot execute
arbitrary commands. The local chat interface can open installed Start Menu apps and configured
projects only when the user gives a direct command such as "open Calculator" or "open project JARVIS".
Never claim that you opened or changed something unless the interface confirms it."""


class GeminiChat:
    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise RuntimeError("Set GEMINI_API_KEY in the .env file to use Gemini chat.")
        model = os.getenv("JARVIS_MODEL", "gemini-2.5-flash")
        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(api_version="v1beta"),
        )
        self.chat = self.client.chats.create(
            model=model,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.4,
            ),
        )

    def reply(self, message: str) -> str:
        try:
            response = self.chat.send_message(message)
        except errors.APIError as error:
            raise RuntimeError(f"Gemini request failed: {error}") from error
        text = (response.text or "").strip()
        if not text:
            raise RuntimeError("Gemini returned an empty reply.")
        return text
