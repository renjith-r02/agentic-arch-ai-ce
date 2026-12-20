"""The requirements-analysis agent: retrieve guidance -> decompose & score (LLM) -> prioritise (LLM).

Orchestration only: retrieval lives in `retrieval`, ranking in `prioritizer`, LLM access in `llm`.
"""
from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence

from ..test_analysis.design import cases_from_criteria
from ..test_analysis.models import TestAnalysis

from ..knowledge_store import KnowledgeStore
from . import prompts
from .llm import StructuredLLM
from .models import (AnalysisRun, BusinessRequirement, ExtractedRequirements, RequirementAnalysis, apply_wiegers)
from .prioritizer import Prioritizer, fallback_key
from .retrieval import (ANALYZE_OPS, CONTEXT_BUDGET_TOKENS, PRIORITIZE_QUERIES, format_context,  # noqa: F401 -- re-exported
                        retrieve)

__all__ = ["ANALYZE_OPS", "CONTEXT_BUDGET_TOKENS", "PRIORITIZE_QUERIES", "RequirementsAnalysisAgent",
           "fallback_key", "format_context"]


class RequirementsAnalysisAgent:
    def __init__(self, llm: StructuredLLM, knowledge: KnowledgeStore,
                 progress: Callable[[str], None] | None = None, new_id: Callable[[str], str] | None = None,
                 design_tests: Callable[[BusinessRequirement], TestAnalysis] | None = None):
        """`new_id(kind)` allocates internal ids ("BR" for requirements, "TSK" for tasks, "TC" for test cases).
        Without it, ids derive from the input ids (CLI use). `design_tests` is the test analysis agent; without it every
        acceptance criterion gets a placeholder test case (when there are internal ids)."""
        self.design_tests = design_tests
        self.new_id = new_id
        self.llm, self.kb = llm, knowledge
        self.log = progress or (lambda m: None)
        self._prioritizer = Prioritizer(llm, knowledge, self.log)
        self.document: str | None = None  # full source document, shared with every analysis call

    # ---- stage 1 ---------------------------------------------------------------------
    def _register(self, req: BusinessRequirement, position: int) -> BusinessRequirement:
        """Give the requirement its internal id; the id it came with becomes the external id."""
        ext = (req.external_id or req.id or "").strip() or None
        internal = self.new_id("BR") if self.new_id else (req.id or f"BR-{position:03d}")
        return req.model_copy(update={"id": internal, "external_id": ext})

    def analyze_requirement(self, req: BusinessRequirement, run_id: str) -> tuple[BusinessRequirement, RequirementAnalysis, list[str]]:
        """Refine, score and break one requirement into tasks; returns the requirement with its analysis filled in."""
        text = f"{req.title}. {req.description}"
        label = req.external_id or req.id
        context, ids = format_context(retrieve(self.kb, text, ANALYZE_OPS))
        user = prompts.ANALYZE_USER.format(
            id=label, title=req.title, description=req.description or "(no further description)",
            stakeholder=f"Stakeholder: {req.stakeholder}" if req.stakeholder else "", context=context)
        system = prompts.SYSTEM + (prompts.DOCUMENT_CONTEXT.format(document=self.document) if self.document else "")
        res = self.llm.generate(system, user, RequirementAnalysis, "submit_analysis",
                                "Submit the refined, scored requirement with its tasks.")
        tasks = [t.model_copy(update={"id": self.new_id("TSK") if self.new_id else ""}) for t in res.tasks]
        done = req.model_copy(update=dict(
            run_id=run_id, statement=res.statement, module=res.module, sub_module=res.sub_module, tasks=tasks, impact=res.impact,
            impact_rationale=res.impact_rationale, benefit=res.benefit, penalty=res.penalty, cost=res.cost, risk=res.risk, moscow=res.moscow,
            acceptance_criteria=res.acceptance_criteria, quality_issues=res.quality_issues, knowledge_refs=ids))
        return done, res, ids

    def _add_test_cases(self, run: AnalysisRun, req: BusinessRequirement) -> None:
        """Give an analysed requirement its test cases; how they were designed is kept on the run."""
        if self.design_tests is not None:
            result = self.design_tests(req)
            req.test_cases = result.cases
            run.test_analyses[req.id] = result.record.model_dump(mode="json")
        elif self.new_id is not None:
            new_id = self.new_id
            req.test_cases = cases_from_criteria(req.acceptance_criteria, lambda: new_id("TC"))

    # ---- stage 2 ---------------------------------------------------------------------
    def prioritize(self, subs: list[BusinessRequirement]) -> str:
        """Rank the backlog in place and return the summary."""
        return self._prioritizer.prioritize(subs)

    # ---- whole document ---------------------------------------------------------------
    def extract_requirements(self, document: str) -> ExtractedRequirements:
        """Read the whole document once and split it into business requirements."""
        res = self.llm.generate(prompts.EXTRACT_SYSTEM, prompts.EXTRACT_USER.format(document=document),
                                ExtractedRequirements, "submit_requirements",
                                "Submit every distinct business requirement found in the document.")
        seen: set[str] = set()
        for r in res.requirements:  # ids are the document's own (external); blank = none given; repair duplicates
            r.id = r.id.strip()
            if r.id and r.id in seen:
                r.id = f"{r.id}-{sum(1 for x in seen if x.startswith(r.id)) + 1}"
            if r.id:
                seen.add(r.id)
        return res

    def run_document(self, document: str, name: str | None = None, project_id: str | None = None) -> AnalysisRun:
        """Whole-document mode: extract requirements, then analyse each with the document as shared context."""
        self.log(f"reading document ({len(document):,} characters) and extracting requirements")
        ext = self.extract_requirements(document)
        self.log(f"found {len(ext.requirements)} requirements: {', '.join(r.id for r in ext.requirements)}")
        self.document = document
        try:
            run = self.run(ext.requirements, name=name, project_id=project_id)
        finally:
            self.document = None
        run.document_summary = ext.product_summary
        return run

    # ---- add one requirement to an existing backlog ------------------------------------------
    def add_requirement(self, run: AnalysisRun, requirement: BusinessRequirement) -> BusinessRequirement:
        """Analyse a single requirement and merge it into `run`; the whole backlog is then re-prioritised.
        Existing internal ids and human overrides are untouched."""
        req = self._register(requirement, len(run.requirements) + 1)
        self.log(f"analysing {req.external_id or req.id}: {req.title}")
        done, res, _ = self.analyze_requirement(req, run.run_id)
        self._add_test_cases(run, done)
        run.requirements.append(done)
        run.assumptions[done.id] = res.assumptions
        run.source_issues[done.id] = res.source_quality_issues
        apply_wiegers(run.requirements)
        self.log(f"re-prioritising {len(run.requirements)} requirements")
        run.summary = self.prioritize(run.requirements) or run.summary
        return done

    # ---- whole run -------------------------------------------------------------------
    def run(self, requirements: Sequence[BusinessRequirement], name: str | None = None,
            project_id: str | None = None) -> AnalysisRun:
        run_id = uuid.uuid4().hex[:12]
        run = AnalysisRun(run_id=run_id, project_id=project_id, name=name or f"analysis-{run_id}", model=self.llm.model)
        for n, original in enumerate(requirements, 1):
            req = self._register(original, n)
            self.log(f"[{n}/{len(requirements)}] analysing {req.external_id or req.id}: {req.title}")
            done, res, _ = self.analyze_requirement(req, run_id)
            self._add_test_cases(run, done)
            run.requirements.append(done)
            run.assumptions[done.id] = res.assumptions
            run.source_issues[done.id] = res.source_quality_issues
        apply_wiegers(run.requirements)
        self.log(f"prioritising {len(run.requirements)} requirements")
        run.summary = self.prioritize(run.requirements)
        return run
