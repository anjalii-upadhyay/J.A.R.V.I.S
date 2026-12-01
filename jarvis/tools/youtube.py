# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L32-33 def _results_page
# L36-41 def _first_video
# L44-48 def _channel_id
# L51-60 def _latest_from_feed
# L72-90 def find_youtube
# ==== END FILE MAP ====
"""Find YouTube videos for Jarvis to open in the owner's own Chrome (Roadmap 1.3, D76).

`find_youtube` returns a title and a watch address; the model then proposes the planned action open_chrome_profile
with that address, so the owner approves it (or, once trusted, it just opens). The latest upload of a channel comes
from the channel's public feed, which needs no key.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

import httpx

from jarvis.core.tools import quick_tool

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36",
    "Accept-Language": "en",
}
_client = httpx.Client(timeout=8, headers=_HEADERS, follow_redirects=True)
_ATOM = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


def _results_page(query: str) -> str:
    return _client.get("https://www.youtube.com/results", params={"search_query": query}).text


def _first_video(page: str) -> tuple[str, str] | None:
    match = re.search(r'"videoId":"([A-Za-z0-9_-]{11})".{0,1500}?"title":\{"runs":\[\{"text":"([^"]+)"', page, re.S)
    if match:
        return match.group(1), match.group(2).encode().decode("unicode_escape", "ignore")
    match = re.search(r'"videoId":"([A-Za-z0-9_-]{11})"', page)
    return (match.group(1), "") if match else None


def _channel_id(page: str) -> str | None:
    match = re.search(r'"channelRenderer":\{"channelId":"(UC[A-Za-z0-9_-]{22})"', page) or re.search(
        r'"browseId":"(UC[A-Za-z0-9_-]{22})"', page
    )
    return match.group(1) if match else None


def _latest_from_feed(channel_id: str) -> tuple[str, str, str] | None:
    feed = _client.get("https://www.youtube.com/feeds/videos.xml", params={"channel_id": channel_id}).text
    root = ET.fromstring(feed)
    entry = root.find("a:entry", _ATOM)
    if entry is None:
        return None
    video = entry.findtext("yt:videoId", namespaces=_ATOM)
    title = entry.findtext("a:title", namespaces=_ATOM) or ""
    channel = root.findtext("a:title", namespaces=_ATOM) or ""
    return (video, title, channel) if video else None


@quick_tool(
    "find_youtube",
    "Find a YouTube video to open in the owner's Chrome: the best match for a search, or the newest upload of a "
    "channel. Returns the title and watch address; then propose open_chrome_profile with that address.",
    {
        "query": "what to search for, or the channel name",
        "latest_from_channel": "true to get the newest upload of the channel named in query",
    },
)
def find_youtube(query: str = "", latest_from_channel: str = "") -> str:
    query = str(query or "").strip()
    if not query:
        return "Tell me what to look for."
    try:
        page = _results_page(query)
        if str(latest_from_channel).strip().lower() in {"true", "yes", "1"}:
            channel_id = _channel_id(page)
            latest = _latest_from_feed(channel_id) if channel_id else None
            if latest:
                video, title, channel = latest
                return f"Latest from {channel}: {title}. Address: https://www.youtube.com/watch?v={video}"
        found = _first_video(page)
        if found is None:
            return f'No video found for "{query}".'
        video, title = found
        return f"{title or 'Top result'}. Address: https://www.youtube.com/watch?v={video}"
    except Exception as error:
        return f"YouTube lookup failed: {error}"
