"""Impact analysis of a requirement on the project's existing code: Qdrant semantic search + FalkorDB graph expansion + LLM."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field

from ..agent import prompts
from ..agent.llm import StructuredLLM
from ..agent.models import BusinessRequirement, ImpactAnalysis, ImpactComponent
from ..architect_inputs import architect_section
from ..repos.code_index import CodeIndex
from .purpose_index import ClassPurposeIndex
from ..repos.store import Repository, RepositoryStore

MAX_SEMANTIC = 12
MAX_DOC_HITS = 4  # Markdown chunks: a requirements document describes the feature in prose and would otherwise crowd out the code
CODE_KINDS = ("function", "class", "endpoint", "asset")
EXPAND_TOP = 6
PURPOSE_HITS = 6
PURPOSE_MIN_SCORE = 0.45


class ComponentNote(BaseModel):
    path: str
    symbol: str = ""
    change_needed: str


class ImpactLLM(BaseModel):
    risk: Literal["Low", "Medium", "High"]
    summary: str
    component_notes: list[ComponentNote] = Field(default_factory=list)
    new_components: list[str] = Field(default_factory=list)
    tests_to_update: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)


def heuristic_risk(components: list[ImpactComponent], endpoints: list[str], files: list[str]) -> str:
    dependents = sum(1 for c in components if c.relation != "similar")
    if len(files) >= 8 or dependents >= 10:
        return "High"
    if len(files) >= 3 or endpoints or dependents >= 3:
        return "Medium"
    return "Low" if components else "Unknown"


class CodeContext(BaseModel):
    """Code evidence for a requirement: Qdrant matches, graph relations and the components derived from them."""
    hits: list[dict] = Field(default_factory=list)
    components: list[ImpactComponent] = Field(default_factory=list)
    relations: dict = Field(default_factory=dict)  # (path, name) -> {callers, callees, endpoints, subclasses}  (key joined with '::')
    endpoints: list[str] = Field(default_factory=list)
    files: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    qdrant_hits: int = 0
    purpose_hits: int = 0  # classes found through the purpose index
    graph_expansions: int = 0


class ImpactAnalyzer:
    def __init__(self, code_index: CodeIndex | None, graph: Callable[[], object], repos: RepositoryStore, purposes: ClassPurposeIndex | None = None):
        self.code_index, self._graph, self.repos, self.purposes = code_index, graph, repos, purposes

    def _repo_for(self, repos: list[Repository], abs_path: str) -> Repository | None:
        return next((r for r in repos if abs_path == r.path or abs_path.startswith(r.path.rstrip("/") + "/")), None)

    def collect(self, project_id: str, query: str, repos: list[Repository], log: Callable[[str], None] = lambda _: None) -> CodeContext:
        """Semantic search in the Qdrant code index + FalkorDB expansion of the best matches (callers, subclasses, endpoints)."""
        ctx = CodeContext()
        if self.code_index is None and self.purposes is None:
            ctx.warnings.append("The Qdrant code index is not configured.")
            return ctx
        hits: list[dict] = []
        if self.code_index is not None:
            log("searching the code index (Qdrant)…")
            try:
                code = self.code_index.search(project_id, query, limit=MAX_SEMANTIC, kinds=CODE_KINDS)
                docs = self.code_index.search(project_id, query, limit=MAX_DOC_HITS, kinds=["doc"])
                hits = sorted(code + docs, key=lambda h: -h["score"])
            except Exception as e:
                ctx.warnings.append(f"Qdrant search failed: {e}")
            if not hits:
                ctx.warnings.append("The code index returned nothing (is it built? rescan a repository to index it into Qdrant).")
        ctx.hits, ctx.qdrant_hits = hits, len(hits)
        comps: dict[tuple[str, str], ImpactComponent] = {}
        for h in hits:
            comps[(h["path"], h["name"])] = ImpactComponent(repository=h.get("repository", ""), path=h["path"], symbol=h["name"], kind=h["kind"], relation="similar",
                                                            why=f"Semantically close to the requirement (similarity {h['score']})", score=h["score"], line=h.get("line"))
        if self.purposes is not None:  # classes whose *purpose* matches the requirement (they may not share any words with it in the code)
            try:
                for h in self.purposes.search(project_id, query, limit=PURPOSE_HITS, min_score=PURPOSE_MIN_SCORE):
                    if h["category"] != "test" and (h["path"], h["name"]) not in comps:
                        comps[(h["path"], h["name"])] = ImpactComponent(repository=h.get("repository", ""), path=h["path"], symbol=h["name"], kind="class", relation="similar",
                                                                        why=f"Its purpose matches the requirement (similarity {h['score']}): {h['summary']}", score=h["score"], line=h.get("line"))
                        ctx.purpose_hits += 1
            except Exception as e:
                ctx.warnings.append(f"Class-purpose search failed: {e}")
        endpoints: set[str] = {h["name"] for h in hits if h["kind"] == "endpoint"}
        log("expanding matches in the code graph (FalkorDB)…")
        try:
            graph = self._graph()
            for h in [x for x in hits if x["kind"] in ("function", "class")][:EXPAND_TOP]:
                repo = self._repo_for(repos, h.get("abs_path", ""))
                if repo is None:
                    continue
                nb = graph.impact_neighbors(project_id, h["abs_path"], h["name"])
                ctx.graph_expansions += 1
                ctx.relations[f"{h['path']}::{h['name']}"] = nb
                for rel, label in (("callers", "caller"), ("subclasses", "subclass")):
                    for name, path, line in nb.get(rel, []):
                        r2 = self._repo_for(repos, path)
                        rp = path[len(r2.path):].lstrip("/") if r2 else path
                        comps.setdefault((rp, name), ImpactComponent(
                            repository=r2.name if r2 else "", path=rp, symbol=name, kind="function" if rel == "callers" else "class", relation=label,
                            why=f"{label.capitalize()} of {h['name']}: breaks or needs updating if {h['name']} changes", score=round(h["score"] * 0.8, 4), line=line))
                for method, route, _p in nb.get("endpoints", []):
                    endpoints.add(f"{method} {route}")
        except Exception as e:
            ctx.warnings.append(f"Code graph (FalkorDB) not available for expansion: {e}")
        ctx.components = sorted(comps.values(), key=lambda c: -c.score)
        ctx.endpoints = sorted(endpoints)
        ctx.files = sorted({c.path for c in ctx.components if c.path})
        return ctx

    def analyze(self, project_id: str, req: BusinessRequirement, llm: StructuredLLM | None = None,
                log: Callable[[str], None] = lambda _: None, architect_inputs: Mapping[str, Any] | None = None) -> ImpactAnalysis:
        """Impact of `req` on the indexed code. The architect's inputs, when given, steer the LLM assessment."""
        repos = self.repos.list(project_id)
        out = ImpactAnalysis(requirement_id=req.id, requirement_external_id=req.external_id,
                             context={"repositories": [r.name for r in repos], "qdrant_hits": 0, "graph_expansions": 0})
        scanned = [r for r in repos if r.last_scan_at]
        if not scanned:
            out.warnings.append("No scanned repository in this project: nothing to compare the requirement against. Onboard and scan a repository first.")
            out.summary = "Impact could not be assessed because no code has been indexed for this project."
            return out
        if self.code_index is None:
            out.warnings.append("The Qdrant code index is not configured.")
            return out

        ctx = self.collect(project_id, f"{req.title}. {req.description}\n{req.statement}\n" + "\n".join(t.title for t in req.tasks), repos, log)
        hits, components, relations = ctx.hits, ctx.components, {tuple(k.split("::", 1)): v for k, v in ctx.relations.items()}
        out.warnings += ctx.warnings
        out.context.update(qdrant_hits=ctx.qdrant_hits, graph_expansions=ctx.graph_expansions)
        out.components = components[:30]
        out.endpoints, out.files = ctx.endpoints, ctx.files
        out.risk = heuristic_risk(components, out.endpoints, out.files)  # type: ignore[assignment]
        out.summary = (f"{len(out.files)} file(s) and {len(components)} component(s) look related to this requirement"
                       f"{f', including {len(out.endpoints)} endpoint(s)' if out.endpoints else ''}." if components else
                       "No existing code looks related: this is mostly new functionality.")

        if llm is not None and (hits or components):
            log("assessing the impact with the LLM…")
            try:
                ctx = []
                for h in hits[:10]:
                    nb = relations.get((h["path"], h["name"]), {})
                    rel = "; ".join(f"{k}: " + ", ".join(f"{r[0]} ({r[1].rsplit('/', 1)[-1]})" if len(r) > 1 else str(r[0]) for r in v[:6]) for k, v in nb.items() if v)
                    ctx.append(f"- [{h['kind']}] {h.get('repository', '')}:{h['path']}{':' + str(h['line']) if h.get('line') else ''} `{h['name']}` (similarity {h['score']})\n"
                               f"  relations: {rel or 'none'}\n  ```\n{(h.get('text') or '')[:700]}\n  ```")
                user = prompts.IMPACT_USER.format(id=req.external_id or req.id, title=req.title, description=req.description or req.title,
                                                  subs="\n".join(f"- {t.title}: {t.description}" for t in req.tasks) or "(none)", n=len(ctx), context="\n".join(ctx),
                                                  architect=architect_section(architect_inputs))
                res = llm.generate(prompts.IMPACT_SYSTEM, user, ImpactLLM, "submit_impact", "Submit the impact assessment of the requirement.")
                notes = {(n.path, n.symbol): n.change_needed for n in res.component_notes}
                for c in out.components:
                    c.change_needed = notes.get((c.path, c.symbol), "") or notes.get((c.path, ""), "")
                out.risk, out.summary = res.risk, res.summary
                out.new_components, out.tests_to_update, out.risks = res.new_components, res.tests_to_update, res.risks
                out.source = "llm"
            except Exception as e:
                out.warnings.append(f"LLM impact assessment failed, showing the structural result only: {e}")
        return out
