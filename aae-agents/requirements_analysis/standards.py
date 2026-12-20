"""Organizational standards (SQLite): categories, per-technology coding standards, versions, rules, publishing."""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from .config import settings
from .db import connect

CATEGORIES: dict[str, dict[str, str]] = {
    "security": {"label": "Security Standards", "description": "Authentication, secrets, data protection and secure delivery."},
    "coding": {"label": "Coding Standards", "description": "Language and framework conventions, per technology."},
    "architecture": {"label": "Architecture Standards", "description": "Guidelines and rules for designing scalable, maintainable and resilient systems."},
    "testing": {"label": "Testing Standards", "description": "Standards and requirements for testing applications."},
}
TECH_STACK_SUGGESTIONS = ["Python", "Spring Boot", "Java", "Unix", "TypeScript", "React", "Node.js", "Go", ".NET", "SQL", "Docker", "Kubernetes"]
Level = Literal["Required", "Recommended", "Optional"]
ChangeType = Literal["Major", "Minor", "Patch"]


class StandardsError(Exception):
    status = 400


class StandardNotFound(StandardsError):
    status = 404


class StandardConflict(StandardsError):
    status = 409


class Rule(BaseModel):
    id: str = ""
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    level: Level = "Required"
    tags: list[str] = Field(default_factory=list)


class Metadata(BaseModel):
    owner: str = ""
    applies_to: str = ""
    tags: list[str] = Field(default_factory=list)


class Content(BaseModel):
    rules: list[Rule] = Field(default_factory=list)
    metadata: Metadata = Field(default_factory=Metadata)
    notes: str = ""


class Version(BaseModel):
    id: int
    standard_id: str
    version: str | None  # None while a draft
    status: Literal["draft", "published"]
    change_type: ChangeType = "Minor"
    version_notes: str = ""
    reviewers: list[str] = Field(default_factory=list)
    content: Content = Field(default_factory=Content)
    base_version: str | None = None
    created_at: str
    created_by: str
    updated_at: str
    updated_by: str
    published_at: str | None = None
    published_by: str | None = None


class Standard(BaseModel):
    id: str
    category: str
    tech_stack: str | None = None
    title: str
    description: str = ""
    created_at: str
    created_by: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slug(*parts: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "-", "-".join(p for p in parts if p).lower()).strip("-")


def tech_key(name: str) -> str:
    """A technology compared by its letters and digits only: "Spring Boot", "spring-boot" and "SpringBoot" are one."""
    return re.sub(r"[^a-z0-9]+", "", name.lower())


# Other names a repository stack goes by, so a standard written for "TypeScript" or "React" applies to a Node / TypeScript / React stack and one for "Shell" to a Unix stack.
STACK_ALIASES: dict[str, set[str]] = {
    "spring-boot": {"springboot", "spring", "springframework"}, "node": {"node", "nodejs", "javascript", "typescript", "react", "reactnative", "expo", "nextjs", "vue", "angular"},
    "unix": {"unix", "shell", "bash", "linux", "sh"}, "go": {"go", "golang"}, "java": {"java", "kotlin"}, "python": {"python", "python3"}, "docker": {"docker", "container", "containers"},
}
CATEGORY_ORDER = ("coding", "security", "architecture", "testing")


def stack_keys(stack_ids: set[str] | list[str], extra_techs: list[str] | None = None) -> set[str]:
    """The technology names (as `tech_key`s) a set of repository stacks, plus technologies chosen by hand, answers to."""
    keys = {tech_key(t) for t in (extra_techs or []) if t.strip()}
    for s in stack_ids:
        keys |= {tech_key(s)} | STACK_ALIASES.get(s, set())
    return keys


def _ver_key(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def bump(latest: str | None, change: str) -> str:
    """Next version number: Major 1.4 -> 2.0, Minor 1.4 -> 1.5, Patch 1.4 -> 1.4.1 (1.4.1 -> 1.4.2)."""
    if not latest:
        return "1.0"
    p = list(_ver_key(latest)) + [0, 0, 0]
    major, minor, patch = p[:3]
    if change == "Major":
        return f"{major + 1}.0"
    if change == "Patch":
        return f"{major}.{minor}.{patch + 1}"
    return f"{major}.{minor + 1}"


def diff_counts(base: Content | None, new: Content) -> dict[str, int]:
    """Rule-level change summary of a draft against the version it was based on."""
    old = {r.id: r for r in base.rules} if base else {}
    cur = {r.id: r for r in new.rules}
    added = sum(1 for i in cur if i not in old)
    removed = sum(1 for i in old if i not in cur)
    updated = sum(1 for i, r in cur.items() if i in old and (r.title, r.description, r.level, r.tags) != (old[i].title, old[i].description, old[i].level, old[i].tags))
    meta = 0 if base and base.metadata == new.metadata and base.notes == new.notes else (1 if base else 0)
    return {"added": added, "updated": updated, "removed": removed, "other": meta, "total": added + updated + removed + meta}


class StandardsStore:
    def __init__(self, path: Path | str | None = None, seed: bool = True, default_documents: Path | None = None):
        """`seed` fills an EMPTY database with the starter standards and, when a folder is given, the standards documents in `default_documents`.
        A database that already has standards is never changed."""
        self._db = connect(path)
        self._lock = threading.RLock()
        with self._lock:
            self._db.executescript("""
                CREATE TABLE IF NOT EXISTS standards (
                    id TEXT PRIMARY KEY, category TEXT NOT NULL, tech_stack TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', created_at TEXT, created_by TEXT,
                    UNIQUE (category, tech_stack));
                CREATE TABLE IF NOT EXISTS standard_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, standard_id TEXT NOT NULL REFERENCES standards(id) ON DELETE CASCADE,
                    version TEXT, status TEXT NOT NULL, change_type TEXT NOT NULL DEFAULT 'Minor', version_notes TEXT DEFAULT '',
                    reviewers TEXT DEFAULT '[]', content TEXT NOT NULL, base_version TEXT, created_at TEXT, created_by TEXT,
                    updated_at TEXT, updated_by TEXT, published_at TEXT, published_by TEXT);
                CREATE UNIQUE INDEX IF NOT EXISTS one_draft ON standard_versions(standard_id) WHERE status = 'draft';
                CREATE UNIQUE INDEX IF NOT EXISTS one_version ON standard_versions(standard_id, version) WHERE version IS NOT NULL;
            """)
            self._db.execute("PRAGMA foreign_keys = ON")
            if seed and not self._db.execute("SELECT 1 FROM standards LIMIT 1").fetchone():
                from .standards_seed import seed_standards

                seed_standards(self)
                if default_documents is not None:
                    from .standards_documents import add_default_documents

                    add_default_documents(self, default_documents)
            self._db.commit()

    # ---- helpers ----------------------------------------------------------------------
    @staticmethod
    def _std(r: sqlite3.Row) -> Standard:
        d = dict(r)
        d["tech_stack"] = d["tech_stack"] or None
        return Standard(**d)

    @staticmethod
    def _ver(r: sqlite3.Row) -> Version:
        d = dict(r)
        d["reviewers"] = json.loads(d["reviewers"] or "[]")
        d["content"] = Content.model_validate_json(d["content"])
        return Version(**d)

    def _versions(self, standard_id: str) -> list[Version]:
        rows = self._db.execute("SELECT * FROM standard_versions WHERE standard_id = ?", (standard_id,)).fetchall()
        vs = [self._ver(r) for r in rows]
        pub = sorted((v for v in vs if v.status == "published"), key=lambda v: _ver_key(v.version or "0"), reverse=True)
        return [v for v in vs if v.status == "draft"] + pub

    @staticmethod
    def _assign_ids(c: Content) -> Content:
        seen: set[str] = set()
        for r in c.rules:
            if not r.id or r.id in seen:
                r.id = uuid.uuid4().hex[:8]
            seen.add(r.id)
            r.title, r.description = r.title.strip(), r.description.strip()
        return c

    # ---- read -------------------------------------------------------------------------
    def get(self, standard_id: str) -> Standard:
        with self._lock:
            r = self._db.execute("SELECT * FROM standards WHERE id = ?", (standard_id,)).fetchone()
        if r is None:
            raise StandardNotFound(f"standard '{standard_id}' not found")
        return self._std(r)

    def versions(self, standard_id: str) -> list[Version]:
        self.get(standard_id)
        with self._lock:
            return self._versions(standard_id)

    def version(self, standard_id: str, version_id: int) -> Version:
        with self._lock:
            r = self._db.execute("SELECT * FROM standard_versions WHERE id = ? AND standard_id = ?", (version_id, standard_id)).fetchone()
        if r is None:
            raise StandardNotFound(f"version {version_id} of '{standard_id}' not found")
        return self._ver(r)

    def latest_published(self, standard_id: str) -> Version | None:
        return next((v for v in self.versions(standard_id) if v.status == "published"), None)

    def draft(self, standard_id: str) -> Version | None:
        return next((v for v in self.versions(standard_id) if v.status == "draft"), None)

    def list(self, category: str | None = None) -> list[dict]:
        with self._lock:
            rows = self._db.execute("SELECT * FROM standards ORDER BY category, tech_stack COLLATE NOCASE, title COLLATE NOCASE").fetchall()
        out = []
        for r in rows:
            s = self._std(r)
            if category and s.category != category:
                continue
            vs = self.versions(s.id)
            pub = next((v for v in vs if v.status == "published"), None)
            dr = next((v for v in vs if v.status == "draft"), None)
            out.append({"standard": s, "latest_published": pub.version if pub else None, "has_draft": dr is not None,
                        "rule_count": len((dr or pub).content.rules) if (dr or pub) else 0,
                        "updated_at": max((v.updated_at for v in vs), default=s.created_at)})
        return out

    def target_version(self, standard_id: str, change_type: str) -> str:
        pub = self.latest_published(standard_id)
        return bump(pub.version if pub else None, change_type)

    def base_content(self, v: Version) -> Content | None:
        if not v.base_version:
            return None
        base = next((x for x in self.versions(v.standard_id) if x.version == v.base_version), None)
        return base.content if base else None

    def published_options(self) -> list[dict]:
        """Standards a project can adopt (those with a published version)."""
        out = []
        for item in self.list():
            if item["latest_published"]:
                s: Standard = item["standard"]
                out.append({"id": s.id, "name": s.title, "description": s.description, "tag": s.tech_stack or CATEGORIES[s.category]["label"].replace(" Standards", ""),
                            "version": item["latest_published"], "kind": s.category, "category": s.category, "techStack": s.tech_stack})
        return out

    # ---- write ------------------------------------------------------------------------
    def create(self, category: str, tech_stack: str | None = None, title: str | None = None, description: str = "",
               by: str = "system") -> Standard:
        if category not in CATEGORIES:
            raise StandardsError(f"category must be one of {list(CATEGORIES)}")
        tech = (tech_stack or "").strip() or None
        if category == "coding" and not tech:
            raise StandardsError("a technology is required for coding standards (e.g. Python, Spring Boot)")
        # Security, architecture and testing standards may be general (no technology) or set for one technology: they apply to projects that use it, next to the general one.
        label = CATEGORIES[category]["label"]
        title = (title or (f"{tech} {label}" if tech else label)).strip()
        s = Standard(id=slug(category, tech), category=category, tech_stack=tech, title=title,
                     description=description or (f"{label} for {tech}." if tech else CATEGORIES[category]["description"]),
                     created_at=_now(), created_by=by)
        with self._lock:
            try:
                self._db.execute("INSERT INTO standards VALUES (?,?,?,?,?,?,?)", (s.id, category, tech or "", s.title, s.description, s.created_at, by))
                self._db.commit()
            except sqlite3.IntegrityError as e:
                raise StandardConflict(f"a {label.lower()[:-1]} for {tech or 'this category'} already exists") from e
        return s

    def save_draft(self, standard_id: str, content: Content, *, change_type: str = "Minor", version_notes: str = "",
                   reviewers: list[str] | None = None, by: str = "system", from_version: int | None = None) -> Version:
        self.get(standard_id)
        content = self._assign_ids(content.model_copy(deep=True))
        now = _now()
        with self._lock:
            cur = self.draft(standard_id)
            if cur:
                self._db.execute("UPDATE standard_versions SET content=?, change_type=?, version_notes=?, reviewers=?, updated_at=?, updated_by=? WHERE id=?",
                                 (content.model_dump_json(), change_type, version_notes, json.dumps(reviewers or []), now, by, cur.id))
                vid = cur.id
            else:
                base = self.version(standard_id, from_version) if from_version else self.latest_published(standard_id)
                self._db.execute("INSERT INTO standard_versions (standard_id, version, status, change_type, version_notes, reviewers, content, base_version, created_at, created_by, updated_at, updated_by) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                                 (standard_id, None, "draft", change_type, version_notes, json.dumps(reviewers or []), content.model_dump_json(),
                                  base.version if base else None, now, by, now, by))
                vid = self._db.execute("SELECT last_insert_rowid()").fetchone()[0]
            self._db.commit()
        return self.version(standard_id, vid)

    def applicable_ids(self, stack_ids: set[str] | list[str], extra_techs: list[str] | None = None) -> list[str]:
        """The standards that apply to code in these stacks (and technologies chosen by hand), in the order coding, security, architecture, testing: the ones set for a
        matching technology first, then the category's general one. Only standards that exist are returned (published or not: the caller reads what is published)."""
        keys = stack_keys(stack_ids, extra_techs)
        with self._lock:
            rows = [self._std(r) for r in self._db.execute("SELECT * FROM standards")]
        out: list[str] = []
        for cat in CATEGORY_ORDER:
            specific = sorted((s for s in rows if s.category == cat and s.tech_stack and tech_key(s.tech_stack) in keys), key=lambda s: s.tech_stack.lower())  # type: ignore[union-attr]
            general = [s for s in rows if s.category == cat and not s.tech_stack]
            out += [s.id for s in specific + general]
        return out

    def _working(self, standard_id: str) -> tuple[Content, Version | None]:
        """The content a draft edit starts from: the draft itself, else the latest published version (a draft is opened on save), else nothing."""
        self.get(standard_id)
        cur = self.draft(standard_id)
        base = cur or self.latest_published(standard_id)
        return (base.content.model_copy(deep=True) if base else Content()), cur

    def _save_working(self, standard_id: str, content: Content, cur: Version | None, by: str) -> Version:
        return self.save_draft(standard_id, content, change_type=cur.change_type if cur else "Minor", version_notes=cur.version_notes if cur else "",
                               reviewers=cur.reviewers if cur else None, by=by)

    @staticmethod
    def _key(title: str) -> str:
        return " ".join("".join(c if c.isalnum() else " " for c in title.lower()).split())

    def import_rules(self, standard_id: str, rules: list[Rule], *, replace: bool = False, by: str = "system") -> dict:
        """Put rules into the standard's draft (opened from the latest published version when there is none). By default they are appended and a rule whose title
        is already there is skipped; `replace` swaps all existing rules for these. Nothing is published. -> {added, skipped_duplicates, removed, total}."""
        content, cur = self._working(standard_id)
        removed = len(content.rules) if replace else 0
        if replace:
            content.rules = []
        have = {self._key(r.title) for r in content.rules}
        added = skipped = 0
        for r in rules:
            k = self._key(r.title)
            if not k or k in have:
                skipped += 1
                continue
            have.add(k)
            content.rules.append(Rule(title=r.title.strip(), description=r.description.strip(), level=r.level, tags=list(r.tags)))
            added += 1
        self._save_working(standard_id, content, cur, by)
        return {"added": added, "skipped_duplicates": skipped, "removed": removed, "total": len(content.rules)}

    def import_grouped(self, rules: list[tuple[str, Rule]], tech_stack: str | None = None, *, replace: bool = False, by: str = "system") -> dict:
        """Put each (category, rule) into the draft of that category's standard: the one for `tech_stack` when given (created when missing), else the general one.
        Coding rules need a technology: without one they are returned as `unplaced`. -> {groups: [{category, standard_id, created, added, skipped_duplicates, ...}], unplaced}."""
        tech = (tech_stack or "").strip() or None
        by_cat: dict[str, list[Rule]] = {}
        for cat, r in rules:
            if cat not in CATEGORIES:
                raise StandardsError(f"unknown category '{cat}'")
            by_cat.setdefault(cat, []).append(r)
        groups, unplaced = [], []
        for cat in CATEGORY_ORDER:
            if cat not in by_cat:
                continue
            if cat == "coding" and not tech:
                unplaced += [r.title for r in by_cat[cat]]
                continue
            sid, created = slug(cat, tech), False
            try:
                self.get(sid)
            except StandardNotFound:
                self.create(cat, tech, by=by)
                created = True
            groups.append({"category": cat, "standard_id": sid, "created": created, **self.import_rules(sid, by_cat[cat], replace=replace, by=by)})
        return {"groups": groups, "unplaced": unplaced}

    def delete_rules(self, standard_id: str, rule_ids: list[str] | None = None, *, by: str = "system") -> dict:
        """Remove rules from the standard's draft: the given ids, or every rule when `rule_ids` is None. -> {removed, total}. Publish the draft to make it count;
        discarding the draft brings the rules back."""
        content, cur = self._working(standard_id)
        if rule_ids is None:
            removed, content.rules = len(content.rules), []
        else:
            wanted = set(rule_ids)
            unknown = wanted - {r.id for r in content.rules}
            if unknown:
                raise StandardNotFound(f"unknown rule id(s): {', '.join(sorted(unknown))}")
            kept = [r for r in content.rules if r.id not in wanted]
            removed, content.rules = len(content.rules) - len(kept), kept
        if removed:
            self._save_working(standard_id, content, cur, by)
        return {"removed": removed, "total": len(content.rules)}

    def start_draft(self, standard_id: str, from_version: int | None = None, by: str = "system") -> Version:
        """Open a draft cloned from the latest published version (or a chosen older one, e.g. to roll back)."""
        with self._lock:
            if self.draft(standard_id):
                raise StandardConflict("a draft already exists - edit or discard it first")
            base = self.version(standard_id, from_version) if from_version else self.latest_published(standard_id)
            if base and base.status != "published":
                raise StandardsError("drafts can only be based on a published version")
            return self.save_draft(standard_id, base.content if base else Content(), by=by, from_version=base.id if base else None)

    def discard_draft(self, standard_id: str) -> None:
        with self._lock:
            d = self.draft(standard_id)
            if d is None:
                raise StandardNotFound("there is no draft to discard")
            self._db.execute("DELETE FROM standard_versions WHERE id = ?", (d.id,))
            self._db.commit()

    def publish(self, standard_id: str, by: str = "system", *, change_type: str | None = None, version_notes: str | None = None,
                reviewers: list[str] | None = None) -> Version:
        with self._lock:
            d = self.draft(standard_id)
            if d is None:
                raise StandardNotFound("there is no draft to publish")
            if not d.content.rules:
                raise StandardsError("add at least one rule before publishing")
            ct = change_type or d.change_type
            if self.base_content(d) is not None and diff_counts(self.base_content(d), d.content)["total"] == 0:
                raise StandardsError("nothing to publish: the draft has no changes")
            version = self.target_version(standard_id, ct)
            now = _now()
            self._db.execute("UPDATE standard_versions SET version=?, status='published', change_type=?, version_notes=?, reviewers=?, published_at=?, published_by=?, updated_at=?, updated_by=? WHERE id=?",
                             (version, ct, d.version_notes if version_notes is None else version_notes,
                              json.dumps(d.reviewers if reviewers is None else reviewers), now, by, now, by, d.id))
            self._db.commit()
            return self.version(standard_id, d.id)
