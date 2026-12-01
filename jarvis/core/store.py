"""Jarvis's local database: one SQLite file on the laptop (~/.jarvis/jarvis.db, or JARVIS_HOME/jarvis.db).

Every module that keeps data (activity log, reminders, memory) gets its connection here and creates its own tables
with CREATE TABLE IF NOT EXISTS. Nothing here leaves the laptop.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from pathlib import Path

_lock = threading.Lock()


def home() -> Path:
    path = Path(os.getenv("JARVIS_HOME") or Path.home() / ".jarvis")
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return home() / "jarvis.db"


def connect() -> sqlite3.Connection:
    """A new connection (one per thread or task; SQLite connections are cheap). Rows behave like dicts."""
    connection = sqlite3.connect(db_path(), timeout=10, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")  # readers never block the writer
    return connection


def write_lock() -> threading.Lock:
    """Held around multi-statement writes so two threads do not interleave them."""
    return _lock
