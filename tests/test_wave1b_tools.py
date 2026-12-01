# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L24-50 class YoutubeTests
# L53-76 class ScreenTests
# L79-84 class AppListTests
# ==== END FILE MAP ====
"""find_youtube, look_at_screen and list_apps (D76). No network, no real screen."""

import unittest
from unittest.mock import MagicMock, patch

from jarvis.core.tools import TOOLS
from jarvis.tools import desktop, screen, youtube

RESULTS_PAGE = (
    '{"channelRenderer":{"channelId":"UCabcdefghijklmnopqrstuv"}} '
    '{"videoId":"AAAAAAAAAAA","thumbnail":{},"title":{"runs":[{"text":"Top video"}]}}'
)
FEED = """<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015">
<title>AI with Surya</title>
<entry><yt:videoId>BBBBBBBBBBB</yt:videoId><title>Newest upload</title></entry>
<entry><yt:videoId>CCCCCCCCCCC</yt:videoId><title>Older upload</title></entry></feed>"""


class YoutubeTests(unittest.TestCase):
    def test_registered(self):
        for name in ("find_youtube", "look_at_screen", "list_apps"):
            self.assertIn(name, TOOLS)
            self.assertEqual(TOOLS[name].level, 0)

    def test_the_latest_upload_of_a_channel_comes_from_its_feed(self):
        with patch.object(youtube, "_results_page", return_value=RESULTS_PAGE), patch.object(
            youtube._client, "get", return_value=MagicMock(text=FEED)
        ):
            text = youtube.find_youtube("AI with Surya", "true")
        self.assertIn("Newest upload", text)
        self.assertIn("watch?v=BBBBBBBBBBB", text)
        self.assertIn("AI with Surya", text)

    def test_a_plain_search_gives_the_top_video(self):
        with patch.object(youtube, "_results_page", return_value=RESULTS_PAGE):
            text = youtube.find_youtube("lofi")
        self.assertIn("Top video", text)
        self.assertIn("watch?v=AAAAAAAAAAA", text)

    def test_failures_come_back_as_text(self):
        with patch.object(youtube, "_results_page", side_effect=OSError("offline")):
            self.assertIn("lookup failed", youtube.find_youtube("lofi"))

    def test_an_empty_query_asks(self):
        self.assertIn("what to look for", youtube.find_youtube(""))


class ScreenTests(unittest.TestCase):
    def test_the_answer_comes_from_the_vision_model(self):
        response = MagicMock(status_code=200)
        response.json.return_value = {"candidates": [{"content": {"parts": [{"text": "You are on section 3."}]}}]}
        with patch.object(screen, "_screenshot_jpeg", return_value=b"jpeg"), patch.object(
            screen, "_active_window_title", return_value="Course - Chrome"
        ), patch.object(screen.httpx, "post", return_value=response) as post, patch.dict(
            "os.environ", {"GEMINI_API_KEY": "test-key"}
        ):
            text = screen.look_at_screen("Which section am I on?")
        self.assertEqual(text, "You are on section 3.")
        body = post.call_args.kwargs["json"]["contents"][0]["parts"]
        self.assertIn("Which section am I on?", body[0]["text"])
        self.assertIn("Course - Chrome", body[0]["text"])

    def test_without_a_key_it_says_so(self):
        with patch.dict("os.environ", {"GEMINI_API_KEY": "", "GOOGLE_API_KEY": ""}):
            self.assertIn("no Gemini key", screen.look_at_screen("x"))

    def test_failures_come_back_as_text(self):
        with patch.object(screen, "_screenshot_jpeg", side_effect=OSError("no display")), patch.dict(
            "os.environ", {"GEMINI_API_KEY": "test-key"}
        ):
            self.assertIn("couldn't look at the screen", screen.look_at_screen("x"))


class AppListTests(unittest.TestCase):
    def test_lists_names_sorted(self):
        apps = [MagicMock(), MagicMock()]
        apps[0].name, apps[1].name = "Spotify", "Access"
        with patch("jarvis.actions.chat_commands.discover_apps", return_value=apps):
            self.assertEqual(desktop.list_apps(), "Access, Spotify")


if __name__ == "__main__":
    unittest.main()
