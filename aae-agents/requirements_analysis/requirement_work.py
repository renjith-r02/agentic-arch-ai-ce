"""Working a whole requirement: assign it, see its work package, mark its finished tasks done.

A requirement is implemented through its Task tickets (the implementation tasks and the quality-engineering
tasks) and checked against its test cases. When a coding agent is assigned the requirement it works all of them;
this module gathers them so the agent does not have to look each one up.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from .agent.models import BusinessRequirement
from .errors import ServiceError
from .quality_tickets import KIND as QUALITY_KIND
from .requirement_status import delivery
from .tickets import Ticket, TicketError

if TYPE_CHECKING:
    from .service import AnalysisService

logger = logging.getLogger(__name__)

_TICKET_FIELDS = ("key", "title", "status", "priority", "assignee", "labels", "description", "has_analysis")

HOW_TO = [
    "Read the requirement context first (get_requirement_context): acceptance criteria, architect decisions, "
    "change plan, standards.",
    "Work the tasks in order: set a task `in-progress` when you start it, implement it and its tests.",
    "Implement every test case (its steps, test data and expected results) and the quality-engineering tasks; run the tests.",
    "Put the test-case id in the NAME of the test (pytest: `def test_tc_aae_01_...`, Vitest: `it('TC-AAE-01 ...')`): "
    "AAE finds and runs the tests of a case by it.",
    "Mark each finished task `done` (complete_requirement_tasks, or update_ticket) with a short comment as soon "
    "as its tests pass.",
    "When every task is done, set the requirement to `Implemented` (set_requirement_status).",
]


class RequirementWork:
    """Assignment, work package and completion of a requirement's tasks."""

    def __init__(self, host: AnalysisService) -> None:
        self._host = host

    # ---- the tickets of a requirement ----------------------------------------------------------------
    def tickets_of(self, project_id: str, req_id: str) -> list[Ticket]:
        """The Task tickets of a requirement (implementation and quality-engineering), in ticket order."""
        found = [
            t for t in self._host.tickets.list(project_id, type="task") if t.source.get("requirement_id") == req_id
        ]
        return sorted(found, key=lambda t: t.number)

    def _ticket_view(self, ticket: Ticket) -> dict[str, Any]:
        summary = self._host.ticket_summary(ticket)
        return {k: summary[k] for k in _TICKET_FIELDS}

    # ---- assignment -------------------------------------------------------------------------------------
    def assign(self, project_id: str, ref: str, assignee: str | None, assignee_type: str | None) -> BusinessRequirement:
        """Assign a requirement to a person or a coding agent (an empty assignee clears it).

        Raises:
            ServiceError: The agent does not exist, is disabled, or the type is not "user" / "agent".
        """
        run, req = self._host._find_requirement(project_id, ref)
        try:
            name, kind = self._host.tickets.resolve_assignee(assignee, assignee_type)
        except TicketError as exc:
            raise ServiceError(str(exc)) from exc
        with self._host._project_lock(project_id):
            return self._host.results.set_assignee(run.run_id, req.id, name, kind, project_id=project_id)

    # ---- the work package ---------------------------------------------------------------------------------
    def progress(self, project_id: str, req_id: str) -> dict[str, Any]:
        """How far the tasks are: counts, the keys still open, and whether everything is done."""
        tickets = self.tickets_of(project_id, req_id)
        counts = delivery(tickets).get(req_id, {"done": 0, "total": 0, "started": 0})
        open_keys = [t.key for t in tickets if t.status != "done"]
        return {**counts, "open": open_keys, "all_done": bool(tickets) and not open_keys}

    def overview(self, project_id: str, ref: str) -> dict[str, Any]:
        """Everything an agent needs to work a requirement: its tasks, quality tasks, test cases and progress."""
        _, req = self._host._find_requirement(project_id, ref)
        tickets = self.tickets_of(project_id, req.id)
        return {
            "requirement": {
                "id": req.id,
                "external_id": req.external_id,
                "title": req.title,
                "statement": req.statement,
                "status": req.status,
                "priority": req.effective_priority,
                "assignee": req.assignee,
                "assignee_type": req.assignee_type,
                "acceptance_criteria": req.acceptance_criteria,
            },
            "tasks": [self._ticket_view(t) for t in tickets if t.source.get("kind") != QUALITY_KIND],
            "quality_tasks": [self._ticket_view(t) for t in tickets if t.source.get("kind") == QUALITY_KIND],
            "test_cases": [c.model_dump(mode="json") for c in req.test_cases],
            "progress": self.progress(project_id, req.id),
            "how_to": HOW_TO,
        }

    # ---- completing tasks ---------------------------------------------------------------------------------
    def complete(self, project_id: str, ref: str, keys: list[str], by: str, comment: str = "") -> dict[str, Any]:
        """Mark tasks of the requirement as done. Only tickets that belong to the requirement can be named.

        Args:
            project_id: The project.
            ref: The requirement (internal or external id).
            keys: The tickets that are finished.
            by: Who finished them (the agent's name).
            comment: An optional note added to each ticket.

        Returns:
            The keys completed, already done and failed (with the reason), the progress, and `requirement_ready`.

        Raises:
            ServiceError: No key was given, or a key does not belong to the requirement.
        """
        _, req = self._host._find_requirement(project_id, ref)
        mine = {t.key.upper(): t for t in self.tickets_of(project_id, req.id)}
        if not keys:
            raise ServiceError("name the tickets to mark as done")
        unknown = [k for k in keys if k.upper() not in mine]
        if unknown:
            raise ServiceError(f"not tasks of {req.external_id or req.id}: {', '.join(unknown)}")
        outcome: dict[str, list[Any]] = {"completed": [], "already_done": [], "failed": []}
        for key in dict.fromkeys(k.upper() for k in keys):
            self._complete_one(project_id, mine[key], by, comment, outcome)
        progress = self.progress(project_id, req.id)
        return {**outcome, "progress": progress, "requirement_ready": progress["all_done"] and not outcome["failed"]}

    def _complete_one(
        self, project_id: str, ticket: Ticket, by: str, comment: str, outcome: dict[str, list[Any]]
    ) -> None:
        if ticket.status == "done":
            outcome["already_done"].append(ticket.key)
            return
        try:
            self._host.tickets.transition(project_id, ticket.key, "done", actor=by)
            if comment.strip():
                self._host.tickets.add_comment(project_id, ticket.key, by, comment.strip())
        except TicketError as exc:
            logger.info("could not complete %s: %s", ticket.key, exc)
            outcome["failed"].append({"key": ticket.key, "reason": str(exc)})
            return
        outcome["completed"].append(ticket.key)

    # ---- an agent's queue -----------------------------------------------------------------------------------
    def assigned_requirements(self, project_id: str, agent: str) -> list[BusinessRequirement]:
        """The requirements assigned to a coding agent (by id or name) in the project's current backlog."""
        name = self._host.tickets.agent(agent).name
        run = self._host._latest_run(project_id)
        if run is None:
            return []
        return [r for r in run.requirements if r.assignee == name and r.assignee_type == "agent"]

    def agent_queue(self, project_id: str, agent: str, *, include_done: bool = False) -> list[dict[str, Any]]:
        """The tickets an agent works: those assigned to it, plus the tasks of the requirements assigned to it."""
        host = self._host
        name = host.tickets.agent(agent).name
        queue: dict[str, dict[str, Any]] = {}
        for t in host.list_tickets(project_id, assignee=name, assignee_type="agent"):
            queue[t.key] = {
                **host.ticket_summary(t),
                "requirement_id": t.source.get("requirement_id"),
                "assigned_via": "ticket",
            }
        for req in self.assigned_requirements(project_id, agent):
            for t in self.tickets_of(project_id, req.id):
                queue.setdefault(
                    t.key, {**host.ticket_summary(t), "requirement_id": req.id, "assigned_via": "requirement"}
                )
        rows = [r for r in queue.values() if include_done or r["status"] != "done"]
        return sorted(rows, key=lambda r: r["number"])


__all__ = ["HOW_TO", "RequirementWork"]
