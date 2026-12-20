"""Turning the LLM's designed cases into the requirement's test cases, and judging what happened to the existing ones.

Pure functions: no LLM, no persistence.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from ..agent.models import BusinessRequirement, SubTask, TestCase

from .models import CaseAction, CaseImpact, DesignedCase, TestAnalysisLLM

NewId = Callable[[], str]

_IDENTITY = {"id", "last_result"}  # what does not count as a change of the case itself


def basis_digest(req: BusinessRequirement) -> str:
    """Digest of what the test cases are designed from: statement, acceptance criteria and tasks."""
    basis = [req.statement or req.description, req.acceptance_criteria, [t.title for t in req.tasks]]
    return hashlib.sha256(json.dumps(basis).encode()).hexdigest()[:12]


def architecture_digest(plan: Mapping[str, Any] | None, diagrams: Mapping[str, Any] | None) -> str:
    """The versions of the change plan and the diagrams; empty when there is no architecture yet."""
    parts = [str((plan or {}).get("revision") or ""), str((diagrams or {}).get("generated_at") or "")]
    return "/".join(parts) if any(parts) else ""


def case_for_criterion(criterion: str, case_id: str) -> TestCase:
    """The minimal case of an acceptance criterion, used when none was designed for it."""
    return TestCase(id=case_id, title=f"Verify: {criterion}"[:200], criterion=criterion)


def cases_from_criteria(criteria: Sequence[str], new_id: NewId) -> list[TestCase]:
    """One minimal test case per acceptance criterion (no LLM)."""
    return [case_for_criterion(c, new_id()) for c in criteria]


def _criterion_of(designed: DesignedCase, criteria: Sequence[str], previous: TestCase | None) -> str:
    if 1 <= designed.criterion_number <= len(criteria):
        return criteria[designed.criterion_number - 1]
    return previous.criterion if previous and previous.criterion in criteria else ""


def _to_case(designed: DesignedCase, case_id: str, criterion: str) -> TestCase:
    fields = designed.model_dump(exclude={"existing_id", "change_reason", "criterion_number", "title"})
    return TestCase(id=case_id, title=designed.title.strip()[:200], criterion=criterion, **fields)


def _same(a: TestCase, b: TestCase) -> bool:
    return a.model_dump(exclude=_IDENTITY) == b.model_dump(exclude=_IDENTITY)


def merge_cases(
    answer: TestAnalysisLLM, criteria: Sequence[str], existing: Sequence[TestCase], new_id: NewId
) -> tuple[list[TestCase], list[CaseImpact]]:
    """Apply the LLM's answer to the existing cases.

    A case keeps its id when it is updated, and also its last result when it did not change. An existing case the
    answer does not mention is kept: only an explicit retirement removes one.

    Args:
        answer: The validated LLM answer.
        criteria: The acceptance criteria, in the order they were numbered.
        existing: The requirement's current test cases.
        new_id: Allocates the id of a new case.

    Returns:
        The test cases, and what happened to each one (including the retired).
    """
    open_cases = {c.id: c for c in existing}
    cases: list[TestCase] = []
    impacts: list[CaseImpact] = []
    titles: set[str] = set()
    for designed in answer.cases:
        title = designed.title.strip()
        if not title or title.lower() in titles:
            continue
        titles.add(title.lower())
        previous = open_cases.pop(designed.existing_id.strip(), None)  # an unknown or repeated id means a new case
        case = _to_case(designed, previous.id if previous else new_id(), _criterion_of(designed, criteria, previous))
        action: CaseAction = "updated" if previous else "new"
        if previous and _same(previous, case):
            case, action = previous, "unchanged"
        cases.append(case)
        impacts.append(CaseImpact(id=case.id, title=case.title, action=action, reason=designed.change_reason))
    reasons = {r.id.strip(): r.reason for r in answer.retired}
    for case in open_cases.values():
        retired = case.id in reasons
        if not retired:
            cases.append(case)
        impacts.append(
            CaseImpact(
                id=case.id,
                title=case.title,
                action="retired" if retired else "unchanged",
                reason=reasons[case.id] if retired else "Not mentioned by the analysis: kept as it is",
            )
        )
    return cases, impacts


def fill_gaps(
    cases: list[TestCase],
    impacts: list[CaseImpact],
    criteria: Sequence[str],
    new_id: NewId,
    tasks: Sequence[SubTask] = (),
) -> list[str]:
    """Add a minimal case for every uncovered criterion (in place) and return the quality warnings."""
    warnings: list[str] = []
    covered = {c.criterion for c in cases}
    for criterion in dict.fromkeys(criteria):
        if criterion in covered:
            continue
        case = case_for_criterion(criterion, new_id())
        cases.append(case)
        impacts.append(CaseImpact(id=case.id, title=case.title, action="new", reason="The criterion had no test case"))
        warnings.append(f"No test case was designed for '{criterion}': added {case.id} as a placeholder.")
    if all(c.path == "positive" for c in cases):
        warnings.append("There are no negative or edge cases.")
    traced = " ".join(t for c in cases for t in c.traces_to).upper()
    untested = [t.id for t in tasks if t.id and not re.search(rf"{re.escape(t.id.upper())}(?!\d)", traced)]
    if untested:
        warnings.append(f"No test case names these tasks: {', '.join(untested)}.")
    orphans = [c.id for c in cases if c.criterion and c.criterion not in criteria]
    if orphans:
        warnings.append(f"Their acceptance criterion no longer exists: {', '.join(orphans)}.")
    return warnings
