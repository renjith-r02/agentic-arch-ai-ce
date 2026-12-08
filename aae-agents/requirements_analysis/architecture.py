"""Combine the Mermaid diagrams of several requirements into one architecture view of a project (or of a set of requirements).

Flowcharts (component / deployment views) are merged deterministically: the same component (same label) becomes one node, edges are
unioned, groups (subgraphs) and the new / modified / existing styling are kept. ER diagrams are merged by entity. Sequence diagrams
describe one flow each and are not combined. An optional LLM pass consolidates the merged flowchart into a cleaner layered diagram.
Views are saved per project (SQLite) and flagged stale when the source diagrams change."""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, Field

from .agent.llm import StructuredLLM
from .agent.models import now
from .config import settings
from .db import connect
from .diagrams import DiagramSetLLM, _label, sanitize_mermaid

ARROW = re.compile(r"(\s*(?:-->|-\.->|==>|---|-\.-|--[ox]>)\s*(?:\|[^|]*\|\s*)?)")
NODE = re.compile(r"""^(?P<id>[A-Za-z_][\w-]*)\s*(?:(?P<open>\[\(|\[\[|\(\(|\[|\(|\{)\s*"?(?P<label>.*?)"?\s*(?P<close>\)\]|\]\]|\)\)|\]|\)|\}))?(?::::(?P<cls>\w+))?$""")
CLASS_PRIORITY = {"mod": 3, "new": 2, "existing": 1}  # a component modified by one requirement and new in another is shown as modified


def norm(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", label.lower())


@dataclass
class Flow:
    direction: str = "LR"
    nodes: dict[str, dict] = field(default_factory=dict)  # id -> {label, group, classes}
    edges: list[tuple[str, str, str, str]] = field(default_factory=list)  # src, dst, arrow, text
    classdefs: dict[str, str] = field(default_factory=dict)


def parse_flowchart(src: str) -> Flow:
    f, stack = Flow(), []
    lines = [l.strip().rstrip(";") for l in src.splitlines()]
    head = lines[0].split() if lines else []
    f.direction = head[1] if len(head) > 1 and head[1] in ("LR", "RL", "TD", "TB", "BT") else "LR"

    def node(token: str):
        m = NODE.match(token.strip())
        if not m:
            return None
        nid = m["id"]
        n = f.nodes.setdefault(nid, {"label": nid, "group": stack[-1] if stack else "", "classes": set()})
        if m["label"]:
            n["label"] = re.sub(r"<[^>]+>", " ", m["label"]).replace('"', "").strip() or nid
        if m["cls"]:
            n["classes"].add(m["cls"])
        return nid

    for line in lines[1:]:
        if not line or line.startswith("%%") or line.startswith(("linkStyle", "style ", "click ", "direction ")):
            continue
        if line.startswith("classDef "):
            name, _, rest = line[len("classDef "):].partition(" ")
            f.classdefs[name.strip()] = rest.strip().rstrip(";")
            continue
        if line.startswith("class "):
            ids, _, cls = line[len("class "):].rpartition(" ")
            for i in ids.split(","):
                if i.strip() in f.nodes:
                    f.nodes[i.strip()]["classes"].add(cls.strip())
            continue
        if line.startswith("subgraph"):
            m = re.match(r'subgraph\s+(?:[\w-]+\s*\[\s*"?(.*?)"?\s*\]|(.+))$', line)
            stack.append(((m.group(1) or m.group(2)) if m else line[8:]).strip().strip('"'))
            continue
        if line == "end":
            if stack:
                stack.pop()
            continue
        parts = ARROW.split(line)
        ids = [node(p) for p in parts[::2]]
        for i, arrow in enumerate(parts[1::2]):
            if ids[i] and ids[i + 1]:
                text = re.search(r"\|([^|]*)\|", arrow)
                f.edges.append((ids[i], ids[i + 1], re.sub(r"\s*\|.*$", "", arrow).strip(), text.group(1).strip() if text else ""))
    return f


def merge_flowcharts(flows: list[tuple[str, Flow]]) -> str:
    """One flowchart from several: same label = same node; edges unioned; first group wins; mod > new > existing."""
    keys: dict[str, str] = {}  # normalized label -> merged id
    merged: dict[str, dict] = {}
    edges: dict[tuple, None] = {}
    defs: dict[str, str] = {"new": "fill:#e6f5ea,stroke:#2fa84f", "mod": "fill:#eaf1ff,stroke:#1463ff", "existing": "fill:#f3f4f6,stroke:#8792a3"}
    direction = "LR"
    for source, f in flows:
        direction = f.direction
        defs.update(f.classdefs)
        idmap: dict[str, str] = {}
        for nid, n in f.nodes.items():
            k = norm(n["label"]) or nid
            if k not in keys:
                keys[k] = f"n{len(keys) + 1}"
                merged[keys[k]] = {"label": n["label"], "group": n["group"], "classes": set(), "sources": []}
            m = merged[keys[k]]
            m["classes"] |= n["classes"]
            m["group"] = m["group"] or n["group"]
            if source not in m["sources"]:
                m["sources"].append(source)
            idmap[nid] = keys[k]
        for a, b, arrow, text in f.edges:
            edges[(idmap[a], idmap[b], arrow or "-->", text)] = None
    lines = [f"flowchart {direction}"]
    lines += [f"  classDef {n} {s};" for n, s in defs.items()]
    groups: dict[str, list[str]] = {}
    for nid, m in merged.items():
        groups.setdefault(m["group"], []).append(nid)
    for g, ids in groups.items():
        if g:
            lines.append(f'  subgraph grp{len(lines)}["{_label(g)}"]')
        for i in ids:
            lines.append(f'  {"  " if g else ""}  {i}["{_label(merged[i]["label"])}"]')
        if g:
            lines.append("  end")
    for a, b, arrow, text in edges:
        lines.append(f"  {a} {arrow} {'|' + _label(text, 30) + '| ' if text else ''}{b}")
    by_class: dict[str, list[str]] = {}
    for nid, m in merged.items():
        cls = max(m["classes"] & CLASS_PRIORITY.keys() or {""}, key=lambda c: CLASS_PRIORITY.get(c, 0))
        if cls:
            by_class.setdefault(cls, []).append(nid)
    lines += [f"  class {','.join(ids)} {c};" for c, ids in by_class.items()]
    lines += [f"  %% {nid}: {', '.join(m['sources'])}" for nid, m in merged.items()]  # which requirements touch each component
    return "\n".join(lines)


def merge_er(sources: list[str]) -> str:
    entities: dict[str, dict[str, None]] = {}
    rels: dict[str, None] = {}
    for src in sources:
        cur = None
        for raw in src.splitlines()[1:]:
            line = raw.strip()
            m = re.match(r"^([A-Za-z_][\w-]*)\s*\{$", line)
            if m:
                cur = entities.setdefault(m.group(1), {})
            elif line == "}":
                cur = None
            elif cur is not None and line:
                cur[line] = None
            elif re.match(r"^[A-Za-z_][\w-]*\s+[|}o{.\-]+\s*[A-Za-z_][\w-]*", line):
                rels[line] = None
    out = ["erDiagram"] + list(rels)
    for name, attrs in entities.items():
        out += [f"  {name} {{"] + [f"    {a}" for a in attrs] + ["  }"]
    return "\n".join(out)


def compose(requirements: list[dict], consolidate_with: StructuredLLM | None = None, log: Callable[[str], None] = lambda _: None,
            context: str = "") -> tuple[list[dict], str, list[str]]:
    """`requirements`: [{label, diagrams:[{title, kind, mermaid}]}]. -> (diagrams, source, warnings)."""
    warnings: list[str] = []
    flows, ers, skipped_seq = [], [], 0
    for r in requirements:
        for d in r["diagrams"]:
            first = d["mermaid"].lstrip().split(None, 1)[0].rstrip(";") if d["mermaid"].strip() else ""
            if first in ("flowchart", "graph"):
                flows.append((r["label"], parse_flowchart(d["mermaid"])))
            elif first == "erDiagram":
                ers.append(d["mermaid"])
            elif first == "sequenceDiagram":
                skipped_seq += 1
    items: list[dict] = []
    source = "merge"
    if flows:
        merged = merge_flowcharts(flows)
        items.append({"title": "Combined architecture", "kind": "component", "description": f"Components of {len(requirements)} requirement(s) merged into one view (blue = modified, green = new, grey = existing).", "mermaid": merged})
        if consolidate_with is not None:
            log("consolidating the combined diagram with the LLM…")
            try:
                from .agent import prompts

                res = consolidate_with.generate(prompts.CONSOLIDATE_SYSTEM, prompts.CONSOLIDATE_USER.format(context=context or "(none)", merged=merged), DiagramSetLLM,
                                                "submit_diagrams", "Submit the consolidated architecture diagram.")
                keep = {norm(m.group(1)) for m in re.finditer(r'^\s*n\d+\["(.*?)"\]', merged, re.M)}
                for d in res.diagrams[:1]:
                    src = sanitize_mermaid(d.mermaid)
                    if src is None:
                        warnings.append("The LLM consolidation was not valid Mermaid; showing the merged diagram only.")
                        continue
                    covered = sum(1 for k in keep if k and k in norm(src))
                    if keep and covered / len(keep) < 0.6:
                        warnings.append("The LLM consolidation dropped too many components; showing the merged diagram only.")
                        continue
                    items.append({"title": "Consolidated architecture (LLM)", "kind": "component", "description": d.description or "Layered view of the combined architecture.", "mermaid": src})
                    source = "llm"
            except Exception as e:
                warnings.append(f"LLM consolidation failed: {e}")
    if ers:
        items.append({"title": "Combined data model", "kind": "data", "description": "Entities of all requirements merged by name.", "mermaid": merge_er(ers)})
    if skipped_seq:
        warnings.append(f"{skipped_seq} sequence diagram(s) were not combined (each describes one flow); open the requirement to see it.")
    if not items:
        warnings.append("The selected requirements have no component or data diagrams to combine.")
    return items, source, warnings


# ---- saved views ---------------------------------------------------------------------------------------------
class ViewRecord(BaseModel):
    id: int
    project_id: str
    name: str
    scope: dict  # {all: bool, requirement_ids: [...]}
    items: list[dict]
    source: str
    warnings: list[str] = Field(default_factory=list)
    based_on: dict = Field(default_factory=dict)  # requirement id -> generated_at of the diagrams used
    created_at: str
    updated_at: str
    created_by: str


class ViewStore:
    def __init__(self, path: Path | str | None = None):
        self._db = connect(path)
        self._lock = threading.RLock()
        with self._lock:
            self._db.execute("""CREATE TABLE IF NOT EXISTS architecture_views (
                id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL, name TEXT NOT NULL COLLATE NOCASE, scope TEXT, items TEXT, source TEXT, warnings TEXT,
                based_on TEXT, created_at TEXT, updated_at TEXT, created_by TEXT, UNIQUE (project_id, name))""")
            self._db.commit()

    @staticmethod
    def _row(r: sqlite3.Row) -> ViewRecord:
        d = dict(r)
        for k in ("scope", "items", "warnings", "based_on"):
            d[k] = json.loads(d[k] or ("[]" if k in ("items", "warnings") else "{}"))
        return ViewRecord(**d)

    def list(self, project_id: str) -> list[ViewRecord]:
        with self._lock:
            return [self._row(r) for r in self._db.execute("SELECT * FROM architecture_views WHERE project_id=? ORDER BY updated_at DESC, id DESC", (project_id,))]

    def get(self, project_id: str, view_id: int) -> ViewRecord | None:
        with self._lock:
            r = self._db.execute("SELECT * FROM architecture_views WHERE project_id=? AND id=?", (project_id, view_id)).fetchone()
        return self._row(r) if r else None

    def by_name(self, project_id: str, name: str) -> ViewRecord | None:
        with self._lock:
            r = self._db.execute("SELECT * FROM architecture_views WHERE project_id=? AND name=?", (project_id, name)).fetchone()
        return self._row(r) if r else None

    def save(self, project_id: str, name: str, scope: dict, items: list[dict], source: str, warnings: list[str], based_on: dict, by: str,
             view_id: int | None = None) -> ViewRecord:
        stamp = now()
        args = (json.dumps(scope), json.dumps(items), source, json.dumps(warnings), json.dumps(based_on))
        with self._lock:
            if view_id is not None:
                self._db.execute("UPDATE architecture_views SET scope=?, items=?, source=?, warnings=?, based_on=?, updated_at=? WHERE project_id=? AND id=?", (*args, stamp, project_id, view_id))
            else:
                self._db.execute("INSERT INTO architecture_views (project_id, name, scope, items, source, warnings, based_on, created_at, updated_at, created_by) VALUES (?,?,?,?,?,?,?,?,?,?)",
                                 (project_id, name, *args, stamp, stamp, by))
                view_id = self._db.execute("SELECT last_insert_rowid()").fetchone()[0]
            self._db.commit()
        return self.get(project_id, view_id)  # type: ignore[arg-type]

    def delete_project(self, project_id: str) -> int:
        with self._lock:
            n = self._db.execute("DELETE FROM architecture_views WHERE project_id=?", (project_id,)).rowcount
            self._db.commit()
        return n

    def delete(self, project_id: str, view_id: int) -> bool:
        with self._lock:
            n = self._db.execute("DELETE FROM architecture_views WHERE project_id=? AND id=?", (project_id, view_id)).rowcount
            self._db.commit()
        return n > 0
