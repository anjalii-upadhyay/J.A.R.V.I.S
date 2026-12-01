# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L20-26 def fake_embedder: Hashed bag of words: texts sharing most words get a high cosine, unrela…
# L29-129 class MemoryTests
# ==== END FILE MAP ====
import json
import os
import re
import shutil
import tempfile
import unittest
import zlib
from unittest.mock import patch

import numpy as np

from jarvis.core.tools import TOOLS, run_tool
from jarvis.memory import store


def fake_embedder(texts):
    """Hashed bag of words: texts sharing most words get a high cosine, unrelated texts about zero."""
    vectors = np.zeros((len(texts), 384), dtype=np.float32)
    for row, text in enumerate(texts):
        for word in re.findall(r"[a-z0-9']+", text.lower()):
            vectors[row, zlib.crc32(word.encode()) % 384] += 1.0
    return vectors


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="jarvis-memory-")
        self.env = patch.dict(os.environ, {"JARVIS_HOME": self.home})
        self.env.start()
        store.set_embedder(fake_embedder)
        store.reset_cache()

    def tearDown(self):
        store.set_embedder(None)
        store.reset_cache()
        self.env.stop()
        shutil.rmtree(self.home, ignore_errors=True)

    def test_secrets_are_refused(self):
        self.assertEqual(store.remember("my password is hunter2xyz"), "not stored: looks like a secret")
        self.assertEqual(store.remember("api key sk-abcdefghijklmnopqrstuv"), "not stored: looks like a secret")
        self.assertEqual(store.all_memories(), [])
        self.assertTrue(store.remember("hi").startswith("not stored"))

    def test_near_duplicate_becomes_update(self):
        first = store.remember("The owner likes strong black coffee every morning")
        self.assertTrue(first.startswith("remembered"))
        second = store.remember("The owner likes strong black coffee every morning now")
        self.assertTrue(second.startswith("updated"), second)
        memories = store.all_memories()
        self.assertEqual(len(memories), 1)
        self.assertEqual(memories[0]["text"], "The owner likes strong black coffee every morning now")
        self.assertEqual(store.remember("The owner likes strong black coffee every morning now"), "already known")

    def test_recall_ranks_and_applies_threshold(self):
        store.remember("The owner's sister Priya lives in Pune")
        store.remember("The owner likes black coffee")
        store.remember("The owner plays badminton on Sundays")
        found = store.recall("where the owner's sister Priya lives")
        self.assertEqual(found[0], "The owner's sister Priya lives in Pune")
        self.assertEqual(store.recall("quantum chromodynamics lecture"), [])
        uses = {m["text"]: m["uses"] for m in store.all_memories()}
        self.assertEqual(uses["The owner's sister Priya lives in Pune"], 1)
        self.assertTrue(next(m for m in store.all_memories() if m["uses"])["last_used"])

    def test_diary_entries_are_recalled(self):
        store.add_diary("2026-11-25", "Went hiking at Sinhagad fort with friends")
        self.assertIn("2026-11-25: Went hiking at Sinhagad fort with friends", store.recall("hiking at Sinhagad fort"))

    def test_forget(self):
        store.remember("The owner likes black coffee")
        self.assertEqual(store.forget("zebra migration patterns"), "Nothing matched to forget.")
        self.assertEqual(store.forget("owner likes black coffee"), "Forgot: The owner likes black coffee")
        self.assertEqual(store.all_memories(), [])
        self.assertEqual(store.recall("black coffee"), [])

    def test_core_facts_always_in_context(self):
        self.assertEqual(store.context_for("anything"), "")
        store.remember("The owner's name is Arjun", kind="core")
        store.remember("The owner likes black coffee")
        context = store.context_for("what is the weather")
        self.assertIn("The owner's name is Arjun", context)
        self.assertNotIn("coffee", context)
        context = store.context_for("does the owner like black coffee")
        self.assertIn("The owner likes black coffee", context)
        self.assertEqual(context.count("Arjun"), 1)

    def test_seed_from_profile(self):
        profile = {"name": "Arjun", "home": {"city": "Pune", "area": "Kothrud", "place": "Green Park Society"}}
        with open(os.path.join(self.home, "profile.json"), "w", encoding="utf-8") as handle:
            json.dump(profile, handle)
        stored = store.seed_core_from_profile()
        self.assertEqual(len(stored), 2)
        self.assertEqual(store.seed_core_from_profile(), [])
        self.assertEqual(store.core_facts(), [
            "The owner's home is at Green Park Society, Kothrud, Pune.",
            "The owner's name is Arjun.",
        ])

    def test_turns_save_recent_prune(self):
        self.assertFalse(store.save_turn("user", "my password is hunter2xyz"))
        with patch.object(store, "MAX_TURNS", 5):
            for i in range(8):
                store.save_turn("user" if i % 2 == 0 else "assistant", f"turn {i}")
        self.assertEqual(store.recent_turns(3), [("assistant", "turn 5"), ("user", "turn 6"), ("assistant", "turn 7")])
        self.assertEqual(len(store.recent_turns(100)), 5)
        self.assertEqual(store.recent_turns(100)[0], ("assistant", "turn 3"))

    def test_persistence_across_fresh_state(self):
        store.remember("The owner's car is a blue Honda City")
        store.remember("The owner works as a software engineer")
        store.reset_cache()
        self.assertEqual(store.recall("blue Honda City car")[0], "The owner's car is a blue Honda City")
        self.assertEqual(store._cache["matrix"].shape, (2, 384))
        memory_id = store.all_memories()[0]["id"]
        self.assertTrue(store.delete_memory(memory_id))
        self.assertEqual(store._cache["matrix"].shape, (1, 384))
        store.reset_cache()
        self.assertEqual(len(store.all_memories()), 1)

    def test_quick_tools(self):
        self.assertEqual(TOOLS["remember_fact"].level, 0)
        self.assertTrue(run_tool("remember_fact", {"fact": "The owner likes black coffee"}).startswith("remembered"))
        self.assertIn("black coffee", run_tool("recall_facts", {"about": "black coffee"}))
        self.assertTrue(run_tool("forget_fact", {"what": "owner likes black coffee"}).startswith("Forgot"))


if __name__ == "__main__":
    unittest.main()
