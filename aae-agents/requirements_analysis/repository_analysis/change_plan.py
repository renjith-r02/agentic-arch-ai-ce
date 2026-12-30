"""'Just analyze': a detailed description of the changes needed to implement a candidate requirement, without adding it to the
backlog. Inputs: similar requirements (Qdrant requirements index), related code (Qdrant code index + FalkorDB graph), standards."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field

from ..agent import prompts
from ..agent.llm import StructuredLLM
from ..agent.models import BusinessRequirement, ImpactComponent, now
from ..agent.result_store import ResultStore
from ..architect_inputs import architect_section
from .current_source import as_prompt, current_sources
from .impact import CodeContext, ImpactAnalyzer, heuristic_risk
from ..repos.store import RepositoryStore
from ..standards import StandardsStore

STACK_STANDARD = {"python": "coding-python", "spring-boot": "coding-spring-boot", "java": "coding-java", "unix": "coding-unix"}
GENERAL_STANDARDS = ("security", "architecture", "testing")
Layer = Literal["api", "ui", "data", "service", "config", "infra", "test", "docs", "security", "other"]


class PlannedChange(BaseModel):
    kind: Literal["modify", "create", "delete", "verify"] = "modify"
    layer: Layer = "other"
    repository: str = ""
    component: str  # "path:symbol" (existing) or a proposed new path
    description: str
    details: list[str] = Field(default_factory=list)
    effort_tokens: int = 0
    evidence: list[str] = Field(default_factory=list)  # filled by the analyzer from the graph (callers, endpoints)


class RequirementRelation(BaseModel):
    requirement_id: str
    relation: Literal["duplicate", "overlaps", "depends_on", "conflicts", "related"] = "related"
    note: str = ""
    external_id: str | None = None
    title: str = ""
    score: float = 0.0


class PlanStep(BaseModel):
    title: str
    description: str = ""


class ChangePlanLLM(BaseModel):
    implementation: Literal["not_started", "partial", "complete"] = Field(
        default="not_started", description="How much of the requirement the CURRENT SOURCE already implements")
    overview: str
    already_covered: str = ""
    relations: list[RequirementRelation] = Field(default_factory=list)
    changes: list[PlannedChange] = Field(default_factory=list)
    data_model_changes: list[str] = Field(default_factory=list)
    api_changes: list[str] = Field(default_factory=list)
    config_changes: list[str] = Field(default_factory=list)
    test_changes: list[str] = Field(default_factory=list)
    steps: list[PlanStep] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    risk: Literal["Low", "Medium", "High"] = "Medium"
    estimated_effort_tokens: int = 0


class ChangePlan(ChangePlanLLM):
    title: str
    external_id: str | None = None
    description: str = ""
    generated_at: str = Field(default_factory=now)
    source: Literal["llm", "heuristic"] = "heuristic"
    warnings: list[str] = Field(default_factory=list)
    similar_requirements: list[dict] = Field(default_factory=list)  # raw Qdrant matches (id, title, score, ...)
    impacted: list[ImpactComponent] = Field(default_factory=list)  # structural impact (similar code + callers)
    endpoints: list[str] = Field(default_factory=list)
    files: list[str] = Field(default_factory=list)
    standards_used: list[str] = Field(default_factory=list)
    context: dict = Field(default_factory=dict)


_STATUS_TEXT = {"not_started": "not started", "partial": "partly implemented in the current code",
                "complete": "already implemented in the current code: the changes only verify it"}


def to_markdown(p: ChangePlan) -> str:
    """The plan as a Markdown document (for copying into a ticket or a coding agent)."""
    ext = f" ({p.external_id})" if p.external_id else ""
    out = [f"# Change plan: {p.title}{ext}", "", f"*Risk: **{p.risk}** · estimated effort ≈ {p.estimated_effort_tokens:,} coding tokens · {p.source} analysis · {p.generated_at}*", "",
           "## Requirement", "", p.description or p.title, "", "## Overview", "", p.overview or "_No overview._", ""]
    if p.implementation != "not_started":
        out += [f"**Implementation status:** {_STATUS_TEXT[p.implementation]}", ""]
    if p.already_covered:
        out += ["## Already covered by the existing system", "", p.already_covered, ""]
    if p.relations:
        out += ["## Related existing requirements", "", "| Requirement | Relation | Note |", "|---|---|---|"]
        out += [f"| {r.requirement_id}{f' ({r.external_id})' if r.external_id and r.external_id != r.requirement_id else ''} {r.title} | {r.relation} | {r.note} |" for r in p.relations] + [""]
    if p.changes:
        out += ["## Required changes", ""]
        for i, c in enumerate(p.changes, 1):
            out += [f"### {i}. {c.kind.upper()} `{c.component}`{f' ({c.repository})' if c.repository else ''} · {c.layer}", "", c.description, ""]
            out += [f"- {d}" for d in c.details] + ([""] if c.details else [])
            out += [f"_Evidence:_ {e}" for e in c.evidence] + ([""] if c.evidence else [])
    for title, items in (("Data model changes", p.data_model_changes), ("API changes", p.api_changes), ("Configuration changes", p.config_changes),
                         ("Tests to add or update", p.test_changes)):
        if items:
            out += [f"## {title}", ""] + [f"- {x}" for x in items] + [""]
    if p.steps:
        out += ["## Implementation steps", ""] + [f"{i}. **{s.title}**{(' — ' + s.description) if s.description else ''}" for i, s in enumerate(p.steps, 1)] + [""]
    for title, items in (("Risks", p.risks), ("Assumptions", p.assumptions), ("Open questions", p.open_questions)):
        if items:
            out += [f"## {title}", ""] + [f"- {x}" for x in items] + [""]
    if p.warnings:
        out += ["## Analysis warnings", ""] + [f"- {w}" for w in p.warnings] + [""]
    out += ["---", f"Evidence: {p.context.get('qdrant_hits', 0)} code matches (Qdrant), {p.context.get('graph_expansions', 0)} graph expansions (FalkorDB), "
            f"{len(p.similar_requirements)} similar requirements (Qdrant), standards: {', '.join(p.standards_used) or 'none'}."]
    return "\n".join(out).rstrip() + "\n"


class ChangeAnalyzer:
    def __init__(self, impact: ImpactAnalyzer, results: ResultStore, standards: StandardsStore, repos: RepositoryStore):
        self.impact, self.results, self.standards, self.repos = impact, results, standards, repos

    # ---- evidence ---------------------------------------------------------------------------
    def _standards(self, stacks: set[str]) -> tuple[str, list[str]]:
        ids = self.standards.applicable_ids(stacks)
        lines, used = [], []
        for sid in ids:
            try:
                pub = self.standards.latest_published(sid)
            except Exception:
                continue
            if not pub:
                continue
            used.append(f"{sid} v{pub.version}")
            lines.append(f"## {self.standards.get(sid).title} v{pub.version}\n" + "\n".join(f"- [{r.level}] {r.title}: {r.description[:160]}" for r in pub.content.rules[:10]))
        return ("\n\n".join(lines) or "(no published standards)"), used

    @staticmethod
    def _normalize_changes(plan: "ChangePlan", ctx: CodeContext) -> None:
        """Make LLM output factual: `path:12` -> `path:symbol`, fill the repository, and drop LLM-written evidence (graph evidence is added later)."""
        by_line = {(h["path"], h.get("line")): h["name"] for h in ctx.hits}
        by_line.update({(c.path, c.line): c.symbol for c in ctx.components if c.line})
        repo_of = {c.path: c.repository for c in ctx.components if c.repository}
        for c in plan.changes:
            path, sep, tail = c.component.rpartition(":")
            if sep and tail.isdigit():
                c.component = f"{path}:{by_line.get((path, int(tail)), '')}".rstrip(":")
            c.repository = c.repository or repo_of.get(c.component.partition(":")[0], "")
            c.evidence = []

    def _existing_classes(self, project_id: str, names: set[str]) -> dict[str, list[str]]:
        """name -> absolute paths of the classes / interfaces with that name in the project's code graph."""
        if not names:
            return {}
        rows = self.impact._graph().query(  # type: ignore[attr-defined]  # the graph adapter is typed as object here
            project_id, "MATCH (c) WHERE (c:Class OR c:Interface) AND c.name IN $names RETURN c.name, c.path", {"names": sorted(names)})
        found: dict[str, list[str]] = {}
        for name, path in rows:
            found.setdefault(name, []).append(path)
        return found

    def _flag_existing(self, plan: "ChangePlan", project_id: str, repos: list) -> None:
        """A planned `create` of a class that already exists becomes a `verify` of the real one: the plan must not rebuild implemented code."""
        planned = {}
        for c in plan.changes:
            path, _, symbol = c.component.partition(":")
            if c.kind == "create" and (name := symbol or path.rsplit("/", 1)[-1].split(".")[0]):
                planned[name] = c
        try:
            existing = self._existing_classes(project_id, set(planned))
        except Exception as e:  # the graph is optional: without it the plan stays as the LLM wrote it
            plan.warnings.append(f"Could not check the code graph for components that already exist: {e}")
            return
        moved = []
        for name, abs_paths in existing.items():
            change, (abs_path, *_) = planned[name], abs_paths
            repo = self.impact._repo_for(repos, abs_path)
            rel = abs_path[len(repo.path.rstrip("/")) + 1:] if repo else abs_path
            moved.append(f"{change.component.partition(':')[0]} -> {rel}")
            change.kind, change.component, change.repository = "verify", f"{rel}:{name}", repo.name if repo else change.repository
            change.description = f"Already exists in the code: check that it does what is planned. {change.description}"
        if moved:
            plan.warnings.append(f"{len(moved)} component(s) the plan wanted to create already exist, so they are to be verified instead: {'; '.join(moved)}.")

    def analyze(self, project_id: str, title: str, description: str, *, external_id: str | None = None, stakeholder: str | None = None,
                llm: StructuredLLM | None = None, log: Callable[[str], None] = lambda _: None,
                existing: BusinessRequirement | None = None, exclude_requirement_ids: set[str] | None = None,
                architect_inputs: Mapping[str, Any] | None = None) -> ChangePlan:
        """`existing` = the requirement itself when it is already in the backlog (its tasks inform the plan) and `exclude_requirement_ids` = its own id
        (so it is not compared with itself). `architect_inputs` (decisions, constraints, rationale, stacks) are authoritative for the LLM plan."""
        text = f"{title}. {description}" + (f"\n{existing.statement}" + "".join(f"\n{t.title}: {t.description}" for t in existing.tasks) if existing else "")
        repos = self.repos.list(project_id)
        plan = ChangePlan(title=title, external_id=external_id, description=description, overview="",
                          context={"repositories": [r.name for r in repos], "qdrant_hits": 0, "graph_expansions": 0})
        # 1. requirements index (Qdrant)
        log("searching the requirements index (Qdrant)…")
        try:
            plan.similar_requirements = self.results.similar_requirements(project_id, text, limit=8, exclude=exclude_requirement_ids)
        except Exception as e:
            plan.warnings.append(f"Requirements index (Qdrant) unavailable: {e}")
        if not plan.similar_requirements:
            plan.warnings.append("No other requirements in this project's backlog to compare with.")
        # 2. code index (Qdrant) + graph (FalkorDB)
        scanned = [r for r in repos if r.last_scan_at]
        ctx = CodeContext()
        if scanned:
            ctx = self.impact.collect(project_id, text, repos, log)
            plan.warnings += ctx.warnings
        else:
            plan.warnings.append("No scanned repository in this project: the plan cannot reference existing code. Onboard and scan a repository first.")
        plan.context.update(qdrant_hits=ctx.qdrant_hits, graph_expansions=ctx.graph_expansions)
        plan.impacted, plan.endpoints, plan.files = ctx.components[:30], ctx.endpoints, ctx.files
        plan.risk = heuristic_risk(ctx.components, ctx.endpoints, ctx.files) if ctx.components else "Low"  # type: ignore[assignment]
        # 3. standards
        std_text, plan.standards_used = self._standards({s for r in repos for s in r.stacks})

        known = {r["id"]: r for r in plan.similar_requirements}
        if llm is not None:
            log("writing the change plan with the LLM…")
            try:
                code = []
                for h in ctx.hits[:14]:
                    nb = ctx.relations.get(f"{h['path']}::{h['name']}", {})
                    rel = "; ".join(f"{k}: " + ", ".join(f"{r[0]} ({str(r[1]).rsplit('/', 1)[-1]})" if len(r) > 1 else str(r[0]) for r in v[:6]) for k, v in nb.items() if v)
                    code.append(f"- [{h['kind']}] repository {h.get('repository', '')} | path {h['path']} | symbol `{h['name']}`{' | line ' + str(h['line']) if h.get('line') else ''} | similarity {h['score']}\n"
                                f"  relations: {rel or 'none'}\n  ```\n{(h.get('text') or '')[:600]}\n  ```")
                listed = {(h["path"], h["name"]) for h in ctx.hits[:14]}
                for comp in [c for c in ctx.components if c.relation == "similar" and (c.path, c.symbol) not in listed][:8]:  # found by purpose, not by the text search
                    code.append(f"- [{comp.kind}] repository {comp.repository} | path {comp.path} | symbol `{comp.symbol}`{' | line ' + str(comp.line) if comp.line else ''} | {comp.why}")
                reqs = "\n".join(f"- {r['id']}" + (f" ({r['external_id']})" if r.get("external_id") not in (None, r["id"]) else "") +
                                 f" [{r.get('moscow')}/{r.get('priority')}] {r['title']}: {(r.get('statement') or '')[:220]} (module {r.get('module')}, similarity {r['score']})"
                                 for r in plan.similar_requirements) or "(none)"
                sources = current_sources([(c.repository, c.path) for c in ctx.components if c.relation == "similar"], repos)
                user = prompts.CHANGE_USER.format(sources=as_prompt(sources), ext=f" {external_id}" if external_id else "", title=title, description=description or title,
                                                  stakeholder=f"Stakeholder: {stakeholder}" if stakeholder else "", requirements=reqs, architect=architect_section(architect_inputs),
                                                  n_code=len(code), code="\n".join(code) or "(no related code found)", standards=std_text,
                                                  decomposition=(f"# Existing tasks of this requirement (already in the backlog; status {existing.status})\n" + "\n".join(
                                                      f"- {x.id or x.title}: {x.title}: {x.description}" for x in existing.tasks) + "\n\n") if existing and existing.tasks else "")
                res = llm.generate(prompts.CHANGE_SYSTEM, user, ChangePlanLLM, "submit_change_plan", "Submit the detailed implementation plan for the requirement.")
                for k in ChangePlanLLM.model_fields:
                    setattr(plan, k, getattr(res, k))
                plan.relations = [r for r in plan.relations if r.requirement_id in known]  # drop hallucinated ids
                self._normalize_changes(plan, ctx)
                if scanned:
                    self._flag_existing(plan, project_id, repos)
                for r in plan.relations:
                    k = known[r.requirement_id]
                    r.external_id, r.title, r.score = k.get("external_id"), k["title"], k["score"]
                plan.source = "llm"
            except Exception as e:
                plan.warnings.append(f"LLM planning failed, showing the structural result only: {e}")
        if plan.source != "llm":  # structural fallback: modify the related code, re-check the dependents
            plan.overview = (f"{len(plan.files)} file(s) look related to this requirement; review them and add the new behaviour. "
                             "Run the analysis with an LLM for a detailed plan." if plan.impacted else "No existing code looks related; this is mostly new functionality.")
            plan.changes = [PlannedChange(kind="modify" if c.relation == "similar" else "verify", layer="other", repository=c.repository, component=f"{c.path}:{c.symbol}",
                                          description=c.why) for c in plan.impacted[:15]]
            plan.relations = [RequirementRelation(requirement_id=r["id"], relation="related", note="Semantically similar existing requirement.", external_id=r.get("external_id"),
                                                  title=r["title"], score=r["score"]) for r in plan.similar_requirements[:5]]
        # graph evidence per change: who calls the component / which endpoints expose it
        for c in plan.changes:
            path, _, sym = c.component.partition(":")
            nb = ctx.relations.get(f"{path}::{sym}")
            if nb:
                if nb.get("callers"):
                    c.evidence.append("Called by " + ", ".join(f"{r[0]} ({str(r[1]).rsplit('/', 1)[-1]})" for r in nb["callers"][:6]))
                if nb.get("endpoints"):
                    c.evidence.append("Exposed through " + ", ".join(f"{r[0]} {r[1]}" for r in nb["endpoints"][:4]))
                if nb.get("subclasses"):
                    c.evidence.append("Subclassed by " + ", ".join(r[0] for r in nb["subclasses"][:4]))
        return plan
