"""The "Analyze" of a Task or Bug ticket: what implementing it would change, saved on the ticket.

The analysis used to live only in the browser, so a refresh lost it. It is now stored with the ticket and
returned with it, which also lets coding agents read it through the API and MCP.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from .agent.llm import StructuredLLM
from .agent.models import now
from .architect_inputs import merge_inputs
from .errors import NotFound, ServiceError, Unavailable
from .repository_analysis.change_plan import to_markdown
from .tickets import Ticket

if TYPE_CHECKING:
    from .service import AnalysisService, Job

logger = logging.getLogger(__name__)

ANALYSABLE_TYPES = ("task", "bug")


class TicketAnalysisWorkflow:
    """Runs the analysis of a ticket as a background job and saves the result on the ticket."""

    def __init__(self, host: AnalysisService) -> None:
        self._host = host

    def start(
        self, project_id: str, key: str, *, provider: str | None = None, model: str | None = None
    ) -> Job:
        """Queue the analysis of a ticket.

        Raises:
            NotFound: The ticket does not exist.
            ServiceError: The ticket is not a Task or a Bug.
            Unavailable: No LLM is configured.
        """
        self._host.project(project_id)
        ticket = self._host.tickets.get(project_id, key)
        if ticket.type not in ANALYSABLE_TYPES:
            raise ServiceError("only Task and Bug tickets can be analyzed")
        try:
            llm = self._host._llm("impact-analyst", provider, model)
        except (RuntimeError, ValueError) as exc:
            raise Unavailable(str(exc)) from exc
        job = self._host.new_job(project_id, kind="ticket-analysis", mode="ticket-analysis")
        return self._host.submit_job(job, self._run, llm, ticket.key)

    def _run(self, job: Job, llm: StructuredLLM, key: str) -> None:
        job.status = "running"
        try:
            ticket = self._host.tickets.get(job.project_id, key)
            inputs = self._architect_inputs(job.project_id, ticket)
            plan = self._host.changes.analyze(
                job.project_id,
                ticket.title,
                ticket.description or ticket.title,
                external_id=ticket.key,
                llm=llm,
                log=job.progress.append,
                architect_inputs=inputs,
            )
            analysis = {
                "plan": plan.model_dump(mode="json"),
                "markdown": to_markdown(plan),
                "generated_at": now(),
                "model": llm.model,
                "source": plan.source,
            }
            if plan.source != "llm" and ticket.analysis.get("source") == "llm":
                reason = "; ".join(plan.warnings) or "the LLM did not answer"
                raise ServiceError(
                    f"the LLM analysis failed, so the previous analysis was kept ({reason})"
                )
            self._host.tickets.set_analysis(job.project_id, key, analysis)
            job.progress.append("analysis saved on the ticket")
            job.result = {"plan": analysis["plan"], "markdown": analysis["markdown"]}
            job.status = "succeeded"
        except Exception as exc:  # noqa: BLE001 -- process boundary: the failure is reported through the job
            logger.exception("analyzing ticket %s failed", key)
            job.status, job.error = "failed", f"{type(exc).__name__}: {exc}"
        finally:
            job.finished_at = now()

    def _architect_inputs(self, project_id: str, ticket: Ticket) -> dict[str, Any]:
        """The architect inputs that apply: the project's defaults, completed by the ticket's requirement's own."""
        project = self._host.projects.architect_inputs(project_id)
        requirement_id = ticket.source.get("requirement_id")
        if not requirement_id:
            return merge_inputs(project, None)
        try:
            return self._host.get_run(project_id).inputs_for(str(requirement_id))
        except NotFound:  # no analysis run yet
            return merge_inputs(project, None)


__all__ = ["TicketAnalysisWorkflow"]
