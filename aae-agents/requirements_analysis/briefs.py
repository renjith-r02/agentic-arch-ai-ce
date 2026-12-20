"""Implementation briefs: everything generated for a requirement (decomposition, architect inputs, change plan, impact, Mermaid diagrams,
standards, current source of the code to change) packaged as one versioned document saved against the project and requirement,
ready to be given to an LLM / coding agent for code generation."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from pathlib import Path

from pydantic import BaseModel, Field

from .test_analysis.render import case_content, case_lines

from .agent.models import AnalysisRun, BusinessRequirement, now
from .config import settings
from .db import connect
from .repos.store import Repository
from .standards import StandardsStore, tech_key

STACK_STANDARD = {"python": "coding-python", "spring-boot": "coding-spring-boot", "java": "coding-java", "unix": "coding-unix"}
GENERAL_STANDARDS = ("security", "architecture", "testing")
MAX_SNIPPETS, MAX_SNIPPET_CHARS = 12, 1800


class BriefRecord(BaseModel):
    id: int
    project_id: str
    requirement_id: str  # business requirement internal id
    external_id: str | None = None
    version: int
    created_at: str
    created_by: str
    content_hash: str
    content: dict
    markdown: str
    prompt: str
    based_on: dict = Field(default_factory=dict)


class BriefStore:
    """Versions of implementation briefs (SQLite, same database file as projects)."""

    def __init__(self, path: Path | str | None = None):
        self._db = connect(path)
        self._lock = threading.RLock()
        with self._lock:
            self._db.execute("""CREATE TABLE IF NOT EXISTS implementation_briefs (
                id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL, requirement_id TEXT NOT NULL, external_id TEXT, version INTEGER NOT NULL,
                created_at TEXT, created_by TEXT, content_hash TEXT, content TEXT NOT NULL, markdown TEXT NOT NULL, prompt TEXT NOT NULL, based_on TEXT,
                UNIQUE (project_id, requirement_id, version))""")
            self._db.commit()

    @staticmethod
    def _row(r: sqlite3.Row) -> BriefRecord:
        d = dict(r)
        d["content"], d["based_on"] = json.loads(d["content"]), json.loads(d["based_on"] or "{}")
        return BriefRecord(**d)

    def latest(self, project_id: str, requirement_id: str) -> BriefRecord | None:
        with self._lock:
            r = self._db.execute("SELECT * FROM implementation_briefs WHERE project_id=? AND requirement_id=? ORDER BY version DESC LIMIT 1", (project_id, requirement_id)).fetchone()
        return self._row(r) if r else None

    def get(self, project_id: str, requirement_id: str, version: int) -> BriefRecord | None:
        with self._lock:
            r = self._db.execute("SELECT * FROM implementation_briefs WHERE project_id=? AND requirement_id=? AND version=?", (project_id, requirement_id, version)).fetchone()
        return self._row(r) if r else None

    def all_latest(self) -> list[BriefRecord]:
        """Latest brief of every requirement of every project."""
        with self._lock:
            rows = self._db.execute("""SELECT b.* FROM implementation_briefs b JOIN (SELECT project_id, requirement_id, MAX(version) v FROM implementation_briefs GROUP BY project_id, requirement_id) m
                                       ON b.project_id=m.project_id AND b.requirement_id=m.requirement_id AND b.version=m.v""").fetchall()
        return [self._row(r) for r in rows]

    def versions(self, project_id: str, requirement_id: str) -> list[BriefRecord]:
        with self._lock:
            return [self._row(r) for r in self._db.execute("SELECT * FROM implementation_briefs WHERE project_id=? AND requirement_id=? ORDER BY version DESC", (project_id, requirement_id))]

    def latest_for_project(self, project_id: str) -> list[BriefRecord]:
        with self._lock:
            rows = self._db.execute("""SELECT b.* FROM implementation_briefs b JOIN (SELECT requirement_id, MAX(version) v FROM implementation_briefs WHERE project_id=? GROUP BY requirement_id) m
                                       ON b.requirement_id=m.requirement_id AND b.version=m.v WHERE b.project_id=? ORDER BY b.created_at DESC""", (project_id, project_id)).fetchall()
        return [self._row(r) for r in rows]

    def delete_project(self, project_id: str) -> int:
        with self._lock:
            n = self._db.execute("DELETE FROM implementation_briefs WHERE project_id=?", (project_id,)).rowcount
            self._db.commit()
        return n

    def add(self, project_id: str, requirement_id: str, external_id: str | None, content: dict, markdown: str, prompt: str, based_on: dict, by: str) -> BriefRecord:
        digest = content_hash(content)
        with self._lock:
            version = (self._db.execute("SELECT COALESCE(MAX(version), 0) FROM implementation_briefs WHERE project_id=? AND requirement_id=?", (project_id, requirement_id)).fetchone()[0]) + 1
            self._db.execute("INSERT INTO implementation_briefs (project_id, requirement_id, external_id, version, created_at, created_by, content_hash, content, markdown, prompt, based_on) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                             (project_id, requirement_id, external_id, version, now(), by, digest, json.dumps(content), markdown, prompt, json.dumps(based_on)))
            self._db.commit()
        return self.get(project_id, requirement_id, version)  # type: ignore[return-value]


def content_hash(content: dict) -> str:
    """Hash of what a coding LLM would see (volatile timestamps are excluded)."""
    stable = {k: v for k, v in content.items() if k not in ("generated_at", "based_on")}
    return hashlib.sha256(json.dumps(stable, sort_keys=True, default=str).encode()).hexdigest()[:16]


def current_revisions(run: AnalysisRun, br_id: str, assets: str | None = None) -> dict:
    """The versions of the generated items a brief is built from; a brief is out of date when any of them changed."""
    br = next((r for r in run.requirements if r.id == br_id), None)
    plan, diagrams, inputs, impact = run.plans.get(br_id), run.diagrams.get(br_id), run.inputs_for(br_id) or None, run.impacts.get(br_id)
    req_digest = hashlib.sha1(json.dumps([br.id, br.effective_priority, br.moscow, br.statement, [t.title for t in br.tasks]] if br else []).encode()).hexdigest()[:10]
    return {"plan": (plan or {}).get("revision"), "diagrams": (diagrams or {}).get("generated_at"), "inputs": (inputs or {}).get("revision"),
            "impact": impact.generated_at if impact else None, "reqs": req_digest, **({"assets": assets} if assets else {}),
            **({"tests": tests["revision"]} if (tests := run.test_analyses.get(br_id)) else {})}


def standards_for(standards: StandardsStore, repos: list[Repository], extra_stacks: list[str] | None = None) -> list[dict]:
    """The published standards that apply: for each category (coding, security, architecture, testing) the ones set for a technology the repositories use, then the
    category's general one. Technologies the architect chose by hand (`extra_stacks`, e.g. "Spring Boot", "React Native") count as well, and the standards they pull in
    are marked `selected_by: architect`."""
    ids = standards.applicable_ids({s for r in repos for s in r.stacks}, extra_stacks)
    extra_keys = {tech_key(t) for t in (extra_stacks or []) if t.strip()}
    out = []
    for sid in ids:
        try:
            pub = standards.latest_published(sid)
            if pub:
                std = standards.get(sid)
                entry = {"id": sid, "title": std.title, "version": pub.version,
                         "rules": [{"level": r.level, "title": r.title, "description": r.description} for r in pub.content.rules]}
                if std.tech_stack and tech_key(std.tech_stack) in extra_keys:
                    entry |= {"selected_by": "architect", "tech_stack": std.tech_stack}
                out.append(entry)
        except Exception:
            continue
    return out


def build_content(*, project_id: str, project_name: str, run: AnalysisRun, br: BusinessRequirement, repos: list[Repository], standards: list[dict],
                  code_context: list[dict], attachments: list[dict] | None = None, assets_digest: str | None = None) -> dict:
    impact = run.impacts.get(br.id)
    diagrams = (run.diagrams.get(br.id) or {}).get("items", [])
    return {
        "project": {"id": project_id, "name": project_name},
        "requirement": {"id": br.id, "external_id": br.external_id, "title": br.title, "description": br.description, "stakeholder": br.stakeholder,
                        "statement": br.statement, "module": br.module, "sub_module": br.sub_module, "moscow": br.moscow, "priority": br.effective_priority,
                        "impact": br.impact, "acceptance_criteria": br.acceptance_criteria,
                        "tasks": [{**({"id": t.id} if t.id else {}), "title": t.title, "description": t.description, "est_coding_tokens": t.est_coding_tokens} for t in br.tasks],
                        **({"test_cases": [case_content(c) for c in br.test_cases]} if br.test_cases else {})},
        "architect_inputs": {k: v for k, v in run.inputs_for(br.id).items() if k in ("decisions", "constraints", "rationale", "updated_by") or (k == "stacks" and v)},
        "change_plan": {k: v for k, v in (run.plans.get(br.id) or {}).items() if k not in ("similar_requirements", "impacted", "context", "description", "generated_at", "revision")} or None,
        "impact": ({"risk": impact.risk, "summary": impact.summary, "endpoints": impact.endpoints, "files": impact.files, "tests_to_update": impact.tests_to_update,
                    "components": [{"path": c.path, "symbol": c.symbol, "relation": c.relation, "why": c.why, "change_needed": c.change_needed} for c in impact.components[:25]]} if impact else None),
        "diagrams": [{"title": d["title"], "kind": d["kind"], "description": d.get("description", ""), "mermaid": d["mermaid"]} for d in diagrams],
        "standards": standards,
        "code_context": code_context,
        "repositories": [{"name": r.name, "path": r.path, "branch": r.branch, "stacks": r.stacks} for r in repos],
        **({"attachments": attachments} if attachments else {}),  # only when there are images, so briefs without any keep their hash
        "based_on": current_revisions(run, br.id, assets_digest),
        "generated_at": now(),
    }


def _bullets(items: list[str]) -> list[str]:
    return [f"- {x}" for x in items] + ([""] if items else [])


def render_markdown(c: dict) -> str:
    r, ext = c["requirement"], c["requirement"].get("external_id")
    out = [f"# Implementation brief: {r['title']}{f' ({ext})' if ext else ''}", "",
           f"Project **{c['project']['name']}** (`{c['project']['id']}`) · requirement `{r['id']}`", ""]
    out += ["## 1. Requirement", "", r["description"] or r["title"], ""]
    out += [f"*{r['moscow']} · {r['priority']} priority · module {r['module']} / {r['sub_module']}*", ""]
    if r["statement"]:
        out += [r["statement"], ""]
    if r["acceptance_criteria"]:
        out += ["### Acceptance criteria", ""] + _bullets(r["acceptance_criteria"])
    if r["tasks"]:
        out += ["### Tasks to implement", ""] + _bullets([f"**{(t['id'] + ': ') if t.get('id') else ''}{t['title']}** (~{t['est_coding_tokens']:,} tokens): {t['description']}" for t in r["tasks"]])
    if r.get("test_cases"):
        out += ["### Test cases", ""] + [line for c in r["test_cases"] for line in (f"- **{c['id']}**: {c['title']}", *case_lines(c))] + [""]
    a = c["architect_inputs"]
    if any(a.get(k) for k in ("decisions", "constraints", "rationale", "stacks")):
        out += ["## 2. Architect inputs (binding)", ""]
        for k, t in (("decisions", "Decisions"), ("constraints", "Constraints"), ("rationale", "Rationale")):
            if a.get(k):
                out += [f"**{t}:** {a[k]}", ""]
        if a.get("stacks"):
            out += ["**Coding standard stacks (binding):** " + ", ".join(a["stacks"]), ""]
    p = c["change_plan"]
    if p:
        out += ["## 3. Change plan", "", f"Risk **{p.get('risk')}** · estimated effort ≈ {p.get('estimated_effort_tokens', 0):,} coding tokens", "", p.get("overview", ""), ""]
        if p.get("already_covered"):
            out += [f"**Already covered by the existing system:** {p['already_covered']}", ""]
        out += ["### Required changes", ""]
        for i, ch in enumerate(p.get("changes", []), 1):
            repo_tag = f" ({ch['repository']})" if ch.get("repository") else ""
            out += [f"{i}. **{ch['kind'].upper()}** `{ch['component']}`{repo_tag} · {ch['layer']}", f"   {ch['description']}"]
            out += [f"   - {d}" for d in ch.get("details", [])] + [f"   - _graph:_ {e}" for e in ch.get("evidence", [])]
        out.append("")
        for key, title in (("data_model_changes", "Data model changes"), ("api_changes", "API changes"), ("config_changes", "Configuration changes"), ("test_changes", "Tests to add or update")):
            if p.get(key):
                out += [f"### {title}", ""] + _bullets(p[key])
        if p.get("steps"):
            out += ["### Implementation order", ""] + [f"{i}. **{s['title']}**{(' — ' + s['description']) if s.get('description') else ''}" for i, s in enumerate(p["steps"], 1)] + [""]
        for key, title in (("risks", "Risks"), ("assumptions", "Assumptions"), ("open_questions", "Open questions")):
            if p.get(key):
                out += [f"### {title}", ""] + _bullets(p[key])
    imp = c["impact"]
    if imp:
        out += ["## 4. Impact on existing code", "", f"Risk **{imp['risk']}**. {imp['summary']}", ""]
        if imp["endpoints"]:
            out += ["Endpoints involved: " + ", ".join(f"`{e}`" for e in imp["endpoints"]), ""]
        out += _bullets([f"`{x['path']}` `{x['symbol']}` ({x['relation']}): {x['change_needed'] or x['why']}" for x in imp["components"]])
    if c["diagrams"]:
        out += ["## 5. Architecture diagrams", ""]
        for d in c["diagrams"]:
            out += [f"### {d['title']} ({d['kind']})", "", d["description"], "", "```mermaid", d["mermaid"], "```", ""]
    if c["standards"]:
        out += ["## 6. Standards to follow", ""]
        for s in c["standards"]:
            out += [f"### {s['title']} v{s['version']}" + (" (chosen by the architect)" if s.get("selected_by") else ""), ""] + [f"- **[{x['level']}]** {x['title']}: {x['description']}" for x in s["rules"]] + [""]
    matched = {(s.get("tech_stack") or "").lower() for s in c["standards"]}
    missing = [x for x in a.get("stacks", []) if x.lower() not in matched]
    if missing:
        out += [f"_No published coding standard exists for: {', '.join(missing)}. Follow the conventions already used in the code base._", ""]
    if c["code_context"]:
        out += ["## 7. Current source of the code to change", ""]
        for x in c["code_context"]:
            out += [f"### `{x['path']}:{x['symbol']}`" + (f" ({x['repository']})" if x.get("repository") else ""), "", f"```{x.get('lang') or ''}", x["source"], "```", ""]
    if c.get("attachments"):
        out += ["## 9. Attached screenshots and images", "",
                "Mock-ups and screenshots attached to this requirement. Treat them as part of the specification. Fetch the pictures with the MCP tool `get_requirement_context` (or `get_attachment` with the id).", ""]
        out += _bullets([f"`{a['id']}` **{a['filename']}** ({a['width']}x{a['height']})" + (f": {a['caption']}" if a.get("caption") else "") for a in c["attachments"]])
    if c["repositories"]:
        out += ["## 8. Repositories", ""] + _bullets([f"**{x['name']}** — `{x['path']}` (branch {x['branch'] or '—'}; stacks: {', '.join(x['stacks']) or '—'})" for x in c["repositories"]])
    return "\n".join(out).rstrip() + "\n"


CODEGEN_PROMPT = """You are a senior software engineer implementing ONE requirement in an existing code base. The implementation brief below is the single \
source of truth, assembled from the project's requirements analysis, the architect's inputs, the code graph and the organisation's standards.

Rules:
1. Implement every task of the requirement and meet its acceptance criteria. Do not add behaviour that is not in the brief.
2. The architect inputs (decisions and constraints) are binding. If a decision cannot be honoured, stop and say why instead of working around it.
3. Follow the change plan: modify and create the listed files and symbols. Touch other files only when necessary and say why. Respect the architecture diagrams.
4. Follow every standard in section 6 (Required rules are mandatory); match the style of the current source in section 7.
5. Write or update the tests listed in the plan; cover the acceptance criteria and the failure paths.
6. Output for each file: its path and either the complete new content or a unified diff. Then list assumptions you made, anything you could not do, and follow-up work.

----- IMPLEMENTATION BRIEF -----
"""


def render_prompt(markdown: str) -> str:
    return CODEGEN_PROMPT + markdown
