# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L28-50 def _from_activity
# L53-61 def _from_memory
# L64-87 def hint: A short comma-separated vocabulary line for the recogniser's prompt, re…
# ==== END FILE MAP ====
"""Words the speech recogniser should expect from this owner (D81).

Whisper has never heard "Rudraksham.in" or most Indian brand and place names, so it writes them as something
similar ("Raksim", "drakshim"). Giving it a short list of the owner's own words as a prompt makes it spell them right.
The list is built from what Jarvis already knows: the sites and apps the owner opened, names in memory, the owner's name.
Nothing is typed in by hand, and nothing secret goes in (the secret guard filters it).
"""

from __future__ import annotations

import re
import time

from jarvis.core.secrets import looks_secret

_cache: tuple[float, str] = (0.0, "")
CACHE_SECONDS = 60
MAX_CHARS = 220
ALWAYS = ("Jarvis", "Anjali")
COMMON = {"the", "this", "that", "with", "from", "have", "owner", "home", "https", "www", "http", "profile", "google", "chrome"}


def _from_activity() -> list[str]:
    from jarvis.core import store

    terms: list[str] = []
    try:
        connection = store.connect()
        try:
            rows = connection.execute(
                # Only things opened at least twice: a one-off could be Jarvis's own wrong guess from a misheard word.
                "SELECT target FROM activity WHERE target != '' AND approval IN ('you','auto') "
                "GROUP BY target HAVING COUNT(*) >= 2 ORDER BY MAX(id) DESC LIMIT 100"
            ).fetchall()
        finally:
            connection.close()
    except Exception:
        return terms
    for (target,) in rows:
        target = str(target).lower().removeprefix("profile:")
        if re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", target):  # a website: its name, and the name with its ending
            terms += [target.split(".")[0].title(), target]
        elif target and len(target) < 30 and "\\" not in target and "/" not in target:
            terms.append(target.title())
    return terms


def _from_memory() -> list[str]:
    try:
        from jarvis.memory.store import all_memories

        texts = " ".join(item["text"] for item in all_memories())
    except Exception:
        return []
    # Capitalised words in the middle of sentences are names: people, places, brands.
    return re.findall(r"(?<=[a-z,] )[A-Z][a-zA-Z]{2,}", texts)


def hint() -> str:
    """A short comma-separated vocabulary line for the recogniser's prompt, rebuilt at most once a minute."""
    global _cache
    import os

    if os.getenv("JARVIS_VOCAB_HINT", "on").lower() in {"0", "off", "no", "false"}:
        return ""
    now = time.monotonic()
    if now - _cache[0] < CACHE_SECONDS and _cache[1]:
        return _cache[1]
    seen: dict[str, None] = {}
    for term in [*ALWAYS, *_from_activity(), *_from_memory()]:
        key = term.strip()
        if len(key) < 3 or key.lower() in COMMON or looks_secret(key):
            continue
        seen.setdefault(key, None)
    words: list[str] = []
    for word in seen:
        if len(", ".join([*words, word])) > MAX_CHARS:
            break
        words.append(word)
    text = ", ".join(words)
    _cache = (now, text)
    return text
