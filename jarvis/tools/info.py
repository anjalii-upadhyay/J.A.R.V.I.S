# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L52-58 def _home
# L61-65 def home_text: 'Place, Area, City' from the profile, or '' when no home is saved.
# L69-71 def home_location
# L76-84 def _geocode
# L87-125 def _weather
# L130-143 def weather
# L149-173 def news
# L180-196 def currency
# L201-211 def _wifi_name
# L215-255 def system_status
# L266-276 def calculate: D116: live, the model 'calculated' 55! in its head and got digits wrong…
# L282-292 def read_clipboard
# L296-302 def copy_to_clipboard
# ==== END FILE MAP ====
"""Information quick tools: home location, weather, news, currency, system status and the clipboard.

Every tool returns a short plain-text result for the language model to say in its own words, and never raises:
failures come back as text ("Couldn't get the weather: ...").
"""

from __future__ import annotations

import json
import subprocess
import time
import xml.etree.ElementTree as ElementTree

import httpx

from jarvis.core.secrets import looks_secret
from jarvis.core.store import home
from jarvis.core.tools import quick_tool

_client = httpx.Client(timeout=6, follow_redirects=True, headers={"User-Agent": "Jarvis-assistant/1.0"})

_WEATHER_CACHE: dict[str, tuple[float, str]] = {}
_CACHE_SECONDS = 600

_WMO = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "freezing fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 56: "light freezing drizzle", 57: "freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain", 66: "light freezing rain", 67: "freezing rain",
    71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains", 80: "light showers", 81: "showers",
    82: "violent showers", 85: "light snow showers", 86: "snow showers", 95: "thunderstorm",
    96: "thunderstorm with light hail", 99: "thunderstorm with heavy hail",
}


# ---------------------------------------------------------------- home location

def _home() -> dict:
    try:
        data = json.loads((home() / "profile.json").read_text(encoding="utf-8"))
        place = data.get("home") if isinstance(data, dict) else None
        return place if isinstance(place, dict) else {}
    except (OSError, ValueError):
        return {}


def home_text() -> str:
    """'Place, Area, City' from the profile, or '' when no home is saved."""
    place = _home()
    parts = [str(place.get(key) or "").strip() for key in ("place", "area", "city")]
    return ", ".join(part for part in parts if part)


@quick_tool("home_location", "The owner's saved home address (place, area, city).")
def home_location() -> str:
    text = home_text()
    return f"Home: {text}" if text else "No home location is saved yet."


# ---------------------------------------------------------------- weather

def _geocode(name: str) -> dict | None:
    name = name.split(",")[0].strip()
    if not name:
        return None
    response = _client.get("https://geocoding-api.open-meteo.com/v1/search",
                           params={"name": name, "count": 1, "language": "en", "format": "json"})
    response.raise_for_status()
    results = response.json().get("results") or []
    return results[0] if results else None


def _weather(place: str) -> str:
    place = (place or "").strip()
    found = None
    if place:
        found = _geocode(place)
        if found is None and "," in place:  # "Area, City": try the city
            found = _geocode(place.split(",")[-1])
    else:
        saved = _home()
        for candidate in (saved.get("area"), saved.get("city")):
            if candidate and (found := _geocode(str(candidate))):
                break
        if not saved:
            return "Couldn't get the weather: no place given and no home location saved."
    if found is None:
        return f"Couldn't get the weather: I couldn't find a place called {place or 'home'}."
    response = _client.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": found["latitude"], "longitude": found["longitude"], "timezone": "auto", "forecast_days": 1,
        "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m,relative_humidity_2m",
        "daily": "temperature_2m_min,temperature_2m_max,precipitation_probability_max",
    })
    response.raise_for_status()
    data = response.json()
    now, daily = data.get("current") or {}, data.get("daily") or {}

    def first(key):
        values = daily.get(key) or [None]
        return values[0]

    name = ", ".join(part for part in (found.get("name"), found.get("admin1")) if part)
    sky = _WMO.get(now.get("weather_code"), "unknown conditions")
    text = (f"Weather in {name}: {sky}, {round(now.get('temperature_2m', 0))}°C "
            f"(feels like {round(now.get('apparent_temperature', 0))}°C), humidity {now.get('relative_humidity_2m')}%, "
            f"wind {round(now.get('wind_speed_10m', 0))} km/h.")
    if first("temperature_2m_min") is not None:
        text += f" Today {round(first('temperature_2m_min'))} to {round(first('temperature_2m_max'))}°C"
        rain = first("precipitation_probability_max")
        text += f", {rain}% chance of rain." if rain is not None else "."
    return text


@quick_tool("weather", "Current weather and today's forecast for a place.",
            {"place": "town or area; empty means home"})
def weather(place: str = "") -> str:
    key = (place or "").strip().lower()
    if key in {"home", "my home", "here", "near me", "my place", "house", "my house", "current location"}:
        key, place = "", ""  # the owner's home (the model sometimes passes the word itself)
    cached = _WEATHER_CACHE.get(key)
    if cached and time.monotonic() - cached[0] < _CACHE_SECONDS:
        return cached[1]
    try:
        text = _weather(place)
    except Exception as error:
        return f"Couldn't get the weather: {error}"
    if not text.startswith("Couldn't"):
        _WEATHER_CACHE[key] = (time.monotonic(), text)
    return text


# ---------------------------------------------------------------- news

@quick_tool("news", "Top news headlines, or headlines about a topic.", {"topic": "subject; empty for top headlines"})
def news(topic: str = "") -> str:
    params = {"hl": "en-IN", "gl": "IN", "ceid": "IN:en"}
    url = "https://news.google.com/rss"
    if (topic or "").strip():
        url += "/search"
        params = {"q": topic.strip(), **params}
    try:
        response = _client.get(url, params=params)
        response.raise_for_status()
        root = ElementTree.fromstring(response.content)
        lines = []
        for item in root.iter("item"):
            title = (item.findtext("title") or "").strip()
            source = (item.findtext("source") or "").strip()
            if source and title.endswith(f" - {source}"):
                title = title[: -len(source) - 3].strip()
            if title:
                lines.append(f"{title} ({source})" if source else title)
            if len(lines) == 5:
                break
    except Exception as error:
        return f"Couldn't get the news: {error}"
    if not lines:
        return f"No news found about {topic}." if topic else "No headlines found."
    return "\n".join(lines)


# ---------------------------------------------------------------- currency

@quick_tool("currency", "Convert money between currencies at today's rate.",
            {"amount": "number", "from_currency": "code like USD", "to_currency": "code like INR"})
def currency(amount=1, from_currency: str = "USD", to_currency: str = "INR") -> str:
    try:
        value = float(str(amount).replace(",", "")) if amount not in (None, "") else 1.0
        source, target = str(from_currency).strip().upper(), str(to_currency).strip().upper()
        response = _client.get("https://api.frankfurter.app/latest",
                               params={"amount": value, "from": source, "to": target})
        if response.status_code == 404 or response.status_code == 422:
            return f"Couldn't convert: {source} or {target} is not a currency code I know."
        response.raise_for_status()
        rate = (response.json().get("rates") or {}).get(target)
        if rate is None:
            return f"Couldn't convert: {target} is not a currency code I know."
    except ValueError:
        return f"Couldn't convert: {amount} is not a number."
    except Exception as error:
        return f"Couldn't convert: {error}"
    return f"{value:,.2f} {source} = {rate:,.2f} {target}"


# ---------------------------------------------------------------- system status

def _wifi_name() -> str:
    try:
        output = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True, timeout=4,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout or ""
    except Exception:
        return ""
    for line in output.splitlines():
        key, _, value = line.partition(":")
        if key.strip() == "SSID":
            return value.strip()
    return ""


@quick_tool("system_status", "Laptop battery, CPU, memory, disk space, busiest apps and Wi-Fi network.")
def system_status() -> str:
    try:
        import psutil
    except ImportError:
        return "Couldn't read the system status: psutil is not installed."
    lines = []
    try:
        battery = psutil.sensors_battery()
        if battery is not None:
            text = f"Battery {round(battery.percent)}%"
            if battery.power_plugged:
                text += ", plugged in"
            elif battery.secsleft and battery.secsleft > 0:
                text += f", about {battery.secsleft // 3600} h {battery.secsleft % 3600 // 60} min left"
            lines.append(text + ".")
    except Exception:
        pass
    try:
        lines.append(f"CPU {psutil.cpu_percent(interval=0.3):.0f}%.")
        memory = psutil.virtual_memory()
        lines.append(f"RAM {memory.used / 2**30:.1f} of {memory.total / 2**30:.1f} GB used.")
        free = psutil.disk_usage("C:\\").free / 2**30
        lines.append(f"C: drive {free:.0f} GB free.")
    except Exception:
        pass
    try:
        usage: dict[str, float] = {}
        for process in psutil.process_iter(["name", "memory_info"]):
            name, info = process.info.get("name"), process.info.get("memory_info")
            if name and info:
                name = name[:-4] if name.lower().endswith(".exe") else name
                usage[name] = usage.get(name, 0) + info.rss / 2**20
        top = sorted(usage.items(), key=lambda item: item[1], reverse=True)[:5]
        if top:
            lines.append("Top apps by memory: " + ", ".join(f"{name} {mb:.0f} MB" for name, mb in top) + ".")
    except Exception:
        pass
    wifi = _wifi_name()
    if wifi:
        lines.append(f"Wi-Fi: {wifi}.")
    return "\n".join(lines) or "Couldn't read the system status."


# ---------------------------------------------------------------- maths

@quick_tool(
    "calculate",
    "Work out any maths exactly: arithmetic, powers, factorials (55!), square roots, logs, trig, combinations. Use it "
    "for every calculation instead of doing it in your head.",
    {"expression": "e.g. 55!, 2^64, sqrt(2)*3, log10(5000), comb(10,3), 17% of 240 as 0.17*240"},
)
def calculate(expression: str = "") -> str:
    """D116: live, the model 'calculated' 55! in its head and got digits wrong; the calculator action also failed."""
    from jarvis.actions.engine import _calculate

    expression = str(expression or "").strip()
    if not expression:
        return "What should I calculate?"
    try:
        return f"{expression} = {_calculate(expression)}"
    except ValueError as error:
        return f"Couldn't calculate {expression}: {error}"


# ---------------------------------------------------------------- clipboard

@quick_tool("read_clipboard", "Read the text currently on the clipboard.")
def read_clipboard() -> str:
    try:
        import pyperclip
        text = pyperclip.paste() or ""
    except Exception as error:
        return f"Couldn't read the clipboard: {error}"
    if not text.strip():
        return "The clipboard is empty."
    if looks_secret(text):
        return "The clipboard holds something that looks like a password or key, so I won't read it out."
    return text[:1500]


@quick_tool("copy_to_clipboard", "Copy text to the clipboard.", {"text": "what to copy"})
def copy_to_clipboard(text: str = "") -> str:
    try:
        import pyperclip
        pyperclip.copy(str(text or ""))
    except Exception as error:
        return f"Couldn't copy: {error}"
    return "Copied."
