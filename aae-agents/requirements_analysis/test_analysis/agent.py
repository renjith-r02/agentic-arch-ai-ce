"""The test analysis agent: what has to be tested for a requirement, and whether it passes.

* design  - test cases from the requirement, the architect's inputs, the affected code and the testing standards, guided by the
  ISTQB-based reference (`knowledge.py`, `prompts.py`); re-running it updates, keeps or retires the existing cases (`design.py`)
* data    - the test data of the cases as CSV (`render.py`)
* execute - runs the automated tests that carry the test-case ids in the project's repositories (`execution.py`)
Its LLM is the one mapped to the *Test Analysis Agent* in Settings.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Final

from ..agent.llm import StructuredLLM
from ..agent.models import BusinessRequirement, ImpactAnalysis, TestCase, TestCaseResult
from ..architect_inputs import architect_section
from ..diagrams import plan_digest
from ..knowledge_store import KnowledgeStore
from ..repos.store import RepositoryStore
from ..standards import StandardsStore

from . import prompts
from .design import NewId, architecture_digest, basis_digest, cases_from_criteria, fill_gaps, merge_cases
from .execution import TestExecutor
from .knowledge import design_context
from .models import MAX_CASES, CaseImpact, TestAnalysis, TestAnalysisLLM, TestAnalysisRecord
from .render import case_content, case_lines

logger = logging.getLogger(__name__)

ROLE: Final = "test-analyst"  # the Settings role whose model this agent uses
Log = Callable[[str], None]


def _bullets(lines: Sequence[str], empty: str = "(none)") -> str:
    return "\n".join(f"- {line}" for line in lines) or empty


def _architecture_section(
    impact: ImpactAnalysis | None, plan: Mapping[str, Any] | None, diagrams: Mapping[str, Any] | None
) -> str:
    """The architecture of the requirement: its change plan, diagrams and impact analysis, when they exist."""
    parts: list[str] = []
    if plan:
        parts.append(plan_digest(dict(plan)))
    for item in (diagrams or {}).get("items", []):
        parts.append(f"Diagram {item['title']} ({item['kind']}): {item.get('description', '')}\n{item['mermaid']}")
    if impact and impact.components:
        parts.append(
            f"Impact: risk {impact.risk}. {impact.summary}\n"
            + _bullets(
                [f"{c.path}:{c.symbol} ({c.relation}) {c.change_needed}".strip() for c in impact.components[:12]]
            )
        )
        if impact.endpoints:
            parts.append("Endpoints: " + ", ".join(impact.endpoints[:20]))
        if impact.tests_to_update:
            parts.append("Existing tests likely affected: " + "; ".join(impact.tests_to_update[:20]))
    return "\n\n".join(parts) or "(not analysed yet)"


def _existing_section(cases: Sequence[TestCase]) -> str:
    lines: list[str] = []
    for case in cases:
        lines.append(f"- {case.id}: {case.title}" + (f" [criterion: {case.criterion}]" if case.criterion else ""))
        lines += case_lines(case_content(case))
    return "\n".join(lines) or "(none)"


class TestAnalysisAgent:
    """Designs and executes the test cases of requirements."""

    __test__ = False  # not a pytest class

    def __init__(
        self,
        knowledge: KnowledgeStore,
        standards: StandardsStore,
        repos: RepositoryStore,
        executor: TestExecutor | None = None,
    ) -> None:
        self._kb, self._standards, self._repos = knowledge, standards, repos
        self._executor = executor or TestExecutor()

    # ---- design --------------------------------------------------------------------------------------------
    def testing_standards(self, project_id: str, stacks: Sequence[str] = ()) -> list[dict[str, Any]]:
        """The published testing standards that apply to the project: its technologies' own ones, then the general one."""
        used = {s for r in self._repos.list(project_id) for s in r.stacks}
        found: list[dict[str, Any]] = []
        ids: Sequence[str] = self._standards.applicable_ids(used, list(stacks))
        for standard_id in ids:
            if self._standards.get(standard_id).category != "testing":
                continue
            published = self._standards.latest_published(standard_id)
            if published:
                found.append({"id": standard_id, "version": published.version, "rules": published.content.rules})
        return found

    def design(
        self,
        project_id: str,
        req: BusinessRequirement,
        llm: StructuredLLM,
        *,
        new_id: NewId,
        architect_inputs: Mapping[str, Any] | None = None,
        impact: ImpactAnalysis | None = None,
        plan: Mapping[str, Any] | None = None,
        diagrams: Mapping[str, Any] | None = None,
        log: Log = lambda _: None,
    ) -> TestAnalysis:
        """Design the test cases of `req` and decide what happens to its existing ones. Nothing is saved.

        Args:
            project_id: The project, whose testing standards apply.
            req: The analysed requirement, with its current test cases.
            llm: The model to use.
            new_id: Allocates the id of a new test case.
            architect_inputs: The inputs that apply to the requirement.
            impact: Its saved impact analysis, if any.
            plan: Its saved change plan, if any.
            diagrams: Its saved architecture diagrams, if any.
            log: Receives progress messages.

        Returns:
            The test cases and the record of the analysis.

        Raises:
            RuntimeError: The LLM gave no valid answer.
        """
        inputs = architect_inputs or {}
        standards = self.testing_standards(project_id, inputs.get("stacks") or [])
        context, refs = design_context(self._kb, f"{req.title}. {req.statement or req.description}")
        log(f"designing the test cases of {req.external_id or req.id} ({len(req.test_cases)} existing)")
        criteria = req.acceptance_criteria
        user = prompts.DESIGN_USER.format(
            ext=f" {req.external_id or req.id}",
            title=req.title,
            statement=req.statement or req.description or req.title,
            criteria="\n".join(f"{n}. {c}" for n, c in enumerate(criteria, 1)) or "(none)",
            tasks=_bullets([f"{t.id + ': ' if t.id else ''}{t.title}: {t.description}" for t in req.tasks]),
            architect=architect_section(inputs),
            architecture=_architecture_section(impact, plan, diagrams),
            standards=_bullets(
                [f"[{r.level}] {r.title}: {r.description}" for s in standards for r in s["rules"]], "(none published)"
            ),
            existing=_existing_section(req.test_cases),
            context=context or "(none)",
        )
        answer = llm.generate(
            prompts.DESIGN_SYSTEM.format(max_cases=MAX_CASES),
            user,
            TestAnalysisLLM,
            "submit_test_cases",
            "Submit the test cases of the requirement.",
        )
        cases, impacts = merge_cases(answer, criteria, req.test_cases, new_id)
        warnings = fill_gaps(cases, impacts, criteria, new_id, req.tasks)
        record = TestAnalysisRecord(
            model=llm.model,
            summary=answer.summary,
            test_conditions=answer.test_conditions,
            open_questions=answer.open_questions,
            impacts=impacts,
            warnings=warnings,
            standards=[f"{s['id']} v{s['version']}" for s in standards],
            knowledge_refs=refs,
            basis=basis_digest(req),
            architecture=architecture_digest(plan, diagrams),
            inputs_revision=int(inputs.get("revision") or 0),
        )
        return TestAnalysis(cases=cases, record=record)

    @staticmethod
    def from_criteria(req: BusinessRequirement, *, new_id: NewId, warning: str) -> TestAnalysis:
        """The fallback without an LLM answer: one minimal case per acceptance criterion."""
        cases = cases_from_criteria(req.acceptance_criteria, new_id)
        record = TestAnalysisRecord(
            source="criteria",
            summary="One placeholder test case per acceptance criterion.",
            impacts=[CaseImpact(id=c.id, title=c.title, action="new") for c in cases],
            warnings=[warning],
            basis=basis_digest(req),
        )
        return TestAnalysis(cases=cases, record=record)

    # ---- execute ----------------------------------------------------------------------------------------------
    def execute(
        self, project_id: str, cases: Sequence[TestCase], *, log: Log = lambda _: None
    ) -> dict[str, TestCaseResult]:
        """Run the automated tests of `cases` in the project's repositories; the result of every case by id."""
        return self._executor.run(self._repos.list(project_id), [c.id for c in cases], log)
