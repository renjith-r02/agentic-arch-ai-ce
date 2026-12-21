"""Portfolio overview: projects, their knowledge repositories, requirements and the standards that apply, in one document."""
from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

from .repos.readiness import readiness
from .standards import CATEGORIES

if TYPE_CHECKING:
    from .service import AnalysisService


def build_overview(svc: "AnalysisService") -> dict:
    """One pass over projects, repositories, backlogs, briefs and standards. Graph / index sizes are those recorded at the last scan."""
    standards = {i["standard"].id: i for i in svc.standards.list()}
    projects = svc.projects.list(sort_by="name", direction="asc")
    all_repos = svc.repos.store.list()
    briefs_by_project: Counter = Counter(b.project_id for b in svc.briefs.all_latest())
    used_by: dict[str, list[str]] = {sid: [] for sid in standards}

    out_projects, moscow_total, status_counts = [], Counter(), Counter()
    for p in projects:
        repos = [r for r in all_repos if r.project_id == p.id]
        runs = svc.results.list_runs(p.id)
        run = svc.results.load_run(runs[0]["run_id"], p.id) if runs else None
        subs = run.requirements if run else []
        scored = [s for s in subs if not s.imported]  # imported ones are already implemented and have no scores
        moscow = Counter("Won't" if s.moscow == "Wont" else s.moscow for s in scored)
        moscow_total.update(moscow)
        status_counts[p.status] += 1
        stacks = {s for r in repos for s in r.stacks}
        applicable = []
        for sid in svc.standards.applicable_ids(stacks):
            if sid in standards and standards[sid]["latest_published"]:
                s = standards[sid]["standard"]
                applicable.append({"id": sid, "title": s.title, "category": s.category, "tech_stack": s.tech_stack, "version": standards[sid]["latest_published"]})
                used_by[sid].append(p.id)
        out_projects.append({
            "project": p.model_dump(include={"id", "name", "description", "status", "team", "updated_at", "updated_by", "icon", "accent", "owner_id", "tech_stack"}),
            "repositories": [{
                "id": r.id, "name": r.name, "path": r.path, "branch": r.branch, "source": r.source, "stacks": r.stacks, "status": r.status, "visibility": r.visibility,
                "auto_sync": r.auto_sync, "last_scan_at": r.last_scan_at, "last_scan_error": r.last_scan_error,
                "graph_nodes": r.summary.get("totalNodes", 0), "graph_relationships": r.summary.get("totalRelationships", 0),
                "code_index_points": (r.summary.get("codeIndex") or {}).get("points", 0), "readiness": readiness(r)["score"]} for r in repos],
            "requirements": {
                "total": len(subs), "by_moscow": {k: moscow.get(k, 0) for k in ("Must", "Should", "Could", "Won't")},
                "high_impact": sum(s.impact == "High" for s in scored), "estimated_effort_tokens": sum(s.effort_tokens for s in subs),
                "analyzed": len(run.plans) if run else 0, "with_diagrams": len(run.diagrams) if run else 0, "with_impact": len(run.impacts) if run else 0,
                "overridden": sum(s.overridden for s in subs), "run_name": run.name if run else None, "last_updated": run.created_at if run else None},
            "briefs": briefs_by_project.get(p.id, 0),
            "standards": applicable,
        })

    std_rows = [{"id": sid, "category": i["standard"].category, "category_label": CATEGORIES[i["standard"].category]["label"], "tech_stack": i["standard"].tech_stack,
                 "title": i["standard"].title, "latest_published": i["latest_published"], "has_draft": i["has_draft"], "rule_count": i["rule_count"],
                 "updated_at": i["updated_at"], "applies_to": used_by[sid]} for sid, i in standards.items()]
    scanned = [r for r in all_repos if r.last_scan_at]
    totals = {
        "projects": len(projects), "projects_by_status": dict(status_counts), "repositories": len(all_repos), "repositories_scanned": len(scanned),
        "graph_nodes": sum(r.summary.get("totalNodes", 0) for r in all_repos), "code_index_points": sum((r.summary.get("codeIndex") or {}).get("points", 0) for r in all_repos),
        "requirements": sum(p["requirements"]["total"] for p in out_projects), "requirements_analyzed": sum(p["requirements"]["analyzed"] for p in out_projects),
        "by_moscow": {k: moscow_total.get(k, 0) for k in ("Must", "Should", "Could", "Won't")}, "briefs": sum(p["briefs"] for p in out_projects),
        "standards": len(std_rows), "standards_published": sum(1 for s in std_rows if s["latest_published"]), "standards_with_draft": sum(1 for s in std_rows if s["has_draft"]),
        "stacks": sorted({s for r in all_repos for s in r.stacks}),
    }
    return {"totals": totals, "projects": out_projects, "standards": std_rows}
