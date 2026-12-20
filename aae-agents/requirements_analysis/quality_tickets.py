"""The quality-engineering tickets of a requirement: the work of automating its test cases, one ticket per test level.

They are derived from the test cases without an LLM, so every case has a ticket and nothing is planned twice.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, get_args

from .test_analysis.render import case_content, case_lines

from .agent.models import BusinessRequirement, TestCase, TestLevel
from .tickets import PRIORITIES, Activity, Ticket

if TYPE_CHECKING:
    from .service import AnalysisService

KIND: Final = "quality"  # `source.kind` of the tickets
_ACTOR: Final = "analysis"
_LABELS: Final[dict[str, str]] = {"e2e": "end-to-end"}


@dataclass(frozen=True, slots=True)
class SyncResult:
    """How many tickets a synchronisation created, updated and removed."""

    created: int = 0
    updated: int = 0
    removed: int = 0


def _digest(case: TestCase) -> str:
    return hashlib.sha256(json.dumps(case_content(case), sort_keys=True).encode()).hexdigest()[:12]


def _body(req: BusinessRequirement, level: str, cases: Sequence[TestCase]) -> str:
    """The ticket text: the full specification of its cases, so it can be worked without looking anything up."""
    lines = [
        f"Automate these {len(cases)} test case(s) as {_LABELS.get(level, level)} tests and run them.",
        "Put the test-case id in the name of the test (pytest: `def test_tc_aae_01_...`, Vitest: `it('TC-AAE-01 ...')`).",
        "",
    ]
    for case in cases:
        lines.append(f"- **{case.id}**: {case.title}" + (f" (criterion: {case.criterion})" if case.criterion else ""))
        lines += case_lines(case_content(case))
    lines += ["", f"**Requirement {req.external_id or req.id}:** {req.statement or req.title}"]
    return "\n".join(lines)


class QualityTickets:
    """Keeps the quality-engineering tickets of a requirement in line with its test cases."""

    def __init__(self, host: AnalysisService) -> None:
        self._host = host

    def of_requirement(self, project_id: str, req_id: str) -> list[Ticket]:
        """The quality-engineering tickets of a requirement, oldest first."""
        found = [
            t
            for t in self._host.tickets.list(project_id, type="task")
            if t.source.get("kind") == KIND and t.source.get("requirement_id") == req_id
        ]
        return sorted(found, key=lambda t: t.number)

    def sync(self, project_id: str, req: BusinessRequirement, retired: Sequence[str] = ()) -> SyncResult:
        """Give every test case a ticket.

        Only tickets nobody has touched are rewritten or removed. A ticket somebody started, assigned, edited or commented
        keeps its cases; the cases that are new or changed since then go to a follow-up ticket of their level.

        Args:
            project_id: The project.
            req: The requirement with its current test cases.
            retired: Ids of cases that were just retired; tickets in progress that contain them get a comment.
        """
        tickets = self.of_requirement(project_id, req.id)
        untouched = [t for t in tickets if self._is_untouched(project_id, t)]
        kept = [t for t in tickets if t not in untouched]
        covered: set[tuple[str, str]] = set()
        for ticket in kept:
            covered |= set((ticket.source.get("cases") or {}).items())
            self._announce_retired(project_id, ticket, retired)
        missing = [c for c in req.test_cases if (c.id, _digest(c)) not in covered]

        created = updated = 0
        for level in get_args(TestLevel):
            cases = [c for c in missing if c.level == level]
            if not cases:
                continue
            current = next((t for t in untouched if t.source.get("level") == level), None)
            if current is None:
                self._create(project_id, req, level, cases)
                created += 1
            else:
                untouched.remove(current)
                updated += self._rewrite(project_id, req, current, cases)
        for ticket in untouched:  # no case is left for it, or it was planned before tickets followed the cases
            self._host.tickets.delete(project_id, ticket.key, actor=_ACTOR)
        return SyncResult(created, updated, len(untouched))

    def _is_untouched(self, project_id: str, ticket: Ticket) -> bool:
        tickets = self._host.tickets
        history: Sequence[Activity] = tickets.activity(project_id, ticket.key)
        return (
            ticket.status == "incoming"
            and not ticket.assignee
            and all(a.actor == _ACTOR for a in history)
            and not tickets.children(project_id, ticket.key)
        )

    def _announce_retired(self, project_id: str, ticket: Ticket, retired: Sequence[str]) -> None:
        cases: dict[str, str] = ticket.source.get("cases") or {}
        gone = [i for i in retired if i in cases]
        if not gone or ticket.status == "done":
            return
        self._host.tickets.add_comment(
            project_id, ticket.key, _ACTOR, f"No longer needed, the test case was retired: {', '.join(gone)}"
        )

    @staticmethod
    def _fields(req: BusinessRequirement, level: str, cases: Sequence[TestCase]) -> dict[str, Any]:
        priority = req.effective_priority
        return {
            "title": f"Test: {_LABELS.get(level, level)} tests of {req.title}"[:200],
            "description": _body(req, level, cases),
            "priority": priority if priority in PRIORITIES else "Medium",
            "source": {
                "kind": KIND,
                "requirement_id": req.id,
                "level": level,
                "cases": {c.id: _digest(c) for c in cases},
            },
        }

    def _create(self, project_id: str, req: BusinessRequirement, level: str, cases: Sequence[TestCase]) -> None:
        host = self._host
        host.tickets.create(
            project_id,
            type="task",
            key=host.projects.next_ref(project_id, "task"),
            prefix=host.project(project_id).acronym,
            reporter=_ACTOR,
            labels=["qe", req.external_id or req.id, f"level:{level}"],
            **self._fields(req, level, cases),
        )

    def _rewrite(self, project_id: str, req: BusinessRequirement, ticket: Ticket, cases: Sequence[TestCase]) -> bool:
        """Bring an untouched ticket up to date; False when nothing changed."""
        new = self._host.tickets.update(
            project_id, ticket.key, actor=_ACTOR, **self._fields(req, ticket.source["level"], cases)
        )
        return new != ticket


__all__ = ["KIND", "QualityTickets", "SyncResult"]
