# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L70-88 class _FastEmbedder: Lazy singleton around fastembed; the model loads on first use (about 10…
#   L73-75 __init__
#   L77-85 _load
#   L87-88 __call__
# L95-98 def set_embedder: Replace the embedder (tests use a fake one); None restores the real mod…
# L101-108 def embed: Unit-length float32 vectors, shape (len(texts), 384).
# L111-122 def warm: Load the embedding model in the background so the first real request is…
# L150-151 def _now
# L155-163 def _session: A connection that commits on success and is always closed (tables creat…
# L166-169 def reset_cache: Forget the in-memory matrix; the next search reloads it from the databa…
# L172-189 def _loaded: The vector cache for the current database, loaded on first use (or when…
# L192-199 def _repair
# L202-206 def _scores
# L209-213 def _cache_add
# L216-221 def _cache_remove
# L227-263 def remember: Store one memory, or update the existing one it nearly repeats. Returns…
# L266-281 def forget: Delete the memory closest to the query, if it is close enough.
# L284-303 def _search
# L306-308 def recall: The memories (facts, core facts and diary entries) that best match the…
# L311-314 def lessons: How the owner wants Jarvis to behave, oldest first (kind "manner", D103…
# L317-319 def core_facts
# L322-329 def context_for: A short block for the language model: core facts plus memories relevant…
# L332-336 def all_memories
# L339-345 def delete_memory
# L348-352 def add_diary
# L355-376 def seed_core_from_profile: Store the owner's home and name from profile.json as core facts (once).…
# L382-391 def save_turn: Keep one conversation turn (secret-looking turns are not stored). Keeps…
# L394-397 def recent_turns
# L405-406 def remember_fact
# L411-412 def forget_fact
# L417-419 def recall_facts
# ==== END FILE MAP ====
"""Long-term memory: short facts about the owner, searched by meaning with local sentence embeddings.

Memories live in the local SQLite database (table memories, with each text's 384-number embedding). All vectors are
also kept in one numpy matrix in memory, loaded once and updated on every write, so a search is a single matrix
product (brute-force cosine, well under a millisecond for thousands of memories). Embeddings come from fastembed
(BAAI/bge-small-en-v1.5, runs on the CPU, nothing leaves the laptop). Secret-looking text is never stored.

Conversation turns are kept too (table turns, last 500) so a conversation survives a restart.
"""

from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from datetime import datetime
from typing import Callable, Iterable

import numpy as np

from jarvis.core.secrets import looks_secret
from jarvis.core.store import connect, db_path, home, write_lock
from jarvis.core.tools import quick_tool

DIMENSIONS = 384
MODEL_NAME = "BAAI/bge-small-en-v1.5"
UPDATE_SIMILARITY = 0.92  # a new memory this close to an old one replaces it (a changed or repeated fact)
FORGET_SIMILARITY = 0.6
# bge-small cosines are compressed: unrelated sentences score about 0.45-0.57, related ones 0.70+ (measured)
RECALL_MIN_SCORE = 0.6
MAX_TURNS = 500
KINDS = ("core", "fact", "diary", "manner")  # manner: lessons about how to behave (D103)

# ---------------------------------------------------------------- embedder


class _FastEmbedder:
    """Lazy singleton around fastembed; the model loads on first use (about 10 s) or early through warm()."""

    def __init__(self) -> None:
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        with self._lock:
            if self._model is None:
                from fastembed import TextEmbedding

                cache = home() / "models" / "fastembed"
                cache.mkdir(parents=True, exist_ok=True)
                self._model = TextEmbedding(MODEL_NAME, cache_dir=str(cache))
            return self._model

    def __call__(self, texts: list[str]) -> np.ndarray:
        return np.asarray(list(self._load().embed(texts)), dtype=np.float32)


_default_embedder = _FastEmbedder()
_embedder: Callable[[list[str]], Iterable] = _default_embedder


def set_embedder(function: Callable[[list[str]], Iterable] | None) -> None:
    """Replace the embedder (tests use a fake one); None restores the real model."""
    global _embedder
    _embedder = function or _default_embedder


def embed(texts: list[str]) -> np.ndarray:
    """Unit-length float32 vectors, shape (len(texts), 384)."""
    if not texts:
        return np.zeros((0, DIMENSIONS), dtype=np.float32)
    vectors = np.asarray(_embedder(list(texts)), dtype=np.float32).reshape(len(texts), -1)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return vectors / norms


def warm() -> threading.Thread:
    """Load the embedding model in the background so the first real request is fast."""

    def load() -> None:
        try:
            embed(["warm up"])
        except Exception:
            pass

    thread = threading.Thread(target=load, name="memory-warm", daemon=True)
    thread.start()
    return thread


# ---------------------------------------------------------------- database and vector cache

_SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY,
    text TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'fact',
    source TEXT,
    created TEXT,
    last_used TEXT,
    uses INTEGER NOT NULL DEFAULT 0,
    vector BLOB
);
CREATE TABLE IF NOT EXISTS turns (
    id INTEGER PRIMARY KEY,
    at TEXT,
    role TEXT NOT NULL,
    text TEXT NOT NULL
);
"""

_cache_lock = threading.RLock()
_cache: dict = {"path": None, "ids": np.zeros(0, dtype=np.int64), "kinds": [], "matrix": None}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def _session():
    """A connection that commits on success and is always closed (tables created on first use)."""
    connection = connect()
    try:
        connection.executescript(_SCHEMA)
        with connection:
            yield connection
    finally:
        connection.close()


def reset_cache() -> None:
    """Forget the in-memory matrix; the next search reloads it from the database."""
    with _cache_lock:
        _cache.update(path=None, ids=np.zeros(0, dtype=np.int64), kinds=[], matrix=None)


def _loaded() -> dict:
    """The vector cache for the current database, loaded on first use (or when JARVIS_HOME changed)."""
    path = str(db_path())
    with _cache_lock:
        if _cache["path"] != path:
            with _session() as connection:
                rows = connection.execute("SELECT id, kind, vector FROM memories ORDER BY id").fetchall()
            missing = [row["id"] for row in rows if not row["vector"]]
            ids = [row["id"] for row in rows]
            kinds = [row["kind"] for row in rows]
            matrix = np.zeros((len(rows), DIMENSIONS), dtype=np.float32)
            for index, row in enumerate(rows):
                if row["vector"]:
                    matrix[index] = np.frombuffer(row["vector"], dtype=np.float32)
            if missing:  # rows written without a vector (should not happen) get one now
                _repair(missing, ids, matrix)
            _cache.update(path=path, ids=np.asarray(ids, dtype=np.int64), kinds=kinds, matrix=matrix)
        return _cache


def _repair(missing: list[int], ids: list[int], matrix: np.ndarray) -> None:
    with _session() as connection:
        texts = {row["id"]: row["text"] for row in connection.execute(
            f"SELECT id, text FROM memories WHERE id IN ({','.join('?' * len(missing))})", missing)}
        vectors = embed([texts[i] for i in missing])
        for memory_id, vector in zip(missing, vectors):
            matrix[ids.index(memory_id)] = vector
            connection.execute("UPDATE memories SET vector=? WHERE id=?", (vector.tobytes(), memory_id))


def _scores(vector: np.ndarray) -> tuple[dict, np.ndarray]:
    cache = _loaded()
    if cache["matrix"] is None or not len(cache["ids"]):
        return cache, np.zeros(0, dtype=np.float32)
    return cache, cache["matrix"] @ vector


def _cache_add(memory_id: int, kind: str, vector: np.ndarray) -> None:
    cache = _loaded()
    cache["ids"] = np.append(cache["ids"], memory_id)
    cache["kinds"].append(kind)
    cache["matrix"] = np.vstack([cache["matrix"], vector[None, :]])


def _cache_remove(memory_id: int) -> None:
    cache = _loaded()
    keep = cache["ids"] != memory_id
    cache["kinds"] = [kind for kind, kept in zip(cache["kinds"], keep) if kept]
    cache["ids"] = cache["ids"][keep]
    cache["matrix"] = cache["matrix"][keep]


# ---------------------------------------------------------------- memories


def remember(text: str, kind: str = "fact", source: str = "conversation") -> str:
    """Store one memory, or update the existing one it nearly repeats. Returns what happened in a few words."""
    text = " ".join((text or "").split())
    if looks_secret(text):
        return "not stored: looks like a secret"
    if len(text) < 4 or len(text.split()) < 2:
        return "not stored: too short"
    if kind not in KINDS:
        kind = "fact"
    vector = embed([text])[0]
    with write_lock(), _cache_lock:
        cache, scores = _scores(vector)
        # a diary entry never replaces a fact and a fact never replaces a diary entry
        same_group = np.array([(k == "diary") == (kind == "diary") for k in cache["kinds"]], dtype=bool)
        if scores.size and same_group.any():
            masked = np.where(same_group, scores, -1.0)
            best = int(np.argmax(masked))
            if masked[best] >= UPDATE_SIMILARITY:
                memory_id = int(cache["ids"][best])
                with _session() as connection:
                    old = connection.execute("SELECT text, kind FROM memories WHERE id=?", (memory_id,)).fetchone()
                    new_kind = "core" if "core" in (kind, old["kind"]) else kind
                    connection.execute(
                        "UPDATE memories SET text=?, kind=?, source=?, vector=?, last_used=? WHERE id=?",
                        (text, new_kind, source, vector.tobytes(), _now(), memory_id))
                cache["matrix"][best] = vector
                cache["kinds"][best] = new_kind
                if old["text"] == text:
                    return "already known"
                return f"updated: {text}"
        with _session() as connection:
            cursor = connection.execute(
                "INSERT INTO memories (text, kind, source, created, last_used, uses, vector) VALUES (?,?,?,?,?,0,?)",
                (text, kind, source, _now(), None, vector.tobytes()))
            memory_id = cursor.lastrowid
        _cache_add(memory_id, kind, vector)
    return f"remembered: {text}"


def forget(query: str) -> str:
    """Delete the memory closest to the query, if it is close enough."""
    query = (query or "").strip()
    if not query:
        return "Nothing matched to forget."
    vector = embed([query])[0]
    with write_lock(), _cache_lock:
        cache, scores = _scores(vector)
        if not scores.size or float(scores.max()) < FORGET_SIMILARITY:
            return "Nothing matched to forget."
        memory_id = int(cache["ids"][int(np.argmax(scores))])
        with _session() as connection:
            row = connection.execute("SELECT text FROM memories WHERE id=?", (memory_id,)).fetchone()
            connection.execute("DELETE FROM memories WHERE id=?", (memory_id,))
        _cache_remove(memory_id)
    return f"Forgot: {row['text'] if row else ''}"


def _search(query: str, k: int, min_score: float, exclude_core: bool = False) -> list[str]:
    query = (query or "").strip()
    if not query or k <= 0:
        return []
    vector = embed([query])[0]
    with _cache_lock:
        cache, scores = _scores(vector)
        if not scores.size:
            return []
        order = np.argsort(-scores)
        chosen = [int(cache["ids"][i]) for i in order
                  if scores[i] >= min_score and not (exclude_core and cache["kinds"][i] == "core")][:k]
    if not chosen:
        return []
    marks = ",".join("?" * len(chosen))
    with write_lock(), _session() as connection:
        connection.execute(f"UPDATE memories SET last_used=?, uses=uses+1 WHERE id IN ({marks})", [_now(), *chosen])
        texts = {row["id"]: row["text"] for row in connection.execute(
            f"SELECT id, text FROM memories WHERE id IN ({marks})", chosen)}
    return [texts[i] for i in chosen if i in texts]


def recall(query: str, k: int = 6, min_score: float = RECALL_MIN_SCORE) -> list[str]:
    """The memories (facts, core facts and diary entries) that best match the query, best first."""
    return _search(query, k, min_score)


def lessons() -> list[str]:
    """How the owner wants Jarvis to behave, oldest first (kind "manner", D103)."""
    with _session() as connection:
        return [row["text"] for row in connection.execute("SELECT text FROM memories WHERE kind='manner' ORDER BY id")]


def core_facts() -> list[str]:
    with _session() as connection:
        return [row["text"] for row in connection.execute("SELECT text FROM memories WHERE kind='core' ORDER BY id")]


def context_for(query: str) -> str:
    """A short block for the language model: core facts plus memories relevant to the query ("" when none)."""
    core = core_facts()
    recalled = [text for text in _search(query, 6, RECALL_MIN_SCORE, exclude_core=True) if text not in core]
    lines = core + recalled
    if not lines:
        return ""
    return "What you remember about the owner:\n" + "\n".join(f"- {line}" for line in lines)


def all_memories() -> list[dict]:
    with _session() as connection:
        rows = connection.execute(
            "SELECT id, text, kind, source, created, last_used, uses FROM memories ORDER BY id DESC").fetchall()
    return [dict(row) for row in rows]


def delete_memory(memory_id: int) -> bool:
    with write_lock(), _cache_lock:
        with _session() as connection:
            deleted = connection.execute("DELETE FROM memories WHERE id=?", (int(memory_id),)).rowcount
        if deleted:
            _cache_remove(int(memory_id))
    return bool(deleted)


def add_diary(date_text: str, summary: str) -> str:
    summary = " ".join((summary or "").split())
    if not summary:
        return "not stored: empty"
    return remember(f"{date_text}: {summary}", kind="diary", source="diary")


def seed_core_from_profile() -> list[str]:
    """Store the owner's home and name from profile.json as core facts (once). Returns what was stored."""
    path = home() / "profile.json"
    try:
        profile = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    facts = []
    place = profile.get("home") if isinstance(profile.get("home"), dict) else {}
    parts = [str(place.get(key) or "").strip() for key in ("place", "area", "city")]
    parts = [part for part in parts if part]
    if parts:
        facts.append(f"The owner's home is at {', '.join(parts)}.")
    name = str(profile.get("name") or "").strip()
    if name:
        facts.append(f"The owner's name is {name}.")
    existing = set(core_facts())
    stored = []
    for fact in facts:
        if fact not in existing and remember(fact, kind="core", source="profile").startswith(("remembered", "updated")):
            stored.append(fact)
    return stored


# ---------------------------------------------------------------- conversation turns


def save_turn(role: str, text: str) -> bool:
    """Keep one conversation turn (secret-looking turns are not stored). Keeps the last 500."""
    text = (text or "").strip()
    if role not in ("user", "assistant") or not text or looks_secret(text):
        return False
    with write_lock(), _session() as connection:
        connection.execute("INSERT INTO turns (at, role, text) VALUES (?,?,?)", (_now(), role, text))
        connection.execute(
            "DELETE FROM turns WHERE id <= (SELECT id FROM turns ORDER BY id DESC LIMIT 1 OFFSET ?)", (MAX_TURNS,))
    return True


def recent_turns(n: int = 20) -> list[tuple[str, str]]:
    with _session() as connection:
        rows = connection.execute("SELECT role, text FROM turns ORDER BY id DESC LIMIT ?", (int(n),)).fetchall()
    return [(row["role"], row["text"]) for row in reversed(rows)]


# ---------------------------------------------------------------- quick tools


@quick_tool("remember_fact", "Store a lasting fact about the owner (preferences, people, places, plans). Never secrets.",
            {"fact": "the fact, as one short sentence"})
def remember_fact(fact: str = "") -> str:
    return remember(fact)


@quick_tool("forget_fact", "Delete the stored memory that best matches a description.",
            {"what": "what to forget"})
def forget_fact(what: str = "") -> str:
    return forget(what)


@quick_tool("recall_facts", "Look up what Jarvis remembers about something.",
            {"about": "the topic or question"})
def recall_facts(about: str = "") -> str:
    found = recall(about)
    return "\n".join(f"- {text}" for text in found) if found else "Nothing remembered about that."
