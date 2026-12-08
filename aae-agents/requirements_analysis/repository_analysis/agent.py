"""The repository analysis agent: everything the platform does to understand a project's repositories and relate them to its requirements.

* describe - what each class is for, embedded by purpose when a repository is scanned (local jina embeddings, free; `purpose.py`, `purpose_index.py`)
* refine   - optional, explicit LLM pass that writes better one-line purposes for classes without a docstring (the only step that costs tokens)
* match    - requirement <-> class matching and the traceability matrix, through the embeddings (`matching.py`)
* impact   - what a requirement changes in the existing code: purpose + code search, graph expansion, LLM judgement (`impact.py`)
* plan     - the detailed change plan for a requirement (`change_plan.py`)
Its LLM is the one mapped to the *Impact Analysis Agent* in Settings. It is kept apart from the requirements-analysis agent (`requirements_analysis.agent`)."""
from __future__ import annotations

from typing import Callable

from ..agent.llm import StructuredLLM
from ..agent.result_store import ResultStore
from ..repos.code_index import CodeIndex
from ..repos.service import RepositoryService
from ..repos.store import Repository
from ..standards import StandardsStore
from .change_plan import ChangeAnalyzer
from .impact import ImpactAnalyzer
from .matching import RequirementMatcher
from .purpose import ClassPurpose, describe_classes, refine
from .purpose_index import ClassPurposeIndex

ROLE = "impact-analyst"  # the Settings role whose model this agent uses


class RepositoryAnalysisAgent:
    def __init__(self, repos: RepositoryService, results: ResultStore, standards: StandardsStore, code_index: CodeIndex | None, purposes: ClassPurposeIndex | None):
        self.repos, self.results, self.purposes = repos, results, purposes
        self.impact = ImpactAnalyzer(code_index, lambda: repos.graph, repos.store, purposes)
        self.changes = ChangeAnalyzer(self.impact, results, standards, repos.store)
        self.matcher = RequirementMatcher(results, purposes)

    # ---- describe / refine ---------------------------------------------------------------------------
    def describe(self, repo: Repository, log: Callable[[str], None] = lambda _: None) -> dict:
        """(Re)build the class-purpose embeddings of a scanned repository from its code graph, without a full rescan."""
        if self.purposes is None:
            raise RuntimeError("the class-purpose index is not configured")
        return self.purposes.index_units(repo, self.repos.graph.code_units(repo.project_id, repo.path), log)

    def refine(self, repo: Repository, llm: StructuredLLM, *, limit: int = 120, log: Callable[[str], None] = lambda _: None) -> dict:
        """Ask the LLM for better purposes of the classes that have no docstring (batched and capped by `limit`), then re-embed only those."""
        if self.purposes is None:
            raise RuntimeError("the class-purpose index is not configured")
        current: list[ClassPurpose] = describe_classes(self.repos.graph.code_units(repo.project_id, repo.path), repo.path)
        stored = {(p["path"], p["name"]): p for p in self.purposes.list_classes(repo.project_id, repository_id=repo.id, limit=100000)}
        already = {(c.path, c.name) for c in current if stored.get((c.path[len(repo.path.rstrip("/")) + 1:], c.name), {}).get("refined")}
        refined = refine([c for c in current if (c.path, c.name) not in already], llm, limit=limit, log=log, repo_path=repo.path)
        stats = self.purposes.upsert(repo, refined, log, replace=False) if refined else {"classes": 0, "embedded": 0, "unchanged": 0, "removed": 0}
        return {**stats, "refined": len(refined), "skipped_already_refined": len(already)}
