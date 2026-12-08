"""Writing the tasks of a requirement after its architecture: implementation tasks and quality-engineering tasks.

Each workflow is a background job: ask the LLM (`task_generation`), save the result on the run,
then create the Task tickets.
"""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING

from .agent.llm import StructuredLLM
from .agent.models import AnalysisRun, BusinessRequirement, SubTask, apply_wiegers, now
from .errors import NotFound, ServiceError, Unavailable
from .task_generation import NoTasksError, generate_quality_tasks, generate_tasks
from .tickets import PRIORITIES, Ticket, TicketError

if TYPE_CHECKING:
    from .service import AnalysisService, Job

logger = logging.getLogger(__name__)

_DRAFT_SOURCES = ("analysis", "brief")  # tickets made from the analysis' draft tasks
_QUALITY_SOURCE = "quality"


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60]


class TaskWorkflow:
    """The "Create tasks" and "Create QE tasks" jobs of a requirement."""

    def __init__(self, host: AnalysisService) -> None:
        self._host = host

    # ---- implementation tasks from the architecture -------------------------------------------------
    def start_generate(
        self, project_id: str, ref: str, *, provider: str | None = None, model: str | None = None
    ) -> Job:
        """Queue the job that rewrites the tasks from the architecture.

        Raises:
            ServiceError: The requirement has no change plan yet.
            Unavailable: No LLM is configured.
        """
        run, req = self._host._find_requirement(project_id, ref)
        if req.id not in run.plans:
            raise ServiceError(
                "analyze the requirement first: the tasks are written from its change plan"
            )
        llm = self._llm(provider, model)
        job = self._host.new_job(project_id, kind="tasks", mode="tasks", requirement_ref=req.id)
        return self._host.submit_job(job, self._run_generate, llm, req.id)

    def _run_generate(self, job: Job, llm: StructuredLLM, req_id: str) -> None:
        job.status = "running"
        try:
            run = self._host.get_run(job.project_id)
            req = self._requirement(run, req_id)
            inputs = run.inputs_for(req_id)
            diagrams = (run.diagrams.get(req_id) or {}).get("items", [])
            job.progress.append("writing the tasks from the architecture…")
            tasks = generate_tasks(llm, req, inputs, run.plans[req_id], diagrams)
            keep = self._save_tasks(job.project_id, req_id, tasks)
            removed = self._retire_drafts(job.project_id, req_id, keep)
            made = self._host.sync_analysis_tickets(
                job.project_id, self._host.get_run(job.project_id), [req_id]
            )
            job.progress.append(
                f"{len(tasks)} task(s) saved: {made} ticket(s) created, {removed} unstarted draft ticket(s) removed"
            )
            self._rebuild_brief(job, req_id)
            job.run_id, job.status = run.run_id, "succeeded"
        except Exception as exc:  # noqa: BLE001 -- process boundary: the failure is reported through the job
            logger.exception("generating tasks of %s failed", req_id)
            job.status, job.error = "failed", f"{type(exc).__name__}: {exc}"
        finally:
            job.finished_at = now()

    def _save_tasks(self, project_id: str, req_id: str, tasks: list[SubTask]) -> set[str]:
        """Replace the requirement's tasks and return the ids now in use.

        A task whose title is unchanged keeps its id, and so its ticket.
        """
        host = self._host
        with host._project_lock(project_id):
            run = host.get_run(project_id)
            req = self._requirement(run, req_id)
            old_ids = {t.title.lower(): t.id for t in req.tasks if t.id}
            req.tasks = [
                t.model_copy(
                    update={
                        "id": old_ids.get(t.title.lower())
                        or host.projects.next_ref(project_id, "task")
                    }
                )
                for t in tasks
            ]
            apply_wiegers(run.requirements)  # the effort, and so the quadrant, follow the tasks
            host.results.save_run(run)
            return {t.id for t in req.tasks}

    def _retire_drafts(self, project_id: str, req_id: str, keep: set[str]) -> int:
        """Delete the tickets of draft tasks that nobody has started and that the architecture dropped."""
        tickets = self._host.tickets
        removed = 0
        for ticket in tickets.list(project_id, type="task"):
            if ticket.key in keep or not self._is_unstarted_draft(ticket, req_id):
                continue
            try:
                tickets.delete(project_id, ticket.key, actor="analysis")
            except TicketError:
                logger.info("kept %s: it has child tickets", ticket.key)
                continue
            removed += 1
        return removed

    @staticmethod
    def _is_unstarted_draft(ticket: Ticket, req_id: str) -> bool:
        return (
            ticket.source.get("requirement_id") == req_id
            and ticket.source.get("kind") in _DRAFT_SOURCES
            and ticket.status == "incoming"
            and not ticket.assignee
            and ticket.reporter == "analysis"
        )

    def _rebuild_brief(self, job: Job, req_id: str) -> None:
        """The implementation brief lists the tasks, so it is saved again (a failure here never fails the tasks)."""
        try:
            record, created = self._host.build_brief(
                job.project_id, req_id, by="analysis", log=job.progress.append
            )
            job.progress.append(
                f"implementation brief v{record.version} {'saved' if created else 'unchanged'}"
            )
        except (ServiceError, ValueError, KeyError) as exc:
            logger.warning("implementation brief not saved for %s: %s", req_id, exc)
            job.progress.append(f"implementation brief not saved: {exc}")

    # ---- quality-engineering tasks --------------------------------------------------------------------
    def start_quality(
        self, project_id: str, ref: str, *, provider: str | None = None, model: str | None = None
    ) -> Job:
        """Queue the job that creates the quality-engineering Task tickets.

        Raises:
            ServiceError: The requirement has no tasks yet.
            Unavailable: No LLM is configured.
        """
        _, req = self._host._find_requirement(project_id, ref)
        if not req.tasks:
            raise ServiceError(
                "the requirement has no tasks yet: the testing work is planned from them"
            )
        llm = self._llm(provider, model)
        job = self._host.new_job(
            project_id, kind="quality-tasks", mode="quality-tasks", requirement_ref=req.id
        )
        return self._host.submit_job(job, self._run_quality, llm, req.id)

    def _run_quality(self, job: Job, llm: StructuredLLM, req_id: str) -> None:
        job.status = "running"
        try:
            run = self._host.get_run(job.project_id)
            req = self._requirement(run, req_id)
            job.progress.append(
                "planning the testing work from the architect inputs and the tasks…"
            )
            tasks = generate_quality_tasks(llm, req, run.inputs_for(req_id))
            made = self._create_quality_tickets(job.project_id, req, tasks)
            job.progress.append(
                f"{made} quality-engineering ticket(s) created ({len(tasks) - made} already existed)"
            )
            job.run_id, job.status = run.run_id, "succeeded"
        except NoTasksError as exc:
            job.status, job.error = "failed", f"NoTasksError: {exc}"
        except Exception as exc:  # noqa: BLE001 -- process boundary: the failure is reported through the job
            logger.exception("creating quality-engineering tasks of %s failed", req_id)
            job.status, job.error = "failed", f"{type(exc).__name__}: {exc}"
        finally:
            job.finished_at = now()

    def _create_quality_tickets(
        self, project_id: str, req: BusinessRequirement, tasks: list[SubTask]
    ) -> int:
        """Create one Task ticket per testing task and return how many were created.

        Idempotent: a task that already has a ticket is kept.
        """
        host = self._host
        made = 0
        for task in tasks:
            ref = f"qe:{req.id}:{_slug(task.title)}"
            if host.tickets.by_source(project_id, ref):
                continue
            host.tickets.create(
                project_id,
                type="task",
                key=host.projects.next_ref(project_id, "task"),
                prefix=host.project(project_id).acronym,
                title=task.title,
                description=self._quality_body(req, task),
                reporter="analysis",
                priority=req.effective_priority
                if req.effective_priority in PRIORITIES
                else "Medium",
                labels=["qe", req.external_id or req.id],
                source={"kind": _QUALITY_SOURCE, "requirement_id": req.id},
                source_ref=ref,
            )
            made += 1
        return made

    @staticmethod
    def _quality_body(req: BusinessRequirement, task: SubTask) -> str:
        lines = [
            task.description,
            "",
            f"**Requirement {req.external_id or req.id}:** {req.statement or req.title}",
        ]
        if task.est_coding_tokens:
            lines += ["", f"Estimated effort: ~{task.est_coding_tokens:,} coding tokens."]
        return "\n".join(lines).strip()

    def list_quality(self, project_id: str, ref: str) -> list[Ticket]:
        """The quality-engineering Task tickets of a requirement, oldest first."""
        _, req = self._host._find_requirement(project_id, ref)
        found = [
            t
            for t in self._host.tickets.list(project_id, type="task")
            if t.source.get("kind") == _QUALITY_SOURCE and t.source.get("requirement_id") == req.id
        ]
        return sorted(found, key=lambda t: t.number)

    # ---- shared ------------------------------------------------------------------------------------------
    def _llm(self, provider: str | None, model: str | None) -> StructuredLLM:
        try:
            return self._host._llm("requirements-analyst", provider, model)
        except (RuntimeError, ValueError) as exc:
            raise Unavailable(str(exc)) from exc

    @staticmethod
    def _requirement(run: AnalysisRun, req_id: str) -> BusinessRequirement:
        for req in run.requirements:
            if req.id == req_id:
                return req
        raise NotFound(f"requirement '{req_id}' not found")


__all__ = ["TaskWorkflow"]
