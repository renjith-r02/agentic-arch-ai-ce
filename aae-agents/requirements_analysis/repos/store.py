"""Repositories registered under projects (SQLite, same database file as projects)."""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from pathlib import Path

from pydantic import BaseModel, Field

from ..agent.models import now
from ..config import settings
from ..db import connect


class Repository(BaseModel):
    id: str
    project_id: str
    name: str
    path: str
    remote_url: str = ""
    branch: str = ""
    source: str = "local"  # local | clone
    stacks: list[str] = Field(default_factory=list)
    status: str = "registered"  # registered | scanning | scanned | failed
    config_path: str = ""
    created_at: str = ""
    last_scan_at: str | None = None
    last_scan_seconds: float | None = None
    last_scan_error: str | None = None
    summary: dict = Field(default_factory=dict)
    description: str = ""
    visibility: str = "internal"  # internal | private | public
    index_markdown: bool = True  # include *.md files in the graph
    include_subdirectories: bool = True
    auto_sync: bool = False  # rescan when the repository's HEAD / working tree changes
    last_scan_fingerprint: str | None = None


class RepositoryExists(Exception):
    pass


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "repo"


class RepositoryStore:
    def __init__(self, path: Path | str | None = None):
        self._db = connect(path)
        self._lock = threading.RLock()
        with self._lock:
            self._db.execute("""CREATE TABLE IF NOT EXISTS repositories (
                id TEXT PRIMARY KEY, project_id TEXT NOT NULL, name TEXT NOT NULL, path TEXT NOT NULL UNIQUE, remote_url TEXT,
                branch TEXT, source TEXT, stacks TEXT, status TEXT, config_path TEXT, created_at TEXT, last_scan_at TEXT,
                last_scan_seconds REAL, last_scan_error TEXT, summary TEXT)""")
            have = {r[1] for r in self._db.execute("PRAGMA table_info(repositories)")}
            for col, ddl in (("description", "TEXT DEFAULT ''"), ("visibility", "TEXT DEFAULT 'internal'"),
                             ("index_markdown", "INTEGER DEFAULT 1"), ("include_subdirectories", "INTEGER DEFAULT 1"),
                             ("auto_sync", "INTEGER DEFAULT 0"), ("last_scan_fingerprint", "TEXT")):
                if col not in have:  # lightweight migration for databases created by earlier versions
                    self._db.execute(f"ALTER TABLE repositories ADD COLUMN {col} {ddl}")
            self._db.commit()

    @staticmethod
    def _row(r: sqlite3.Row) -> Repository:
        d = dict(r)
        d["stacks"] = json.loads(d["stacks"] or "[]")
        d["summary"] = json.loads(d["summary"] or "{}")
        for k in ("index_markdown", "include_subdirectories", "auto_sync"):
            d[k] = bool(d[k]) if d.get(k) is not None else (k != "auto_sync")
        d["description"] = d.get("description") or ""
        d["visibility"] = d.get("visibility") or "internal"
        return Repository(**d)

    def list(self, project_id: str | None = None) -> list[Repository]:
        with self._lock:
            q, a = ("SELECT * FROM repositories WHERE project_id = ? ORDER BY created_at, name", (project_id,)) if project_id else \
                ("SELECT * FROM repositories ORDER BY project_id, created_at, name", ())
            return [self._row(r) for r in self._db.execute(q, a)]

    def get(self, repo_id: str) -> Repository | None:
        with self._lock:
            r = self._db.execute("SELECT * FROM repositories WHERE id = ?", (repo_id,)).fetchone()
        return self._row(r) if r else None

    def by_path(self, path: str) -> Repository | None:
        with self._lock:
            r = self._db.execute("SELECT * FROM repositories WHERE path = ?", (path,)).fetchone()
        return self._row(r) if r else None

    def unique_id(self, project_id: str, name: str) -> str:
        base, n = f"{slug(project_id)}-{slug(name)}", 1
        with self._lock:
            while self._db.execute("SELECT 1 FROM repositories WHERE id = ?", (base if n == 1 else f"{base}-{n}",)).fetchone():
                n += 1
        return base if n == 1 else f"{base}-{n}"

    def add(self, repo: Repository) -> Repository:
        repo.created_at = repo.created_at or now()
        row = repo.model_dump()
        row["stacks"], row["summary"] = json.dumps(repo.stacks), json.dumps(repo.summary)
        cols = list(row)
        with self._lock:
            try:
                self._db.execute(f"INSERT INTO repositories ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [row[c] for c in cols])
                self._db.commit()
            except sqlite3.IntegrityError as e:
                raise RepositoryExists(f"repository {repo.path} is already registered") from e
        return repo

    def update(self, repo_id: str, **fields) -> Repository:
        cols = {"stacks": json.dumps, "summary": json.dumps}
        sets, vals = [], []
        for k, v in fields.items():
            sets.append(f"{k} = ?")
            vals.append(cols[k](v) if k in cols else v)
        with self._lock:
            self._db.execute(f"UPDATE repositories SET {', '.join(sets)} WHERE id = ?", (*vals, repo_id))
            self._db.commit()
        return self.get(repo_id)  # type: ignore[return-value]

    def delete_project(self, project_id: str) -> int:
        with self._lock:
            n = self._db.execute("DELETE FROM repositories WHERE project_id = ?", (project_id,)).rowcount
            self._db.commit()
        return n

    def delete(self, repo_id: str) -> bool:
        with self._lock:
            n = self._db.execute("DELETE FROM repositories WHERE id = ?", (repo_id,)).rowcount
            self._db.commit()
        return n > 0
