"""Knowledge readiness: how complete and useful the repository's knowledge graph is (0-100)."""
from __future__ import annotations

import re

from .store import Repository

_EXT = re.compile(r"(\.[\w+-]+)\s*\(([\w-]+)\):\s*(\d+)")


def _files_by_kind(cgc: dict) -> tuple[int, int]:
    """(parsed code files, all scanned files) from the CGC summary row 'Files by extension'."""
    parsed = total = 0
    for _ext, kind, n in _EXT.findall(str(cgc.get("Files by extension", ""))):
        total += int(n)
        if kind != "generic":
            parsed += int(n)
    return parsed, total


def readiness(repo: Repository) -> dict:
    """Score and the reasons behind it. Before the first scan it is an estimate from the detected stacks."""
    if not repo.last_scan_at:
        score = 20 + (20 if repo.stacks else 0)
        return {"score": score, "scanned": False, "label": "Not scanned yet",
                "notes": ["Scan the repository to build its knowledge graph."] + ([] if repo.stacks else ["No technology stack detected yet."])}
    s, nodes = repo.summary, repo.summary.get("nodes", {})
    parsed, total = _files_by_kind(s.get("cgc", {}))
    coverage = parsed / total if total else 0
    symbols = nodes.get("Function", 0) + nodes.get("Class", 0) + nodes.get("Interface", 0)
    assets = sum(v for k, v in nodes.items() if k.startswith("Aae") and k != "AaeStack")
    docs = repo.index_markdown and any(".md" in str(s.get("cgc", {}).get("Files by extension", "")) for _ in [0])
    notes, score = [], 30
    score += round(30 * coverage)
    notes.append(f"{parsed} of {total} scanned files are parsed code ({round(coverage * 100)}%).")
    if symbols:
        score += 15
        notes.append(f"{symbols} functions/classes/interfaces captured.")
    else:
        notes.append("No functions or classes found: the repository may contain no parsed code.")
    if repo.stacks:
        score += 10
        notes.append("Stacks: " + ", ".join(repo.stacks) + ".")
    if assets:
        score += 10
        notes.append(f"{assets} stack assets (endpoints, dependencies, Docker/shell/Spring files).")
    if docs:
        score += 5
        notes.append("Markdown documentation is indexed.")
    if repo.status == "failed":
        score = min(score, 40)
        notes.append("The last scan failed.")
    score = max(0, min(100, score))
    return {"score": score, "scanned": True, "label": "Ready" if score >= 70 else "Partial" if score >= 40 else "Limited", "notes": notes}
