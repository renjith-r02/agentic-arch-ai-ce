"""Reading business requirements and exporting analysis results."""
from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

from .models import AnalysisRun, BusinessRequirement


DOCUMENT_SUFFIXES = {".txt", ".md", ".markdown"}


def is_document(path: Path) -> bool:
    return path.suffix.lower() in DOCUMENT_SUFFIXES


def load_document(path: Path) -> str:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"{path} is empty")
    return text


def load_requirements(path: Path, per_line: bool = False) -> list[BusinessRequirement]:
    """.json (list of objects/strings), .csv (id,title,description[,stakeholder]) or .txt/.md (one per line / bullet)."""
    raw = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    items: list[BusinessRequirement] = []
    if suffix == ".json":
        data = json.loads(raw)
        data = data.get("requirements", data) if isinstance(data, dict) else data
        for n, d in enumerate(data, 1):
            if isinstance(d, str):
                items.append(BusinessRequirement(id=f"BR-{n:03d}", title=d[:80], description=d))
            else:
                d = {**d}
                d.setdefault("id", f"BR-{n:03d}")
                d.setdefault("title", (d.get("description") or d["id"])[:80])
                items.append(BusinessRequirement.model_validate(d))
    elif suffix == ".csv":
        for n, row in enumerate(csv.DictReader(io.StringIO(raw)), 1):
            row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            title = row.get("title") or row.get("requirement") or row.get("description", "")
            items.append(BusinessRequirement(id=row.get("id") or f"BR-{n:03d}", title=title[:80],
                                             description=row.get("description", title),
                                             stakeholder=row.get("stakeholder") or None))
    else:  # .txt / .md as a list: one requirement per line (whole documents go through load_document)
        lines = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", l).strip() for l in raw.splitlines()]
        for n, l in enumerate((l for l in lines if l), 1):
            items.append(BusinessRequirement(id=f"BR-{n:03d}", title=l[:80], description=l))
    ids = [i.id for i in items]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate business requirement ids in input")
    if not items:
        raise ValueError(f"no requirements found in {path}")
    return items


def to_markdown(run: AnalysisRun) -> str:
    out = [f"# {run.name}", f"run `{run.run_id}` · model `{run.model}` · {run.created_at}", ""]
    if run.summary:
        out += [run.summary, ""]
    out += ["| # | ID | External ID | Status | Priority | MoSCoW | Impact | Effort (tokens) | Quadrant | Title | Human |",
            "|---|----|-------------|--------|----------|--------|--------|-----------------|----------|-------|-------|"]
    for n, s in enumerate(run.ranked(), 1):
        human = f"{s.human_priority or '-'}/{s.human_rank or '-'}" if s.overridden else ""
        out.append(f"| {n} | {s.id} | {s.external_id or ''} | {s.status} | {s.effective_priority} | {s.moscow} | {s.impact} | {s.effort_tokens:,} ({s.effort}) "
                   f"| {s.quadrant} | {s.title} | {human} |")
    out.append("")
    for s in run.ranked():
        out += [f"## {s.id} {s.title}" + (f" ({s.external_id})" if s.external_id else ""), f"*{s.statement or s.description}*", "",
                f"- Module: {s.module} / {s.sub_module}",
                f"- Impact **{s.impact}**: {s.impact_rationale}",
                f"- Priority **{s.effective_priority}** (agent: {s.llm_priority}, rank {s.llm_rank}): {s.priority_rationale}",
                f"- Wiegers: benefit {s.benefit}, penalty {s.penalty}, cost {s.cost}, risk {s.risk} → {s.wiegers_score}"]
        if s.quality_issues:
            out.append(f"- Source quality issues: {'; '.join(s.quality_issues)}")
        out += ["- Tasks:"] + [f"  - {t.title} (~{t.est_coding_tokens:,} tokens): {t.description}" for t in s.tasks]
        if s.acceptance_criteria:
            out += ["- Acceptance criteria:"] + [f"  - {c}" for c in s.acceptance_criteria]
        out.append("")
    return "\n".join(out)


def to_json(run: AnalysisRun) -> str:
    data = run.model_dump(mode="json")
    data["requirements"] = [s.model_dump(mode="json") for s in run.ranked()]
    return json.dumps(data, indent=2, ensure_ascii=False)


def to_csv(run: AnalysisRun) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["rank", "id", "external_id", "title", "status", "priority", "agent_priority", "human_priority", "moscow", "impact",
                "effort_tokens", "effort", "quadrant", "module", "sub_module", "wiegers"])
    for n, s in enumerate(run.ranked(), 1):
        w.writerow([n, s.id, s.external_id or '', s.title, s.status, s.effective_priority, s.llm_priority,
                    s.human_priority or "", s.moscow, s.impact, s.effort_tokens, s.effort, s.quadrant, s.module,
                    s.sub_module, s.wiegers_score])
    return buf.getvalue()
