"""Application service shared by the API and MCP layers: project-scoped analysis runs with async jobs."""
from __future__ import annotations

import hashlib
import re
import shutil
import threading
import uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from pydantic import BaseModel, Field

from .agent.analyzer import RequirementsAnalysisAgent
from .agent.io import to_csv, to_json, to_markdown
from .agent.llm import StructuredLLM, make_llm
from .agent.models import AnalysisRun, BusinessRequirement, Level, now
from .agent.result_store import ResultStore
from .knowledge_store import KnowledgeStore, make_client
from .projects import Project, ProjectStore
from .requirement_status import delivery as delivery_of, suggest as suggest_status
from .repository_analysis.agent import RepositoryAnalysisAgent
from .repository_analysis.change_plan import to_markdown as plan_markdown
from .repository_analysis.matching import MatchError
from .repository_analysis.purpose_index import ClassPurposeIndex
from .test_analysis.agent import TestAnalysisAgent
from .test_analysis.render import case_content, case_lines
from .briefs import BriefRecord, BriefStore, build_content, content_hash, current_revisions, render_markdown, render_prompt, standards_for, MAX_SNIPPETS, MAX_SNIPPET_CHARS
from .attachments import AGENT_MAX_DIMENSION, Attachment, AttachmentError, AttachmentNotFound, AttachmentStore, for_agent
from .architecture import ViewRecord, ViewStore, compose
from .diagrams import DiagramGenerator
from .embeddings import LazyEmbedder, configure_embeddings
from .model_settings import ModelSettings
from .repos.code_index import CodeIndex
from .config import settings
from .repos.service import RepositoryService, RepoError, RepoUnavailable, fingerprint
from .repos.store import Repository, slug
from .standards import StandardNotFound, StandardsStore
from .tickets import LINK_TYPES, PRIORITIES, STATUS_LABELS, STATUSES, TRANSITIONS, TYPES, Ticket, TicketStore
from .architect_inputs import architect_text, clean_stacks
from .errors import Conflict, NotFound, ServiceError, Unavailable  # noqa: F401 -- re-exported: the API imports them from here
from .tags import task_layer_tags
from .task_workflow import TaskWorkflow
from .test_case_workflow import TestCaseWorkflow
from .ticket_analysis import TicketAnalysisWorkflow
from .coding_agents import CodingAgents
from .quality_tickets import QualityTickets
from .requirement_import import ImportFormat, RequirementImport, carry_over
from .requirement_work import RequirementWork





class Job(BaseModel):
    id: str
    project_id: str
    status: str = "queued"  # queued | running | succeeded | failed
    created_at: str = Field(default_factory=now)
    finished_at: str | None = None
    progress: list[str] = Field(default_factory=list)
    run_id: str | None = None
    error: str | None = None
    mode: str = "document"
    kind: str = "analysis"  # analysis | scan | impact | change-plan | diagram | architecture | purposes | tasks | test-cases | test-run | import
    repository_id: str | None = None
    analyze_impact: bool = False
    requirement_ref: str | None = None
    result: dict | None = None  # kind=change-plan: {plan, markdown}


class AnalysisService:
    def __init__(self, *, knowledge: KnowledgeStore | None = None, results: ResultStore | None = None,
                 projects: ProjectStore | None = None, standards: StandardsStore | None = None, repos: RepositoryService | None = None,
                 briefs: BriefStore | None = None, tickets: TicketStore | None = None, models: ModelSettings | None = None, attachments: AttachmentStore | None = None, views: ViewStore | None = None, code_index: CodeIndex | None = None, purposes: ClassPurposeIndex | None = None, llm_factory: Callable[..., StructuredLLM] | None = None,
                 workers: int = 2):
        self.models = models or ModelSettings()
        self.attachments = attachments or AttachmentStore()
        client = None
        if knowledge is None or results is None:  # real wiring: the embedding model chosen in Settings applies
            configure_embeddings(self.models.embedding(), self.models.key_for)
            client = make_client()
        self.kb = knowledge or KnowledgeStore(client)
        self.results = results or ResultStore(client)
        self.projects = projects or ProjectStore()
        self.standards = standards or StandardsStore(default_documents=settings.standards_dir)
        if repos is None:  # real wiring: scans also index the code into Qdrant for semantic impact analysis
            code_index = code_index or CodeIndex(client or make_client(), LazyEmbedder())
            purposes = purposes or ClassPurposeIndex(client or make_client(), LazyEmbedder())
            repos = RepositoryService(self.projects, code_index=code_index, purposes=purposes)
        self.repos = repos
        self.code_index = code_index or repos.code_index
        self.purposes = purposes or repos.purposes
        # the repository analysis agent (its own module): class purposes, requirement <-> class matching, impact, change plans
        self.repo_agent = RepositoryAnalysisAgent(self.repos, self.results, self.standards, self.code_index, self.purposes)
        self.impact, self.changes = self.repo_agent.impact, self.repo_agent.changes
        # the test analysis agent (its own module): test-case design, impact on existing cases, test data, execution
        self.test_agent = TestAnalysisAgent(self.kb, self.standards, self.repos.store)
        self.diagram_generator = DiagramGenerator()
        self.briefs = briefs or BriefStore()
        self.views = views or ViewStore()
        self.tickets = tickets or TicketStore()
        self._llm_factory = llm_factory or self._default_llm
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="analysis")
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._project_locks: dict[str, threading.Lock] = {}
        self.task_workflow = TaskWorkflow(self)
        self.quality_tickets = QualityTickets(self)
        self.test_case_workflow = TestCaseWorkflow(self)
        self.ticket_analysis = TicketAnalysisWorkflow(self)
        self.coding_agents = CodingAgents(self)
        self.requirement_work = RequirementWork(self)
        self.requirement_import = RequirementImport(self)

    # ---- LLM selection (Settings: keys, default model, per-agent mapping) ------------------------------------------
    def _default_llm(self, provider: str | None = None, model: str | None = None) -> StructuredLLM:
        return make_llm(provider, model, key_for=self.models.key_for, default=self.models.default(), model_for=self.models.inference_model)

    def _llm(self, role: str, provider: str | None, model: str | None) -> StructuredLLM:
        """The model for an agent role: an explicit provider/model wins, else the admin's mapping for the role, else the default."""
        if provider is None and model is None:
            provider, model = self.models.assignment(role)
        return self._llm_factory(provider, model)

    def _diagram_llm(self, fallback: StructuredLLM, log: Callable[[str], None]) -> StructuredLLM:
        """Diagrams may use their own model (Architecture Agent mapping); otherwise they share the analysis model."""
        if self.models.assignment("architecture-agent") == (None, None):
            return fallback
        try:
            return self._llm("architecture-agent", None, None)
        except Exception as e:
            log(f"architecture model unavailable ({e}); using the analysis model")
            return fallback

    # ---- projects ---------------------------------------------------------------------
    def project(self, project_id: str) -> Project:
        p = self.projects.get(project_id)
        if p is None:
            raise NotFound(f"project '{project_id}' not found")
        return p

    # ---- analysis ---------------------------------------------------------------------
    def _check_ready(self) -> None:
        try:
            ready = self.kb.client.collection_exists(self.kb.collection) and self.kb.count() > 0
        except Exception as e:  # Qdrant down
            raise Unavailable(f"Qdrant is not reachable: {e}") from e
        if not ready:
            raise Unavailable("knowledge base is empty - run `aae ingest` first")

    def start_analysis(self, project_id: str, *, text: str | None = None,
                       requirements: list[BusinessRequirement] | None = None, mode: str = "document",
                       name: str | None = None, provider: str | None = None, model: str | None = None) -> Job:
        """Validate, then run the analysis in the background; poll with `get_job`."""
        self.project(project_id)
        if mode not in ("document", "list"):
            raise ServiceError("mode must be 'document' (extract requirements from the text) or 'list'")
        if mode == "document" and not (text and text.strip()):
            raise ServiceError("text is required in document mode")
        if mode == "list" and not requirements:
            raise ServiceError("requirements are required in list mode")
        if requirements and len({r.id for r in requirements}) != len(requirements):
            raise ServiceError("duplicate requirement ids")
        self._check_ready()
        try:
            llm = self._llm("requirements-analyst", provider, model)
        except (RuntimeError, ValueError) as e:
            raise Unavailable(str(e)) from e
        job = Job(id=uuid.uuid4().hex[:12], project_id=project_id, mode=mode)
        with self._lock:
            self._jobs[job.id] = job
        self._pool.submit(self._execute, job, llm, text, requirements, name)
        return job

    # the analyzer's id kinds -> internal id kinds: REQ-<acronym>-01, TSK-<acronym>-01, TC-<acronym>-01
    REF_KINDS = {"BR": "requirement", "TSK": "task", "TC": "test_case"}

    def _agent(self, job: Job, llm: StructuredLLM) -> RequirementsAnalysisAgent:
        return RequirementsAnalysisAgent(llm, self.kb, progress=job.progress.append,
                                         new_id=lambda kind: self.projects.next_ref(job.project_id, self.REF_KINDS[kind]),
                                         design_tests=self.test_case_workflow.designer(job.project_id, llm, job.progress.append))

    def new_job(self, project_id: str, **fields: object) -> Job:
        """A queued job (not yet running) for a project; `submit_job` registers and starts it."""
        return Job(id=uuid.uuid4().hex[:12], project_id=project_id, **fields)

    def submit_job(self, job: Job, fn: Callable[..., None], *args: object) -> Job:
        """Register `job` (so it can be polled with `get_job`) and run `fn(job, *args)` on the worker pool."""
        with self._lock:
            self._jobs[job.id] = job
        self._pool.submit(fn, job, *args)
        return job

    def start_generate_tasks(self, project_id: str, ref: str, provider: str | None = None, model: str | None = None) -> Job:
        """Write the implementation tasks of a requirement from its architecture (inputs, change plan, diagrams); poll the job."""
        return self.task_workflow.start_generate(project_id, ref, provider=provider, model=model)

    def test_case_overview(self, project_id: str, ref: str) -> dict:
        """The test cases of a requirement with their last results, how they were designed and whether that is out of date."""
        return self.test_case_workflow.overview(project_id, ref)

    def test_data_csv(self, project_id: str, ref: str) -> str:
        """The test data of a requirement's test cases as CSV."""
        return self.test_case_workflow.data_csv(project_id, ref)

    def start_design_test_cases(self, project_id: str, ref: str, provider: str | None = None, model: str | None = None) -> Job:
        """(Re)design the test cases of a requirement from its requirement and architecture inputs, and bring its quality-engineering tickets in line; poll the job."""
        return self.test_case_workflow.start_design(project_id, ref, provider=provider, model=model)

    def start_run_test_cases(self, project_id: str, ref: str, case_ids: list[str] | None = None) -> Job:
        """Run the automated tests that carry the test-case ids in the project's repositories (needs RA_TEST_EXECUTION_ENABLED); poll the job."""
        return self.test_case_workflow.start_run(project_id, ref, case_ids)

    def start_ticket_analysis(self, project_id: str, key: str, provider: str | None = None, model: str | None = None) -> Job:
        """Analyze a Task or Bug ticket (what implementing it would change) and SAVE the result on the ticket; poll the job."""
        return self.ticket_analysis.start(project_id, key, provider=provider, model=model)

    def assign_requirement(self, project_id: str, ref: str, assignee: str | None, assignee_type: str | None = None) -> BusinessRequirement:
        """Assign a requirement to a person or coding agent (empty = nobody). An agent then works all its tasks."""
        return self.requirement_work.assign(project_id, ref, assignee, assignee_type)

    def requirement_work_package(self, project_id: str, ref: str) -> dict:
        """The requirement, its task and quality tickets, test cases, progress and the steps to follow."""
        return self.requirement_work.overview(project_id, ref)

    def complete_requirement_tasks(self, project_id: str, ref: str, keys: list[str], by: str = "human", comment: str = "") -> dict:
        """Mark finished tasks of a requirement as done; `requirement_ready` says when every task is done."""
        return self.requirement_work.complete(project_id, ref, keys, by, comment)

    def agent_work(self, project_id: str, agent: str, include_done: bool = False) -> list[dict]:
        """The tickets an agent works: assigned to it, plus the tasks of the requirements assigned to it."""
        return self.requirement_work.agent_queue(project_id, agent, include_done=include_done)

    def agent_requirements(self, project_id: str, agent: str) -> list[dict]:
        """The requirements assigned to a coding agent, each with its progress."""
        return [{"id": r.id, "external_id": r.external_id, "title": r.title, "status": r.status, "progress": self.requirement_work.progress(project_id, r.id)}
                for r in self.requirement_work.assigned_requirements(project_id, agent)]

    def project_coding_agents(self, project_id: str) -> dict:
        """The coding agents and whether the project supports each (all enabled ones until the project chooses)."""
        return self.coding_agents.overview(project_id)

    def set_project_coding_agents(self, project_id: str, agent_ids: list[str] | None, by: str = "human") -> dict:
        """Choose the coding agents a project supports (None = every enabled coding agent again)."""
        return self.coding_agents.set_supported(project_id, agent_ids, by)

    def agent_setup(self, project_id: str, client: str, *, repository_id: str | None = None, transport: str = "http", mcp_url: str | None = None,
                    mcp_dir: str | None = None) -> dict:
        """The files a developer copies into a repository (instruction file + MCP configuration) so a coding tool works with AAE on this project."""
        return self.coding_agents.setup_files(project_id, client, repository_id=repository_id, transport=transport, mcp_url=mcp_url, mcp_dir=mcp_dir)

    def list_quality_tasks(self, project_id: str, ref: str) -> list[Ticket]:
        """The quality-engineering Task tickets of a requirement."""
        _, br = self._find_requirement(project_id, ref)
        return self.quality_tickets.of_requirement(project_id, br.id)

    def _project_lock(self, project_id: str) -> threading.Lock:
        with self._lock:
            return self._project_locks.setdefault(project_id, threading.Lock())

    def _latest_run(self, project_id: str) -> AnalysisRun | None:
        return self.results.load_run("latest", project_id) if self.results.list_runs(project_id) else None

    def add_requirement(self, project_id: str, *, title: str, description: str = "", external_id: str | None = None,
                        stakeholder: str | None = None, provider: str | None = None, model: str | None = None,
                        analyze_impact: bool = True) -> Job:
        """Analyse ONE requirement and add it to the project's current backlog (a new backlog if there is none).
        `external_id` is your own reference (e.g. JIRA-123); the system assigns the internal ids."""
        self.project(project_id)
        title, external_id = title.strip(), (external_id or "").strip() or None
        if not title:
            raise ServiceError("title is required")
        run = self._latest_run(project_id)
        if external_id and run and external_id.lower() in {(r.external_id or "").lower() for r in run.requirements}:
            raise Conflict(f"external id '{external_id}' already exists in this project's backlog")
        self._check_ready()
        try:
            llm = self._llm("requirements-analyst", provider, model)
        except (RuntimeError, ValueError) as e:
            raise Unavailable(str(e)) from e
        job = Job(id=uuid.uuid4().hex[:12], project_id=project_id, mode="add", analyze_impact=analyze_impact)
        with self._lock:
            self._jobs[job.id] = job
        req = BusinessRequirement(id="", external_id=external_id, title=title[:200], description=description.strip() or title,
                                  stakeholder=(stakeholder or "").strip() or None)
        self._pool.submit(self._execute, job, llm, None, [req], None)
        return job

    def import_requirements(self, project_id: str, text: str, fmt: ImportFormat = "document", by: str = "human") -> Job:
        """Import requirements that are already implemented: they join the backlog with the status Implemented and are not analysed; poll the job.
        `fmt`: json, csv or lines (one per line) are read without an LLM; document takes one LLM call. Ones the backlog already has are skipped."""
        return self.requirement_import.start(project_id, text, fmt, by=by)

    def _impact_safe(self, job: Job, llm: StructuredLLM, br, architect_inputs: dict | None = None):
        """Impact analysis must never fail the requirement it belongs to. The architect's inputs, if any, steer it."""
        from .agent.models import ImpactAnalysis

        try:
            return self.impact.analyze(job.project_id, br, llm, log=job.progress.append, architect_inputs=architect_inputs)
        except Exception as e:
            job.progress.append(f"impact analysis failed: {e}")
            return ImpactAnalysis(requirement_id=br.id, requirement_external_id=br.external_id, warnings=[f"Impact analysis failed: {e}"])

    # ---- impact analysis on demand --------------------------------------------------------------
    def _find_requirement(self, project_id: str, ref: str):
        """Resolve a requirement reference (internal or external id) -> (run, requirement)."""
        run = self.get_run(project_id)
        low = ref.lower()
        br = next((r for r in run.requirements if r.id.lower() == low or (r.external_id or "").lower() == low), None)
        if br is None:
            raise NotFound(f"requirement '{ref}' not found")
        return run, br

    def get_impact(self, project_id: str, ref: str):
        run, br = self._find_requirement(project_id, ref)
        return run.impacts.get(br.id)

    def start_impact(self, project_id: str, ref: str, provider: str | None = None, model: str | None = None) -> Job:
        """(Re)run the impact analysis of a requirement; poll the job."""
        run, br = self._find_requirement(project_id, ref)
        self._check_ready()
        try:
            llm = self._llm("impact-analyst", provider, model)
        except (RuntimeError, ValueError) as e:
            raise Unavailable(str(e)) from e
        job = Job(id=uuid.uuid4().hex[:12], project_id=project_id, kind="impact", mode="impact", requirement_ref=br.id)
        with self._lock:
            self._jobs[job.id] = job
        self._pool.submit(self._execute_impact, job, llm, br.id)
        return job

    def _execute_impact(self, job: Job, llm: StructuredLLM, br_id: str) -> None:
        job.status = "running"
        try:
            with self._project_lock(job.project_id):
                run = self.get_run(job.project_id)
                br = next(r for r in run.requirements if r.id == br_id)
                run.impacts[br_id] = self._impact_safe(job, llm, br, run.inputs_for(br_id))
                self.results.save_run(run)
            job.run_id, job.status = run.run_id, "succeeded"
        except Exception as e:
            job.status, job.error = "failed", f"{type(e).__name__}: {e}"
        finally:
            job.finished_at = now()

    def analyze_changes(self, project_id: str, *, title: str, description: str = "", external_id: str | None = None, stakeholder: str | None = None,
                        provider: str | None = None, model: str | None = None) -> Job:
        """'Just analyze': a detailed description of the changes needed to implement a candidate requirement, WITHOUT adding it to the
        backlog. Uses the requirements index (Qdrant), the code index (Qdrant), the code graph (FalkorDB) and the project's standards.
        The result is on the job (`job.result` = {plan, markdown}); nothing is saved."""
        self.project(project_id)
        title = title.strip()
        if not title:
            raise ServiceError("title is required")
        try:
            llm = self._llm("impact-analyst", provider, model)
        except (RuntimeError, ValueError) as e:
            raise Unavailable(str(e)) from e
        job = Job(id=uuid.uuid4().hex[:12], project_id=project_id, kind="change-plan", mode="change-plan")
        with self._lock:
            self._jobs[job.id] = job
        self._pool.submit(self._execute_plan, job, llm, title, description.strip() or title, (external_id or "").strip() or None, (stakeholder or "").strip() or None)
        return job

    # ---- change plan of a requirement that is already in the backlog (saved against the project) ------------
    def get_plan(self, project_id: str, ref: str) -> dict | None:
        """The saved change plan of a requirement (internal or external id): {plan, markdown} or None."""
        from .repository_analysis.change_plan import ChangePlan

        run, br = self._find_requirement(project_id, ref)
        saved = run.plans.get(br.id)
        if not saved:
            return None
        # a plan written before the architect inputs last changed did not take them into account
        stale = saved.get("inputs_revision", 0) != run.inputs_for(br.id).get("revision", 0)
        return {"plan": saved, "markdown": plan_markdown(ChangePlan.model_validate(saved)), "stale": stale,
                "stale_reasons": ["The architect inputs changed after this plan was written. Re-analyze to apply them."] if stale else []}

    def start_requirement_plan(self, project_id: str, ref: str, provider: str | None = None, model: str | None = None) -> Job:
        """Analyze an existing requirement (code index + graph + requirements index + standards) and SAVE the plan against the project."""
        run, br = self._find_requirement(project_id, ref)
        try:
            llm = self._llm("impact-analyst", provider, model)
        except (RuntimeError, ValueError) as e:
            raise Unavailable(str(e)) from e
        job = Job(id=uuid.uuid4().hex[:12], project_id=project_id, kind="change-plan", mode="change-plan", requirement_ref=br.id)
        with self._lock:
            self._jobs[job.id] = job
        self._pool.submit(self._execute_requirement_plan, job, llm, br.id)
        return job

    def _execute_requirement_plan(self, job: Job, llm: StructuredLLM, br_id: str) -> None:
        job.status = "running"
        try:
            run = self.get_run(job.project_id)
            br = next(r for r in run.requirements if r.id == br_id)
            inputs = run.inputs_for(br_id)
            if architect_text(inputs):
                job.progress.append("using the architect inputs")
            plan = self.changes.analyze(job.project_id, br.title, br.description or br.title, external_id=br.external_id, stakeholder=br.stakeholder, llm=llm,
                                        log=job.progress.append, existing=br, exclude_requirement_ids={br.id}, architect_inputs=inputs)
            with self._project_lock(job.project_id):  # reload: the backlog may have changed (human edits) while the LLM was working
                run = self.get_run(job.project_id)
                # revision: detects stale diagrams; inputs_revision: the architect inputs this plan was written with
                run.plans[br_id] = {**plan.model_dump(mode="json"), "revision": uuid.uuid4().hex[:10], "inputs_revision": inputs.get("revision", 0)}
                self.results.save_run(run)
            job.progress.append("saved against the project")
            try:  # the architecture diagrams follow every analysis (never fails the plan itself)
                self._generate_diagrams(job, self._diagram_llm(llm, job.progress.append), br_id)
            except Exception as e:
                job.progress.append(f"diagram generation failed: {e}")
            try:  # ... and everything is saved as a new implementation brief version for code generation
                rec, created = self.build_brief(job.project_id, br_id, by="analysis", log=job.progress.append)
                job.progress.append(f"implementation brief v{rec.version} {'saved' if created else 'unchanged'}")
            except Exception as e:
                job.progress.append(f"implementation brief not saved: {e}")
            job.result = {"plan": plan.model_dump(mode="json"), "markdown": plan_markdown(plan)}
            job.run_id, job.status = run.run_id, "succeeded"
        except Exception as e:
            job.status, job.error = "failed", f"{type(e).__name__}: {e}"
        finally:
            job.finished_at = now()

    # ---- architect inputs and architecture diagrams (Mermaid) ---------------------------------------------
    def get_architect_inputs(self, project_id: str, ref: str) -> dict:
        run, br = self._find_requirement(project_id, ref)
        own = run.architect_inputs.get(br.id) or {"decisions": "", "constraints": "", "rationale": "", "stacks": [], "updated_at": None, "updated_by": None, "revision": 0}
        return {**own, "project": self.projects.architect_inputs(project_id)}  # the project's defaults fill what the requirement leaves empty

    def get_project_architect_inputs(self, project_id: str) -> dict:
        """The project's default architect inputs, shared by all its requirements (all empty when none were saved)."""
        self.project(project_id)
        return self.projects.architect_inputs(project_id) or {"decisions": "", "constraints": "", "rationale": "", "stacks": [], "updated_at": None, "updated_by": None, "revision": 0}

    def save_project_architect_inputs(self, project_id: str, *, decisions: str = "", constraints: str = "", rationale: str = "", stacks: list[str] | None = None,
                                      by: str = "human") -> dict:
        """Save the architect inputs once for the whole project: every requirement uses them for the fields it leaves empty (and adds their stacks).
        Saving replaces the previous defaults and marks the plans, diagrams and briefs that were built with the old ones as out of date."""
        self.project(project_id)
        return self.projects.save_architect_inputs(project_id, decisions=decisions.strip(), constraints=constraints.strip(), rationale=rationale.strip(),
                                                   stacks=clean_stacks(stacks), by=by)

    def save_architect_inputs(self, project_id: str, ref: str, *, decisions: str = "", constraints: str = "", rationale: str = "", by: str = "human",
                              stacks: list[str] | None = None) -> dict:
        """Architect inputs steer the diagrams; saving them marks existing diagrams as out of date (regenerate to apply). `stacks` are the coding
        standard stacks (e.g. "Spring Boot") whose standards go into the implementation brief; None keeps the ones already saved."""
        with self._project_lock(project_id):
            run, br = self._find_requirement(project_id, ref)
            old = run.architect_inputs.get(br.id) or {}
            if stacks is None:
                stacks = old.get("stacks", [])
            stacks = list({x.strip().lower(): x.strip() for x in stacks if x and x.strip()}.values())[:20]
            run.architect_inputs[br.id] = {"decisions": decisions.strip(), "constraints": constraints.strip(), "rationale": rationale.strip(), "stacks": stacks,
                                           "updated_at": now(), "updated_by": by, "revision": old.get("revision", 0) + 1}
            self.results.save_run(run)
            return run.architect_inputs[br.id]

    def get_diagrams(self, project_id: str, ref: str) -> dict:
        """{items, generated_at, source, warnings, stale, stale_reasons, plan_available}; `stale` when the plan or architect inputs changed since."""
        run, br = self._find_requirement(project_id, ref)
        return self._diagram_view(run, br.id)

    @staticmethod
    def _diagram_view(run: AnalysisRun, br_id: str) -> dict:
        d, plan, inputs = run.diagrams.get(br_id), run.plans.get(br_id), run.inputs_for(br_id) or None
        reasons: list[str] = []
        if d:
            if (plan or {}).get("revision") != d["based_on"].get("plan_revision"):
                reasons.append("The change plan was updated after these diagrams were generated.")
            if (inputs or {}).get("revision") != d["based_on"].get("inputs_revision"):
                reasons.append("The architect inputs changed after these diagrams were generated.")
        return {"items": (d or {}).get("items", []), "generated_at": (d or {}).get("generated_at"), "source": (d or {}).get("source"), "warnings": (d or {}).get("warnings", []),
                "stale": bool(reasons), "stale_reasons": reasons, "plan_available": plan is not None}

    def list_project_diagrams(self, project_id: str) -> list[dict]:
        """Every requirement of the project that has diagrams (for the project-level Architecture view)."""
        self.project(project_id)
        if not self.results.list_runs(project_id):
            return []
        run = self.get_run(project_id)
        out = []
        for br in run.requirements:
            if br.id in run.diagrams:
                out.append({"requirement": {"id": br.id, "external_id": br.external_id, "title": br.title}, **self._diagram_view(run, br.id)})
        return out

    @staticmethod
    def _requirement_brief(br) -> str:
        """The requirement as the diagrams should see it: its description, refined statement, tasks and acceptance criteria."""
        parts = [br.description or br.title]
        if br.statement and br.statement.strip() not in parts[0]:
            parts.append(f"Statement: {br.statement.strip()}")
        if br.tasks:
            parts.append("Tasks:\n" + "\n".join(f"- {t.title}: {t.description}" for t in br.tasks))
        if br.acceptance_criteria:
            parts.append("Acceptance criteria:\n" + "\n".join(f"- {c}" for c in br.acceptance_criteria))
        return "\n\n".join(parts)

    def _generate_diagrams(self, job: Job, llm: StructuredLLM, br_id: str) -> None:
        """Generate and save the diagrams of a requirement from its saved plan + architect inputs."""
        run = self.get_run(job.project_id)
        br = next(r for r in run.requirements if r.id == br_id)
        plan, inputs = run.plans.get(br_id), run.inputs_for(br_id)
        if plan is None:
            raise ServiceError("analyze the requirement first: the diagrams are generated from its change plan")
        items, source, warnings = self.diagram_generator.generate(br.title, br.external_id, self._requirement_brief(br), plan, inputs, llm, log=job.progress.append)
        with self._project_lock(job.project_id):
            run = self.get_run(job.project_id)
            run.diagrams[br_id] = {"items": items, "generated_at": now(), "source": source, "warnings": warnings,
                                   "based_on": {"plan_revision": plan.get("revision"), "inputs_revision": inputs.get("revision")}}
            self.results.save_run(run)
        job.progress.append(f"saved {len(items)} architecture diagram(s)")

    def start_diagrams(self, project_id: str, ref: str, provider: str | None = None, model: str | None = None) -> Job:
        """(Re)generate the diagrams from the saved change plan and the current architect inputs; poll the job."""
        run, br = self._find_requirement(project_id, ref)
        if br.id not in run.plans:
            raise ServiceError("analyze the requirement first: the diagrams are generated from its change plan")
        try:
            llm = self._llm("architecture-agent", provider, model)
        except (RuntimeError, ValueError) as e:
            raise Unavailable(str(e)) from e
        job = Job(id=uuid.uuid4().hex[:12], project_id=project_id, kind="diagram", mode="diagram", requirement_ref=br.id)
        with self._lock:
            self._jobs[job.id] = job
        self._pool.submit(self._execute_diagrams, job, llm, br.id)
        return job

    def _execute_diagrams(self, job: Job, llm: StructuredLLM, br_id: str) -> None:
        job.status = "running"
        try:
            self._generate_diagrams(job, llm, br_id)
            job.status = "succeeded"
        except Exception as e:
            job.status, job.error = "failed", f"{type(e).__name__}: {e}"
        finally:
            job.finished_at = now()

    # ---- combined architecture views: the diagrams of several requirements merged into one picture ---------------------
    @staticmethod
    def _diagram_rev(d: dict) -> str:
        """Changes on every (re)generation: the diagram ids are fresh uuids (timestamps only have second resolution)."""
        return ",".join(i["id"] for i in d["items"])

    def _view_dict(self, rec: ViewRecord, run: AnalysisRun | None) -> dict:
        ids = list(rec.based_on)
        reasons: list[str] = []
        if run is not None:
            by_id = {r.id: r for r in run.requirements}
            for rid, stamp in rec.based_on.items():
                label = by_id[rid].external_id or rid if rid in by_id else rid
                d = run.diagrams.get(rid)
                if rid not in by_id or d is None:
                    reasons.append(f"{label} no longer has diagrams.")
                elif self._diagram_rev(d) != stamp:
                    reasons.append(f"The diagrams of {label} changed after this view was combined.")
            if rec.scope.get("all"):
                new = [r.external_id or r.id for r in run.requirements if r.id in run.diagrams and r.id not in ids]
                if new:
                    reasons.append(f"{', '.join(new)} gained diagrams after this view was combined.")
        return {**rec.model_dump(), "requirement_ids": ids, "stale": bool(reasons), "stale_reasons": reasons}

    def list_architecture_views(self, project_id: str) -> list[dict]:
        self.project(project_id)
        run = self.get_run(project_id) if self.results.list_runs(project_id) else None
        return [self._view_dict(v, run) for v in self.views.list(project_id)]

    def get_architecture_view(self, project_id: str, view_id: int) -> dict:
        self.project(project_id)
        rec = self.views.get(project_id, view_id)
        if rec is None:
            raise NotFound(f"architecture view {view_id} not found")
        return self._view_dict(rec, self.get_run(project_id) if self.results.list_runs(project_id) else None)

    def delete_architecture_view(self, project_id: str, view_id: int) -> None:
        self.project(project_id)
        if not self.views.delete(project_id, view_id):
            raise NotFound(f"architecture view {view_id} not found")

    def start_combine_diagrams(self, project_id: str, requirement_ids: list[str] | None = None, name: str | None = None, use_llm: bool = False,
                               provider: str | None = None, model: str | None = None, by: str = "human") -> Job:
        """Combine the saved diagrams of the given requirements (all that have diagrams when none given) into one saved architecture view.
        Merging is deterministic; `use_llm` adds a consolidated, layered version. Saving under an existing name updates that view."""
        self.project(project_id)
        run = self.get_run(project_id) if self.results.list_runs(project_id) else None
        if run is None:
            raise ServiceError("no requirements analysed yet")
        chosen = [self._find_requirement(project_id, r)[1] for r in requirement_ids] if requirement_ids else [r for r in run.requirements if r.id in run.diagrams]
        chosen = [b for i, b in enumerate(chosen) if b not in chosen[:i]]
        missing = [b.external_id or b.id for b in chosen if b.id not in run.diagrams]
        if missing:
            raise ServiceError(f"no diagrams yet for: {', '.join(missing)}; generate them first")
        if not chosen:
            raise ServiceError("no requirement has architecture diagrams yet")
        llm = None
        if use_llm:
            try:
                llm = self._llm("architecture-agent", provider, model)
            except (RuntimeError, ValueError) as e:
                raise Unavailable(str(e)) from e
        job = Job(id=uuid.uuid4().hex[:12], project_id=project_id, kind="architecture", mode="architecture")
        with self._lock:
            self._jobs[job.id] = job
        self._pool.submit(self._execute_combine, job, [b.id for b in chosen], bool(requirement_ids), (name or "").strip(), llm, by)
        return job

    def _execute_combine(self, job: Job, ids: list[str], selected: bool, name: str, llm: StructuredLLM | None, by: str) -> None:
        job.status = "running"
        try:
            run = self.get_run(job.project_id)
            by_id = {r.id: r for r in run.requirements}
            labels = [by_id[i].external_id or i for i in ids]
            reqs = [{"label": by_id[i].external_id or i, "diagrams": run.diagrams[i]["items"]} for i in ids]
            context = "\n".join(f"- {by_id[i].external_id or i}: {by_id[i].title}" for i in ids)
            job.progress.append(f"combining the diagrams of {len(ids)} requirement(s)")
            items, source, warnings = compose(reqs, llm, log=job.progress.append, context=context)
            if not items:
                raise ServiceError(warnings[0] if warnings else "nothing to combine")
            name = name or ("Selected: " + ", ".join(labels[:4]) + ("…" if len(labels) > 4 else "") if selected else "Whole project")
            based_on = {i: self._diagram_rev(run.diagrams[i]) for i in ids}
            with self._project_lock(job.project_id):
                old = self.views.by_name(job.project_id, name)
                rec = self.views.save(job.project_id, name, {"all": not selected}, items, source, warnings, based_on, by, old.id if old else None)
            job.result = self._view_dict(rec, run)
            job.progress.append(f"saved architecture view '{name}'")
            job.status = "succeeded"
        except Exception as e:
            job.status, job.error = "failed", f"{type(e).__name__}: {e}"
        finally:
            job.finished_at = now()

    # ---- tickets -----------------------------------------------------------------------------------------------------
    def ticket_meta(self, project_id: str) -> dict:
        self.project(project_id)
        return {"types": [{"id": k, "label": v["label"], "description": v["description"], "parents": v["parents"]} for k, v in TYPES.items()],
                "statuses": [{"id": k, "label": STATUS_LABELS[k], "transitions": TRANSITIONS[k]} for k in STATUSES], "priorities": PRIORITIES,
                "link_types": list(LINK_TYPES), "counts": self.tickets.counts(project_id)}

    def list_tickets(self, project_id: str, **filters) -> list[Ticket]:
        self.project(project_id)
        return self.tickets.list(project_id, **filters)

    TICKET_REFS = {"task": "task", "bug": "bug"}

    def create_ticket(self, project_id: str, **fields) -> Ticket:
        """Ticket keys follow the id convention: Task TSK-<acronym>-01, Bug BUG-<acronym>-01; the other
        types (Architecture Change Request ...) are <acronym>-1, <acronym>-2 ..."""
        project = self.project(project_id)
        if fields.get("standards"):
            fields["standards"] = self.standard_refs(fields["standards"])
        kind = self.TICKET_REFS.get(fields.get("type", ""))
        fields.setdefault("key", (lambda: self.projects.next_ref(project_id, kind)) if kind else None)  # drawn only if the ticket is valid
        fields.setdefault("prefix", project.acronym)
        return self.tickets.create(project_id, **fields)

    def standard_refs(self, refs: list[dict] | None) -> list[dict]:
        """Validate the standards tagged on a ticket and normalise them to [{id, version}]: the standard must exist and the version must be a published
        one (no version = the latest published). The same standard is tagged once."""
        out: dict[str, dict] = {}
        for r in refs or []:
            sid, ver = str(r.get("id") or "").strip(), str(r.get("version") or "").strip()
            try:
                self.standards.get(sid)
            except StandardNotFound as e:
                raise ServiceError(f"standard '{sid}' not found") from e
            published = [v.version for v in self.standards.versions(sid) if v.status == "published"]
            if not published:
                raise ServiceError(f"standard '{sid}' has no published version to tag")
            if ver and ver not in published:
                raise ServiceError(f"standard '{sid}' has no published version {ver} (published: {', '.join(published)})")
            out[sid] = {"id": sid, "version": ver or published[0]}  # versions() lists the newest first
        return list(out.values())

    def tagged_standards(self, refs: list[dict]) -> list[dict]:
        """The tagged standards at exactly the tagged version, with their rules, for whoever implements the ticket. `outdated` = a newer version is published."""
        out = []
        for r in refs:
            try:
                std = self.standards.get(r["id"])
                vs = [v for v in self.standards.versions(r["id"]) if v.status == "published"]
                tagged = next((v for v in vs if v.version == r["version"]), None)
            except StandardNotFound:
                std, vs, tagged = None, [], None
            out.append({"id": r["id"], "version": r["version"], "title": std.title if std else r["id"], "category": std.category if std else None,
                        "tech_stack": std.tech_stack if std else None, "available": tagged is not None,
                        "latest_version": vs[0].version if vs else None, "outdated": bool(vs and tagged and vs[0].version != tagged.version),
                        "rules": [{"level": x.level, "title": x.title, "description": x.description} for x in tagged.content.rules] if tagged else []})
        return out

    @staticmethod
    def standards_markdown(tagged: list[dict]) -> str:
        """The tagged standards as a Markdown section an implementing agent must follow."""
        if not tagged:
            return ""
        out = ["## Standards to follow (tagged on this ticket; binding at the stated version)", ""]
        for s in tagged:
            out += [f"### {s['title']} v{s['version']}" + (" (a newer version exists: v" + s["latest_version"] + ")" if s["outdated"] else ""), ""]
            out += [f"- **[{r['level']}]** {r['title']}" + (f": {r['description']}" if r["description"] else "") for r in s["rules"]] or ["(this version is no longer available)"]
            out.append("")
        return "\n".join(out).rstrip() + "\n"

    def update_ticket(self, project_id: str, key: str, actor: str = "human", **fields) -> Ticket:
        """Edit a ticket; tagged standards are validated first."""
        self.project(project_id)
        if fields.get("standards") is not None:
            fields["standards"] = self.standard_refs(fields["standards"])
        return self.tickets.update(project_id, key, actor=actor, **fields)

    @staticmethod
    def ticket_summary(ticket: Ticket) -> dict:
        """A ticket for lists: everything but the saved analysis (which can be large), with `has_analysis` instead. Read the analysis with ticket_detail."""
        return {**ticket.model_dump(exclude={"analysis"}), "has_analysis": bool(ticket.analysis)}

    def ticket_detail(self, project_id: str, key: str) -> dict:
        self.project(project_id)
        t = self.tickets.get(project_id, key)
        tagged = self.tagged_standards(t.standards)
        parent = self.tickets.get(project_id, t.parent_key) if t.parent_key else None
        return {**t.model_dump(), "standards": tagged, "standards_markdown": self.standards_markdown(tagged), "parent": {"key": parent.key, "title": parent.title, "type": parent.type} if parent else None,
                "children": [{"key": c.key, "title": c.title, "type": c.type, "status": c.status, "priority": c.priority, "assignee": c.assignee, "assignee_type": c.assignee_type} for c in self.tickets.children(project_id, t.key)],
                "links": self.tickets.links(project_id, t.key), "comments": [c.model_dump() for c in self.tickets.comments(project_id, t.key)],
                "activity": [a.model_dump() for a in self.tickets.activity(project_id, t.key)], "transitions": TRANSITIONS[t.status]}

    @staticmethod
    def _task_source_ref(requirement_id: str, title: str) -> str:
        """Stable idempotency key of a task ticket: the same task never becomes two tickets, whoever creates it first."""
        return f"task:{requirement_id}:{re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:60]}"

    def _ensure_task_tickets(self, project_id: str, br, tasks: list[dict], *, statement: str, criteria: list[str], priority: str,
                             module: str | None, stacks: list[str], artifacts: list[dict], source: dict) -> int:
        """Create a Task ticket for every task that has none yet (idempotent; existing tickets keep any human edits). Returns how many were created."""
        made = 0
        for t in tasks:
            ref = self._task_source_ref(br.id, t["title"])
            existing = self.tickets.by_source(project_id, ref)
            if existing:  # ticketed by the analysis: the brief only adds its link and stacks, never overwrites human edits
                if artifacts and not existing.artifacts:
                    self.tickets.update(project_id, existing.key, actor="analysis", artifacts=artifacts,
                                        architecture=existing.architecture or ({"stacks": stacks} if stacks else None))
                continue
            body = [t.get("description") or "", "", f"**Requirement {br.external_id or br.id}:** {statement}"]
            if criteria:
                body += ["", "**Acceptance criteria**"] + [f"- {a}" for a in criteria]
            if t.get("est_coding_tokens"):
                body += ["", f"Estimated effort: ~{t['est_coding_tokens']:,} coding tokens."]
            self.tickets.create(project_id, type="task", key=t.get("id") or self.projects.next_ref(project_id, "task"), prefix=self.project(project_id).acronym,
                                title=t["title"], description="\n".join(body).strip(), reporter="analysis", artifacts=artifacts, architecture={"stacks": stacks} if stacks else {},
                                priority=priority if priority in PRIORITIES else "Medium", labels=[x for x in (br.external_id or br.id, module, *task_layer_tags(t.get("layers") or [], t["title"], t.get("description") or "")) if x],
                                source=source, source_ref=ref)
            made += 1
        return made

    def sync_analysis_tickets(self, project_id: str, run: AnalysisRun, requirement_ids: list[str] | None = None) -> int:
        """Turn the tasks produced by a requirement analysis into Task tickets, so they are listed in the tickets section as soon as the
        analysis finishes (no change plan or brief needed). Idempotent; `requirement_ids` limits it to some requirements of the run."""
        made = 0
        for br in run.requirements:
            if requirement_ids is not None and br.id not in requirement_ids:
                continue
            made += self._ensure_task_tickets(
                project_id, br, [{"id": t.id, "title": t.title, "description": t.description, "est_coding_tokens": t.est_coding_tokens, "layers": t.layers} for t in br.tasks],
                statement=br.statement or br.description or br.title, criteria=br.acceptance_criteria, priority=br.effective_priority, module=br.module,
                stacks=run.inputs_for(br.id).get("stacks", []), artifacts=[], source={"kind": "analysis", "requirement_id": br.id, "run_id": run.run_id})
        return made

    def sync_brief_tickets(self, project_id: str, br, content: dict, brief_version: int) -> int:
        """Convert the tasks of an implementation brief into top-level Task tickets. Idempotent: a task already ticketed is kept
        (and keeps any human edits); returns the number of tickets created."""
        req = content["requirement"]
        layers = {t.title: t.layers for t in br.tasks}  # not part of the brief content (its hash would change)
        tasks = [{**t, "layers": layers.get(t["title"], [])} for t in req["tasks"]]
        artifacts = [{"kind": "brief", "title": f"Implementation brief v{brief_version}", "subtitle": br.external_id or br.id, "ref": f"/requirements/{br.id}"}]
        return self._ensure_task_tickets(
            project_id, br, tasks, statement=req["statement"] or req["description"] or br.title, criteria=req["acceptance_criteria"], priority=req["priority"],
            module=req.get("module"), stacks=content["architect_inputs"].get("stacks", []), artifacts=artifacts,
            source={"kind": "brief", "requirement_id": br.id, "brief_version": brief_version})

    def suggest_ticket_context(self, project_id: str, type: str, description: str) -> dict:
        """AA-RAG preview for the create dialog: impacted systems (code index), technology and standards of the
        project's repositories, and artifacts worth linking (diagrams, briefs, combined views, related tickets)."""
        self.project(project_id)
        text = description.strip()
        words = {w for w in re.findall(r"[a-z0-9]{4,}", text.lower())}

        def overlap(s: str) -> int:
            return len(words & set(re.findall(r"[a-z0-9]{4,}", s.lower())))

        impacted: list[dict] = []
        try:
            hits = self.code_index.search(project_id, text, limit=10, min_score=0.2) if text else []
        except Exception:
            hits = []
        seen: set[str] = set()
        for h in hits:
            if h["path"] not in seen:
                seen.add(h["path"])
                impacted.append({"name": h["path"], "detail": f"{h.get('kind', '')} {h.get('name', '')}".strip(), "repository": h.get("repository", "")})
        level = "High" if len(impacted) >= 5 else "Medium" if len(impacted) >= 2 else "Low"
        repos = self.repos.store.list(project_id)
        stacks = sorted({st for r in repos for st in r.stacks})
        std = [x for x in standards_for(self.standards, repos)]
        tickets = self.tickets.list(project_id)
        arts: list[dict] = []
        for t in sorted((t for t in tickets if overlap(f"{t.title} {t.description}")), key=lambda t: -overlap(f"{t.title} {t.description}"))[:4]:
            arts.append({"kind": "ticket", "title": f"{t.key}: {t.title}", "subtitle": TYPES[t.type]["label"], "ref": t.key})
        if self.results.list_runs(project_id):
            run = self.get_run(project_id)
            for br in run.requirements:
                if br.id in run.diagrams and overlap(f"{br.title} {br.description}"):
                    for d in run.diagrams[br.id]["items"][:2]:
                        arts.append({"kind": "diagram", "title": f"{d['title']}: {br.external_id or br.id}", "subtitle": "Mermaid diagram", "ref": f"/requirements/{br.id}"})
                if self.briefs.latest(project_id, br.id) and overlap(f"{br.title} {br.description}"):
                    arts.append({"kind": "brief", "title": f"Implementation brief: {br.external_id or br.id}", "subtitle": br.title, "ref": f"/requirements/{br.id}"})
        for v in self.views.list(project_id)[:2]:
            arts.append({"kind": "architecture", "title": f"Architecture view: {v.name}", "subtitle": "Combined diagram", "ref": "/architecture"})
        first = re.split(r"(?<=[.!?])\s|\n", text, maxsplit=1)[0].strip().rstrip(".") if text else ""
        return {"title": first[:100], "impacted_systems": impacted[:5], "impact": level if impacted else None,
                "technology": stacks, "standards": [{"id": x["id"], "title": x["title"], "version": x["version"]} for x in std],
                "artifacts": arts[:4], "total_artifacts": len(arts), "all_artifacts": arts[:12]}

    # ---- implementation briefs: all generated items, saved per project + requirement, for LLM code generation ---------------
    def _code_context(self, repos, plan: dict) -> list[dict]:
        out: list[dict] = []
        for ch in plan.get("changes", []):
            if len(out) >= MAX_SNIPPETS:
                break
            rel, _, sym = ch["component"].partition(":")
            if not sym or ch.get("kind") == "create":
                continue
            for r in repos:
                try:
                    hit = self.repos.graph.symbol_source(r.project_id, f"{r.path.rstrip('/')}/{rel}", sym)
                except Exception:
                    hit = None
                if hit:
                    out.append({"repository": r.name, "path": rel, "symbol": sym, "lang": hit.get("lang") or "", "line": hit.get("line"), "source": (hit["source"] or "")[:MAX_SNIPPET_CHARS]})
                    break
        return out

    def build_brief(self, project_id: str, ref: str, by: str = "human", log: Callable[[str], None] = lambda _: None) -> tuple[BriefRecord, bool]:
        """Assemble the generated items of a requirement into an implementation brief and save it as a new version.
        Returns (record, created); `created` is False when nothing changed since the latest version."""
        run, br = self._find_requirement(project_id, ref)
        if br.id not in run.plans:
            raise ServiceError("analyze the requirement first: the brief is built from its change plan")
        repos = self.repos.store.list(project_id)
        content = build_content(project_id=project_id, project_name=self.project(project_id).name, run=run, br=br, repos=repos,
                                standards=standards_for(self.standards, repos, run.inputs_for(br.id).get("stacks")), code_context=self._code_context(repos, run.plans[br.id]),
                                attachments=self._asset_summaries(project_id, run, br.id), assets_digest=self._assets_digest(project_id, run, br.id))
        markdown = render_markdown(content)
        latest = self.briefs.latest(project_id, br.id)
        if latest and latest.content_hash == content_hash(content):
            rec, created = latest, False
        else:
            rec, created = self.briefs.add(project_id, br.id, br.external_id, content, markdown, render_prompt(markdown), content["based_on"], by), True
        try:  # the tasks of the brief become tickets (idempotent: existing ones are kept)
            made = self.sync_brief_tickets(project_id, br, content, rec.version)
            if made:
                log(f"created {made} ticket(s) from the brief's tasks")
        except Exception as e:
            log(f"tickets not created: {e}")
        return rec, created

    def get_brief(self, project_id: str, ref: str, version: int | None = None) -> tuple[BriefRecord | None, dict]:
        """(record, status): `status` = {stale, reasons, latest_version}; the record is None when no brief was saved."""
        run, br = self._find_requirement(project_id, ref)
        latest = self.briefs.latest(project_id, br.id)
        rec = self.briefs.get(project_id, br.id, version) if version else latest
        if version and rec is None:
            raise NotFound(f"brief version {version} not found")
        reasons: list[str] = []
        if rec is not None:
            cur, then = current_revisions(run, br.id, self._assets_digest(project_id, run, br.id)), rec.based_on
            labels = {"plan": "the change plan", "diagrams": "the architecture diagrams", "inputs": "the architect inputs", "impact": "the impact analysis", "reqs": "the requirement", "assets": "the attached images", "tests": "the test cases"}
            reasons = [f"{labels[k].capitalize()} changed after this brief was saved." for k in labels if cur.get(k) != then.get(k)]
            if latest and rec.version != latest.version:
                reasons.insert(0, f"A newer version (v{latest.version}) exists.")
        return rec, {"stale": bool(reasons), "reasons": reasons, "latest_version": latest.version if latest else None, "plan_available": br.id in run.plans}

    def list_brief_versions(self, project_id: str, ref: str) -> list[BriefRecord]:
        _, br = self._find_requirement(project_id, ref)
        return self.briefs.versions(project_id, br.id)

    def list_project_briefs(self, project_id: str) -> list[BriefRecord]:
        self.project(project_id)
        return self.briefs.latest_for_project(project_id)

    def overview(self) -> dict:
        """Portfolio overview: totals, every project with its repositories / requirements / applicable standards, and all standards."""
        from .overview import build_overview

        return build_overview(self)

    def delete_plan(self, project_id: str, ref: str) -> bool:
        with self._project_lock(project_id):
            run, br = self._find_requirement(project_id, ref)
            if br.id not in run.plans:
                return False
            del run.plans[br.id]
            self.results.save_run(run)
            return True

    def _execute_plan(self, job: Job, llm: StructuredLLM, title: str, description: str, external_id: str | None, stakeholder: str | None) -> None:
        job.status = "running"
        try:
            plan = self.changes.analyze(job.project_id, title, description, external_id=external_id, stakeholder=stakeholder, llm=llm, log=job.progress.append)
            job.result = {"plan": plan.model_dump(mode="json"), "markdown": plan_markdown(plan)}
            job.status = "succeeded"
        except Exception as e:
            job.status, job.error = "failed", f"{type(e).__name__}: {e}"
        finally:
            job.finished_at = now()

    def search_code(self, project_id: str, query: str, limit: int = 10, kinds: list[str] | None = None) -> list[dict]:
        self.project(project_id)
        if self.code_index is None:
            raise Unavailable("the Qdrant code index is not configured")
        try:
            return self.code_index.search(project_id, query, limit=limit, kinds=kinds)
        except Exception as e:
            raise Unavailable(f"code search failed: {e}") from e

    def _ticket_tasks(self, job: Job, run: AnalysisRun, requirement_ids: list[str] | None = None) -> None:
        """Create the Task tickets of a finished analysis. A ticketing problem must never fail the analysis itself."""
        try:
            made = self.sync_analysis_tickets(job.project_id, run, requirement_ids)
            if made:
                job.progress.append(f"created {made} task ticket(s)")
        except Exception as e:  # noqa: BLE001 -- boundary: the analysis is already saved
            job.progress.append(f"task tickets not created: {e}")

    def _execute(self, job: Job, llm: StructuredLLM, text, requirements, name) -> None:
        job.status = "running"
        agent = self._agent(job, llm)
        try:
            if job.mode == "add":
                with self._project_lock(job.project_id):  # load -> merge -> save must not interleave
                    run = self._latest_run(job.project_id) or AnalysisRun(
                        run_id=uuid.uuid4().hex[:12], project_id=job.project_id, name="Backlog", model=llm.model)
                    agent.add_requirement(run, requirements[0])
                    job.requirement_ref = run.requirements[-1].id
                    if job.analyze_impact:
                        br = run.requirements[-1]
                        run.impacts[br.id] = self._impact_safe(job, llm, br)
                    self.results.save_run(run)
                    self._ticket_tasks(job, run, [job.requirement_ref])
            else:
                run = (agent.run_document(text, name=name, project_id=job.project_id) if job.mode == "document"
                       else agent.run(requirements, name=name, project_id=job.project_id))
                with self._project_lock(job.project_id):  # the new run becomes the backlog: requirements imported as implemented stay in it
                    carried = carry_over(self._latest_run(job.project_id), run)
                    self.results.save_run(run)
                if carried:
                    job.progress.append(f"kept {len(carried)} imported requirement(s) that are already implemented")
                self._ticket_tasks(job, run)
            job.run_id, job.status = run.run_id, "succeeded"
        except Exception as e:  # surfaced to the caller through the job
            job.status, job.error = "failed", f"{type(e).__name__}: {e}"
        finally:
            job.finished_at = now()

    def get_job(self, job_id: str) -> Job:
        job = self._jobs.get(job_id)
        if job is None:
            raise NotFound(f"job '{job_id}' not found (jobs are kept in memory only)")
        return job

    def wait(self, job_id: str, timeout: float | None = None) -> Job:
        import time

        end = None if timeout is None else time.monotonic() + timeout
        job = self.get_job(job_id)
        while job.status in ("queued", "running") and (end is None or time.monotonic() < end):
            time.sleep(0.2)
        return job

    # ---- repositories (CodeGraphContext -> FalkorDB) -------------------------------------------------
    def add_repository(self, project_id: str, location: str, *, name: str | None = None, branch: str | None = None,
                       stacks: list[str] | None = None, scan: bool = False, **settings_: object) -> tuple[Repository, Job | None]:
        """Register a repository (local path or git URL) under a project, write its .aae-repo.config and optionally scan it."""
        self.project(project_id)
        repo = self.repos.add(project_id, location, name=name, branch=branch, stacks=stacks, **settings_)  # type: ignore[arg-type]
        return repo, (self.start_scan(project_id, repo.id) if scan else None)

    # ---- screenshots and images attached to requirements; the full context for a coding agent -------------------------
    def _assets_of(self, project_id: str, run: AnalysisRun, br_id: str) -> list[Attachment]:
        return self.attachments.list(project_id, [br_id])

    def _asset_summaries(self, project_id: str, run: AnalysisRun, br_id: str) -> list[dict]:
        return [{"id": a.id, "filename": a.filename, "caption": a.caption, "content_type": a.content_type, "width": a.width, "height": a.height, "requirement_id": a.requirement_id}
                for a in self._assets_of(project_id, run, br_id)]

    def _assets_digest(self, project_id: str, run: AnalysisRun, br_id: str) -> str | None:
        items = self._assets_of(project_id, run, br_id)
        return hashlib.sha1("|".join(f"{a.id}:{a.caption}" for a in items).encode()).hexdigest()[:10] if items else None

    def add_attachment(self, project_id: str, ref: str, filename: str, data: bytes, caption: str = "", by: str = "human") -> tuple[Attachment, bool]:
        """Attach an image to a requirement (internal or external id). Returns (attachment, created); the same image twice is stored once."""
        self.project(project_id)
        _, br = self._find_requirement(project_id, ref)
        return self.attachments.add(project_id, br.id, filename, data, caption, by)

    def list_attachments(self, project_id: str, ref: str) -> list[dict]:
        """The images of a requirement."""
        self.project(project_id)
        _, br = self._find_requirement(project_id, ref)
        return [{**a.model_dump(), "scope": "own", "requirement_title": br.title} for a in sorted(self.attachments.list(project_id, [br.id]), key=lambda a: a.created_at)]

    def attachment_content(self, project_id: str, attachment_id: str, max_dimension: int | None = None) -> tuple[Attachment, bytes, str]:
        """The image bytes, optionally scaled down so the longest side is at most `max_dimension` (thumbnails, or an agent-sized copy)."""
        self.project(project_id)
        a, data = self.attachments.read(project_id, attachment_id)
        if max_dimension:
            data, ctype = for_agent(data, a.content_type, max(16, min(max_dimension, 4096)))
            return a, data, ctype
        return a, data, a.content_type

    def set_attachment_caption(self, project_id: str, attachment_id: str, caption: str) -> Attachment:
        self.project(project_id)
        return self.attachments.set_caption(project_id, attachment_id, caption)

    def delete_attachment(self, project_id: str, attachment_id: str) -> None:
        self.project(project_id)
        self.attachments.delete(project_id, attachment_id)

    def requirement_context(self, project_id: str, ref: str, *, related_limit: int = 8) -> dict:
        """EVERYTHING a coding agent needs about a requirement, as one Markdown document plus structured parts: the requirement, acceptance criteria, tasks and test
        cases with their ids, the implementation brief (architect inputs, change plan, impact, diagrams, standards, current source), existing code whose purpose
        matches, the tickets, and the attached images (listed here; the pictures themselves are returned by the MCP tool / the content endpoint)."""
        self.project(project_id)
        run, br = self._find_requirement(project_id, ref)
        brief, status = self.get_brief(project_id, br.id)
        images = self.list_attachments(project_id, ref)
        try:
            related = self.related_code(project_id, ref, limit=related_limit)["classes"]
        except (NotFound, ServiceError):
            related = []
        tickets = [t for t in self.tickets.list(project_id) if t.key == br.id or t.source.get("requirement_id") == br.id]
        ext = f" ({br.external_id})" if br.external_id and br.external_id != br.id else ""
        md = [f"# Context for {br.id}{ext}: {br.title}", "", f"Project **{self.project(project_id).name}** (`{project_id}`).", ""]
        p = self.delivery_progress(project_id).get(br.id)
        hint = suggest_status(br.status, p)
        md += [f"**Status: {br.status}**" + (f" · tasks {p['done']}/{p['total']} done" if p else "") + (f" (the tickets suggest: {hint})" if hint else ""), ""]
        md += ["## The requirement to implement", "", f"*{br.moscow} · {br.effective_priority} priority · module {br.module} / {br.sub_module}*", "", br.statement or br.description or br.title, ""]
        if br.acceptance_criteria:
            md += ["**Acceptance criteria**", ""] + [f"- {c}" for c in br.acceptance_criteria] + [""]
        if br.tasks:
            md += ["**Tasks**", ""] + [f"- {(t.id + ': ') if t.id else ''}**{t.title}**: {t.description}" for t in br.tasks] + [""]
        if br.test_cases:
            md += ["**Test cases**", ""] + [line for c in br.test_cases for line in (f"- {c.id}: {c.title}", *case_lines(case_content(c)))] + [""]
        if brief is not None:
            if status["stale"]:
                md += ["> **Out of date:** " + " ".join(status["reasons"]) + " Re-analyse the requirement to refresh the brief.", ""]
            md += [f"## Implementation brief (v{brief.version})", "", re.sub(r"^# [^\n]*\n+", "", brief.markdown, count=1).rstrip(), ""]
        else:
            md += ["## Implementation brief", "", "Not available: the requirement has not been analysed against the code yet (no change plan).", ""]
        if related:
            md += ["## Existing code that matches by purpose", "", "Classes whose purpose is closest to this requirement (similarity / relevance: >= 3 sigma is a good match):", ""]
            for c in related:
                rel = "" if c["relevance"] is None else f" / {c['relevance']}"
                md.append(f"- `{c['path']}` **{c['name']}** ({c['category']}, {c['repository']}): {c['summary']} [{c['score']}{rel}]")
            md.append("")
        if tickets:
            md += ["## Tickets", ""] + [f"- **{t.key}** [{t.type}, {t.status}{', ' + t.assignee if t.assignee else ''}] {t.title}" for t in sorted(tickets, key=lambda t: t.number)] + [""]
        if images:
            md += [f"## Attached screenshots and images ({len(images)})", "", "These pictures are part of the specification (mock-ups, screenshots, designs). They follow this text.", ""]
            md += [f"{n}. `{a['id']}` **{a['filename']}** ({a['width']}x{a['height']})"
                   + (f": {a['caption']}" if a["caption"] else "") for n, a in enumerate(images, 1)] + [""]
        return {"requirement": {"id": br.id, "external_id": br.external_id, "title": br.title, "kind": "requirement", "status": br.status},
                "markdown": "\n".join(md).rstrip() + "\n", "brief": {"version": brief.version, "stale": status["stale"], "reasons": status["reasons"]} if brief else None,
                "related_code": related, "tickets": [{"key": t.key, "type": t.type, "status": t.status, "title": t.title, "assignee": t.assignee} for t in tickets], "attachments": images}

    # ---- repository analysis: classes by purpose <-> requirements -------------------------------------------------
    def _matcher_call(self, fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except MatchError as e:
            raise NotFound(str(e)) from e

    def related_code(self, project_id: str, ref: str, *, limit: int = 8, min_score: float = 0.0, category: str | None = None, include_tests: bool = False) -> dict:
        """Classes whose purpose matches a requirement (by embedding similarity): the code that serves it, or would be touched by it."""
        self.project(project_id)
        run, _ = self._find_requirement(project_id, ref)
        return self._matcher_call(self.repo_agent.matcher.classes_for_requirement, project_id, run, ref, limit=limit, min_score=min_score, category=category, include_tests=include_tests)

    def requirements_for_class(self, project_id: str, name: str, path: str | None = None, *, limit: int = 8, min_score: float = 0.0) -> dict:
        """Requirements of the current backlog whose embedding is closest to a class's purpose."""
        self.project(project_id)
        return self._matcher_call(self.repo_agent.matcher.requirements_for_class, project_id, name, path, limit=limit, min_score=min_score)

    def traceability(self, project_id: str, *, min_relevance: float | None = None, min_score: float | None = None, per_requirement: int = 3, include_tests: bool = False) -> dict:
        """Requirement -> classes matrix over the whole backlog, with the requirements no class matches (gaps)."""
        from .repository_analysis.matching import DEFAULT_MIN_RELEVANCE, DEFAULT_MIN_SCORE

        self.project(project_id)
        return self._matcher_call(self.repo_agent.matcher.traceability, project_id, min_relevance=DEFAULT_MIN_RELEVANCE if min_relevance is None else min_relevance,
                                  min_score=DEFAULT_MIN_SCORE if min_score is None else min_score, per_requirement=per_requirement, include_tests=include_tests)

    def list_classes(self, project_id: str, *, repository_id: str | None = None, category: str | None = None, q: str = "", limit: int = 200) -> dict:
        """The classes of the project's scanned repositories with their purpose (category + summary)."""
        from .repository_analysis.purpose import CATEGORIES

        self.project(project_id)
        if self.purposes is None:
            return {"classes": [], "categories": {}, "category_labels": CATEGORIES}
        return {"classes": self.purposes.list_classes(project_id, repository_id=repository_id, category=category, q=q, limit=limit),
                "categories": self.purposes.categories(project_id, repository_id), "category_labels": CATEGORIES}

    def describe_repository(self, project_id: str, repo_id: str) -> dict:
        """(Re)build a scanned repository's class-purpose embeddings from its code graph, without rescanning (local embeddings, no LLM)."""
        self.project(project_id)
        repo = self.repos.get(project_id, repo_id)
        if not repo.last_scan_at:
            raise ServiceError("scan the repository first: the classes come from its code graph")
        stats = self.repo_agent.describe(repo)
        self.repos.store.update(repo.id, summary={**repo.summary, "classPurposes": stats})
        return stats

    def start_refine_purposes(self, project_id: str, repo_id: str, *, limit: int = 120, provider: str | None = None, model: str | None = None) -> Job:
        """Optional LLM pass: one-line purposes for classes without a docstring (batched, capped by `limit`, the Impact Analysis Agent's model); only those are re-embedded."""
        self.project(project_id)
        repo = self.repos.get(project_id, repo_id)
        if not repo.last_scan_at:
            raise ServiceError("scan the repository first: the classes come from its code graph")
        try:
            llm = self._llm("impact-analyst", provider, model)
        except (RuntimeError, ValueError) as e:
            raise Unavailable(str(e)) from e
        job = Job(id=uuid.uuid4().hex[:12], project_id=project_id, kind="purposes", mode="purposes", repository_id=repo.id)
        with self._lock:
            self._jobs[job.id] = job
        self._pool.submit(self._execute_refine, job, llm, repo, max(1, min(limit, 500)))
        return job

    def _execute_refine(self, job: Job, llm: StructuredLLM, repo: Repository, limit: int) -> None:
        job.status = "running"
        try:
            stats = self.repo_agent.refine(repo, llm, limit=limit, log=job.progress.append)
            self.repos.store.update(repo.id, summary={**self.repos.get(repo.project_id, repo.id).summary, "classPurposes": stats})
            job.result = stats
            job.progress.append(f"refined {stats['refined']} class purposes")
            job.status = "succeeded"
        except Exception as e:
            job.status, job.error = "failed", f"{type(e).__name__}: {e}"
        finally:
            job.finished_at = now()

    # ---- deleting a project and everything linked to it ------------------------------------------------------
    def project_footprint(self, project_id: str) -> dict:
        """What deleting the project would remove (shown in the confirmation): counts per store, the repositories (their folders are NOT deleted) and any running jobs."""
        p = self.project(project_id)
        runs = self.results.list_runs(project_id)
        run = self._latest_run(project_id)
        repos = self.repos.store.list(project_id)
        try:
            chunks = self.code_index.count(project_id)
        except Exception:
            chunks = None  # Qdrant unreachable: unknown
        workspace = settings.repos_workspace / slug(project_id)
        return {"project": {"id": p.id, "name": p.name, "acronym": p.acronym},
                "counts": {"requirements": len(run.requirements) if run else 0, "analysis_runs": len(runs),
                           "tickets": len(self.tickets.list(project_id)), "implementation_briefs": len(self.briefs.latest_for_project(project_id)),
                           "architecture_views": len(self.views.list(project_id)), "repositories": len(repos), "code_chunks": chunks, "class_purposes": self._count_purposes(project_id), "images": self.attachments.count(project_id),
                           "graph_nodes": sum(int(r.summary.get("totalNodes", 0) or 0) for r in repos)},
                "repositories": [{"name": r.name, "path": r.path, "source": r.source} for r in repos],
                "running_jobs": [j.id for j in self._project_jobs(project_id) if j.status in ("queued", "running")],
                "cloned_files": str(workspace) if workspace.exists() else None}

    def _count_purposes(self, project_id: str) -> int | None:
        try:
            return self.purposes.count(project_id) if self.purposes is not None else 0
        except Exception:
            return None

    def _project_jobs(self, project_id: str) -> list[Job]:
        with self._lock:
            return [j for j in self._jobs.values() if j.project_id == project_id]

    def purge_legacy_analysis(self) -> dict:
        """Remove what analyses made when requirements still had sub-requirements left behind: the old Qdrant collection (`ra_subrequirements`) and the saved
        implementation briefs, which were built from them. Tickets, repositories and standards are untouched. Idempotent."""
        old = "ra_subrequirements"
        dropped = False
        if self.results.client.collection_exists(old):
            self.results.client.delete_collection(old)
            dropped = True
        briefs = sum(self.briefs.delete_project(p.id) for p in self.projects.list())
        return {"dropped_collection": old if dropped else None, "briefs_deleted": briefs}

    def delete_project(self, project_id: str, confirm: str) -> dict:
        """Permanently delete a project and everything linked to it: requirements and analysis runs (Qdrant), the code index (Qdrant), the code graph
        (FalkorDB), repositories, tickets with their comments / links / audit trail, implementation briefs, architecture views, id counters, the repo
        config files AAE wrote, the repositories AAE cloned and the generated docs. Your own local repository folders are kept (only `.aae-repo.config` is removed).
        `confirm` must be the project's name or id. External stores are cleaned first: if one is unreachable nothing in SQLite is deleted and the call can be retried."""
        p = self.project(project_id)
        if confirm.strip().lower() not in (p.name.lower(), p.id.lower()):
            raise ServiceError(f"confirmation does not match: type the project's name ('{p.name}') to delete it")
        running = [j.id for j in self._project_jobs(project_id) if j.status in ("queued", "running")]
        if running:
            raise Conflict(f"{len(running)} job(s) are still running for this project; wait for them to finish")
        summary = self.project_footprint(project_id)["counts"]
        with self._project_lock(project_id):
            try:
                self.repos.graph.drop_project(project_id)  # FalkorDB: the whole project graph
            except Exception as e:
                raise RepoUnavailable(f"could not delete the code graph in FalkorDB ({e}); nothing was deleted, start FalkorDB and retry") from e
            try:
                self.results.delete_project(project_id)  # Qdrant: runs + requirements
                if self.code_index is not None:
                    self.code_index.delete_project(project_id)  # Qdrant: code chunks
                if self.purposes is not None:
                    self.purposes.delete_project(project_id)  # Qdrant: class purposes
            except Exception as e:
                raise RepoUnavailable(f"could not delete the project's vectors in Qdrant ({e}); the SQL data was kept, start Qdrant and retry") from e
            for r in self.repos.store.list(project_id):  # repo config files this system wrote (the folders themselves are kept)
                try:
                    self.repos.remove(project_id, r.id, purge_graph=False)
                except Exception:
                    self.repos.store.delete(r.id)
            self.repos.store.delete_project(project_id)
            for d in (settings.repos_workspace / slug(project_id), settings.repos_workspace.parent / "docs" / project_id):  # AAE-owned: clones and generated docs
                if d.exists() and settings.repos_workspace.parent in d.resolve().parents:
                    shutil.rmtree(d, ignore_errors=True)
            self.tickets.delete_project(project_id)
            self.attachments.delete_project(project_id)
            self.briefs.delete_project(project_id)
            self.views.delete_project(project_id)
            self.projects.delete(project_id)
        stale = [j.id for j in self._project_jobs(project_id)]
        with self._lock:
            for jid in stale:
                self._jobs.pop(jid, None)
            self._project_locks.pop(project_id, None)
        return {"deleted": {"id": p.id, "name": p.name}, "removed": summary}

    def set_project_acronym(self, project_id: str, acronym: str) -> Project:
        """Change the prefix of the project's internal ids (REQ-<acronym>-01 ...); only until the first id has been issued."""
        from .projects import AcronymLocked

        self.project(project_id)
        try:
            return self.projects.set_acronym(project_id, acronym)
        except AcronymLocked as e:
            raise Conflict(str(e)) from e
        except ValueError as e:
            raise ServiceError(str(e)) from e

    def create_project(self, *, name: str, description: str = "", owner_id: str | None = None, tech_stack: list[str] | None = None,
                       standard_id: str = "", repositories: list[dict] | None = None, scan: bool = False, acronym: str = ""
                       ) -> tuple[Project, list[Repository], list[Job], list[str]]:
        """Create a project and onboard its repositories (each gets a .aae-repo.config with the project id).
        Repositories are validated first and any failure rolls everything back; scan problems are only warnings."""
        from .projects import ProjectExists

        repositories = repositories or []
        for r in repositories:  # fail early, before anything is written
            info = self.repos.inspect(r.get("location", ""))
            if not info.get("ok"):
                raise RepoError(f"{r.get('location', '')}: {info.get('message')}")
            if info.get("projectId"):
                raise Conflict(f"{r['location']} already belongs to project '{info['projectId']}'")
        try:
            project = self.projects.create(name=name, description=description, owner_id=owner_id, tech_stack=tech_stack,
                                           repository_url=(repositories[0]["location"] if repositories else ""), standard_id=standard_id, acronym=acronym)
        except ProjectExists as e:
            raise Conflict(str(e)) from e
        except ValueError as e:  # e.g. an invalid acronym
            raise ServiceError(str(e)) from e
        added: list[Repository] = []
        try:
            for r in repositories:
                added.append(self.repos.add(project.id, r["location"], name=r.get("name"), branch=r.get("branch"), stacks=r.get("stacks")))
        except Exception:
            for a in added:
                self.repos.remove(project.id, a.id, purge_graph=False)
            self.projects.delete(project.id)
            raise
        jobs, warnings = [], []
        if scan:
            for a in added:
                try:
                    jobs.append(self.start_scan(project.id, a.id))
                except ServiceError as e:
                    warnings.append(f"scan of {a.name} not started: {e}")
                except RepoError as e:
                    warnings.append(f"scan of {a.name} not started: {e}")
        return project, added, jobs, warnings

    def browse_folders(self, path: str | None = None) -> dict:
        """The sub-folders of a folder on the API machine, to pick a repository by clicking (only under RA_REPO_BROWSE_ROOTS)."""
        from .repos.browse import browse

        return browse(path, settings.repo_browse_roots).model_dump()

    def start_scan(self, project_id: str, repo_id: str) -> Job:
        repo = self.repos.get(project_id, repo_id)
        self.repos.check_ready()
        job = Job(id=uuid.uuid4().hex[:12], project_id=project_id, kind="scan", mode="scan", repository_id=repo.id)
        with self._lock:
            self._jobs[job.id] = job
        self._pool.submit(self._execute_scan, job, repo)
        return job

    # ---- auto-sync: rescan repositories whose HEAD / working tree changed ---------------------------------
    def _scan_running(self, repo_id: str) -> bool:
        return any(j.kind == "scan" and j.repository_id == repo_id and j.status in ("queued", "running") for j in list(self._jobs.values()))

    def sync_once(self) -> list[Job]:
        """Start a scan for every auto-sync repository that changed since its last scan. Returns the jobs started."""
        started: list[Job] = []
        for repo in self.repos.store.list():
            if not (repo.auto_sync and repo.status == "scanned") or self._scan_running(repo.id):
                continue
            fp = fingerprint(Path(repo.path))
            if fp and fp != repo.last_scan_fingerprint:
                try:
                    started.append(self.start_scan(repo.project_id, repo.id))
                except (ServiceError, RepoError):
                    continue  # FalkorDB / cgc unavailable right now: try again next round
        return started

    def start_auto_sync(self, interval_seconds: float = 60.0) -> threading.Thread:
        """Background thread calling `sync_once` periodically (daemon; stops with `stop_auto_sync`)."""
        self._stop_sync = threading.Event()

        def loop() -> None:
            while not self._stop_sync.wait(interval_seconds):
                try:
                    self.sync_once()
                except Exception:  # never let the loop die
                    pass

        t = threading.Thread(target=loop, name="auto-sync", daemon=True)
        t.start()
        return t

    def stop_auto_sync(self) -> None:
        if getattr(self, "_stop_sync", None):
            self._stop_sync.set()

    def _execute_scan(self, job: Job, repo: Repository) -> None:
        job.status = "running"
        try:
            done = self.repos.scan(repo, log=job.progress.append)
            job.status = "succeeded"
            job.progress.append(f"done: {done.summary.get('totalNodes', 0)} nodes, {done.summary.get('totalRelationships', 0)} relationships")
        except Exception as e:
            job.status, job.error = "failed", f"{type(e).__name__}: {e}"
        finally:
            job.finished_at = now()

    # ---- results ----------------------------------------------------------------------
    def list_runs(self, project_id: str) -> list[dict]:
        self.project(project_id)
        return [{"run_id": r["run_id"], "name": r["name"], "created_at": r["created_at"], "model": r.get("model", ""),
                 "requirements": r.get("requirement_count", 0), "summary": r.get("summary", "")}
                for r in self.results.list_runs(project_id)]

    def get_run(self, project_id: str, run_id: str = "latest") -> AnalysisRun:
        self.project(project_id)
        try:
            run = self.results.load_run(run_id, project_id)
        except KeyError as e:
            raise NotFound(str(e.args[0])) from e
        run.project_architect_inputs = self.projects.architect_inputs(project_id) or {}  # not saved with the run
        return run

    def ranked(self, project_id: str, run_id: str = "latest") -> tuple[AnalysisRun, list[BusinessRequirement]]:
        run = self.get_run(project_id, run_id)
        return run, run.ranked()

    def resolve_requirement_id(self, project_id: str, ref: str, run_id: str = "latest") -> str:
        """Accept either the internal id (REQ-AAE-07) or the external id (M1) of a requirement."""
        run = self.get_run(project_id, run_id)
        hit = next((s.id for s in run.requirements if s.id == ref), None) or \
            next((s.id for s in run.requirements if (s.external_id or "").lower() == ref.lower()), None)
        if hit is None:
            raise NotFound(f"requirement '{ref}' not found")
        return hit

    def adjust(self, project_id: str, req_id: str, *, run_id: str = "latest", priority: Level | None = None,
               rank: int | None = None, note: str = "", by: str = "human", clear: bool = False) -> BusinessRequirement:
        self.project(project_id)
        try:
            rid = self.results.resolve_run_id(run_id, project_id)
            req_id = self.resolve_requirement_id(project_id, req_id, rid)
            return self.results.adjust(rid, req_id, project_id=project_id, priority=priority, rank=rank, note=note,
                                       by=by, clear=clear)
        except KeyError as e:
            raise NotFound(str(e.args[0])) from e
        except ValueError as e:
            raise ServiceError(str(e)) from e

    # ---- requirement status ---------------------------------------------------------------------------
    def set_status(self, project_id: str, ref: str, status: str, *, note: str = "", by: str = "human") -> BusinessRequirement:
        """Set the lifecycle status of a requirement (In Review, Approved, In Progress, Implemented or Deferred). Returns the requirement."""
        self.project(project_id)
        run, br = self._find_requirement(project_id, ref)
        try:
            return self.results.set_status(run.run_id, br.id, status, project_id=project_id, note=note, by=by)
        except KeyError as e:
            raise NotFound(str(e.args[0])) from e
        except ValueError as e:
            raise ServiceError(str(e)) from e

    def delivery_progress(self, project_id: str) -> dict[str, dict]:
        """requirement id -> {done, total, started} Task tickets (from the implementation brief's tasks)."""
        return delivery_of(self.tickets.list(project_id))

    def status_of_requirement(self, project_id: str, ref: str) -> dict:
        """{status, progress} of a requirement: its lifecycle status and how far its Task tickets are."""
        _, br = self._find_requirement(project_id, ref)
        return {"status": br.status, "progress": self.delivery_progress(project_id).get(br.id)}

    def export(self, project_id: str, run_id: str = "latest", fmt: str = "json") -> tuple[str, str]:
        run = self.get_run(project_id, run_id)
        fn, mime = {"json": (to_json, "application/json"), "md": (to_markdown, "text/markdown"),
                    "csv": (to_csv, "text/csv")}.get(fmt, (None, None))
        if fn is None:
            raise ServiceError("format must be json, md or csv")
        return fn(run), mime

    # ---- knowledge --------------------------------------------------------------------
    def search_knowledge(self, query: str, operations: list[str] | None = None, limit: int = 5) -> list[dict]:
        self._check_ready()
        return [{k: h[k] for k in ("score", "source", "section_title", "operation", "priority_for_agent", "page_range", "text")}
                for h in self.kb.search(query, operations=operations or None, limit=limit)]
