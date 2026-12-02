# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L15-23 class FacePlanner
# L26-28 class BrokenPlanner
# L31-33 class FakeBrowserLoop
# L36-61 class FaceChoiceTests
# L64-89 class FaceStateTests
# ==== END FILE MAP ====
"""The console face (D114): the brain picks a look for each answer and the page gets it with the state."""
import unittest

from jarvis.brain.planner import FACE_TEXT, FACES, PLAN_SCHEMA, Planner, face_for
from jarvis.web.server import FACE_FRAMES, STATIC_FILES, WEB_ROOT, JarvisState


class FacePlanner:
    def __init__(self, face):
        self.face = face

    def plan(self, _message):
        return {"reply": "Ha, good one.", "face": self.face, "actions": []}

    def add_action_results(self, _results):
        pass


class BrokenPlanner:
    def plan(self, _message):
        raise RuntimeError("Every language model failed.")


class FakeBrowserLoop:
    def close(self):
        pass


class FaceChoiceTests(unittest.TestCase):
    def test_the_models_choice_wins(self):
        self.assertEqual(face_for({"reply": "[deadpan] Sure.", "face": "Laugh"}), "laugh")

    def test_vocal_directions_stand_in_when_the_model_left_it_out(self):
        self.assertEqual(face_for({"reply": "[dark chuckle] Nice one."}), "laugh")
        self.assertEqual(face_for({"reply": "[deadpan] Riveting."}), "dry-wit")
        self.assertEqual(face_for({"reply": "[warm] Glad you're back."}), "smile")
        self.assertEqual(face_for({"reply": "[exasperated sigh] Fine."}), "sad")

    def test_unknown_or_missing_faces_are_neutral(self):
        self.assertEqual(face_for({"reply": "It is 4 pm.", "face": "smirk"}), "neutral")
        self.assertEqual(face_for({"reply": "It is 4 pm."}), "neutral")

    def test_the_schema_and_prompt_offer_the_faces_and_the_joke_rule(self):
        self.assertEqual(PLAN_SCHEMA["properties"]["face"]["enum"], list(FACES))
        self.assertIn("joke", FACE_TEXT)
        self.assertIn("comeback", FACE_TEXT)

    def test_finish_keeps_the_face(self):
        planner = Planner.__new__(Planner)
        planner.history = []
        result = planner._finish('{"reply": "Oh, a comedian.", "face": "dry-wit", "actions": []}', "knock knock")
        self.assertEqual(result["face"], "dry-wit")
        result = planner._finish('{"reply": "Done.", "actions": []}', "status")
        self.assertEqual(result["face"], "neutral")


class FaceStateTests(unittest.TestCase):
    def test_every_answer_bumps_the_face(self):
        state = JarvisState(FacePlanner("laugh"), FakeBrowserLoop())
        try:
            self.assertEqual(state.snapshot()["face"], {"name": "neutral", "seq": 0})
            state.submit_message("Why did the scarecrow win an award?")
            self.assertEqual(state.snapshot()["face"], {"name": "laugh", "seq": 1})
            state.submit_message("Another one.")
            self.assertEqual(state.snapshot()["face"]["seq"], 2)
        finally:
            state.close()

    def test_a_failed_answer_looks_sorry(self):
        state = JarvisState(BrokenPlanner(), FakeBrowserLoop())
        try:
            state.submit_message("hello")
            self.assertEqual(state.snapshot()["face"]["name"], "sad")
        finally:
            state.close()

    def test_every_frame_is_served_and_exists(self):
        self.assertIn("/face.js", STATIC_FILES)
        for name in FACE_FRAMES:
            path, kind = STATIC_FILES[f"/face/{name}.jpg"]
            self.assertEqual(kind, "image/jpeg")
            self.assertTrue((WEB_ROOT / path).is_file(), path)


if __name__ == "__main__":
    unittest.main()
