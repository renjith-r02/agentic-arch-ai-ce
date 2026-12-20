"""The test cases of a requirement: designing them with the test analysis agent, planning the work of automating them
(quality-engineering tickets), running them, and reading them back.

Designing and running are background jobs. The cases are saved on the requirement; how they were designed
(`TestAnalysisRecord`) is saved with the run, by requirement.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any

from .test_analysis.agent import ROLE
from .test_analysis.design import architecture_digest, basis_digest
from .test_analysis.models import TestAnalysis
from .test_analysis.render import data_csv

from .agent.llm import StructuredLLM
from .agent.models import AnalysisRun, BusinessRequirement, TestCase, now
from .config import settings
from .errors import NotFound, ServiceError, Unavailable
from .tickets import TicketError

if TYPE_CHECKING:
    from .service import AnalysisService, Job

logger = logging.getLogger(__name__)


class TestCaseWorkflow:
    """The "Create test cases" and "Run test cases" jobs of a requirement."""

    __test__ = False  # not a pytest class

    def __init__(self, host: AnalysisService) -> None:
        self._host = host

    # ---- reading -------------------------------------------------------------------------------------------
    def overview(self, project_id: str, ref: str) -> dict[str, Any]:
        """The test cases, how they were designed, whether that is out of date, and the totals of the last execution."""
        run, req = self._host._find_requirement(project_id, ref)
        record = run.test_analyses.get(req.id)
        reasons = self._stale_reasons(run, req, record) if record else []
        counts: dict[str, int] = {}
        for case in req.test_cases:
            status = case.last_result.status if case.last_result else "not_run"
            counts[status] = counts.get(status, 0) + 1
        return {
            "requirement_id": req.id,
            "external_id": req.external_id,
            "test_cases": [c.model_dump(mode="json") for c in req.test_cases],
            "analysis": record,
            "stale": bool(reasons),
            "stale_reasons": reasons,
            "results": counts,
            "execution_enabled": settings.test_execution_enabled,
        }

    @staticmethod
    def _stale_reasons(run: AnalysisRun, req: BusinessRequirement, record: dict[str, Any]) -> list[str]:
        reasons: list[str] = []
        if record.get("basis") != basis_digest(req):
            reasons.append("The requirement or its tasks changed after the test cases were designed.")
        if record.get("inputs_revision", 0) != run.inputs_for(req.id).get("revision", 0):
            reasons.append("The architect inputs changed after the test cases were designed.")
        used = record.get("architecture")  # None: designed before this was recorded
        if used is not None and used != architecture_digest(run.plans.get(req.id), run.diagrams.get(req.id)):
            reasons.append("The architecture (change plan or diagrams) changed after the test cases were designed.")
        return reasons

    def data_csv(self, project_id: str, ref: str) -> str:
        """The test data of the requirement's cases as CSV."""
        _, req = self._host._find_requirement(project_id, ref)
        return data_csv(req.test_cases)

    # ---- designing during an analysis ------------------------------------------------------------------------
    def designer(
        self, project_id: str, llm: StructuredLLM, log: Callable[[str], None]
    ) -> Callable[[BusinessRequirement], TestAnalysis]:
        """How the requirements analysis gets its test cases.

        A failure never fails the analysis: the requirement then gets one placeholder case per acceptance criterion.
        The model mapped to the agent is used, else the one of the analysis.
        """
        model = self._analysis_llm(llm, log)
        inputs = self._host.projects.architect_inputs(project_id)  # a new requirement has no inputs of its own yet

        def design(req: BusinessRequirement) -> TestAnalysis:
            agent, new_id = self._host.test_agent, self._new_id(project_id)
            try:
                return agent.design(project_id, req, model, new_id=new_id, architect_inputs=inputs, log=log)
            except Exception as exc:  # noqa: BLE001 -- boundary: an LLM failure must not lose the analysis
                logger.warning("designing the test cases of %s failed", req.id, exc_info=True)
                log(f"test cases of {req.external_id or req.id} not designed: {exc}")
                return agent.from_criteria(
                    req, new_id=new_id, warning=f"The test cases could not be designed: {exc}. Design them again."
                )

        return design

    def _analysis_llm(self, fallback: StructuredLLM, log: Callable[[str], None]) -> StructuredLLM:
        if self._host.models.assignment(ROLE) == (None, None):
            return fallback
        try:
            return self._host._llm(ROLE, None, None)
        except (RuntimeError, ValueError) as exc:
            log(f"test analysis model unavailable ({exc}); using the analysis model")
            return fallback

    def _new_id(self, project_id: str) -> Callable[[], str]:
        return lambda: self._host.projects.next_ref(project_id, "test_case")

    # ---- designing on demand ------------------------------------------------------------------------------------
    def start_design(self, project_id: str, ref: str, *, provider: str | None = None, model: str | None = None) -> Job:
        """Queue the job that designs the test cases from everything now known about the requirement and its architecture,
        and brings the quality-engineering tickets in line with them.

        Raises:
            Unavailable: No LLM is configured.
        """
        _, req = self._host._find_requirement(project_id, ref)
        try:
            llm = self._host._llm(ROLE, provider, model)
        except (RuntimeError, ValueError) as exc:
            raise Unavailable(str(exc)) from exc
        job = self._host.new_job(project_id, kind="test-cases", mode="test-cases", requirement_ref=req.id)
        return self._host.submit_job(job, self._run_design, llm, req.id)

    def _run_design(self, job: Job, llm: StructuredLLM, req_id: str) -> None:
        job.status = "running"
        try:
            run = self._host.get_run(job.project_id)
            result = self._host.test_agent.design(
                job.project_id,
                self._requirement(run, req_id),
                llm,
                new_id=self._new_id(job.project_id),
                architect_inputs=run.inputs_for(req_id),
                impact=run.impacts.get(req_id),
                plan=run.plans.get(req_id),
                diagrams=run.diagrams.get(req_id),
                log=job.progress.append,
            )
            run_id = self._save_design(job.project_id, req_id, result)
            actions: list[str] = [i.action for i in result.record.impacts]
            job.progress.append(
                ", ".join(f"{actions.count(a)} {a}" for a in ("new", "updated", "unchanged", "retired"))
            )
            job.progress += result.record.warnings
            self._sync_tickets(job, req_id, [i.id for i in result.record.impacts if i.action == "retired"])
            if req_id in run.plans:
                self._host.task_workflow.rebuild_brief(job, req_id)
            job.run_id, job.status = run_id, "succeeded"
        except Exception as exc:  # noqa: BLE001 -- process boundary: the failure is reported through the job
            logger.exception("designing the test cases of %s failed", req_id)
            job.status, job.error = "failed", f"{type(exc).__name__}: {exc}"
        finally:
            job.finished_at = now()

    def _sync_tickets(self, job: Job, req_id: str, retired: Sequence[str]) -> None:
        """The cases are already saved: a ticketing problem is reported but does not fail the job."""
        host = self._host
        try:
            with host._project_lock(job.project_id):
                req = self._requirement(host.get_run(job.project_id), req_id)
                done = host.quality_tickets.sync(job.project_id, req, retired)
        except TicketError as exc:
            logger.warning("quality-engineering tickets of %s not updated", req_id, exc_info=True)
            job.progress.append(f"quality-engineering tasks not updated: {exc}")
            return
        job.progress.append(
            f"quality-engineering tasks: {done.created} created, {done.updated} updated, {done.removed} removed"
        )

    def _save_design(self, project_id: str, req_id: str, result: TestAnalysis) -> str:
        host = self._host
        with host._project_lock(project_id):  # reload: the backlog may have changed while the LLM was working
            run = host.get_run(project_id)
            self._requirement(run, req_id).test_cases = result.cases
            run.test_analyses[req_id] = result.record.model_dump(mode="json")
            host.results.save_run(run)
            return run.run_id

    # ---- running -----------------------------------------------------------------------------------------------------
    def start_run(self, project_id: str, ref: str, case_ids: Sequence[str] | None = None) -> Job:
        """Queue the job that runs the automated tests of the cases in the project's repositories.

        Args:
            project_id: The project.
            ref: The requirement (internal or external id).
            case_ids: The cases to run; all of them when empty.

        Raises:
            ServiceError: Execution is switched off, or there is nothing to run.
        """
        _, req = self._host._find_requirement(project_id, ref)
        if not settings.test_execution_enabled:
            raise ServiceError(
                "running test cases is switched off: it executes the code of the project's repositories on the AAE server. "
                "Set RA_TEST_EXECUTION_ENABLED=true if you trust them"
            )
        known = {c.id.upper(): c.id for c in req.test_cases}
        unknown = [i for i in case_ids or [] if i.upper() not in known]
        if unknown:
            raise ServiceError(f"not test cases of {req.external_id or req.id}: {', '.join(unknown)}")
        chosen = [known[i.upper()] for i in case_ids or []] or list(known.values())
        if not chosen:
            raise ServiceError("the requirement has no test cases: design them first")
        if not self._host.repos.store.list(project_id):
            raise ServiceError("the project has no repository to run the tests in")
        job = self._host.new_job(project_id, kind="test-run", mode="test-run", requirement_ref=req.id)
        return self._host.submit_job(job, self._run_tests, req.id, list(dict.fromkeys(chosen)))

    def _run_tests(self, job: Job, req_id: str, case_ids: list[str]) -> None:
        job.status = "running"
        try:
            req = self._requirement(self._host.get_run(job.project_id), req_id)
            cases = [c for c in req.test_cases if c.id in case_ids]
            results = self._host.test_agent.execute(job.project_id, cases, log=job.progress.append)
            with self._host._project_lock(job.project_id):
                run = self._host.get_run(job.project_id)
                for case in self._requirement(run, req_id).test_cases:
                    if case.id in results and self._unchanged(case, cases):
                        case.last_result = results[case.id]
                self._host.results.save_run(run)
            job.progress += [f"{i}: {r.status}" for i, r in results.items()]
            job.result = {"results": {i: r.model_dump(mode="json") for i, r in results.items()}}
            job.run_id, job.status = run.run_id, "succeeded"
        except Exception as exc:  # noqa: BLE001 -- process boundary: the failure is reported through the job
            logger.exception("running the test cases of %s failed", req_id)
            job.status, job.error = "failed", f"{type(exc).__name__}: {exc}"
        finally:
            job.finished_at = now()

    @staticmethod
    def _unchanged(case: TestCase, executed: Sequence[TestCase]) -> bool:
        """A case that was redesigned while its tests were running does not get their result."""
        before = next(c for c in executed if c.id == case.id)
        return case.model_dump(exclude={"last_result"}) == before.model_dump(exclude={"last_result"})

    @staticmethod
    def _requirement(run: AnalysisRun, req_id: str) -> BusinessRequirement:
        for req in run.requirements:
            if req.id == req_id:
                return req
        raise NotFound(f"requirement '{req_id}' not found")


__all__ = ["TestCaseWorkflow"]
