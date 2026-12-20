"""AAE ticketing: AAE intermediate types (Architecture Change Request, Impact Analysis Task, Governance Review) -> Task / Bug.
Tickets are keyed per project (AAE-1, AAE-2 ...), move through a workflow, can be linked (blocks / is blocked by /
relates to), commented, and every change is audited. SQLite, like the other stores."""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, Field

from .tags import normalize_tags
from .agent.models import now
from .config import settings
from .db import connect

AAE_TYPES = ["architecture-change-request", "impact-analysis-task", "governance-review"]
TYPES: dict[str, dict] = {
    "architecture-change-request": {"label": "Architecture Change Request", "description": "Change to architecture or design", "parents": []},
    "impact-analysis-task": {"label": "Impact Analysis Task", "description": "Analyze impact of a proposed change", "parents": []},
    "governance-review": {"label": "Governance Review", "description": "Review against standards, with approval gate", "parents": []},
    "task": {"label": "Task", "description": "General task or activity", "parents": AAE_TYPES},
    "bug": {"label": "Bug", "description": "Defect or incorrect behavior", "parents": AAE_TYPES},
}
REMOVED_TYPES = ("requirement", "sub-task", "adr", "artifact-update")  # no longer creatable; rows of these types are purged on start
NEEDS_PARENT: set[str] = set()  # every type may stand alone
STATUSES = ["incoming", "triaged", "in-progress", "awaiting-input", "done"]
STATUS_LABELS = {"incoming": "Incoming", "triaged": "Triaged", "in-progress": "In Progress", "awaiting-input": "Awaiting Input", "done": "Done"}
TRANSITIONS = {"incoming": ["triaged", "in-progress", "done"], "triaged": ["incoming", "in-progress", "awaiting-input", "done"],
               "in-progress": ["triaged", "awaiting-input", "done"], "awaiting-input": ["triaged", "in-progress", "done"], "done": ["in-progress"]}
PRIORITIES = ["Highest", "High", "Medium", "Low", "Lowest"]
LINK_TYPES = {"blocks": "is blocked by", "is blocked by": "blocks", "relates to": "relates to"}


class TicketError(Exception):
    status = 400


class TicketNotFound(TicketError):
    status = 404


class Comment(BaseModel):
    id: int
    author: str
    body: str
    created_at: str


class Activity(BaseModel):
    actor: str
    action: str
    detail: str = ""
    at: str


# The tools a coding agent can be: each one has its own instruction file and MCP configuration (see agent_setup).
CODING_CLIENTS = ("claude", "copilot", "antigravity", "other")


class Agent(BaseModel):
    """An AI agent that can be assigned tickets and work on them (via the MCP tools / API), like a user."""
    id: str
    name: str
    description: str = ""
    ticket_types: list[str] = Field(default_factory=list)  # the issue types it works on; empty = any
    enabled: bool = True
    created_at: str
    # The coding tool it is ("claude", "copilot", "antigravity", "other"); empty for AAE's own agents (analysts, reviewers ...).
    client: str = ""

    @property
    def is_coding_agent(self) -> bool:
        """True for the agents that write code in a developer's repository (they have a tool to generate the setup files for)."""
        return bool(self.client)


DEFAULT_AGENTS = [
    ("requirements-analyst", "Requirements Analyst Agent", "Decomposes and prioritises requirements and keeps their acceptance criteria sharp.", ["architecture-change-request"]),
    ("impact-analyst", "Impact Analysis Agent", "Analyses the impact of a change on existing code, APIs and dependencies.", ["impact-analysis-task", "architecture-change-request"]),
    ("architecture-agent", "Architecture Agent", "Updates diagrams and other architecture artifacts.", ["architecture-change-request"]),
    ("test-analyst", "Test Analysis Agent", "Designs the test cases and test data of a requirement according to the testing standards.", ["task"]),
    ("governance-reviewer", "Governance Review Agent", "Checks changes against the organisation's standards.", ["governance-review"]),
    ("code-generation", "Code Generation Agent", "Implements tasks from the implementation brief.", ["task", "bug"]),
    # coding agents that work tickets through the AAE MCP server (get_agent_work / get_ticket / update_ticket)
    ("claude", "Claude", "Claude Code: implements tasks and fixes bugs from the ticket, its saved analysis and the implementation brief.", ["task", "bug"]),
    ("github-copilot", "GitHub Copilot", "GitHub Copilot coding agent: implements tasks and fixes bugs from the ticket and its analysis.", ["task", "bug"]),
    ("antigravity", "Antigravity", "Google Antigravity agent: implements tasks and fixes bugs from the ticket and its analysis.", ["task", "bug"]),
]
DEFAULT_CODING_CLIENTS = {"claude": "claude", "github-copilot": "copilot", "antigravity": "antigravity"}  # default agent id -> its coding tool


class Ticket(BaseModel):
    project_id: str
    key: str
    number: int
    type: str
    title: str
    description: str = ""
    status: str = "incoming"
    priority: str = "Medium"
    assignee: str | None = None
    assignee_type: str | None = None  # "user" | "agent" (None when unassigned)
    reporter: str = "human"
    parent_key: str | None = None
    labels: list[str] = Field(default_factory=list)
    # architecture metadata (FR-1.6): quality attributes, standards, component / service owner ...
    architecture: dict = Field(default_factory=dict)
    standards: list[dict] = Field(default_factory=list)  # tagged standards: {id, version} (a published version); resolved to their rules when the ticket is read for implementation
    artifacts: list[dict] = Field(default_factory=list)  # linked artifacts: {kind, title, subtitle, ref}
    source: dict = Field(default_factory=dict)  # e.g. {"kind": "brief", "requirement_id": ..., "ref": ...} for generated tickets
    # The saved "Analyze" result: {plan, markdown, generated_at, model, source}; empty until the ticket was analysed. Read by people and coding agents.
    analysis: dict = Field(default_factory=dict)
    created_at: str
    updated_at: str
    resolved_at: str | None = None


def _slug(project_id: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", project_id.upper()) or "T"


class TicketStore:
    def __init__(self, path: Path | str | None = None, seed_agents: bool = True):
        self._db = connect(path)
        self._lock = threading.RLock()
        with self._lock:
            self._db.executescript("""
                CREATE TABLE IF NOT EXISTS tickets (
                    project_id TEXT NOT NULL, number INTEGER NOT NULL, key TEXT NOT NULL, type TEXT NOT NULL, title TEXT NOT NULL, description TEXT DEFAULT '',
                    status TEXT NOT NULL, priority TEXT NOT NULL, assignee TEXT, assignee_type TEXT, reporter TEXT, parent_key TEXT, labels TEXT, architecture TEXT, artifacts TEXT,
                    source TEXT, source_ref TEXT, created_at TEXT, updated_at TEXT, resolved_at TEXT,
                    PRIMARY KEY (project_id, number));
                CREATE UNIQUE INDEX IF NOT EXISTS tickets_key ON tickets (project_id, key);
                CREATE UNIQUE INDEX IF NOT EXISTS tickets_source ON tickets (project_id, source_ref) WHERE source_ref IS NOT NULL;
                CREATE TABLE IF NOT EXISTS ticket_comments (id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT, key TEXT, author TEXT, body TEXT, created_at TEXT);
                CREATE TABLE IF NOT EXISTS ticket_links (project_id TEXT, src TEXT, dst TEXT, type TEXT, PRIMARY KEY (project_id, src, dst, type));
                CREATE TABLE IF NOT EXISTS agents (id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, description TEXT DEFAULT '', ticket_types TEXT, enabled INTEGER DEFAULT 1, created_at TEXT);
                CREATE TABLE IF NOT EXISTS ticket_activity (id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT, key TEXT, actor TEXT, action TEXT, detail TEXT, at TEXT);
            """)
            if "standards" not in {c["name"] for c in self._db.execute("PRAGMA table_info(tickets)")}:
                self._db.execute("ALTER TABLE tickets ADD COLUMN standards TEXT")
            if "client" not in {c["name"] for c in self._db.execute("PRAGMA table_info(agents)")}:
                self._db.execute("ALTER TABLE agents ADD COLUMN client TEXT")
            if "analysis" not in {c["name"] for c in self._db.execute("PRAGMA table_info(tickets)")}:
                self._db.execute("ALTER TABLE tickets ADD COLUMN analysis TEXT")
            if "assignee_type" not in {c["name"] for c in self._db.execute("PRAGMA table_info(tickets)")}:
                self._db.execute("ALTER TABLE tickets ADD COLUMN assignee_type TEXT")
                self._db.execute("UPDATE tickets SET assignee_type='user' WHERE assignee IS NOT NULL")
            if seed_agents:
                self._seed_default_agents()
            self._purge_removed_types()
            self._db.commit()

    def _seed_default_agents(self) -> None:
        """Add the default agents that are missing, so databases created before an agent was added get it too.

        An agent is skipped when one with the same id or name exists (a default the admin disabled or changed stays as it is).
        """
        for agent_id, name, description, ticket_types in DEFAULT_AGENTS:
            taken = self._db.execute("SELECT 1 FROM agents WHERE id=? OR lower(name)=lower(?)", (agent_id, name)).fetchone()
            if taken is None:
                self._db.execute("INSERT INTO agents (id, name, description, ticket_types, enabled, created_at, client) VALUES (?,?,?,?,1,?,?)",
                                 (agent_id, name, description, json.dumps(ticket_types), now(), DEFAULT_CODING_CLIENTS.get(agent_id, "")))
        for agent_id, client in DEFAULT_CODING_CLIENTS.items():  # agents seeded before the tool was recorded
            self._db.execute("UPDATE agents SET client=? WHERE id=? AND (client IS NULL OR client='')", (client, agent_id))

    def _purge_removed_types(self) -> None:
        """Requirement, Sub-task, ADR and Artifact Update tickets are no longer a thing: delete them (with their comments, links and audit trail),
        detach tickets that hung under them, and drop the types from the agents' lists. Idempotent."""
        marks = ",".join("?" * len(REMOVED_TYPES))
        gone = self._db.execute(f"SELECT project_id, key FROM tickets WHERE type IN ({marks})", REMOVED_TYPES).fetchall()
        for r in gone:
            for table, cols in (("ticket_comments", "key"), ("ticket_activity", "key")):
                self._db.execute(f"DELETE FROM {table} WHERE project_id=? AND {cols}=?", (r["project_id"], r["key"]))
            self._db.execute("DELETE FROM ticket_links WHERE project_id=? AND (src=? OR dst=?)", (r["project_id"], r["key"], r["key"]))
            self._db.execute("UPDATE tickets SET parent_key=NULL WHERE project_id=? AND parent_key=?", (r["project_id"], r["key"]))
        if gone:
            self._db.execute(f"DELETE FROM tickets WHERE type IN ({marks})", REMOVED_TYPES)
        for a in self._db.execute("SELECT id, ticket_types FROM agents").fetchall():
            types = json.loads(a["ticket_types"] or "[]")
            kept = [t for t in types if t not in REMOVED_TYPES]
            if kept != types:
                self._db.execute("UPDATE agents SET ticket_types=? WHERE id=?", (json.dumps(kept), a["id"]))

    # ---- agents --------------------------------------------------------------------------------------
    @staticmethod
    def _agent(r: sqlite3.Row) -> Agent:
        d = dict(r)
        return Agent(**{**d, "ticket_types": json.loads(d["ticket_types"] or "[]"), "enabled": bool(d["enabled"]), "client": d.get("client") or ""})

    def agents(self, include_disabled: bool = True) -> list[Agent]:
        with self._lock:
            rows = self._db.execute("SELECT * FROM agents ORDER BY name COLLATE NOCASE").fetchall()
        return [a for a in map(self._agent, rows) if include_disabled or a.enabled]

    def agent(self, ref: str) -> Agent:
        with self._lock:
            r = self._db.execute("SELECT * FROM agents WHERE id=? COLLATE NOCASE OR name=? COLLATE NOCASE", (ref, ref)).fetchone()
        if r is None:
            raise TicketNotFound(f"agent '{ref}' not found")
        return self._agent(r)

    def create_agent(self, name: str, description: str = "", ticket_types: list[str] | None = None, client: str = "") -> Agent:
        """Add an agent. `client` makes it a coding agent: one of `CODING_CLIENTS` (empty for an agent that is not a coding tool)."""
        name = name.strip()
        if not name:
            raise TicketError("an agent needs a name")
        if client and client not in CODING_CLIENTS:
            raise TicketError(f"client must be one of {list(CODING_CLIENTS)}")
        bad = [t for t in ticket_types or [] if t not in TYPES]
        if bad:
            raise TicketError(f"unknown ticket type(s): {', '.join(bad)}")
        aid = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        with self._lock:
            if self._db.execute("SELECT 1 FROM agents WHERE id=? OR name=? COLLATE NOCASE", (aid, name)).fetchone():
                raise TicketError(f"an agent named '{name}' already exists")
            self._db.execute("INSERT INTO agents (id, name, description, ticket_types, enabled, created_at, client) VALUES (?,?,?,?,1,?,?)",
                             (aid, name, description.strip(), json.dumps(ticket_types or []), now(), client))
            self._db.commit()
        return self.agent(aid)

    def update_agent(self, ref: str, *, description: str | None = None, ticket_types: list[str] | None = None, enabled: bool | None = None,
                     client: str | None = None) -> Agent:
        a = self.agent(ref)
        if client and client not in CODING_CLIENTS:
            raise TicketError(f"client must be one of {list(CODING_CLIENTS)}")
        with self._lock:
            self._db.execute("UPDATE agents SET description=?, ticket_types=?, enabled=?, client=? WHERE id=?",
                             (a.description if description is None else description.strip(), json.dumps(a.ticket_types if ticket_types is None else ticket_types),
                              int(a.enabled if enabled is None else enabled), a.client if client is None else client, a.id))
            self._db.commit()
        return self.agent(a.id)

    def resolve_assignee(self, assignee: str | None, kind: str | None = None) -> tuple[str | None, str | None]:
        """The assignee as (name, "user"|"agent"), or (None, None) for nobody. An agent must exist and be enabled."""
        return self._resolve_assignee(assignee, kind)

    def _resolve_assignee(self, assignee: str | None, kind: str | None) -> tuple[str | None, str | None]:
        """-> (name, "user"|"agent"). An agent must exist and be enabled; with no kind given, a name matching an agent is that agent."""
        if not assignee or not assignee.strip():
            return None, None
        assignee = assignee.strip()
        if kind not in (None, "user", "agent"):
            raise TicketError("assigneeType must be 'user' or 'agent'")
        if kind in (None, "agent"):
            try:
                a = self.agent(assignee)
            except TicketNotFound:
                if kind == "agent":
                    raise
            else:
                if not a.enabled:
                    raise TicketError(f"agent '{a.name}' is disabled")
                return a.name, "agent"
        return assignee, "user"

    @staticmethod
    def _row(r: sqlite3.Row) -> Ticket:
        d = dict(r)
        d.pop("source_ref", None)
        for k, default in (("labels", []), ("architecture", {}), ("artifacts", []), ("source", {}), ("standards", []), ("analysis", {})):
            d[k] = json.loads(d[k]) if d[k] else default
        return Ticket(**d)

    def _audit(self, project_id: str, key: str, actor: str, action: str, detail: str = "") -> None:
        self._db.execute("INSERT INTO ticket_activity (project_id, key, actor, action, detail, at) VALUES (?,?,?,?,?,?)", (project_id, key, actor, action, detail, now()))

    # ---- read ----------------------------------------------------------------------------------------
    def get(self, project_id: str, key: str) -> Ticket:
        with self._lock:
            r = self._db.execute("SELECT * FROM tickets WHERE project_id=? AND key=? COLLATE NOCASE", (project_id, key)).fetchone()
        if r is None:
            raise TicketNotFound(f"ticket '{key}' not found")
        return self._row(r)

    def exists(self, project_id: str, key: str) -> bool:
        with self._lock:
            return self._db.execute("SELECT 1 FROM tickets WHERE project_id=? AND key=? COLLATE NOCASE", (project_id, key)).fetchone() is not None

    def by_source(self, project_id: str, source_ref: str) -> Ticket | None:
        with self._lock:
            r = self._db.execute("SELECT * FROM tickets WHERE project_id=? AND source_ref=?", (project_id, source_ref)).fetchone()
        return self._row(r) if r else None

    def list(self, project_id: str, *, status: str | None = None, type: str | None = None, assignee: str | None = None, parent_key: str | None = None,
             q: str = "", reporter: str | None = None, assignee_type: str | None = None) -> list[Ticket]:
        sql, args = "SELECT * FROM tickets WHERE project_id=?", [project_id]
        for col, val in (("status", status), ("type", type), ("assignee", assignee), ("parent_key", parent_key), ("reporter", reporter), ("assignee_type", assignee_type)):
            if val:
                sql += f" AND {col}=?"
                args.append(val)
        with self._lock:
            rows = [self._row(r) for r in self._db.execute(sql + " ORDER BY number DESC", args)]
        term = q.strip().lower()
        return [t for t in rows if not term or term in f"{t.key} {t.title} {t.description} {' '.join(t.labels)}".lower()]

    def counts(self, project_id: str) -> dict:
        with self._lock:
            rows = self._db.execute("SELECT status, COUNT(*) n FROM tickets WHERE project_id=? GROUP BY status", (project_id,)).fetchall()
        by = {r["status"]: r["n"] for r in rows}
        return {s: by.get(s, 0) for s in STATUSES}

    def children(self, project_id: str, key: str) -> list[Ticket]:
        return sorted(self.list(project_id, parent_key=key), key=lambda t: t.number)

    def comments(self, project_id: str, key: str) -> list[Comment]:
        with self._lock:
            return [Comment(**dict(r)) for r in self._db.execute("SELECT id, author, body, created_at FROM ticket_comments WHERE project_id=? AND key=? ORDER BY id", (project_id, key))]

    def activity(self, project_id: str, key: str) -> list[Activity]:
        with self._lock:
            return [Activity(**dict(r)) for r in self._db.execute("SELECT actor, action, detail, at FROM ticket_activity WHERE project_id=? AND key=? ORDER BY id DESC", (project_id, key))]

    def links(self, project_id: str, key: str) -> list[dict]:
        """Links as seen from `key`: {type, key, title, status}."""
        out = []
        with self._lock:
            rows = self._db.execute("SELECT * FROM ticket_links WHERE project_id=? AND (src=? OR dst=?)", (project_id, key, key)).fetchall()
        for r in rows:
            other, typ = (r["dst"], r["type"]) if r["src"] == key else (r["src"], LINK_TYPES[r["type"]])
            try:
                t = self.get(project_id, other)
                out.append({"type": typ, "key": t.key, "title": t.title, "status": t.status, "ticket_type": t.type})
            except TicketNotFound:
                continue
        return out

    # ---- write ---------------------------------------------------------------------------------------
    def create(self, project_id: str, *, type: str, title: str, description: str = "", priority: str = "Medium", assignee: str | None = None, assignee_type: str | None = None,
               reporter: str = "human", parent_key: str | None = None, key: str | Callable[[], str] | None = None, prefix: str | None = None, labels: list[str] | None = None, architecture: dict | None = None,
               artifacts: list[dict] | None = None, source: dict | None = None, source_ref: str | None = None, status: str = "incoming",
               standards: list[dict] | None = None) -> Ticket:
        if type not in TYPES:
            raise TicketError(f"type must be one of {list(TYPES)}")
        title = title.strip()
        if not title:
            raise TicketError("a title is required")
        if priority not in PRIORITIES:
            raise TicketError(f"priority must be one of {PRIORITIES}")
        if status not in STATUSES:
            raise TicketError(f"status must be one of {STATUSES}")
        with self._lock:
            parent = None
            if parent_key:
                parent = self.get(project_id, parent_key)
                if parent.type not in TYPES[type]["parents"]:
                    allowed = [TYPES[p]["label"] for p in TYPES[type]["parents"]]
                    raise TicketError(f"a {TYPES[type]['label']} cannot be placed under a {TYPES[parent.type]['label']}" + (f" (allowed: {', '.join(allowed)})" if allowed else " (it is top level)"))
            elif type in NEEDS_PARENT:
                raise TicketError(f"a {TYPES[type]['label']} needs a parent ({', '.join(TYPES[p]['label'] for p in TYPES[type]['parents'])})")
            n = (self._db.execute("SELECT COALESCE(MAX(number),0) FROM tickets WHERE project_id=?", (project_id,)).fetchone()[0]) + 1
            key, stamp = ((key() if callable(key) else key) or f"{prefix or _slug(project_id)}-{n}").strip(), now()  # a callable key is only drawn once the ticket is valid
            if self.exists(project_id, key):
                raise TicketError(f"ticket {key} already exists")
            who, kind = self._resolve_assignee(assignee, assignee_type)
            self._db.execute("INSERT INTO tickets (project_id, number, key, type, title, description, status, priority, assignee, assignee_type, reporter, parent_key, labels,"
                             " architecture, artifacts, source, source_ref, created_at, updated_at, resolved_at, standards) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                             (project_id, n, key, type, title, description.strip(), status, priority, who, kind, reporter, parent.key if parent else None,
                              json.dumps(normalize_tags(labels)), json.dumps(architecture or {}), json.dumps(artifacts or []), json.dumps(source or {}), source_ref, stamp, stamp,
                              stamp if status == "done" else None, json.dumps(standards or [])))
            self._audit(project_id, key, reporter, "created", f"{TYPES[type]['label']}: {title}")
            self._db.commit()
        return self.get(project_id, key)

    EDITABLE = ("title", "description", "priority", "labels", "architecture", "artifacts", "standards", "source")

    def update(self, project_id: str, key: str, actor: str = "human", assignee_type: str | None = None, **fields) -> Ticket:
        t = self.get(project_id, key)
        sets, args, notes = [], [], []
        if "assignee" in fields and fields["assignee"] is not None:  # "" unassigns; a name assigns a user or an agent
            who, kind = self._resolve_assignee(fields.pop("assignee"), assignee_type)
            if (who, kind) != (t.assignee, t.assignee_type):
                sets += ["assignee=?", "assignee_type=?"]
                args += [who, kind]
                label = lambda n, k: f"{n} (agent)" if k == "agent" else (n or "Unassigned")  # noqa: E731
                notes.append(f"assignee: {label(t.assignee, t.assignee_type)} → {label(who, kind)}")
        if fields.get("labels") is not None:
            fields["labels"] = normalize_tags(fields["labels"])
        for k, v in fields.items():
            if v is None or k not in self.EDITABLE:
                continue
            if k == "priority" and v not in PRIORITIES:
                raise TicketError(f"priority must be one of {PRIORITIES}")
            if k == "title" and not str(v).strip():
                raise TicketError("a title is required")
            old = getattr(t, k)
            if v == old:
                continue
            sets.append(f"{k}=?")
            args.append(json.dumps(v) if k in ("labels", "architecture", "artifacts", "standards", "source") else (v.strip() if isinstance(v, str) else v))
            notes.append(f"{k}: {old if not isinstance(old, (list, dict)) else '…'} → {v if not isinstance(v, (list, dict)) else '…'}" if k not in ("description",) else "description edited")
        if sets:
            with self._lock:
                self._db.execute(f"UPDATE tickets SET {', '.join(sets)}, updated_at=? WHERE project_id=? AND key=?", (*args, now(), project_id, t.key))
                self._audit(project_id, t.key, actor, "updated", "; ".join(notes))
                self._db.commit()
        return self.get(project_id, t.key)

    def set_analysis(self, project_id: str, key: str, analysis: dict, actor: str = "analysis") -> Ticket:
        """Save the result of "Analyze" on the ticket (replacing the previous one) so it survives a page refresh and can be read through the API / MCP."""
        ticket = self.get(project_id, key)
        plan = analysis.get("plan") or {}
        detail = f"{len(plan.get('changes') or [])} change(s), risk {plan.get('risk', 'unknown')}"
        with self._lock:
            self._db.execute("UPDATE tickets SET analysis=?, updated_at=? WHERE project_id=? AND key=?", (json.dumps(analysis), now(), project_id, ticket.key))
            self._audit(project_id, ticket.key, actor, "analyzed", detail)
            self._db.commit()
        return self.get(project_id, ticket.key)

    def transition(self, project_id: str, key: str, status: str, actor: str = "human") -> Ticket:
        t = self.get(project_id, key)
        if status not in STATUSES:
            raise TicketError(f"status must be one of {STATUSES}")
        if status == t.status:
            return t
        if status not in TRANSITIONS[t.status]:
            raise TicketError(f"cannot move from {STATUS_LABELS[t.status]} to {STATUS_LABELS[status]} (allowed: {', '.join(STATUS_LABELS[s] for s in TRANSITIONS[t.status])})")
        if status == "done":
            open_children = [c.key for c in self.children(project_id, t.key) if c.status != "done"]
            if open_children:
                raise TicketError(f"finish the child tickets first: {', '.join(open_children)}")
        stamp = now()
        with self._lock:
            self._db.execute("UPDATE tickets SET status=?, updated_at=?, resolved_at=? WHERE project_id=? AND key=?", (status, stamp, stamp if status == "done" else None, project_id, t.key))
            self._audit(project_id, t.key, actor, "transitioned", f"{STATUS_LABELS[t.status]} → {STATUS_LABELS[status]}")
            self._db.commit()
        return self.get(project_id, t.key)

    def add_comment(self, project_id: str, key: str, author: str, body: str) -> Comment:
        t = self.get(project_id, key)
        if not body.strip():
            raise TicketError("a comment cannot be empty")
        with self._lock:
            cur = self._db.execute("INSERT INTO ticket_comments (project_id, key, author, body, created_at) VALUES (?,?,?,?,?)", (project_id, t.key, author, body.strip(), now()))
            self._db.execute("UPDATE tickets SET updated_at=? WHERE project_id=? AND key=?", (now(), project_id, t.key))
            self._audit(project_id, t.key, author, "commented")
            self._db.commit()
        return next(c for c in self.comments(project_id, t.key) if c.id == cur.lastrowid)

    def link(self, project_id: str, key: str, other: str, type: str, actor: str = "human") -> None:
        if type not in LINK_TYPES:
            raise TicketError(f"link type must be one of {list(LINK_TYPES)}")
        a, b = self.get(project_id, key), self.get(project_id, other)
        if a.key == b.key:
            raise TicketError("a ticket cannot be linked to itself")
        with self._lock:
            self._db.execute("INSERT OR IGNORE INTO ticket_links VALUES (?,?,?,?)", (project_id, a.key, b.key, type))
            self._audit(project_id, a.key, actor, "linked", f"{type} {b.key}")
            self._audit(project_id, b.key, actor, "linked", f"{LINK_TYPES[type]} {a.key}")
            self._db.commit()

    def unlink(self, project_id: str, key: str, other: str, actor: str = "human") -> None:
        a, b = self.get(project_id, key), self.get(project_id, other)
        with self._lock:
            self._db.execute("DELETE FROM ticket_links WHERE project_id=? AND ((src=? AND dst=?) OR (src=? AND dst=?))", (project_id, a.key, b.key, b.key, a.key))
            self._audit(project_id, a.key, actor, "unlinked", b.key)
            self._db.commit()

    def delete_project(self, project_id: str) -> int:
        """Remove every ticket of a project with its comments, links and audit trail."""
        with self._lock:
            n = self._db.execute("DELETE FROM tickets WHERE project_id=?", (project_id,)).rowcount
            for tbl in ("ticket_comments", "ticket_links", "ticket_activity"):
                self._db.execute(f"DELETE FROM {tbl} WHERE project_id=?", (project_id,))
            self._db.commit()
        return n

    def delete(self, project_id: str, key: str, actor: str = "human") -> None:
        t = self.get(project_id, key)
        if self.children(project_id, t.key):
            raise TicketError("delete or move the child tickets first")
        with self._lock:
            for tbl, cols in (("tickets", "key"), ("ticket_comments", "key"), ("ticket_activity", "key")):
                self._db.execute(f"DELETE FROM {tbl} WHERE project_id=? AND {cols}=?", (project_id, t.key))
            self._db.execute("DELETE FROM ticket_links WHERE project_id=? AND (src=? OR dst=?)", (project_id, t.key, t.key))
            self._db.commit()
