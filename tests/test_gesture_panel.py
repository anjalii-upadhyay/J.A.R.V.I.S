# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L12-13 def _read
# L16-70 class GesturePanelTests
# ==== END FILE MAP ====
"""The console's gesture panel (D127, docs/gestures.md part 3): static checks on index.html, hud.js and the socket."""
import re
import unittest

from jarvis.web.server import WEB_ROOT


def _read(name: str) -> str:
    return (WEB_ROOT / name).read_text(encoding="utf-8")


class GesturePanelTests(unittest.TestCase):
    def test_panel_ids_hud_js_uses_are_on_the_page(self):
        page_ids = set(re.findall(r'id="([^"]+)"', _read("index.html")))
        used = {name for name in re.findall(r'\$\("([a-z0-9-]+)"\)', _read("hud.js")) if name.startswith("gest-")}
        self.assertIn("gest-view", used)
        self.assertIn("gest-panel", used)
        self.assertEqual(used - page_ids, set())

    def test_panel_sits_under_the_system_log(self):
        page = _read("index.html")
        self.assertLess(page.index('id="log"'), page.index('id="gest-panel"'))
        self.assertLess(page.index('id="gest-panel"'), page.index("Protocols"))
        self.assertIn("Gestures off", page)
        self.assertNotIn("<video", page)  # only hand points, never video

    def test_missing_state_gestures_is_handled(self):
        code = _read("hud.js")
        self.assertIn("drawGestures(next.gestures)", code)
        body = code[code.index("function drawGestures(g)"):]
        body = body[: body.index("\n  }\n")]
        # every read of g's fields comes after the "off" early return, which covers g being undefined
        self.assertIn("const on = Boolean(g && g.on);", body)
        early = body.index("if (!on) return;")
        self.assertNotRegex(body[:early].replace("!g ?", "").replace("g && g.on", ""), r"\bg\.(?!reason|hand)")
        self.assertIn("Array.isArray(g.log)", body)

    def test_owner_chip_and_face_learning_line(self):
        """Only the owner's hand (D129): a chip in the panel header from state.gestures.owner, and the face-learning
        prompt with its step while "learn my face" runs."""
        page, code, css = _read("index.html"), _read("hud.js"), _read("style.css")
        header = page[page.index('id="gest-panel"'):page.index('id="gest-off"')]
        self.assertIn('id="gest-who"', header[:header.index('id="gest-tag"')])  # in the header, before the tag
        self.assertIn('id="gest-face"', header)  # outside the "on" body: shown while off too (learning by itself)
        chips = code[code.index("const OWNER_CHIP"):code.index("function drawOwner")]
        for state, words, look in (("you", "You ✓", "you"), ('"not you"', "Not your hand", "warn"),
                                   ('"no face"', "I don't see you", "warn"), ('"not learned"', "Face not learned", "muted")):
            self.assertRegex(chips, re.escape(f'{state}: ["{words}", "{look}"'))
            self.assertIn(f".gest-who.{look}", css)
        self.assertIn("var(--green)", css[css.index(".gest-who.you"):][:60])
        self.assertIn("var(--amber)", css[css.index(".gest-who.warn"):][:60])
        body = code[code.index("function drawGestures(g)"):]
        self.assertLess(body.index("drawOwner(g);"), body.index("if (!on) return;"))
        owner = code[code.index("function drawOwner(g)"):code.index("function drawGestures(g)")]
        self.assertIn("training.prompt", owner)
        self.assertIn("Step ${step} of ${of}", owner)
        self.assertIn('Face not learned: say \\"learn my face\\"', owner)
        self.assertIn("const chip = g ? OWNER_CHIP[g.owner] : null", owner)  # no state.gestures: no chip

    def test_hand_messages_are_routed_to_the_hud(self):
        self.assertIn('message.type === "hand"', _read("phone-voice.js"))
        code = _read("hud.js")
        self.assertIn("window.jarvisHud = { update, hand };", code)
        self.assertIn('request("/api/gestures", { on })', code)
        self.assertEqual(code.count("[0, 1], [1, 2]"), 1)  # MediaPipe's 21-point bone list
        self.assertIn("prefers-reduced-motion", code)


if __name__ == "__main__":
    unittest.main()
