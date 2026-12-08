"""Database access for all AAE stores: one SQLite file (``RA_DB_PATH``, default ``~/.aae/data/aae.db``) or ``:memory:`` in tests."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .config import settings

IntegrityError = sqlite3.IntegrityError


def target(path: Path | str | None = None) -> str:
    """Where a store keeps its data: an explicit path, else the SQLite file RA_DB_PATH."""
    return str(path) if path is not None else str(settings.db_path)


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    """A connection for a store. Files use WAL so the server and the `aae` command line can use the database at the same time."""
    t = target(path)
    if t != ":memory:":
        Path(t).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(t, check_same_thread=False, timeout=30)
    db.row_factory = sqlite3.Row
    if t != ":memory:":
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA busy_timeout=30000")
    return db
