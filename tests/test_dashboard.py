# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L14-74 class DashboardTests
# ==== END FILE MAP ====
"""The HUD's side panels (D115): vitals, Moodle deadlines and reminders from /api/dashboard."""
import time
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from jarvis.web import dashboard
from jarvis.web.server import HUD_FONTS, STATIC_FILES, WEB_ROOT


class DashboardTests(unittest.TestCase):
    def test_vitals_are_percentages_and_a_rate(self):
        dashboard.vitals()
        v = dashboard.vitals()
        for key in ("cpu", "memory", "disk"):
            self.assertGreaterEqual(v[key], 0)
            self.assertLessEqual(v[key], 100)
        self.assertGreaterEqual(v["net_down"], 0)
        self.assertGreaterEqual(v["uptime"], 0)

    def test_deadlines_are_sorted_overdue_first_and_old_ones_dropped(self):
        now = datetime.now().astimezone()
        items = [
            {"title": "Later", "course": "A", "due": now + timedelta(days=5), "submitted": False},
            {"title": "Done", "course": "A", "due": now + timedelta(days=1), "submitted": True},
            {"title": "Late", "course": "B", "due": now - timedelta(days=1), "submitted": False},
            {"title": "Tonight", "course": "B", "due": now + timedelta(hours=5), "submitted": None},
            {"title": "Ancient", "course": "C", "due": now - timedelta(days=40), "submitted": False},
            {"title": "No date", "course": "C", "due": None, "submitted": None},
        ]
        with patch("jarvis.tools.moodle.items", return_value=items):
            rows, note = dashboard._deadline_rows(now)
        self.assertEqual([row["title"] for row in rows], ["Late", "Tonight", "Later", "Done"])
        self.assertEqual([row["state"] for row in rows], ["overdue", "soon", "open", "done"])
        self.assertEqual(note, "")

    def test_moodle_trouble_becomes_a_note_not_an_error(self):
        with patch("jarvis.tools.moodle.items", side_effect=LookupError("Moodle isn't set up.")):
            rows, note = dashboard._deadline_rows(datetime.now().astimezone())
        self.assertEqual(rows, [])
        self.assertIn("Moodle isn't set up", note)

    def test_lists_never_wait_for_moodle(self):
        def slow(**_kwargs):
            time.sleep(2)
            return []

        with patch("jarvis.tools.moodle.items", side_effect=slow), patch.dict(dashboard._lists, {"at": 0.0}):
            started = time.monotonic()
            result = dashboard.lists()
            self.assertLess(time.monotonic() - started, 1)
        self.assertIn("deadlines", result)
        self.assertIn("reminders", result)

    def test_hud_files_are_served_and_exist(self):
        for route in ("/hud.js", "/face.js", "/style.css", "/app.js"):
            self.assertTrue((WEB_ROOT / STATIC_FILES[route][0]).is_file(), route)
        for name in HUD_FONTS:
            path, kind = STATIC_FILES[f"/fonts/{name}.woff2"]
            self.assertEqual(kind, "font/woff2")
            self.assertTrue((WEB_ROOT / path).is_file(), path)

    def test_every_id_the_scripts_use_is_on_the_page(self):
        import re

        page = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
        ids = set(re.findall(r'id="([^"]+)"', page))
        for script in ("app.js", "hud.js", "face.js", "phone-voice.js"):
            code = (WEB_ROOT / script).read_text(encoding="utf-8")
            used = set(re.findall(r'querySelector\("#([a-z0-9-]+)"\)', code)) | set(re.findall(r'\$\("([a-z0-9-]+)"\)', code))
            self.assertEqual(used - ids, set(), script)


if __name__ == "__main__":
    unittest.main()
