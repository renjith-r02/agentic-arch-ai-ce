"""Project registry (SQLite). Shared by the API and MCP layers."""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field

from .config import local_user, settings
from .db import connect

TECH_STACK_OPTIONS = ["Spring Boot", "React", "TypeScript", "PostgreSQL", "Docker", "Kafka"]
STANDARD_OPTIONS = [
    {"id": "spring-boot-1.2", "name": "Spring Boot v1.2", "kind": "spring", "tag": "Spring Boot", "version": "1.2.0",
     "description": "Includes Spring Boot 3.2.x baseline, best practices, dependency management, and security configurations."},
    {"id": "security-1.0", "name": "Security Standards", "kind": "security", "tag": "Security", "version": "1.0.0",
     "description": "Core security policies, authentication, authorization, secret management, and compliance controls."},
]
BRANCHES = ["main", "develop", "release"]

_SEED = [
    ("aae", "Agentic Architecture Evolution", "Agentic Architecture Evolution platform: requirements analysis, organizational standards and architecture assurance.",
     "Active", "Platform Team", "2026-11-11", "Alex Johnson", "folder", "blue"),
    ("stylesync", "StyleSync Wardrobe", "AI-powered wardrobe and style recommendation platform.", "Active",
     "Design & AI Team", "2024-05-18", "Jamie Lin", "hanger", "purple"),
]
_REPO_RE = re.compile(r"^(https://|git@)[\w.-]+[/:][\w.-]+/[\w.-]+(\.git)?$")


class Project(BaseModel):
    id: str
    name: str
    description: str = ""
    status: str = "Active"  # Active | Maintenance | Archived
    team: str = "Platform Team"
    updated_at: str
    updated_by: str = "Unknown"
    icon: str = "folder"
    accent: str = "blue"
    owner_id: str | None = None
    tech_stack: list[str] = Field(default_factory=list)
    repository_url: str = ""
    branch: str = "main"
    standard_id: str = ""
    acronym: str = ""  # prefix of the internal ids: REQ-<acronym>-01, TSK-<acronym>-01 ...


class ProjectExists(Exception):
    pass


# Internal id formats (the counter kind -> prefix). The number has at least two digits: REQ-AAE-01 ... REQ-AAE-99, REQ-AAE-100.
REF_FORMATS = {"requirement": "REQ-{a}-", "test_case": "TC-{a}-", "task": "TSK-{a}-", "bug": "BUG-{a}-"}
_ACRONYM_RE = re.compile(r"^[A-Z][A-Z0-9]{1,7}$")


class AcronymLocked(Exception):
    pass


def derive_acronym(name: str, taken: set[str] | None = None) -> str:
    """Initials of the words of the name (Agentic Architecture Evolution -> AAE); a single word gives its first letters (Checkout -> CHK)."""
    words = re.findall(r"[A-Za-z0-9]+", name)
    base = ("".join(w[0] for w in words)[:5] if len(words) > 1 else (words[0][:3] if words else "PRJ")).upper()
    base = base if len(base) >= 2 else (base + "X")
    taken, acr, n = taken or set(), base, 2
    while acr in taken:
        acr, n = f"{base}{n}", n + 1
    return acr


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")


def validate_repository(url: str) -> dict:
    """Format check only (no network access)."""
    ok = bool(_REPO_RE.match(url.strip()))
    return {"ok": ok, "message": "Repository URL looks valid." if ok else
            "Could not recognise a repository URL (expected https://host/org/repo or git@host:org/repo)."}


class ProjectStore:
    def __init__(self, path: Path | str | None = None, seed: bool = True):
        self._db = connect(path)
        self._lock = threading.Lock()
        with self._lock:
            self._db.execute("""CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, description TEXT, status TEXT,
                team TEXT, updated_at TEXT, updated_by TEXT, icon TEXT, accent TEXT, owner_id TEXT,
                tech_stack TEXT, repository_url TEXT, branch TEXT, standard_id TEXT, acronym TEXT)""")
            self._db.execute("""CREATE TABLE IF NOT EXISTS id_counters (
                project_id TEXT NOT NULL, kind TEXT NOT NULL, value INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (project_id, kind))""")
            self._db.execute("""CREATE TABLE IF NOT EXISTS project_architect_inputs (
                project_id TEXT PRIMARY KEY, decisions TEXT, constraints TEXT, rationale TEXT, stacks TEXT,
                updated_at TEXT, updated_by TEXT, revision INTEGER NOT NULL DEFAULT 0)""")
            self._db.execute("""CREATE TABLE IF NOT EXISTS project_coding_agents (
                project_id TEXT PRIMARY KEY, agent_ids TEXT NOT NULL, updated_at TEXT, updated_by TEXT)""")
            if seed and not self._db.execute("SELECT 1 FROM projects LIMIT 1").fetchone():
                for pid, name, desc, status, team, upd, by, icon, accent in _SEED:
                    self._insert(Project(id=pid, name=name, description=desc, status=status, team=team,
                                         updated_at=upd, updated_by=by, icon=icon, accent=accent))
            if "acronym" not in {c["name"] for c in self._db.execute("PRAGMA table_info(projects)")}:
                self._db.execute("ALTER TABLE projects ADD COLUMN acronym TEXT")
            taken = {r[0] for r in self._db.execute("SELECT acronym FROM projects WHERE acronym IS NOT NULL AND acronym != ''")}
            for pid, name in self._db.execute("SELECT id, name FROM projects WHERE acronym IS NULL OR acronym = ''").fetchall():
                acr = derive_acronym(name, taken)
                taken.add(acr)
                self._db.execute("UPDATE projects SET acronym=? WHERE id=?", (acr, pid))
            self._db.commit()

    def _insert(self, p: Project) -> None:
        if not p.acronym:
            p.acronym = derive_acronym(p.name, {r[0] for r in self._db.execute("SELECT acronym FROM projects")})
        self._db.execute("INSERT INTO projects (id, name, description, status, team, updated_at, updated_by, icon, accent, owner_id, tech_stack, repository_url, branch, standard_id, acronym)"
                         " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (p.id, p.name, p.description, p.status, p.team, p.updated_at, p.updated_by, p.icon, p.accent,
                          p.owner_id, json.dumps(p.tech_stack), p.repository_url, p.branch, p.standard_id, p.acronym))

    @staticmethod
    def _row(r: sqlite3.Row) -> Project:
        d = dict(r)
        d["tech_stack"] = json.loads(d["tech_stack"] or "[]")
        return Project(**d)

    def list(self, search: str = "", status: str = "All", sort_by: str = "updatedAt",
             direction: str = "desc") -> list[Project]:
        with self._lock:
            rows = [self._row(r) for r in self._db.execute("SELECT * FROM projects")]
        term = search.strip().lower()
        rows = [p for p in rows if (status in ("All", "", None) or p.status == status)
                and (not term or term in f"{p.name} {p.description} {p.team}".lower())]
        key = (lambda p: p.name.lower()) if sort_by == "name" else (lambda p: p.updated_at)
        return sorted(rows, key=key, reverse=direction != "asc")

    def get(self, project_id: str) -> Project | None:
        with self._lock:
            r = self._db.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return self._row(r) if r else None

    def next_id(self, project_id: str, kind: str) -> str:
        """Atomically allocate the next internal id for a project, e.g. ('aae','REQ') -> 'REQ-0007'. Never reused."""
        with self._lock:
            n = self._db.execute(
                "INSERT INTO id_counters (project_id, kind, value) VALUES (?, ?, 1) "
                "ON CONFLICT (project_id, kind) DO UPDATE SET value = id_counters.value + 1 RETURNING value", (project_id, kind)).fetchone()[0]
            self._db.commit()
        return f"{kind}-{n:04d}"

    def next_ref(self, project_id: str, kind: str) -> str:
        """Allocate the next internal id of a kind for a project: requirement REQ-AAE-01, test_case TC-AAE-01, task TSK-AAE-01, bug BUG-AAE-01. Counters are per project and kind and ids are never reused."""
        if kind not in REF_FORMATS:
            raise ValueError(f"unknown id kind '{kind}' (use {list(REF_FORMATS)})")
        p = self.get(project_id)
        if p is None:
            raise ValueError(f"project '{project_id}' not found")
        with self._lock:
            n = self._db.execute(
                "INSERT INTO id_counters (project_id, kind, value) VALUES (?, ?, 1) "
                "ON CONFLICT (project_id, kind) DO UPDATE SET value = id_counters.value + 1 RETURNING value", (project_id, f"ref:{kind}")).fetchone()[0]
            self._db.commit()
        return f"{REF_FORMATS[kind].format(a=p.acronym)}{n:02d}"

    def set_acronym(self, project_id: str, acronym: str) -> Project:
        """Change the id prefix. Only possible before the project's first id has been issued (changing it later would make ids inconsistent)."""
        acr = acronym.strip().upper()
        if not _ACRONYM_RE.match(acr):
            raise ValueError("the acronym must be 2-8 letters or digits and start with a letter, e.g. AAE")
        p = self.get(project_id)
        if p is None:
            raise ValueError(f"project '{project_id}' not found")
        with self._lock:
            if self._db.execute("SELECT 1 FROM projects WHERE acronym=? AND id != ?", (acr, project_id)).fetchone():
                raise ValueError(f"the acronym {acr} is already used by another project")
            if acr != p.acronym and self._db.execute("SELECT 1 FROM id_counters WHERE project_id=? AND kind LIKE 'ref:%'", (project_id,)).fetchone():
                raise AcronymLocked("ids with the current acronym were already issued, so it can no longer be changed")
            self._db.execute("UPDATE projects SET acronym=? WHERE id=?", (acr, project_id))
            self._db.commit()
        return self.get(project_id)  # type: ignore[return-value]

    def delete(self, project_id: str) -> bool:
        with self._lock:
            n = self._db.execute("DELETE FROM projects WHERE id = ?", (project_id,)).rowcount
            self._db.execute("DELETE FROM id_counters WHERE project_id = ?", (project_id,))  # a re-created project starts numbering again
            self._db.execute("DELETE FROM project_architect_inputs WHERE project_id = ?", (project_id,))
            self._db.execute("DELETE FROM project_coding_agents WHERE project_id = ?", (project_id,))
            self._db.commit()
        return n > 0

    def architect_inputs(self, project_id: str) -> dict | None:
        """The project's default architect inputs (reused by its requirements), or None when none were saved."""
        with self._lock:
            row = self._db.execute("SELECT * FROM project_architect_inputs WHERE project_id = ?", (project_id,)).fetchone()
        if row is None:
            return None
        saved = dict(row)
        return {"decisions": saved["decisions"] or "", "constraints": saved["constraints"] or "", "rationale": saved["rationale"] or "",
                "stacks": json.loads(saved["stacks"] or "[]"), "updated_at": saved["updated_at"], "updated_by": saved["updated_by"],
                "revision": saved["revision"]}

    def save_architect_inputs(self, project_id: str, *, decisions: str, constraints: str, rationale: str, stacks: list[str], by: str) -> dict:
        """Save the project's default architect inputs (replacing the saved ones); the revision grows with every save."""
        from .agent.models import now

        stamp = now()
        with self._lock:
            row = self._db.execute("SELECT revision FROM project_architect_inputs WHERE project_id = ?", (project_id,)).fetchone()
            revision = (row["revision"] if row else 0) + 1
            self._db.execute(
                "INSERT INTO project_architect_inputs (project_id, decisions, constraints, rationale, stacks, updated_at, updated_by, revision) VALUES (?,?,?,?,?,?,?,?) "
                "ON CONFLICT (project_id) DO UPDATE SET decisions=excluded.decisions, constraints=excluded.constraints, rationale=excluded.rationale, "
                "stacks=excluded.stacks, updated_at=excluded.updated_at, updated_by=excluded.updated_by, revision=excluded.revision",
                (project_id, decisions, constraints, rationale, json.dumps(stacks), stamp, by, revision))
            self._db.commit()
        return {"decisions": decisions, "constraints": constraints, "rationale": rationale, "stacks": stacks, "updated_at": stamp, "updated_by": by,
                "revision": revision}

    def coding_agents(self, project_id: str) -> list[str] | None:
        """The ids of the coding agents the project supports, or None when it was never configured (then every enabled coding agent counts)."""
        with self._lock:
            row = self._db.execute("SELECT agent_ids FROM project_coding_agents WHERE project_id = ?", (project_id,)).fetchone()
        return None if row is None else list(json.loads(row["agent_ids"]))

    def set_coding_agents(self, project_id: str, agent_ids: list[str] | None, by: str) -> None:
        """Save the coding agents a project supports (None forgets the choice: every enabled coding agent counts again)."""
        from .agent.models import now

        with self._lock:
            if agent_ids is None:
                self._db.execute("DELETE FROM project_coding_agents WHERE project_id = ?", (project_id,))
            else:
                self._db.execute(
                    "INSERT INTO project_coding_agents (project_id, agent_ids, updated_at, updated_by) VALUES (?,?,?,?) "
                    "ON CONFLICT (project_id) DO UPDATE SET agent_ids=excluded.agent_ids, updated_at=excluded.updated_at, updated_by=excluded.updated_by",
                    (project_id, json.dumps(agent_ids), now(), by))
            self._db.commit()

    def create(self, *, name: str, description: str = "", owner_id: str | None = None, tech_stack: list[str] | None = None,
               repository_url: str = "", branch: str = "main", standard_id: str = "", acronym: str = "") -> Project:
        name = name.strip()
        if not name:
            raise ValueError("name is required")
        owner = local_user() if owner_id in (None, "", local_user()["id"]) else None  # one local user owns every project
        p = Project(id=slugify(name) or "project", name=name, description=description.strip(),
                    updated_at=date.today().isoformat(), updated_by=owner["name"] if owner else "Unknown",
                    owner_id=owner["id"] if owner else owner_id, tech_stack=tech_stack or [], repository_url=repository_url.strip(),
                    branch=branch, standard_id=standard_id, acronym=acronym.strip().upper())
        if p.acronym and not _ACRONYM_RE.match(p.acronym):
            raise ValueError("the acronym must be 2-8 letters or digits and start with a letter, e.g. AAE")
        with self._lock:
            try:
                self._insert(p)
                self._db.commit()
            except sqlite3.IntegrityError as e:
                raise ProjectExists("A project with this name already exists.") from e
        return p
