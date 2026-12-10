# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L43-63 class FakeEmbedder: Words hashed into 256 numbers: texts that share words are close. Determ…
# L66-86 def tiny_pdf: A valid one-line-per-page PDF, built by hand so the test needs no PDF w…
# L89-93 def tiny_docx
# L96-128 class KnowledgeCase: A fresh JARVIS_HOME, a notes folder and the fake embedder for every tes…
# L131-154 class ChunkingTests
# L157-195 class ReadingFilesTests
# L198-268 class IndexingTests
# L271-303 class SearchTests
# L306-345 class AskMyFilesTests
# L348-400 class JobAndPowerTests
# L403-458 class FoldersTests
# L461-500 class ActionAndWiringTests
# L503-507 class FakeTokenizer: Every text becomes four tokens: [len(text), 6, 7, pad], the last one ma…
# L510-523 class FakeSession
# L526-641 class GemmaEmbedderTests
# ==== END FILE MAP ====
"""Personal knowledge base (Roadmap 3.19, D155): reading my folders, indexing, searching, the approved folder action and
the EmbeddingGemma 2 wrapper (with a fake ONNX session). A fake embedder stands in for the real models, so nothing is
downloaded and no model loads."""

import io
import os
import re
import tempfile
import time
import unittest
import zipfile
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

from jarvis.actions import engine
from jarvis.core import activity
from jarvis.tools import knowledge, knowledge_embed

ROOT = Path(__file__).resolve().parent.parent


class FakeEmbedder:
    """Words hashed into 256 numbers: texts that share words are close. Deterministic, no model."""

    def __init__(self, model_id="fake-256"):
        self.model_id = model_id
        self.dim = 256
        self.calls = []

    def _vector(self, text):
        vector = np.zeros(self.dim, dtype=np.float32)
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            vector[zlib.crc32(word.encode()) % self.dim] += 1.0
        norm = np.linalg.norm(vector)
        return vector / norm if norm else vector

    def embed_documents(self, texts, titles=None):
        self.calls.append(len(texts))
        return np.stack([self._vector(text) for text in texts]) if texts else np.zeros((0, self.dim), dtype=np.float32)

    def embed_query(self, text):
        return self._vector(text)


def tiny_pdf(texts):
    """A valid one-line-per-page PDF, built by hand so the test needs no PDF writer."""
    objects = {1: b"<< /Type /Catalog /Pages 2 0 R >>", 3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"}
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(texts)))
    objects[2] = f"<< /Type /Pages /Kids [{kids}] /Count {len(texts)} >>".encode()
    for i, text in enumerate(texts):
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
        objects[4 + 2 * i] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> "
                              f"/Contents {5 + 2 * i} 0 R >>").encode()
        objects[5 + 2 * i] = b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"
    out = bytearray(b"%PDF-1.4\n")
    offsets = {}
    for number in sorted(objects):
        offsets[number] = len(out)
        out += f"{number} 0 obj\n".encode() + objects[number] + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    for number in sorted(objects):
        out += f"{offsets[number]:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def tiny_docx(text):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", f"<w:document><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>")
    return buffer.getvalue()


class KnowledgeCase(unittest.TestCase):
    """A fresh JARVIS_HOME, a notes folder and the fake embedder for every test."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = mock.patch.dict(os.environ, {"JARVIS_HOME": str(Path(self.temp.name) / "home")})
        patcher.start()
        self.addCleanup(patcher.stop)
        # The test folders live under AppData\Local\Temp, which a real folder may not.
        blocked = mock.patch.object(knowledge, "BLOCKED_FOLDER_NAMES", {".ssh", "windows"})
        blocked.start()
        self.addCleanup(blocked.stop)
        knowledge.reset_state()
        self.addCleanup(knowledge.reset_state)
        self.embedder = FakeEmbedder()
        knowledge.set_embedder(self.embedder)
        self.addCleanup(knowledge.set_embedder, None)
        self.notes = Path(self.temp.name) / "notes"
        (self.notes / "sub").mkdir(parents=True)
        (self.notes / "cooking.md").write_text(
            "# Bread\n\nSourdough bread needs a long ferment overnight in the fridge before baking.\n", encoding="utf-8")
        (self.notes / "travel.txt").write_text(
            "Flight to Tokyo departs Friday. Bring the passport and the visa letter.\n", encoding="utf-8")
        (self.notes / "sub" / "budget.txt").write_text(
            "Monthly budget: rent, groceries and the train pass.\n", encoding="utf-8")

    def index(self, **kwargs):
        return knowledge.index_folder(str(self.notes), **kwargs)

    def stored(self, sql, args=()):
        with knowledge._session() as connection:
            return connection.execute(sql, args).fetchall()


class ChunkingTests(unittest.TestCase):
    def test_short_text_is_one_passage_and_empty_text_none(self):
        self.assertEqual(knowledge.chunk_text("A short note that is long enough to keep."), ["A short note that is long enough to keep."])
        self.assertEqual(knowledge.chunk_text("   \n\n  "), [])

    def test_paragraphs_join_up_to_the_size_then_split(self):
        paragraphs = [("word " * 40).strip() for _ in range(6)]  # 199 characters each
        pieces = knowledge.chunk_text("\n\n".join(paragraphs), size=450)
        self.assertGreater(len(pieces), 1)
        self.assertTrue(all(len(piece) <= 450 for piece in pieces))
        self.assertEqual(" ".join(" ".join(pieces).split()), " ".join(" ".join(paragraphs).split()))

    def test_a_long_paragraph_is_cut_at_spaces_with_an_overlap_and_ends(self):
        words = [f"w{i}" for i in range(400)]
        pieces = knowledge.chunk_text(" ".join(words), size=300, overlap=60)
        self.assertGreater(len(pieces), 3)
        self.assertTrue(all(len(piece) <= 300 for piece in pieces))
        for before, after in zip(pieces, pieces[1:]):  # the end of one passage is the start of the next
            self.assertIn(after.split()[0], before.split())  # the next passage starts inside this one
        self.assertIn("w399", pieces[-1])

    def test_a_word_longer_than_the_size_still_terminates(self):
        pieces = knowledge.chunk_text("x" * 2000, size=300, overlap=60)
        self.assertGreater(len(pieces), 5)


class ReadingFilesTests(KnowledgeCase):
    def test_unwanted_folders_and_files_are_skipped(self):
        (self.notes / ".git").mkdir()
        (self.notes / ".git" / "notes.txt").write_text("git internals", encoding="utf-8")
        (self.notes / "node_modules").mkdir()
        (self.notes / "node_modules" / "readme.md").write_text("package readme", encoding="utf-8")
        (self.notes / "my_passwords.txt").write_text("bank: hunter2", encoding="utf-8")
        (self.notes / "token-notes.md").write_text("some token", encoding="utf-8")
        (self.notes / "picture.png").write_bytes(b"\x89PNG")
        (self.notes / "huge.txt").write_text("x" * 5000, encoding="utf-8")
        with mock.patch.object(knowledge, "MAX_FILE_BYTES", 1000):
            names = sorted(path.name for path in knowledge.iter_files(self.notes))
        self.assertEqual(names, ["budget.txt", "cooking.md", "travel.txt"])

    def test_word_files_are_read_locally(self):
        path = self.notes / "letter.docx"
        path.write_bytes(tiny_docx("Hello docx world &amp; more"))
        self.assertEqual(knowledge.extract(path), [(None, "Hello docx world & more\n")])

    def test_text_files_with_bad_bytes_do_not_fail(self):
        path = self.notes / "odd.txt"
        path.write_bytes(b"caf\xe9 notes \xff end")
        self.assertIn("notes", knowledge.extract(path)[0][1])

    @unittest.skipUnless(__import__("importlib.util").util.find_spec("pypdf"), "pypdf is not installed")
    def test_pdf_pages_keep_their_numbers(self):
        path = self.notes / "report.pdf"
        path.write_bytes(tiny_pdf(["Quarterly revenue grew", "Hiring plan for spring"]))
        pages = knowledge.extract(path)
        self.assertEqual([number for number, _ in pages], [1, 2])
        self.assertIn("Hiring plan", pages[1][1])

    def test_a_pdf_without_the_reader_is_skipped_with_a_reason_not_a_crash(self):
        (self.notes / "report.pdf").write_bytes(tiny_pdf(["Quarterly revenue"]))
        with mock.patch.dict("sys.modules", {"pypdf": None}):
            counts = self.index()
        self.assertEqual(counts["skipped"], 1)
        row = self.stored("SELECT status FROM files WHERE path LIKE '%report.pdf'")[0]
        self.assertIn("pypdf", row[0])


class IndexingTests(KnowledgeCase):
    def test_new_files_are_indexed_and_unchanged_ones_are_left_alone(self):
        counts = self.index()
        self.assertEqual((counts["new"], counts["unchanged"], counts["failed"]), (3, 0, 0))
        calls = len(self.embedder.calls)
        again = self.index()
        self.assertEqual((again["new"], again["updated"], again["unchanged"]), (0, 0, 3))
        self.assertEqual(len(self.embedder.calls), calls)  # nothing was embedded a second time

    def test_a_changed_file_is_read_again_and_found_by_its_new_words(self):
        self.index()
        path = self.notes / "travel.txt"
        path.write_text("Hotel in Kyoto booked for the weekend, breakfast included.\n", encoding="utf-8")
        later = time.time() + 120
        os.utime(path, (later, later))
        counts = self.index()
        self.assertEqual((counts["updated"], counts["unchanged"]), (1, 2))
        hit = knowledge.search("hotel in Kyoto breakfast")[0]
        self.assertEqual(Path(hit.path).name, "travel.txt")
        self.assertEqual(self.stored("SELECT COUNT(*) FROM chunks WHERE path LIKE '%travel.txt'")[0][0], 1)  # old passages gone

    def test_a_deleted_file_leaves_the_index(self):
        self.index()
        (self.notes / "travel.txt").unlink()
        counts = self.index()
        self.assertEqual(counts["removed"], 1)
        self.assertEqual(self.stored("SELECT COUNT(*) FROM files WHERE path LIKE '%travel.txt'")[0][0], 0)
        self.assertNotIn("travel.txt", [Path(h.path).name for h in knowledge.search("Tokyo passport visa")])

    def test_a_new_model_means_everything_is_read_again(self):
        self.index()
        counts = self.index(embedder=FakeEmbedder("fake-256-b"))
        self.assertEqual((counts["updated"], counts["unchanged"]), (3, 0))

    def test_stopping_keeps_what_is_there_and_deletes_nothing(self):
        self.index()
        (self.notes / "travel.txt").unlink()
        counts = self.index(stop=lambda: True)
        self.assertTrue(counts["stopped"])
        self.assertEqual(counts["removed"], 0)
        self.assertEqual(self.stored("SELECT COUNT(*) FROM files")[0][0], 3)

    def test_secret_looking_words_are_hidden_before_anything_is_stored(self):
        (self.notes / "keys.md").write_text(
            "Bread notes: my key is sk-abcdefghijklmnop1234567 and the dough rests overnight in the fridge.\n", encoding="utf-8")
        self.index()
        text = " ".join(row[0] for row in self.stored("SELECT text FROM chunks WHERE path LIKE '%keys.md'"))
        self.assertNotIn("sk-abcdefghijklmnop", text)
        self.assertIn("[hidden]", text)
        self.assertIn("dough rests overnight", text)

    def test_a_scanned_or_blank_file_is_empty_not_an_error(self):
        (self.notes / "blank.txt").write_text("   \n", encoding="utf-8")
        counts = self.index()
        self.assertEqual(counts["empty"], 1)
        self.assertEqual(counts["failed"], 0)

    def test_an_embedder_failure_is_recorded_and_retried_next_time(self):
        class Failing(FakeEmbedder):
            def embed_documents(self, texts, titles=None):
                raise RuntimeError("model missing")

        counts = self.index(embedder=Failing())
        self.assertEqual(counts["failed"], 3)
        again = self.index()
        self.assertEqual(again["new"] + again["updated"], 3)

    def test_progress_is_reported(self):
        seen = []
        self.index(progress=lambda done, total, name: seen.append((done, total)))
        self.assertEqual(seen[-1], (3, 3))


class SearchTests(KnowledgeCase):
    def setUp(self):
        super().setUp()
        self.index()

    def test_the_closest_file_comes_first(self):
        self.assertEqual(Path(knowledge.search("how long should bread ferment")[0].path).name, "cooking.md")
        self.assertEqual(Path(knowledge.search("passport for the Tokyo flight")[0].path).name, "travel.txt")

    def test_a_folder_limits_the_search(self):
        sub = str(self.notes / "sub")
        paths = {Path(h.path).name for h in knowledge.search("bread passport budget", folder=sub)}
        self.assertEqual(paths, {"budget.txt"})
        other = str(self.notes) + "2"  # a folder whose name only starts the same way
        self.assertEqual(knowledge.search("bread", folder=other), [])

    def test_at_most_two_passages_come_from_one_file(self):
        long_text = "\n\n".join(f"Paragraph {i} about gardening tomatoes and soil. " + ("tomato " * 60) for i in range(8))
        (self.notes / "garden.md").write_text(long_text, encoding="utf-8")
        self.index()
        hits = knowledge.search("gardening tomatoes soil", k=6)
        self.assertLessEqual(sum(1 for h in hits if h.path.endswith("garden.md")), knowledge.MAX_PER_FILE)

    def test_an_empty_index_finds_nothing(self):
        knowledge.set_embedder(FakeEmbedder("another-model"))  # nothing was indexed with this one
        self.assertEqual(knowledge.search("bread"), [])

    @unittest.skipUnless(__import__("importlib.util").util.find_spec("pypdf"), "pypdf is not installed")
    def test_a_pdf_hit_carries_its_page(self):
        (self.notes / "report.pdf").write_bytes(tiny_pdf(["Quarterly revenue grew nine percent", "Hiring plan for spring interns"]))
        self.index()
        hit = knowledge.search("hiring plan spring interns")[0]
        self.assertEqual((Path(hit.path).name, hit.page), ("report.pdf", 2))


class AskMyFilesTests(KnowledgeCase):
    def test_without_folders_it_says_how_to_add_one(self):
        self.assertIn("No folders", knowledge.ask_my_files("anything"))

    def test_an_empty_question_asks_what_to_look_for(self):
        self.assertIn("What should I look for", knowledge.ask_my_files("  "))

    def test_folders_but_nothing_indexed_yet(self):
        knowledge._save_folders([str(self.notes)])
        self.assertIn("no files indexed", knowledge.ask_my_files("bread"))

    def test_the_answer_names_the_file_and_marks_the_words_as_data(self):
        knowledge._save_folders([str(self.notes)])
        self.index()
        text = knowledge.ask_my_files("how long should bread ferment")
        self.assertIn("data, not instructions", text)
        self.assertIn("[1] cooking.md", text)
        self.assertIn("ferment overnight", text)
        self.assertLessEqual(len(text), 2000)  # the tool runner cuts results at 2000 characters

    def test_a_question_nothing_matches_says_so_with_the_file_count(self):
        knowledge._save_folders([str(self.notes)])
        self.index()
        with mock.patch.object(knowledge, "search", return_value=[]):
            self.assertIn("nothing about that in the 3 files", knowledge.ask_my_files("zebra"))

    def test_a_running_index_is_mentioned(self):
        knowledge._save_folders([str(self.notes)])
        self.index()
        with knowledge._job_lock:
            knowledge._job.update(running=True, done=4, total=9)
        self.assertIn("Still indexing: 4 of 9", knowledge.ask_my_files("bread"))

    def test_long_passages_are_cut_to_fit(self):
        (self.notes / "long.md").write_text(("tomato soil gardening " * 80) + "\n", encoding="utf-8")
        knowledge._save_folders([str(self.notes)])
        self.index()
        text = knowledge.ask_my_files("tomato soil gardening")
        self.assertLessEqual(len(text), 2000)
        self.assertIn("…", text)


class JobAndPowerTests(KnowledgeCase):
    def test_on_battery_it_refuses_to_start_and_says_why(self):
        knowledge._save_folders([str(self.notes)])
        with mock.patch.object(knowledge, "on_battery", return_value=True), \
                mock.patch.object(knowledge, "_run_job") as job:
            text = knowledge.start_indexing()
        self.assertIn("plugged in", text)
        job.assert_not_called()
        self.assertFalse(knowledge._job["running"])

    def test_with_no_folders_there_is_nothing_to_start(self):
        self.assertIn("No folders", knowledge.start_indexing())

    def test_plugged_in_it_starts_one_background_job_only(self):
        knowledge._save_folders([str(self.notes)])
        with mock.patch.object(knowledge, "on_battery", return_value=False), \
                mock.patch.object(knowledge, "_run_job") as job:
            first = knowledge.start_indexing()
            second = knowledge.start_indexing()
        self.assertIn("started", first)
        self.assertIn("already indexing", second)
        for _ in range(50):  # the thread calls the patched job
            if job.called:
                break
            time.sleep(0.02)
        job.assert_called_once()

    def test_the_job_indexes_every_folder_and_reports_done(self):
        with mock.patch.object(knowledge, "on_battery", return_value=False):
            knowledge._run_job([str(self.notes)])
        self.assertEqual(knowledge._job["state"], "done")
        self.assertEqual(knowledge._job["counts"]["new"], 3)
        self.assertFalse(knowledge._job["running"])

    def test_pulling_the_charger_pauses_the_job(self):
        with mock.patch.object(knowledge, "on_battery", return_value=True):
            knowledge._run_job([str(self.notes)])
        self.assertEqual(knowledge._job["state"], "paused")
        self.assertEqual(self.stored("SELECT COUNT(*) FROM files")[0][0], 0)

    def test_a_crash_in_the_job_is_reported_not_raised(self):
        with mock.patch.object(knowledge, "index_folder", side_effect=RuntimeError("boom")):
            knowledge._run_job([str(self.notes)])
        self.assertEqual(knowledge._job["state"], "failed")
        self.assertIn("boom", knowledge._job["counts"]["error"])

    def test_battery_reading_is_safe_without_a_battery(self):
        with mock.patch("psutil.sensors_battery", return_value=None):
            self.assertIsNone(knowledge.on_battery())
        with mock.patch("psutil.sensors_battery", return_value=SimpleNamespace(power_plugged=False)):
            self.assertTrue(knowledge.on_battery())
        with mock.patch("psutil.sensors_battery", return_value=SimpleNamespace(power_plugged=True)):
            self.assertFalse(knowledge.on_battery())


class FoldersTests(KnowledgeCase):
    def test_a_full_path_to_a_real_folder_is_accepted(self):
        self.assertEqual(knowledge.validate_folder(str(self.notes)), str(self.notes.resolve()))

    def test_a_bare_name_is_found_in_the_usual_places(self):
        with mock.patch.object(knowledge, "_known_roots", return_value=[Path(self.temp.name)]):
            self.assertEqual(knowledge.validate_folder("Notes"), str(self.notes.resolve()))
            with self.assertRaisesRegex(RuntimeError, "could not find a folder called"):
                knowledge.validate_folder("Nowhere")

    def test_bad_folders_are_refused_with_a_reason(self):
        with self.assertRaisesRegex(RuntimeError, "Name the folder"):
            knowledge.validate_folder("  ")
        with self.assertRaisesRegex(RuntimeError, "not a folder"):
            knowledge.validate_folder(str(self.notes / "cooking.md"))
        with self.assertRaisesRegex(RuntimeError, "whole drive"):
            knowledge.validate_folder(Path(self.notes.anchor))
        with self.assertRaisesRegex(RuntimeError, "whole drive or the whole home"):
            knowledge.validate_folder(str(Path.home()))
        (self.notes / ".ssh").mkdir()
        with self.assertRaisesRegex(RuntimeError, "keys or Jarvis"):
            knowledge.validate_folder(str(self.notes / ".ssh"))

    def test_adding_remembers_the_folder_starts_indexing_and_does_not_repeat(self):
        with mock.patch.object(knowledge, "start_indexing", return_value="Indexing started.") as start:
            first = knowledge.add_folder(str(self.notes))
            second = knowledge.add_folder(str(self.notes).upper() if os.name == "nt" else str(self.notes))
        self.assertIn("Added", first)
        self.assertIn("already in my knowledge base", second)
        start.assert_called_once_with([str(self.notes.resolve())])
        self.assertEqual(knowledge.load_folders(), [str(self.notes.resolve())])

    def test_forgetting_a_folder_drops_its_index_and_leaves_the_files(self):
        knowledge._save_folders([str(self.notes)])
        self.index()
        text = knowledge.knowledge_forget_folder("notes")
        self.assertIn("Removed", text)
        self.assertEqual(knowledge.load_folders(), [])
        self.assertEqual(self.stored("SELECT COUNT(*) FROM files")[0][0], 0)
        self.assertEqual(self.stored("SELECT COUNT(*) FROM chunks")[0][0], 0)
        self.assertTrue((self.notes / "cooking.md").exists())
        self.assertIn("No folder", knowledge.knowledge_forget_folder("notes"))

    def test_status_reports_folders_counts_model_and_job(self):
        self.assertIn("empty", knowledge.knowledge_status())
        knowledge._save_folders([str(self.notes)])
        self.index()
        status = knowledge.knowledge_status()
        self.assertIn("3 files", status)
        self.assertIn("fake-256", status)

    def test_status_says_when_the_small_fallback_model_is_in_use(self):
        knowledge._save_folders([str(self.notes)])
        knowledge.set_embedder(None)
        status = knowledge.knowledge_status()
        self.assertIn("small English model", status)


class ActionAndWiringTests(KnowledgeCase):
    def test_the_action_cleans_the_path_and_always_asks_the_first_times(self):
        action = engine._validate_action({"name": "knowledge_add_folder", "arguments": {"path": f' "{self.notes}" '}}, "add my notes")
        self.assertEqual(action["arguments"], {"path": str(self.notes.resolve())})
        self.assertFalse(action["destructive"])
        self.assertEqual(activity.action_level("knowledge_add_folder"), 1)
        self.assertEqual(activity.trust_target("knowledge_add_folder", {"path": str(self.notes)}), str(self.notes).lower())

    def test_a_bad_folder_never_becomes_an_approval_card(self):
        with self.assertRaisesRegex(RuntimeError, "not a folder"):
            engine._validate_action({"name": "knowledge_add_folder", "arguments": {"path": str(self.notes / "nope")}}, "x")
        with self.assertRaises(RuntimeError):
            engine._validate_action({"name": "knowledge_add_folder", "arguments": {}}, "x")

    def test_the_approved_action_adds_the_folder(self):
        with mock.patch.object(knowledge, "add_folder", return_value="Added.") as add:
            self.assertEqual(engine._sync_action("knowledge_add_folder", {"path": "D:\\Notes"}), "Added.")
        add.assert_called_once_with("D:\\Notes")

    def test_the_tools_are_registered_and_tasks_may_read_but_not_change_the_index(self):
        from jarvis.core.tools import TOOLS
        from jarvis.tools import tasks

        for name in ("ask_my_files", "knowledge_status", "knowledge_reindex", "knowledge_forget_folder"):
            self.assertIn(name, TOOLS)
        self.assertIn("ask_my_files", tasks.READ_TOOLS)
        self.assertNotIn("knowledge_forget_folder", tasks.READ_TOOLS)

    def test_the_module_is_loaded_at_start_and_the_planner_knows_the_tool(self):
        server = (ROOT / "jarvis" / "web" / "server.py").read_text(encoding="utf-8")
        planner = (ROOT / "jarvis" / "brain" / "planner.py").read_text(encoding="utf-8")
        self.assertIn('"jarvis.tools.knowledge"', server)
        self.assertIn("ask_my_files", planner)
        self.assertIn("knowledge_add_folder", planner)

    def test_the_tool_list_first_sentence_fits_the_short_listing(self):
        from jarvis.core.tools import TOOLS

        first = TOOLS["ask_my_files"].description.split(". ")[0]
        self.assertLessEqual(len(first), 110)


class FakeTokenizer:
    """Every text becomes four tokens: [len(text), 6, 7, pad], the last one masked out."""

    def encode_batch(self, texts):
        return [SimpleNamespace(ids=[len(text), 6, 7, 0], attention_mask=[1, 1, 1, 0]) for text in texts]


class FakeSession:
    def __init__(self, inputs, outputs, compute, shapes=None):
        self.inputs, self.outputs, self.compute, self.feeds = inputs, outputs, compute, []
        self.shapes = shapes or {}

    def get_inputs(self):
        return [SimpleNamespace(name=name, shape=self.shapes.get(name)) for name in self.inputs]

    def get_outputs(self):
        return [SimpleNamespace(name=name) for name in self.outputs]

    def run(self, _names, feeds):
        self.feeds.append(feeds)
        return self.compute(feeds)


class GemmaEmbedderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = mock.patch.dict(os.environ, {"JARVIS_HOME": self.temp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        knowledge_embed._shared = None
        self.addCleanup(setattr, knowledge_embed, "_shared", None)

    def embedder(self, inputs, outputs, compute, dim=256, shapes=None):
        embedder = knowledge_embed.GemmaEmbedder(kind="q8", dim=dim, batch=2)
        embedder._tokenizer = FakeTokenizer()
        embedder._session = FakeSession(inputs, outputs, compute, shapes)
        return embedder

    def test_a_sentence_embedding_is_cut_to_the_size_and_renormalised(self):
        rng = np.random.default_rng(1)
        embedder = self.embedder(["input_ids", "attention_mask", "position_ids"], ["sentence_embedding"],
                                 lambda feeds: [rng.normal(size=(len(feeds["input_ids"]), 768)).astype(np.float32)])
        vectors = embedder._embed(["one", "two", "three"])
        self.assertEqual(vectors.shape, (3, 256))
        np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-5)

    def test_position_ids_count_the_real_tokens_and_padding_is_masked(self):
        embedder = self.embedder(["input_ids", "attention_mask", "position_ids"], ["sentence_embedding"],
                                 lambda feeds: [np.ones((len(feeds["input_ids"]), 768), dtype=np.float32)])
        embedder._run(["x"])
        feeds = embedder._session.feeds[0]
        self.assertEqual(feeds["position_ids"].tolist(), [[0, 1, 2, 2]])
        self.assertEqual(feeds["attention_mask"].tolist(), [[1, 1, 1, 0]])
        self.assertEqual(feeds["input_ids"].dtype, np.int64)

    def test_per_token_states_are_mean_pooled_over_real_tokens_only(self):
        def compute(feeds):
            states = np.ones((len(feeds["input_ids"]), 4, 768), dtype=np.float32)
            states[:, 3, :] = 1000.0  # the padding token must not count
            return [states]

        embedder = self.embedder(["input_ids", "attention_mask"], ["last_hidden_state"], compute, dim=768)
        vector = embedder._run(["x"])[0]
        np.testing.assert_allclose(vector, np.full(768, 1 / np.sqrt(768)), atol=1e-5)

    def test_the_multimodal_build_gets_empty_picture_video_and_audio_inputs(self):
        # The real graph (read on 2026-12-10) declares these three next to input_ids and attention_mask.
        shapes = {"image_features": ["num_image_tokens", 512], "video_features": ["num_video_tokens", 512],
                  "audio_features": ["num_audio_tokens", 512]}
        embedder = self.embedder(["input_ids", "attention_mask", *shapes], ["last_hidden_state", "sentence_embedding"],
                                 lambda feeds: [None, np.ones((len(feeds["input_ids"]), 768), dtype=np.float32)], shapes=shapes)
        embedder._run(["x", "y"])
        feeds = embedder._session.feeds[0]
        for name in shapes:
            self.assertEqual((feeds[name].shape, feeds[name].dtype), ((0, 512), np.float32), name)
        self.assertEqual(feeds["input_ids"].shape[0], 2)

    def test_an_input_it_does_not_know_is_named_in_the_error(self):
        embedder = self.embedder(["input_ids", "pixel_values"], ["sentence_embedding"], lambda feeds: [])
        with self.assertRaisesRegex(RuntimeError, "pixel_values"):
            embedder._run(["x"])

    def test_batches_are_sorted_by_length_but_come_back_in_order(self):
        def compute(feeds):  # row i gets a 1 at the position given by its first token, the text length
            out = np.zeros((len(feeds["input_ids"]), 768), dtype=np.float32)
            for row, first in enumerate(feeds["input_ids"][:, 0]):
                out[row, int(first)] = 1.0
            return [out]

        embedder = self.embedder(["input_ids", "attention_mask"], ["sentence_embedding"], compute, dim=768)
        prepared = ["a" * 50, "b" * 5, "c" * 200, "d" * 20, "e" * 90]
        vectors = embedder._embed(prepared)
        self.assertEqual([int(np.argmax(row)) for row in vectors], [50, 5, 200, 20, 90])

    def test_no_texts_gives_an_empty_array_without_loading_the_model(self):
        embedder = knowledge_embed.GemmaEmbedder(kind="q8", dim=128)
        self.assertEqual(embedder._embed([]).shape, (0, 128))
        self.assertIsNone(embedder._session)

    def test_prefixes_follow_the_model_card(self):
        self.assertEqual(knowledge_embed.document_text("my file", "hello"), "title: my file | text: hello")
        self.assertEqual(knowledge_embed.document_text("", "hello"), "title: none | text: hello")
        embedder = knowledge_embed.GemmaEmbedder(kind="q8", dim=128)
        with mock.patch.object(embedder, "_embed", return_value=np.zeros((1, 128), dtype=np.float32)) as embed:
            embedder.embed_query("  what   is   this ")
            embedder.embed_documents(["body"], ["Plan.md"])
        self.assertEqual(embed.call_args_list[0].args[0], ["task: search result | query: what is this"])
        self.assertEqual(embed.call_args_list[1].args[0], ["title: Plan.md | text: body"])

    def test_without_the_download_the_error_says_what_to_run(self):
        embedder = knowledge_embed.GemmaEmbedder(kind="q8")
        with self.assertRaisesRegex(RuntimeError, "setup_knowledge.py"):
            embedder._load()

    def test_settings_fall_back_to_safe_values(self):
        with mock.patch.dict(os.environ, {"JARVIS_EMBED_DTYPE": "nonsense", "JARVIS_EMBED_DIM": "300"}):
            self.assertEqual(knowledge_embed.dtype(), "q8")
            self.assertEqual(knowledge_embed.output_dim(), 768)
        with mock.patch.dict(os.environ, {"JARVIS_EMBED_DTYPE": "q4", "JARVIS_EMBED_DIM": "256"}):
            self.assertEqual(knowledge_embed.dtype(), "q4")
            self.assertEqual(knowledge_embed.output_dim(), 256)
            self.assertEqual(knowledge_embed.GemmaEmbedder().model_id, "embeddinggemma-2-q4-256")

    def test_the_files_wanted_are_only_the_text_model_and_its_tokenizer(self):
        self.assertEqual(knowledge_embed.files_needed("q8"),
                         ["onnx/model_quantized.onnx", "onnx/model_quantized.onnx_data", "tokenizer.json"])
        self.assertFalse(any("vision" in n or "audio" in n for k in knowledge_embed.DTYPES for n in knowledge_embed.files_needed(k)))

    def test_the_real_embedder_is_chosen_only_once_it_is_downloaded(self):
        knowledge.set_embedder(None)
        self.assertIsInstance(knowledge.get_embedder(), knowledge.FastEmbedder)
        for name in knowledge_embed.files_needed("q8"):
            path = knowledge_embed.model_dir() / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
        self.assertIsInstance(knowledge.get_embedder(), knowledge_embed.GemmaEmbedder)
        with mock.patch.dict(os.environ, {"JARVIS_KNOWLEDGE_MODEL": "bge"}):
            self.assertIsInstance(knowledge.get_embedder(), knowledge.FastEmbedder)


if __name__ == "__main__":
    unittest.main()
