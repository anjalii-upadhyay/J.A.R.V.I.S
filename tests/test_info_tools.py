# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L29-30 def geocode_reply
# L40-163 class InfoToolsTest
# ==== END FILE MAP ====
"""Tests for jarvis.tools.info: no network, no real clipboard, temporary JARVIS_HOME."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import httpx

from jarvis.core.tools import TOOLS, run_tool
from jarvis.tools import info

RSS = b"""<?xml version="1.0"?><rss><channel><title>Top</title>
<item><title>Rain lashes Pune - Times of India</title><source url="x">Times of India</source></item>
<item><title>Markets rise - Mint</title><source url="y">Mint</source></item>
<item><title>Third</title></item><item><title>Fourth</title></item>
<item><title>Fifth</title></item><item><title>Sixth</title></item>
</channel></rss>"""


def geocode_reply(name):
    return {"results": [{"name": name, "admin1": "Maharashtra", "latitude": 18.5, "longitude": 73.8}]}


FORECAST = {
    "current": {"temperature_2m": 27.6, "apparent_temperature": 29.1, "weather_code": 2,
                "wind_speed_10m": 11.2, "relative_humidity_2m": 60},
    "daily": {"temperature_2m_min": [18.2], "temperature_2m_max": [31.0], "precipitation_probability_max": [20]},
}


class InfoToolsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"JARVIS_HOME": self.tmp.name})
        self.env.start()
        info._WEATHER_CACHE.clear()
        self.requests: list[httpx.Request] = []
        self.handler = None
        transport = httpx.MockTransport(self._dispatch)
        self.client = mock.patch.object(info, "_client", httpx.Client(transport=transport))
        self.client.start()

    def tearDown(self):
        self.client.stop()
        self.env.stop()
        self.tmp.cleanup()

    def _dispatch(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.handler(request)

    def save_home(self):
        home = {"city": "Pune", "area": "Pimple Saudagar", "place": "Siddhivinayak Ginger"}
        with open(os.path.join(self.tmp.name, "profile.json"), "w", encoding="utf-8") as file:
            json.dump({"home": home}, file)

    # ---- registry
    def test_registered_at_level_zero(self):
        for name in ("home_location", "weather", "news", "currency", "system_status", "read_clipboard",
                     "copy_to_clipboard"):
            self.assertIn(name, TOOLS)
            self.assertEqual(TOOLS[name].level, 0)

    # ---- home
    def test_home_location(self):
        self.assertIn("No home", info.home_location())
        self.save_home()
        self.assertEqual(info.home_location(), "Home: Siddhivinayak Ginger, Pimple Saudagar, Pune")

    # ---- weather
    def test_weather_home_falls_back_to_city_and_caches(self):
        self.save_home()

        def handler(request):
            if "geocoding" in request.url.host:
                name = request.url.params["name"]
                return httpx.Response(200, json=geocode_reply(name) if name == "Pune" else {})
            self.assertEqual(request.url.params["timezone"], "auto")
            return httpx.Response(200, json=FORECAST)

        self.handler = handler
        text = info.weather("")
        self.assertIn("Weather in Pune", text)
        self.assertIn("partly cloudy", text)
        self.assertIn("28°C", text)
        self.assertIn("20% chance of rain", text)
        count = len(self.requests)
        self.assertEqual(info.weather(""), text)
        self.assertEqual(len(self.requests), count)  # cached

    def test_weather_errors_are_text(self):
        self.handler = lambda request: httpx.Response(500)
        self.assertTrue(info.weather("Mumbai").startswith("Couldn't get the weather:"))
        self.handler = lambda request: httpx.Response(200, json={})
        self.assertIn("couldn't find", info.weather("Nowhereville"))

    # ---- news
    def test_news_top_five_with_source(self):
        self.handler = lambda request: httpx.Response(200, content=RSS)
        lines = info.news("").splitlines()
        self.assertEqual(len(lines), 5)
        self.assertEqual(lines[0], "Rain lashes Pune (Times of India)")
        self.assertEqual(self.requests[0].url.path, "/rss")
        info.news("cricket")
        self.assertEqual(self.requests[1].url.path, "/rss/search")
        self.assertEqual(self.requests[1].url.params["q"], "cricket")

    def test_news_failure(self):
        self.handler = lambda request: httpx.Response(200, content=b"not xml")
        self.assertTrue(info.news("x").startswith("Couldn't get the news"))

    # ---- currency
    def test_currency(self):
        self.handler = lambda request: httpx.Response(200, json={"amount": 10, "base": "USD", "rates": {"INR": 834.5}})
        self.assertEqual(info.currency(10, "usd", "inr"), "10.00 USD = 834.50 INR")
        self.handler = lambda request: httpx.Response(404, json={"message": "not found"})
        self.assertIn("not a currency code", info.currency(5, "XXX", "INR"))
        self.assertIn("not a number", info.currency("lots", "USD", "INR"))

    # ---- system status
    def test_system_status(self):
        fake = mock.MagicMock()
        fake.sensors_battery.return_value = SimpleNamespace(percent=76.4, power_plugged=False, secsleft=5400)
        fake.cpu_percent.return_value = 12.0
        fake.virtual_memory.return_value = SimpleNamespace(used=6 * 2**30, total=16 * 2**30)
        fake.disk_usage.return_value = SimpleNamespace(free=120 * 2**30)
        procs = [SimpleNamespace(info={"name": "chrome.exe", "memory_info": SimpleNamespace(rss=300 * 2**20)}),
                 SimpleNamespace(info={"name": "chrome.exe", "memory_info": SimpleNamespace(rss=200 * 2**20)}),
                 SimpleNamespace(info={"name": "Code.exe", "memory_info": SimpleNamespace(rss=400 * 2**20)})]
        fake.process_iter.return_value = procs
        netsh = SimpleNamespace(stdout="    Name : Wi-Fi\n    SSID                   : HomeNet\n    BSSID : aa:bb\n")
        with mock.patch.dict("sys.modules", {"psutil": fake}), \
                mock.patch.object(info.subprocess, "run", return_value=netsh) as run:
            text = info.system_status()
        self.assertIn("Battery 76%, about 1 h 30 min left", text)
        self.assertIn("CPU 12%", text)
        self.assertIn("RAM 6.0 of 16.0 GB", text)
        self.assertIn("120 GB free", text)
        self.assertIn("chrome 500 MB, Code 400 MB", text)
        self.assertIn("Wi-Fi: HomeNet", text)
        self.assertIn("creationflags", run.call_args.kwargs)

    # ---- clipboard
    def test_clipboard(self):
        fake = mock.MagicMock()
        with mock.patch.dict("sys.modules", {"pyperclip": fake}):
            fake.paste.return_value = ""
            self.assertEqual(info.read_clipboard(), "The clipboard is empty.")
            fake.paste.return_value = "password: hunter2xyz"
            self.assertIn("won't read it out", info.read_clipboard())
            fake.paste.return_value = "hello " * 400
            self.assertEqual(len(info.read_clipboard()), 1500)
            self.assertEqual(run_tool("copy_to_clipboard", {"text": "abc"}), "Copied.")
            fake.copy.assert_called_with("abc")


if __name__ == "__main__":
    unittest.main()
