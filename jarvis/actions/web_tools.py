# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L146-147 class NeedsBrowserChoice: Raised when Jarvis has to ask the owner which browser to use. The messa…
# L150-152 def _short
# L155-156 def _norm
# L161-162 def _home
# L165-169 def _load_prefs
# L172-177 def _save_prefs
# L182-206 def _discover: Chromium-based browsers installed on this computer.
# L209-211 def discover_installed_browsers: Return installed browsers with their executable paths.
# L214-243 def _resolve_choice: Turn what the owner said ('brave', 'edge', a full path) into one browse…
# L248-265 def clean_url: Return a safe http(s) address, or None. 'github.com' becomes 'https://g…
# L268-269 def _youtube_base
# L272-275 def _youtube_watch_url: Strip tracking junk: .../watch?v=ID&pp=... becomes .../watch?v=ID
# L278-285 def _unwrap_search_redirect: DuckDuckGo wraps links as /l/?uddg=<real address>. Return the real addr…
# L290-380 class _Session: One shared browser window for the whole voice session.
#   L293-299 __init__
#   L301-304 _reset
#   L306-310 _ensure_pw
#   L312-319 installed
#   L321-328 _choice_message
#   L330-341 get_page
#   L343-363 _launch
#   L365-371 close_context
#   L373-380 close
# L386-401 def _tool: Run one tool at a time. Any problem becomes a sentence the LLM can say…
# L404-409 def _goto
# L412-417 def _eval: Run a snippet inside the page, but never wait on it for more than a few…
# L420-445 def _ensure_playing: Make sure the video on a YouTube watch page is actually playing.
# L496-502 def list_browsers: List the browsers installed here and which one the owner prefers.
# L506-517 def set_browser: Save the owner's preferred browser, by name ('brave', 'edge', 'chrome')…
# L521-553 def youtube_search: Search YouTube and list the top videos. Set play_first=True to start th…
# L557-589 def web_search: Search the web and list the top results with a short description.
# L592-609 def _open_result_impl
# L613-615 def open_result: Open result N from the most recent search. YouTube videos start playing.
# L619-626 def open_website: Open a web address. Only http and https addresses are allowed.
# L630-639 def read_page: Read the visible text of the page that is open now, so the model can an…
# L643-646 def close_browser: Close the browser window.
# L649-652 def browser_status
# L669-698 def _repl
# ==== END FILE MAP ====
"""Jarvis step 4a: a browser Jarvis can drive. It asks which browser you prefer, then remembers.

Nothing about the browser is hardcoded. The first time a browsing tool is needed, Jarvis finds
the browsers installed on this computer and asks the owner which one to use. The answer is saved
in ~/.jarvis/preferences.json, so it is never asked again unless the owner says "switch to ...".

Which browsers work:
  * Any Chromium-based browser: Brave, Edge, Chrome, Vivaldi, Chromium, and others, through the
    copy installed on your PC. Browsers that are not in the built-in list can be chosen by giving
    the full path to their .exe.
  * Firefox and WebKit only through Playwright's own builds (run: playwright install firefox).
    Playwright cannot drive the Firefox or Safari you have installed.

Tools (each returns plain text the LLM can read and act on):
    list_browsers()            installed browsers and the saved preference
    set_browser(browser)       save the owner's preferred browser (a name like "brave", or a full path)
    web_search(query)          search the web, returns a numbered list
    youtube_search(query)      search YouTube: title, channel, length, views
    open_result(number)        open result N from the last search (YouTube videos start playing)
    open_website(url)          open any http(s) address
    read_page()                read the text of the page that is open now
    close_browser()            close the window

The LLM chooses the tools and the order. "Play a good Pipecat tutorial" becomes
youtube_search -> (the model compares the list) -> open_result(2).

Test from the keyboard first:

    python web_tools.py

Safety: Jarvis uses its own empty profile in ~/.jarvis/browser-profile. It is not signed in to
anything of yours. Only http and https addresses can be opened.

Settings (environment variables or your .env file), all optional:
    JARVIS_HOME           where Jarvis keeps its files (default: ~/.jarvis)
    JARVIS_HEADLESS=1     run without a visible window
    JARVIS_BROWSER_ARGS   extra flags for Chromium-based browsers, e.g. "--no-sandbox"
    JARVIS_SEARCH_URL     search page to use, with {q} for the query
                          (default: https://html.duckduckgo.com/html/?q={q})
    JARVIS_YOUTUBE_URL    YouTube address (default: https://www.youtube.com)

One-time setup:  pip install playwright
"""

import asyncio
import functools
import json
import os
import re
import shlex
import shutil
import sys
import urllib.parse
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Where Chromium-based browsers usually live. This is only a list of places to look. It chooses
# nothing, and a browser that is not listed here can still be used by giving its full path.
KNOWN_BROWSERS = {
    "brave": ("Brave", {
        "win32": ["BraveSoftware/Brave-Browser/Application/brave.exe"],
        "darwin": ["/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"],
        "linux": ["brave-browser", "brave"],
    }),
    "msedge": ("Microsoft Edge", {
        "win32": ["Microsoft/Edge/Application/msedge.exe"],
        "darwin": ["/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"],
        "linux": ["microsoft-edge", "microsoft-edge-stable"],
    }),
    "chrome": ("Google Chrome", {
        "win32": ["Google/Chrome/Application/chrome.exe"],
        "darwin": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"],
        "linux": ["google-chrome", "google-chrome-stable"],
    }),
    "vivaldi": ("Vivaldi", {
        "win32": ["Vivaldi/Application/vivaldi.exe"],
        "darwin": ["/Applications/Vivaldi.app/Contents/MacOS/Vivaldi"],
        "linux": ["vivaldi", "vivaldi-stable"],
    }),
    "chromium": ("Chromium", {
        "win32": ["Chromium/Application/chrome.exe"],
        "darwin": ["/Applications/Chromium.app/Contents/MacOS/Chromium"],
        "linux": ["chromium", "chromium-browser"],
    }),
}
WINDOWS_ROOTS = ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")

# Browsers Playwright downloads itself (playwright install <name>).
PLAYWRIGHT_BUILDS = (
    ("firefox", "playwright-firefox", "Firefox (Playwright's own build)"),
    ("webkit", "playwright-webkit", "WebKit (Playwright's own build)"),
    ("chromium", "playwright-chromium", "Chromium (Playwright's own build)"),
)
NOT_DRIVABLE = re.compile(r"\b(firefox|librewolf|waterfox|zen|safari|tor)\b", re.I)

DEFAULT_SEARCH_URL = "https://html.duckduckgo.com/html/?q={q}"
DEFAULT_YOUTUBE_URL = "https://www.youtube.com"
BLOCKED_PREFIXES = ("javascript:", "data:", "file:", "about:", "chrome:", "edge:", "brave:", "vbscript:", "blob:", "view-source:")
TIMEOUT_MS = 15000
TOOL_TIMEOUT_S = 60  # no single tool may hold up the voice conversation longer than this


class NeedsBrowserChoice(Exception):
    """Raised when Jarvis has to ask the owner which browser to use. The message says what to ask."""


def _short(error: Exception) -> str:
    lines = [line for line in str(error).splitlines() if line.strip()]
    return (lines[0] if lines else type(error).__name__)[:220]


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


# ---------------------------------------------------------------- the owner's saved preferences

def _home() -> Path:
    return Path(os.getenv("JARVIS_HOME") or (Path.home() / ".jarvis"))


def _load_prefs() -> dict:
    try:
        return json.loads((_home() / "preferences.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_prefs(prefs: dict) -> None:
    _home().mkdir(parents=True, exist_ok=True)
    target = _home() / "preferences.json"
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(prefs, indent=2), encoding="utf-8")
    temporary.replace(target)


# ---------------------------------------------------------------- finding browsers

def _discover(platform: str | None = None, env: dict | None = None, which=shutil.which) -> list[dict]:
    """Chromium-based browsers installed on this computer."""
    platform = platform or sys.platform
    env = os.environ if env is None else env
    system = "win32" if platform.startswith("win") else "darwin" if platform == "darwin" else "linux"
    found = []
    for key, (label, places) in KNOWN_BROWSERS.items():
        path = None
        for candidate in places.get(system, []):
            if system == "win32":
                for root_name in WINDOWS_ROOTS:
                    root = env.get(root_name)
                    if root and (Path(root) / candidate).is_file():
                        path = str(Path(root) / candidate)
                        break
            elif system == "darwin":
                if Path(candidate).expanduser().is_file():
                    path = str(Path(candidate).expanduser())
            else:
                path = which(candidate)
            if path:
                break
        if path:
            found.append({"key": key, "label": label, "engine": "chromium", "path": path})
    return found


def discover_installed_browsers() -> list[dict]:
    """Return installed browsers with their executable paths."""
    return _discover()


def _resolve_choice(choice: str, installed: list[dict]) -> tuple[dict | None, str]:
    """Turn what the owner said ('brave', 'edge', a full path) into one browser. Returns (browser, message)."""
    raw = (choice or "").strip().strip('"')
    if not raw:
        return None, "Which browser should I use?"

    if os.path.isfile(raw):  # the owner gave a full path
        name = Path(raw).stem
        if NOT_DRIVABLE.search(name):
            return None, ("Playwright cannot drive that browser. It only works with Chromium-based browsers, "
                          "or with its own copy of Firefox (run: playwright install firefox).")
        return {"key": "custom-" + (_norm(name) or "browser"), "label": name, "engine": "chromium",
                "path": str(Path(raw).resolve())}, ""

    wanted = _norm(raw)
    names = ", ".join(b["label"] for b in installed) or "none found"
    exact = [b for b in installed if wanted in (b["key"].replace("-", ""), _norm(b["label"]))]
    if len(exact) == 1:
        return exact[0], ""
    partial = [b for b in installed if wanted and (wanted in _norm(b["label"]) or wanted in b["key"].replace("-", ""))]
    if len(partial) == 1:
        return partial[0], ""
    if len(partial) > 1:
        return None, "That could mean more than one: " + ", ".join(b["label"] for b in partial) + ". Which one?"

    hint = ""
    if wanted in ("firefox", "safari", "webkit"):
        hint = (" Playwright can only drive its own Firefox or WebKit build, not the one installed on this computer. "
                "To use it, run: playwright install firefox (or webkit).")
    return None, f"I could not find '{raw}'. Installed: {names}.{hint}"


# ---------------------------------------------------------------- addresses

def clean_url(url: str) -> str | None:
    """Return a safe http(s) address, or None. 'github.com' becomes 'https://github.com'."""
    url = (url or "").strip()
    if not url or any(c in url for c in "\r\n\t "):
        return None
    if url.lower().startswith(BLOCKED_PREFIXES):
        return None
    if "://" not in url:
        host = re.split(r"[/:?#]", url, maxsplit=1)[0].lower()
        url = ("http://" if host in ("localhost", "127.0.0.1") else "https://") + url
    try:
        parts = urllib.parse.urlsplit(url)
        _ = parts.port  # raises if the port is not a number
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None
    return url


def _youtube_base() -> str:
    return os.getenv("JARVIS_YOUTUBE_URL", DEFAULT_YOUTUBE_URL).rstrip("/")


def _youtube_watch_url(href: str) -> str:
    """Strip tracking junk: .../watch?v=ID&pp=... becomes .../watch?v=ID"""
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query)
    return f"{_youtube_base()}/watch?v={query['v'][0]}" if query.get("v") else href


def _unwrap_search_redirect(href: str) -> str:
    """DuckDuckGo wraps links as /l/?uddg=<real address>. Return the real address."""
    parts = urllib.parse.urlsplit(href)
    if parts.hostname and parts.hostname.endswith("duckduckgo.com") and parts.path.startswith("/l/"):
        real = urllib.parse.parse_qs(parts.query).get("uddg")
        if real:
            return real[0]
    return href


# ---------------------------------------------------------------- the browser window

class _Session:
    """One shared browser window for the whole voice session."""

    def __init__(self):
        self.pw = None
        self.context = None
        self.page = None
        self.browser_key = None
        self.results: list[dict] = []
        self.lock = asyncio.Lock()

    def _reset(self):
        self.context = None
        self.page = None
        self.browser_key = None

    async def _ensure_pw(self):
        if self.pw is None:
            from playwright.async_api import async_playwright

            self.pw = await async_playwright().start()

    async def installed(self) -> list[dict]:
        found = discover_installed_browsers()
        await self._ensure_pw()
        for engine, key, label in PLAYWRIGHT_BUILDS:
            path = getattr(self.pw, engine).executable_path
            if path and Path(path).exists():
                found.append({"key": key, "label": label, "engine": engine, "path": None})
        return found

    async def _choice_message(self, prefix: str = "") -> str:
        installed = await self.installed()
        if not installed:
            return (prefix + "I could not find a browser I can drive. Install Brave, Edge or Chrome, "
                    "or run: playwright install chromium. Then try again.")
        names = ", ".join(b["label"] for b in installed)
        return (prefix + f"I don't know which browser the owner prefers yet. Installed here: {names}. "
                "Ask the owner which one to use, then call set_browser with their answer and try again.")

    async def get_page(self):
        if self.context is None:
            browser = _load_prefs().get("browser")
            if not browser:
                raise NeedsBrowserChoice(await self._choice_message())
            if browser.get("path") and not Path(browser["path"]).exists():
                raise NeedsBrowserChoice(await self._choice_message(
                    f"The saved browser, {browser.get('label', 'it')}, is no longer installed. "))
            await self._launch(browser)
        open_pages = [p for p in self.context.pages if not p.is_closed()]
        self.page = open_pages[-1] if open_pages else await self.context.new_page()
        return self.page

    async def _launch(self, browser: dict):
        await self._ensure_pw()
        headless = os.getenv("JARVIS_HEADLESS") == "1"
        options = {"headless": headless, "no_viewport": not headless}
        if browser.get("path"):
            options["executable_path"] = browser["path"]
        if browser["engine"] == "chromium":
            # Lets YouTube start playing without a click.
            options["args"] = ["--autoplay-policy=no-user-gesture-required"] + shlex.split(
                os.getenv("JARVIS_BROWSER_ARGS", ""))
        profile = _home() / "browser-profile" / browser["key"]  # one profile per browser
        profile.mkdir(parents=True, exist_ok=True)
        try:
            context = await getattr(self.pw, browser["engine"]).launch_persistent_context(str(profile), **options)
        except Exception as error:
            raise RuntimeError(
                f"{browser.get('label', 'The browser')} would not start ({_short(error)}). Tell the owner, "
                "and offer to pick another browser with list_browsers and set_browser.")
        context.set_default_timeout(TIMEOUT_MS)
        context.on("close", lambda *_: self._reset())  # the owner closed the window
        self.context, self.browser_key = context, browser["key"]

    async def close_context(self):
        if self.context is not None:
            try:
                await self.context.close()
            except Exception:
                pass
        self._reset()

    async def close(self):
        await self.close_context()
        if self.pw is not None:
            try:
                await self.pw.stop()
            except Exception:
                pass
            self.pw = None


_session = _Session()


def _tool(fn):
    """Run one tool at a time. Any problem becomes a sentence the LLM can say out loud."""

    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        async with _session.lock:
            try:
                return await asyncio.wait_for(fn(*args, **kwargs), TOOL_TIMEOUT_S)
            except NeedsBrowserChoice as question:
                return str(question)
            except asyncio.TimeoutError:
                return "That took too long, so I gave up on it."
            except Exception as error:
                return f"That did not work: {_short(error)}"

    return wrapper


async def _goto(page, url: str) -> str:
    response = await page.goto(url, wait_until="domcontentloaded")
    await page.bring_to_front()
    if response is not None and response.status >= 400:
        return f" (the site answered with error {response.status})"
    return ""


async def _eval(page, script: str, default=None, seconds: float = 5):
    """Run a snippet inside the page, but never wait on it for more than a few seconds."""
    try:
        return await asyncio.wait_for(page.evaluate(script), seconds)
    except Exception:
        return default


async def _ensure_playing(page) -> str:
    """Make sure the video on a YouTube watch page is actually playing."""
    try:
        await page.wait_for_selector("video", timeout=10000)
    except Exception:
        return "The page opened but I could not find a video player."

    is_playing = "() => { const v = document.querySelector('video'); return !!v && !v.paused && v.readyState > 2; }"
    # play() is started but its result is not awaited: on a player with no source yet it never finishes.
    start_playing = "() => { const v = document.querySelector('video'); if (v) { v.play().catch(() => {}); } }"
    for _ in range(3):
        if await _eval(page, is_playing, default=False):
            break
        await _eval(page, start_playing)
        await page.wait_for_timeout(1000)
    else:
        try:  # a real click counts as the "user pressed play" that browsers want
            await page.locator("button.ytp-play-button").first.click(timeout=3000)
            await page.wait_for_timeout(1000)
        except Exception:
            pass

    if not await _eval(page, is_playing, default=False):
        return "It opened but I could not confirm it is playing. It may be paused."
    ad = await _eval(page, "() => !!document.querySelector('.html5-video-player.ad-showing')", default=False)
    return "An ad is playing first." if ad else "It is playing."


# ---------------------------------------------------------------- page readers (run inside the page)

YOUTUBE_RESULTS_JS = """
(limit) => {
  const text = (el, selector) => (el.querySelector(selector)?.textContent || '').replace(/\\s+/g, ' ').trim();
  const cards = Array.from(document.querySelectorAll('ytd-video-renderer')).slice(0, limit * 2).map(el => {
    const a = el.querySelector('a#video-title');
    return {
      title: (a?.getAttribute('title') || a?.textContent || '').replace(/\\s+/g, ' ').trim(),
      href: a?.href || '',
      channel: text(el, 'ytd-channel-name #text') || text(el, 'ytd-channel-name'),
      meta: Array.from(el.querySelectorAll('#metadata-line span')).map(s => s.textContent.trim()).filter(Boolean).join(' · '),
      duration: text(el, 'ytd-thumbnail-overlay-time-status-renderer #text') || text(el, 'ytd-thumbnail-overlay-time-status-renderer'),
    };
  }).filter(r => r.href.includes('/watch'));
  if (cards.length) return cards;
  // Fallback if YouTube changes its page layout: any link that points to a video.
  return Array.from(document.querySelectorAll('a[href*="/watch?v="]'))
    .map(a => ({title: (a.getAttribute('title') || a.textContent || '').replace(/\\s+/g, ' ').trim(), href: a.href, channel: '', meta: '', duration: ''}))
    .filter(r => r.title.length > 3);
}
"""

WEB_RESULTS_JS = """
() => {
  const out = [];
  const add = (title, href, snippet) => {
    if (title && href && href.startsWith('http')) out.push({title: title.replace(/\\s+/g, ' ').trim(), href, snippet: (snippet || '').replace(/\\s+/g, ' ').trim()});
  };
  document.querySelectorAll('.result').forEach(r => {                       // DuckDuckGo
    const a = r.querySelector('a.result__a');
    if (a) add(a.textContent, a.href, r.querySelector('.result__snippet')?.textContent);
  });
  if (!out.length) document.querySelectorAll('li.b_algo').forEach(r => {    // Bing
    const a = r.querySelector('h2 a');
    if (a) add(a.textContent, a.href, r.querySelector('p')?.textContent);
  });
  if (!out.length) document.querySelectorAll('a:has(h3)').forEach(a => {    // Google
    add(a.querySelector('h3').textContent, a.href, '');
  });
  return out;
}
"""


# ---------------------------------------------------------------- tools

@_tool
async def list_browsers() -> str:
    """List the browsers installed here and which one the owner prefers."""
    installed = await _session.installed()
    saved = _load_prefs().get("browser")
    names = ", ".join(b["label"] for b in installed) or "none found"
    preferred = f"The owner prefers {saved['label']}." if saved else "No preference is saved yet."
    return f"Installed: {names}. {preferred}"


@_tool
async def set_browser(browser: str) -> str:
    """Save the owner's preferred browser, by name ('brave', 'edge', 'chrome') or the full path to its program."""
    installed = await _session.installed()
    chosen, message = _resolve_choice(browser, installed)
    if chosen is None:
        return message
    prefs = _load_prefs()
    prefs["browser"] = chosen
    _save_prefs(prefs)
    if _session.context is not None and _session.browser_key != chosen["key"]:
        await _session.close_context()  # the next tool call opens the new one
    return f"Okay, I'll use {chosen['label']} from now on and remember that."


@_tool
async def youtube_search(query: str, count: int = 5, play_first: bool = False) -> str:
    """Search YouTube and list the top videos. Set play_first=True to start the first one straight away."""
    query = (query or "").strip()
    if not query:
        return "There is nothing to search for."
    count = max(1, min(int(count), 8))
    page = await _session.get_page()
    await _goto(page, f"{_youtube_base()}/results?search_query=" + urllib.parse.quote_plus(query))
    try:
        await page.wait_for_selector("ytd-video-renderer, a[href*='/watch?v=']", timeout=TIMEOUT_MS)
    except Exception:
        return "YouTube did not show any results. It may still be loading, or it may be showing a consent page."

    found = await page.evaluate(YOUTUBE_RESULTS_JS, count)
    results, seen = [], set()
    for item in found:
        url = _youtube_watch_url(item["href"])
        if url in seen:
            continue
        seen.add(url)
        results.append({"title": item["title"], "url": url, "kind": "youtube",
                        "detail": " · ".join(x for x in (item["channel"], item["duration"], item["meta"]) if x)})
        if len(results) == count:
            break
    if not results:
        return "I could not read any videos from that YouTube page."

    _session.results = results
    listing = "\n".join(f"{i}. {r['title']} — {r['detail']}" if r["detail"] else f"{i}. {r['title']}"
                        for i, r in enumerate(results, 1))
    if play_first:
        return listing + "\n" + await _open_result_impl(1)
    return listing


@_tool
async def web_search(query: str, count: int = 5) -> str:
    """Search the web and list the top results with a short description."""
    query = (query or "").strip()
    if not query:
        return "There is nothing to search for."
    count = max(1, min(int(count), 8))
    template = os.getenv("JARVIS_SEARCH_URL", DEFAULT_SEARCH_URL)
    page = await _session.get_page()
    await _goto(page, template.replace("{q}", urllib.parse.quote_plus(query)))
    try:
        await page.wait_for_selector(".result, li.b_algo, a:has(h3)", timeout=TIMEOUT_MS)
    except Exception:
        return "The search page showed no results. The search site may be blocking automated browsers."

    found = await page.evaluate(WEB_RESULTS_JS)
    results, seen = [], set()
    for item in found:
        url = _unwrap_search_redirect(item["href"])
        if url in seen or not clean_url(url):
            continue
        seen.add(url)
        host = urllib.parse.urlsplit(url).hostname or ""
        results.append({"title": item["title"], "url": url, "kind": "web", "detail": item["snippet"][:160], "host": host})
        if len(results) == count:
            break
    if not results:
        return "I could not read any results from the search page."

    _session.results = results
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r['title']} — {r['host']}" + (f"\n   {r['detail']}" if r["detail"] else ""))
    return "\n".join(lines)


async def _open_result_impl(number: int) -> str:
    results = _session.results
    if not results:
        return "There are no search results to open yet. Search first."
    try:
        number = int(number)
    except (TypeError, ValueError):
        return "Tell me which result number to open."
    if not 1 <= number <= len(results):
        return f"There are {len(results)} results. Pick a number from 1 to {len(results)}."

    item = results[number - 1]
    page = await _session.get_page()
    warning = await _goto(page, item["url"])
    if item["kind"] == "youtube":
        status = await _ensure_playing(page)
        return f"Opened '{item['title']}'. {status}"
    return f"Opened '{item['title']}' ({item['url']}).{warning}"


@_tool
async def open_result(number: int) -> str:
    """Open result N from the most recent search. YouTube videos start playing."""
    return await _open_result_impl(number)


@_tool
async def open_website(url: str) -> str:
    """Open a web address. Only http and https addresses are allowed."""
    safe = clean_url(url)
    if safe is None:
        return "I can only open normal web addresses that start with http or https."
    page = await _session.get_page()
    warning = await _goto(page, safe)
    return f"Opened '{await page.title()}' ({page.url}).{warning}"


@_tool
async def read_page(max_chars: int = 3000) -> str:
    """Read the visible text of the page that is open now, so the model can answer questions about it."""
    max_chars = max(200, min(int(max_chars), 8000))
    page = await _session.get_page()
    body = await page.inner_text("body")
    text = re.sub(r"\s+", " ", body).strip()
    if not text:
        return f"The page '{await page.title()}' has no readable text yet."
    clipped = text[:max_chars] + (" ... (cut off)" if len(text) > max_chars else "")
    return f"Page: {await page.title()} ({page.url})\n{clipped}"


@_tool
async def close_browser() -> str:
    """Close the browser window."""
    await _session.close()
    return "Closed the browser."


def browser_status() -> str:
    saved = _load_prefs().get("browser")
    running = f"Running {_session.browser_key}." if _session.browser_key else "No window is open yet."
    return running + (f" Saved preference: {saved['label']}." if saved else " No saved preference yet.")


# ---------------------------------------------------------------- keyboard test prompt

HELP = """Type a command (this is also how you answer the browser question the first time):
  browsers            list installed browsers
  use <browser>       choose your browser, e.g.  use brave   (or a full path to its .exe)
  yt <query>          search YouTube
  play <n>            open result n (YouTube videos start playing)
  search <query>      web search
  open <url>          open a site
  read                print the text of the open page
  status              show the running and saved browser
  quit"""


async def _repl():
    print(HELP)
    while True:
        try:
            line = (await asyncio.to_thread(input, "> ")).strip()
        except (EOFError, KeyboardInterrupt):
            break
        command, _, rest = line.partition(" ")
        command = command.lower()
        if command in ("quit", "exit", "q"):
            break
        elif command == "browsers":
            print(await list_browsers())
        elif command == "use" and rest:
            print(await set_browser(rest))
        elif command in ("yt", "youtube") and rest:
            print(await youtube_search(rest))
        elif command == "play" and rest.strip().isdigit():
            print(await open_result(int(rest)))
        elif command == "search" and rest:
            print(await web_search(rest))
        elif command == "open" and rest:
            print(await open_website(rest))
        elif command == "read":
            print(await read_page())
        elif command == "status":
            print(browser_status())
        elif line:
            print(HELP)
    print(await close_browser())


if __name__ == "__main__":
    asyncio.run(_repl())
