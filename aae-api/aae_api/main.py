"""FastAPI application. Run: `uv run uvicorn aae_api.main:app --reload --port 8000`."""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, FastAPI, File, Form, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from requirements_analysis.config import local_user
from requirements_analysis.projects import BRANCHES, TECH_STACK_OPTIONS
from requirements_analysis.service import AnalysisService, Conflict, ServiceError

from requirements_analysis.repos.service import RepoError
from requirements_analysis.repos.stacks import STACKS
from requirements_analysis.standards import StandardsError

from .standards_api import router as standards_router
from requirements_analysis.attachments import MAX_BYTES, AttachmentError, TooLarge
from .settings_api import router as settings_router
from requirements_analysis.model_settings import SettingsError
from requirements_analysis.tickets import TicketError
from .schemas import (BriefMetaOut, BriefOut, ArchitectInputsIn, CombineDiagramsIn, TicketIn, TicketPatch, ProjectCodingAgentsIn, RequirementAssigneeIn, CompleteTasksIn, RunTestCasesIn, TicketTransitionIn, TicketCommentIn, TicketLinkIn, TicketSuggestIn, AcronymIn, CaptionIn, StatusIn, AgentIn, AgentPatch, camelize, AnalyzeOnlyIn, ImpactOut, AddRepositoryIn, RepositorySettingsIn, GraphQueryIn, InspectIn, RepositoryOut, StackOut, AddRequirementIn, ImportRequirementsIn, AnalysisIn, JobOut, OnboardingIn, PriorityIn, ProjectOut, RequirementOut,
                      SummaryOut, requirement_out, summary_out)


def get_service(request: Request) -> AnalysisService:
    svc = request.app.state.service
    if svc is None:  # lazily connect so the app can start (and /health can report) without Qdrant
        svc = request.app.state.service = AnalysisService()
    return svc


Svc = Depends(get_service)
router = APIRouter(prefix="/api")


# ---- health ------------------------------------------------------------------------
@router.get("/health", tags=["system"])
def health(svc: AnalysisService = Svc) -> dict:
    out: dict = {"status": "ok", "llm": {"anthropic": bool(os.getenv("ANTHROPIC_API_KEY")),
                                          "gemini": bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))}}
    try:
        out["knowledgeChunks"] = svc.kb.count() if svc.kb.client.collection_exists(svc.kb.collection) else 0
        out["qdrant"] = "up"
    except Exception as e:
        out.update(status="degraded", qdrant=f"down: {type(e).__name__}", knowledgeChunks=0)
    try:
        svc.repos.graph.ping()
        out["falkordb"] = "up"
    except Exception as e:
        out["falkordb"] = f"down: {type(e).__name__}"
    from requirements_analysis.repos.cgc import find_cgc

    out["codeGraphContext"] = "installed" if find_cgc() else "missing (uv tool install codegraphcontext)"
    return out


@router.get("/me", tags=["system"])
def me(svc: AnalysisService = Svc) -> dict:
    """The local user: AAE runs on your machine for one developer, with no login and full access to every project."""
    user = local_user()
    return camelize({"user": user, "platform_admin": True, "enforce": False, "admin_projects": [p.id for p in svc.projects.list()],
                     "projects": {p.id: {"admin": True, "access": {}, "via": ["local user"]} for p in svc.projects.list()}})


# ---- overview ------------------------------------------------------------------------
@router.get("/overview", tags=["overview"])
def overview(svc: AnalysisService = Svc) -> dict:
    """Portfolio overview: totals; every project with its knowledge repositories, requirements, saved briefs and applicable standards; all standards."""
    return camelize(svc.overview())


# ---- projects ------------------------------------------------------------------------
@router.get("/projects", response_model=list[ProjectOut], tags=["projects"])
def list_projects(search: str = "", status: str = "All", sort_by: str = Query("updatedAt", alias="sortBy"),
                  direction: str = "desc", svc: AnalysisService = Svc):
    return [ProjectOut.of(p) for p in svc.projects.list(search, status, sort_by, direction)]


class ProjectCreatedOut(ProjectOut):
    repositories: list[RepositoryOut] = []
    scan_jobs: list[JobOut] = []
    warnings: list[str] = []


@router.post("/projects", response_model=ProjectCreatedOut, status_code=201, tags=["projects"])
def create_project(body: OnboardingIn, svc: AnalysisService = Svc):
    """Create a project and onboard its repositories: each gets a `.aae-repo.config` with the project id, and (scanMode=now)
    a scan job that loads the code graph into FalkorDB. Nothing is created if a repository is invalid."""
    project, repos, jobs, warnings = svc.create_project(
        name=body.name, description=body.description, owner_id=body.owner_id, tech_stack=body.tech_stack,
        standard_id=body.standard_id, repositories=[r.model_dump() for r in body.repositories], scan=body.scan_mode == "now", acronym=body.acronym)
    return ProjectCreatedOut(**ProjectOut.of(project).model_dump(), repositories=[RepositoryOut.of(r) for r in repos],
                             scan_jobs=[JobOut.of(j) for j in jobs], warnings=warnings)


@router.get("/projects/{project_id}/deletion-preview", tags=["projects"])
def project_deletion_preview(project_id: str, svc: AnalysisService = Svc) -> dict:
    """What deleting the project would remove (counts, repositories, running jobs): show it before asking for confirmation."""
    return camelize(svc.project_footprint(project_id))


@router.delete("/projects/{project_id}", tags=["projects"])
def delete_project(project_id: str, confirm: str = "", svc: AnalysisService = Svc) -> dict:
    """PERMANENTLY delete the project and everything linked to it (requirements and analysis runs, code index and graph, repositories, tickets, briefs, architecture views,
    generated files). `confirm` must be the project's name or id; without it nothing happens (400). Your own repository folders are kept."""
    if not confirm.strip():
        raise ServiceError("confirmation required: pass ?confirm=<project name>")
    return camelize(svc.delete_project(project_id, confirm))


@router.put("/projects/{project_id}/acronym", response_model=ProjectOut, tags=["projects"])
def set_project_acronym(project_id: str, body: AcronymIn, svc: AnalysisService = Svc):
    """Change the prefix of the project's internal ids (REQ-<acronym>-01 ...). 409 once the first id has been issued."""
    return ProjectOut.of(svc.set_project_acronym(project_id, body.acronym))


@router.get("/projects/{project_id}", response_model=ProjectOut, tags=["projects"])
def get_project(project_id: str, svc: AnalysisService = Svc):
    return ProjectOut.of(svc.project(project_id))


@router.get("/onboarding/options", tags=["projects"])
def onboarding_options(svc: AnalysisService = Svc) -> dict:
    return {"users": [local_user()], "techStackOptions": TECH_STACK_OPTIONS, "standardOptions": svc.standards.published_options(),
            "branches": BRANCHES}


@router.get("/stacks", response_model=list[StackOut], tags=["repositories"])
def list_stacks():
    """Technology stacks AAE can scan."""
    return [StackOut(id=s.id, label=s.label, description=s.description, cgc_parsed=s.cgc_parsed, extra_scanner=s.extra_scanner)
            for s in STACKS.values()]


@router.get("/repositories/browse", tags=["repositories"])
def browse_folders(path: str | None = Query(None, max_length=4096), svc: AnalysisService = Svc) -> dict:
    """The sub-folders of `path` on the API machine (the first allowed root when omitted), to pick a repository folder. Only folder names are
    listed, only under RA_REPO_BROWSE_ROOTS (the home folder by default); git repositories and already onboarded folders are marked."""
    return camelize(svc.browse_folders(path))


@router.post("/repositories/inspect", tags=["repositories"])
def inspect_repository(body: InspectIn, svc: AnalysisService = Svc) -> dict:
    """Check a local path or git URL before onboarding: exists, git branch/remote, detected stacks, existing project binding."""
    return svc.repos.inspect(body.location)


@router.get("/projects/{project_id}/repositories", response_model=list[RepositoryOut], tags=["repositories"])
def list_repositories(project_id: str, svc: AnalysisService = Svc):
    return [RepositoryOut.of(r) for r in svc.repos.list(project_id)]


@router.post("/projects/{project_id}/repositories", status_code=201, tags=["repositories"])
def add_repository(project_id: str, body: AddRepositoryIn, svc: AnalysisService = Svc) -> dict:
    """Onboard a repository (local path or git URL). Writes `.aae-repo.config` with the project id into it."""
    repo, job = svc.add_repository(project_id, body.location, name=body.name, branch=body.branch, stacks=body.stacks, scan=body.scan,
                                   description=body.description, visibility=body.visibility, index_markdown=body.index_markdown,
                                   include_subdirectories=body.include_subdirectories, auto_sync=body.auto_sync)
    return {"repository": RepositoryOut.of(repo).model_dump(by_alias=True), "job": JobOut.of(job).model_dump(by_alias=True) if job else None}


@router.get("/projects/{project_id}/repositories/{repo_id}", response_model=RepositoryOut, tags=["repositories"])
def get_repository(project_id: str, repo_id: str, svc: AnalysisService = Svc):
    return RepositoryOut.of(svc.repos.get(project_id, repo_id))


@router.patch("/projects/{project_id}/repositories/{repo_id}", response_model=RepositoryOut, tags=["repositories"])
def update_repository(project_id: str, repo_id: str, body: RepositorySettingsIn, svc: AnalysisService = Svc):
    """Change name/branch/stacks/description/visibility and the ingestion settings (index markdown, include subdirectories, auto-sync)."""
    return RepositoryOut.of(svc.repos.update_settings(project_id, repo_id, **body.model_dump(exclude_none=True)))


@router.post("/projects/{project_id}/repositories/{repo_id}/outputs/markdown", tags=["repositories"])
def generate_markdown_output(project_id: str, repo_id: str, svc: AnalysisService = Svc) -> dict:
    """Generate a structured Markdown overview of the repository from its knowledge graph (saved under ~/.aae/docs)."""
    repo = svc.repos.get(project_id, repo_id)
    text, path = svc.repos.markdown(project_id, repo_id)
    return {"markdown": text, "path": str(path), "filename": f"{repo.name}.md"}


@router.delete("/projects/{project_id}/repositories/{repo_id}", status_code=204, tags=["repositories"])
def remove_repository(project_id: str, repo_id: str, purge_graph: bool = Query(True, alias="purgeGraph"), svc: AnalysisService = Svc):
    svc.repos.remove(project_id, repo_id, purge_graph)


@router.post("/projects/{project_id}/repositories/{repo_id}/scan", response_model=JobOut, status_code=202, tags=["repositories"])
def scan_repository(project_id: str, repo_id: str, svc: AnalysisService = Svc):
    """Scan with CodeGraphContext + AAE scanners and load the result into the project's FalkorDB graph. Poll `GET /api/jobs/{id}`."""
    return JobOut.of(svc.start_scan(project_id, repo_id))


@router.get("/projects/{project_id}/graph", tags=["repositories"])
def graph_summary(project_id: str, svc: AnalysisService = Svc) -> dict:
    """Overview of the project's code graph (FalkorDB)."""
    from requirements_analysis.repos.graph import graph_name

    svc.project(project_id)
    repos = svc.repos.list(project_id)
    try:
        per_repo = [{"repositoryId": r.id, "name": r.name, **svc.repos.graph.summary(project_id, r.path)} for r in repos]
        up = True
    except Exception as e:
        raise RepoError(f"FalkorDB is not reachable: {e}") from e
    totals: dict[str, int] = {}
    for r in per_repo:
        for k, v in r["nodes"].items():
            totals[k] = totals.get(k, 0) + v
    return {"graph": graph_name(project_id), "up": up, "repositories": per_repo, "nodes": dict(sorted(totals.items(), key=lambda kv: -kv[1])),
            "totalNodes": sum(totals.values())}


@router.post("/projects/{project_id}/graph/query", tags=["repositories"])
def graph_query(project_id: str, body: GraphQueryIn, svc: AnalysisService = Svc) -> dict:
    """Run a READ-ONLY Cypher query against the project's graph (e.g. `MATCH (f:Function) RETURN f.name LIMIT 10`)."""
    svc.project(project_id)
    try:
        rows = svc.repos.graph.query(project_id, body.cypher, body.params, body.limit)
    except ValueError as e:
        raise RepoError(str(e)) from e
    return {"rows": rows, "count": len(rows)}


# ---- analysis ------------------------------------------------------------------------
@router.post("/projects/{project_id}/analyses", response_model=JobOut, status_code=202, tags=["analysis"])
def start_analysis(project_id: str, body: AnalysisIn, svc: AnalysisService = Svc):
    """Start an analysis in the background. Poll `GET /api/jobs/{id}` until `status` is succeeded/failed."""
    job = svc.start_analysis(project_id, text=body.text, requirements=body.business_requirements(),
                             mode=body.resolved_mode(), name=body.name, provider=body.provider, model=body.model)
    return JobOut.of(job)


@router.get("/jobs/{job_id}", response_model=JobOut, tags=["analysis"])
def get_job(job_id: str, svc: AnalysisService = Svc):
    return JobOut.of(svc.get_job(job_id))


@router.get("/projects/{project_id}/analyses", tags=["analysis"])
def list_runs(project_id: str, svc: AnalysisService = Svc) -> list[dict]:
    return [{"runId": r["run_id"], "name": r["name"], "createdAt": r["created_at"], "model": r["model"],
             "requirements": r["requirements"], "summary": r["summary"]} for r in svc.list_runs(project_id)]


@router.get("/projects/{project_id}/analyses/{run_id}/export", tags=["analysis"])
def export_run(project_id: str, run_id: str, format: str = "json", svc: AnalysisService = Svc):
    text, mime = svc.export(project_id, run_id, format)
    return Response(text, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{project_id}-{run_id}.{format}"'})


# ---- prioritised requirements -------------------------------------------------------------
@router.get("/projects/{project_id}/requirements", response_model=list[RequirementOut], tags=["requirements"])
def list_requirements(project_id: str, run_id: str = Query("latest", alias="runId"), svc: AnalysisService = Svc):
    """Prioritised requirements of a run (latest by default), human overrides applied. Empty before the first analysis."""
    if not svc.list_runs(project_id):
        return []
    run, ranked = svc.ranked(project_id, run_id)
    progress = svc.delivery_progress(project_id)
    return [requirement_out(run, s, n, progress) for n, s in enumerate(ranked, 1)]


@router.post("/projects/{project_id}/requirements", response_model=JobOut, status_code=202, tags=["requirements"])
def add_requirement(project_id: str, body: AddRequirementIn, svc: AnalysisService = Svc):
    """Add ONE requirement to the project's backlog: it is analysed, gets internal ids, and the backlog is re-prioritised.
    `externalId` (optional) is your own reference and must be unique in the project. Poll `GET /api/jobs/{id}`."""
    job = svc.add_requirement(project_id, title=body.title, description=body.description, external_id=body.external_id,
                              stakeholder=body.stakeholder, provider=body.provider, model=body.model, analyze_impact=body.analyze_impact)
    return JobOut.of(job)


@router.post("/projects/{project_id}/requirements/import", response_model=JobOut, status_code=202, tags=["requirements"])
def import_requirements(project_id: str, body: ImportRequirementsIn, svc: AnalysisService = Svc):
    """Import requirements that are ALREADY IMPLEMENTED: they join the backlog with the status Implemented and are not analysed (no tasks, tickets or scores).
    `format` json / csv / lines uses no LLM, document one call. Requirements the backlog already has are skipped. Poll `GET /api/jobs/{id}`: `result` = `{imported, skipped}`."""
    return JobOut.of(svc.import_requirements(project_id, body.text, body.format, by=body.by))


@router.post("/projects/{project_id}/requirements/analyze", response_model=JobOut, status_code=202, tags=["impact"])
def analyze_requirement_only(project_id: str, body: AnalyzeOnlyIn, svc: AnalysisService = Svc):
    """'Just analyze': describe in detail the changes needed to implement a candidate requirement WITHOUT adding it to the backlog.
    Uses the requirements index (Qdrant), the code index (Qdrant), the code graph (FalkorDB) and the project's standards. Poll
    `GET /api/jobs/{id}`: when succeeded, `result` = `{plan, markdown}`."""
    return JobOut.of(svc.analyze_changes(project_id, title=body.title, description=body.description, external_id=body.external_id,
                                         stakeholder=body.stakeholder, provider=body.provider, model=body.model))


@router.get("/projects/{project_id}/requirements/{ref}/plan", tags=["impact"])
def get_requirement_plan(project_id: str, ref: str, svc: AnalysisService = Svc) -> dict | None:
    """The saved change plan of a requirement (`{plan, markdown}`), or `null` if none has been saved. `ref` = internal or external id."""
    return camelize(svc.get_plan(project_id, ref))


@router.post("/projects/{project_id}/requirements/{ref}/plan", response_model=JobOut, status_code=202, tags=["impact"])
def run_requirement_plan(project_id: str, ref: str, svc: AnalysisService = Svc):
    """Analyze an existing requirement (requirements index + code index + code graph + standards) and SAVE the change plan against the
    project. Poll `GET /api/jobs/{id}`; re-running replaces the saved plan."""
    return JobOut.of(svc.start_requirement_plan(project_id, ref))


@router.post("/projects/{project_id}/requirements/{ref}/tasks/generate", response_model=JobOut, status_code=202, tags=["requirements"])
def generate_requirement_tasks(project_id: str, ref: str, svc: AnalysisService = Svc):
    """Write the implementation tasks of a requirement from its architecture (architect inputs, change plan, diagrams), replace the draft tasks
    and create their Task tickets. Needs a saved change plan (400 otherwise). Poll `GET /api/jobs/{id}`."""
    return JobOut.of(svc.start_generate_tasks(project_id, ref))


@router.get("/projects/{project_id}/requirements/{ref}/quality-tasks", tags=["requirements"])
def list_requirement_quality_tasks(project_id: str, ref: str, svc: AnalysisService = Svc) -> list[dict]:
    """The quality-engineering Task tickets of a requirement, oldest first: one per test level, created with the test cases (`POST .../test-cases/design`)."""
    return camelize([svc.ticket_summary(t) for t in svc.list_quality_tasks(project_id, ref)])


@router.get("/projects/{project_id}/requirements/{ref}/test-cases", tags=["test-cases"])
def get_test_cases(project_id: str, ref: str, svc: AnalysisService = Svc) -> dict:
    """The test cases of a requirement with the result of their last execution, how the test analysis agent designed them (`analysis`: summary, impact on
    earlier cases, warnings, open questions) and whether that is out of date (`stale`)."""
    return camelize(svc.test_case_overview(project_id, ref))


@router.post("/projects/{project_id}/requirements/{ref}/test-cases/design", response_model=JobOut, status_code=202, tags=["test-cases"])
def design_test_cases(project_id: str, ref: str, svc: AnalysisService = Svc):
    """(Re)design the test cases with the test analysis agent (calls an LLM), from the requirement, the architecture (architect inputs, change plan, diagrams,
    impact) and the testing standards. Existing cases are updated, kept or retired, and the quality-engineering tickets that automate them follow (tickets
    somebody started, assigned or edited are kept). Poll `GET /api/jobs/{id}`."""
    return JobOut.of(svc.start_design_test_cases(project_id, ref))


@router.post("/projects/{project_id}/requirements/{ref}/test-cases/run", response_model=JobOut, status_code=202, tags=["test-cases"])
def run_test_cases(project_id: str, ref: str, body: RunTestCasesIn | None = None, svc: AnalysisService = Svc):
    """Run the automated tests whose name carries the id of a test case, in the project's repositories (`caseIds` limits it to some cases). Executes repository
    code on the server: 400 unless `RA_TEST_EXECUTION_ENABLED` is set. Poll `GET /api/jobs/{id}`; the results are saved on the cases."""
    return JobOut.of(svc.start_run_test_cases(project_id, ref, body.case_ids if body else None))


@router.get("/projects/{project_id}/requirements/{ref}/test-cases/data.csv", tags=["test-cases"])
def export_test_data(project_id: str, ref: str, svc: AnalysisService = Svc):
    """The test data of the requirement's test cases as CSV, one row per data set."""
    return Response(svc.test_data_csv(project_id, ref), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="test-data.csv"'})


@router.delete("/projects/{project_id}/requirements/{ref}/plan", status_code=204, tags=["impact"])
def delete_requirement_plan(project_id: str, ref: str, svc: AnalysisService = Svc):
    svc.delete_plan(project_id, ref)


def _brief_out(rec, status, created=None) -> BriefOut:
    return BriefOut(version=rec.version, requirement_id=rec.requirement_id, external_id=rec.external_id, created_at=rec.created_at, created_by=rec.created_by,
                    content_hash=rec.content_hash, project_id=rec.project_id, markdown=rec.markdown, prompt=rec.prompt, content=camelize(rec.content),
                    stale=status["stale"], stale_reasons=status["reasons"], latest_version=status["latest_version"], created=created)


@router.get("/projects/{project_id}/requirements/{ref}/brief", response_model=BriefOut | None, tags=["codegen"])
def get_brief(project_id: str, ref: str, version: int | None = Query(None, ge=1), svc: AnalysisService = Svc):
    """The implementation brief saved for a requirement (latest, or a given `version`): everything generated for it (decomposition, architect
    inputs, change plan, impact, Mermaid diagrams, standards, current source of the code to change) as `markdown`, a ready-to-use code-generation
    `prompt`, and structured `content`. `null` if none has been saved. `stale` = items changed after it was saved."""
    rec, status = svc.get_brief(project_id, ref, version)
    return _brief_out(rec, status) if rec else None


@router.post("/projects/{project_id}/requirements/{ref}/brief", response_model=BriefOut, tags=["codegen"])
def save_brief(project_id: str, ref: str, by: str = "ui-user", svc: AnalysisService = Svc):
    """Assemble the generated items into an implementation brief and save it as a new version (a no-op when nothing changed:
    `created=false`). Briefs are also saved automatically after every analysis."""
    rec, created = svc.build_brief(project_id, ref, by=by)
    return _brief_out(rec, svc.get_brief(project_id, ref, rec.version)[1], created)


@router.get("/projects/{project_id}/requirements/{ref}/brief/versions", response_model=list[BriefMetaOut], tags=["codegen"])
def list_brief_versions(project_id: str, ref: str, svc: AnalysisService = Svc):
    return [BriefMetaOut(**r.model_dump(include=set(BriefMetaOut.model_fields))) for r in svc.list_brief_versions(project_id, ref)]


@router.get("/projects/{project_id}/briefs", response_model=list[BriefMetaOut], tags=["codegen"])
def list_project_briefs(project_id: str, svc: AnalysisService = Svc):
    """Latest implementation brief of every requirement of the project that has one."""
    return [BriefMetaOut(**r.model_dump(include=set(BriefMetaOut.model_fields))) for r in svc.list_project_briefs(project_id)]


@router.put("/projects/{project_id}/requirements/{ref}/assignee", tags=["requirements"])
def assign_requirement(project_id: str, ref: str, body: RequirementAssigneeIn, svc: AnalysisService = Svc) -> dict:
    """Assign a requirement to a person or a coding agent (`assignee` null clears it). A coding agent works all the requirement's tasks and test cases."""
    req = svc.assign_requirement(project_id, ref, body.assignee, body.assignee_type)
    return camelize({"id": req.id, "external_id": req.external_id, "assignee": req.assignee, "assignee_type": req.assignee_type})


@router.get("/projects/{project_id}/requirements/{ref}/work", tags=["requirements"])
def get_requirement_work(project_id: str, ref: str, svc: AnalysisService = Svc) -> dict:
    """The work package of a requirement: its tasks and quality tasks (tickets), test cases, progress and the steps to follow."""
    return camelize(svc.requirement_work_package(project_id, ref))


@router.post("/projects/{project_id}/requirements/{ref}/work/complete", tags=["requirements"])
def complete_requirement_tasks(project_id: str, ref: str, body: CompleteTasksIn, svc: AnalysisService = Svc) -> dict:
    """Mark finished tasks of the requirement as done (only its own tickets can be named). `requirementReady` is true when every task is done."""
    return camelize(svc.complete_requirement_tasks(project_id, ref, body.keys, by=body.by, comment=body.comment))


@router.get("/projects/{project_id}/coding-agents", tags=["projects"])
def get_project_coding_agents(project_id: str, svc: AnalysisService = Svc) -> dict:
    """The coding agents and which of them the project supports (`configured` false = it never chose: every enabled coding agent counts)."""
    return camelize(svc.project_coding_agents(project_id))


@router.put("/projects/{project_id}/coding-agents", tags=["projects"])
def set_project_coding_agents(project_id: str, body: ProjectCodingAgentsIn, svc: AnalysisService = Svc) -> dict:
    """Choose the coding agents the project supports (`agentIds` null = every enabled coding agent again). Project admins only when access is enforced."""
    return camelize(svc.set_project_coding_agents(project_id, body.agent_ids, by=body.by))


@router.get("/projects/{project_id}/agent-setup", tags=["projects"])
def get_agent_setup(project_id: str, client: str, repository_id: str | None = Query(None, alias="repositoryId"), transport: str = "http",
                    mcp_url: str | None = Query(None, alias="mcpUrl"), mcp_dir: str | None = Query(None, alias="mcpDir", max_length=500),
                    svc: AnalysisService = Svc) -> dict:
    """The files a developer copies into a repository so a coding tool (`client`: claude, copilot, antigravity, other) works with AAE on this project:
    the instruction file (CLAUDE.md, AGENTS.md, ...) and the MCP configuration. `repositoryId` makes them specific to one repository; `transport`
    is `http` (default: it connects to the running AAE server's /mcp, or `mcpUrl`) or `stdio` (the tool starts aae-mcp from `mcpDir`)."""
    return camelize(svc.agent_setup(project_id, client, repository_id=repository_id, transport=transport, mcp_url=mcp_url, mcp_dir=mcp_dir))


@router.get("/projects/{project_id}/architect-inputs", tags=["architecture"])
def get_project_architect_inputs(project_id: str, svc: AnalysisService = Svc) -> dict:
    """The project's default architect inputs: saved once, used by every requirement for the fields it leaves empty (all empty when none were saved)."""
    return camelize(svc.get_project_architect_inputs(project_id))


@router.put("/projects/{project_id}/architect-inputs", tags=["architecture"])
def save_project_architect_inputs(project_id: str, body: ArchitectInputsIn, svc: AnalysisService = Svc) -> dict:
    """Save the project's default architect inputs (replacing the saved ones). Plans, diagrams and briefs built with the old ones become out of date."""
    return camelize(svc.save_project_architect_inputs(project_id, decisions=body.decisions, constraints=body.constraints, rationale=body.rationale,
                                                      stacks=body.stacks, by=body.by))


@router.get("/projects/{project_id}/requirements/{ref}/architect-inputs", tags=["architecture"])
def get_architect_inputs(project_id: str, ref: str, svc: AnalysisService = Svc) -> dict:
    """The architect's decisions, constraints and rationale for a requirement. They steer the generated diagrams."""
    return camelize(svc.get_architect_inputs(project_id, ref))


@router.put("/projects/{project_id}/requirements/{ref}/architect-inputs", tags=["architecture"])
def save_architect_inputs(project_id: str, ref: str, body: ArchitectInputsIn, svc: AnalysisService = Svc) -> dict:
    """Save the architect inputs. Existing diagrams become `stale` until regenerated."""
    return camelize(svc.save_architect_inputs(project_id, ref, decisions=body.decisions, constraints=body.constraints, rationale=body.rationale, by=body.by, stacks=body.stacks))


@router.get("/projects/{project_id}/requirements/{ref}/diagrams", tags=["architecture"])
def get_requirement_diagrams(project_id: str, ref: str, svc: AnalysisService = Svc) -> dict:
    """Mermaid architecture diagrams of a requirement (`items[].mermaid`), generated after its analysis from the change plan and the architect
    inputs. `stale` is true when the plan or the architect inputs changed since they were generated."""
    return camelize(svc.get_diagrams(project_id, ref))


@router.post("/projects/{project_id}/requirements/{ref}/diagrams", response_model=JobOut, status_code=202, tags=["architecture"])
def regenerate_requirement_diagrams(project_id: str, ref: str, svc: AnalysisService = Svc):
    """Regenerate the diagrams from the saved change plan and the current architect inputs (409/400 if the requirement was never analyzed)."""
    return JobOut.of(svc.start_diagrams(project_id, ref))


@router.get("/projects/{project_id}/diagrams", tags=["architecture"])
def list_project_diagrams(project_id: str, svc: AnalysisService = Svc) -> list[dict]:
    """All requirements of the project that have architecture diagrams."""
    return camelize(svc.list_project_diagrams(project_id))


@router.post("/projects/{project_id}/architecture/combine", response_model=JobOut, status_code=202, tags=["architecture"])
def combine_diagrams(project_id: str, body: CombineDiagramsIn, svc: AnalysisService = Svc):
    """Combine the diagrams of the whole project (or of `requirementIds`) into one architecture view and save it. The finished job's `result` is the view."""
    return JobOut.of(svc.start_combine_diagrams(project_id, body.requirement_ids, body.name, body.use_llm, body.provider, body.model, body.by))


@router.get("/projects/{project_id}/architecture/views", tags=["architecture"])
def list_architecture_views(project_id: str, svc: AnalysisService = Svc) -> list[dict]:
    """Saved combined architecture views; `stale` when a source requirement's diagrams changed since."""
    return camelize(svc.list_architecture_views(project_id))


@router.get("/projects/{project_id}/architecture/views/{view_id}", tags=["architecture"])
def get_architecture_view(project_id: str, view_id: int, svc: AnalysisService = Svc) -> dict:
    return camelize(svc.get_architecture_view(project_id, view_id))


@router.delete("/projects/{project_id}/architecture/views/{view_id}", status_code=204, tags=["architecture"])
def delete_architecture_view(project_id: str, view_id: int, svc: AnalysisService = Svc):
    svc.delete_architecture_view(project_id, view_id)


@router.get("/agents", tags=["tickets"])
def list_agents(svc: AnalysisService = Svc) -> list[dict]:
    """AI agents that can be assigned tickets (like users) and work on them through the API / MCP tools."""
    return camelize([a.model_dump() for a in svc.tickets.agents()])


@router.post("/agents", status_code=201, tags=["tickets"])
def create_agent(body: AgentIn, svc: AnalysisService = Svc) -> dict:
    return camelize(svc.tickets.create_agent(body.name, body.description, body.ticket_types).model_dump())


@router.patch("/agents/{agent_id}", tags=["tickets"])
def update_agent(agent_id: str, body: AgentPatch, svc: AnalysisService = Svc) -> dict:
    """Edit an agent or disable it (a disabled agent cannot be assigned new tickets)."""
    return camelize(svc.tickets.update_agent(agent_id, **body.model_dump(exclude_unset=True)).model_dump())


@router.get("/projects/{project_id}/tickets/meta", tags=["tickets"])
def ticket_meta(project_id: str, svc: AnalysisService = Svc) -> dict:
    """Issue types (with allowed parents), statuses (with allowed transitions), priorities, link types and the queue counts."""
    return camelize(svc.ticket_meta(project_id))


@router.post("/projects/{project_id}/tickets/suggest", tags=["tickets"])
def suggest_ticket_context(project_id: str, body: TicketSuggestIn, svc: AnalysisService = Svc) -> dict:
    """AA-RAG preview for a ticket being created: impacted systems, related decisions, technology / standards and artifacts worth linking."""
    return camelize(svc.suggest_ticket_context(project_id, body.type, body.description))


@router.get("/projects/{project_id}/tickets", tags=["tickets"])
def list_tickets(project_id: str, status: str | None = None, type: str | None = None, assignee: str | None = None, q: str = "",
                 reporter: str | None = None, assignee_type: str | None = Query(None, alias="assigneeType"), parent_key: str | None = Query(None, alias="parentKey"), svc: AnalysisService = Svc) -> list[dict]:
    """Tickets of the project, newest first. Filters: status, type, assignee, reporter, parentKey (children of a ticket), q (text search)."""
    return camelize([svc.ticket_summary(t) for t in svc.list_tickets(project_id, status=status, type=type, assignee=assignee, q=q, reporter=reporter, parent_key=parent_key,
                                                                     assignee_type=assignee_type)])


@router.post("/projects/{project_id}/tickets", status_code=201, tags=["tickets"])
def create_ticket(project_id: str, body: TicketIn, svc: AnalysisService = Svc) -> dict:
    """Create a ticket (an AAE intermediate type, Task or Bug). The parent must be an allowed type: Task and Bug may go under an AAE type."""
    return camelize(svc.create_ticket(project_id, type=body.type, title=body.title, description=body.description, priority=body.priority, assignee=body.assignee, assignee_type=body.assignee_type,
                                      parent_key=body.parent_key, labels=body.labels, architecture=body.architecture, artifacts=body.artifacts,
                                      standards=[s.model_dump() for s in body.standards], reporter=body.by).model_dump())


@router.get("/projects/{project_id}/tickets/{key}", tags=["tickets"])
def get_ticket(project_id: str, key: str, svc: AnalysisService = Svc) -> dict:
    """A ticket with its parent, children, links, comments, activity (audit) and the transitions allowed from its status."""
    return camelize(svc.ticket_detail(project_id, key))


@router.patch("/projects/{project_id}/tickets/{key}", tags=["tickets"])
def update_ticket(project_id: str, key: str, body: TicketPatch, svc: AnalysisService = Svc) -> dict:
    fields = body.model_dump(exclude={"by"}, exclude_unset=True)
    if "assignee" in fields and fields["assignee"] is None:
        fields["assignee"] = ""  # an explicit null unassigns
    svc.update_ticket(project_id, key, actor=body.by, **fields)
    return camelize(svc.ticket_detail(project_id, key))


@router.post("/projects/{project_id}/tickets/{key}/analysis", response_model=JobOut, status_code=202, tags=["tickets"])
def analyze_ticket(project_id: str, key: str, svc: AnalysisService = Svc):
    """Analyze a Task or Bug ticket (what implementing it would change: related code, endpoints, standards, steps, risks) and SAVE the result on the ticket
    (`analysis` in `GET /tickets/{key}`; replaced by a new analysis). Poll `GET /api/jobs/{id}`."""
    return JobOut.of(svc.start_ticket_analysis(project_id, key))


@router.post("/projects/{project_id}/tickets/{key}/transition", tags=["tickets"])
def transition_ticket(project_id: str, key: str, body: TicketTransitionIn, svc: AnalysisService = Svc) -> dict:
    svc.project(project_id)
    svc.tickets.transition(project_id, key, body.status, actor=body.by)
    return camelize(svc.ticket_detail(project_id, key))


@router.post("/projects/{project_id}/tickets/{key}/comments", status_code=201, tags=["tickets"])
def comment_ticket(project_id: str, key: str, body: TicketCommentIn, svc: AnalysisService = Svc) -> dict:
    svc.project(project_id)
    return camelize(svc.tickets.add_comment(project_id, key, body.by, body.body).model_dump())


@router.post("/projects/{project_id}/tickets/{key}/links", status_code=201, tags=["tickets"])
def link_ticket(project_id: str, key: str, body: TicketLinkIn, svc: AnalysisService = Svc) -> dict:
    """Link to another ticket: `blocks`, `is blocked by` or `relates to`."""
    svc.project(project_id)
    svc.tickets.link(project_id, key, body.key, body.type, actor=body.by)
    return camelize(svc.ticket_detail(project_id, key))


@router.delete("/projects/{project_id}/tickets/{key}/links/{other}", status_code=204, tags=["tickets"])
def unlink_ticket(project_id: str, key: str, other: str, svc: AnalysisService = Svc):
    svc.project(project_id)
    svc.tickets.unlink(project_id, key, other)


@router.delete("/projects/{project_id}/tickets/{key}", status_code=204, tags=["tickets"])
def delete_ticket(project_id: str, key: str, svc: AnalysisService = Svc):
    svc.project(project_id)
    svc.tickets.delete(project_id, key)


@router.get("/projects/{project_id}/requirements/{ref}/impact", response_model=ImpactOut | None, tags=["impact"])
def get_impact(project_id: str, ref: str, svc: AnalysisService = Svc):
    """Impact of a requirement on the project's existing code (Qdrant semantic search + FalkorDB graph + LLM). `ref` = internal or
    external id. `null` when no impact analysis has been run for it."""
    imp = svc.get_impact(project_id, ref)
    return ImpactOut.model_validate(imp.model_dump()) if imp else None


@router.post("/projects/{project_id}/requirements/{ref}/impact", response_model=JobOut, status_code=202, tags=["impact"])
def run_impact(project_id: str, ref: str, svc: AnalysisService = Svc):
    """(Re)run the impact analysis, e.g. after rescanning a repository. Poll `GET /api/jobs/{id}`."""
    return JobOut.of(svc.start_impact(project_id, ref))


@router.get("/projects/{project_id}/code/search", tags=["impact"])
def search_code(project_id: str, q: str, limit: int = Query(10, ge=1, le=30), kind: list[str] = Query(default=[]), svc: AnalysisService = Svc) -> list[dict]:
    """Semantic search over the project's indexed code (functions, classes, endpoints, docs, stack assets)."""
    return [{k: h[k] for k in ("score", "repository", "kind", "name", "path", "line", "text")} for h in svc.search_code(project_id, q, limit, kind or None)]


def _attachment_out(project_id: str, a: dict) -> dict:
    return camelize({**a, "url": f"/api/projects/{project_id}/attachments/{a['id']}/content"})


@router.post("/projects/{project_id}/requirements/{ref}/attachments", status_code=201, tags=["attachments"])
async def upload_attachments(project_id: str, ref: str, files: list[UploadFile] = File(...), caption: str = Form(""), by: str = Form("ui-user"), svc: AnalysisService = Svc) -> dict:
    """Attach screenshots / images (PNG, JPEG, GIF, WebP; up to 10 MB each, 10 files per request) to a requirement (internal or external id).
    Each file is validated by decoding it; files that fail are reported in `rejected` without failing the others. A coding agent gets them through the MCP server."""
    if len(files) > 10:
        raise AttachmentError("at most 10 files per request")
    uploaded, rejected = [], []
    for f in files:
        data = await f.read(MAX_BYTES + 1)
        try:
            a, created = await run_in_threadpool(svc.add_attachment, project_id, ref, f.filename or "image", data, caption, by)
            uploaded.append({**a.model_dump(), "created": created})
        except AttachmentError as e:
            rejected.append({"filename": f.filename, "error": str(e), "status": e.status})
    if rejected and not uploaded:
        err = TooLarge if any(r["status"] == 413 for r in rejected) else AttachmentError  # report the most specific problem
        raise err("; ".join(f"{r['filename']}: {r['error']}" for r in rejected))
    return {"uploaded": [_attachment_out(project_id, a) for a in uploaded], "rejected": camelize(rejected)}


@router.get("/projects/{project_id}/requirements/{ref}/attachments", tags=["attachments"])
def list_attachments(project_id: str, ref: str, svc: AnalysisService = Svc) -> list[dict]:
    """Images of a requirement: the requirement's own images (`scope` is always `own`)."""
    return [_attachment_out(project_id, a) for a in svc.list_attachments(project_id, ref)]


@router.get("/projects/{project_id}/requirements/{ref}/context", tags=["attachments"])
def requirement_context(project_id: str, ref: str, svc: AnalysisService = Svc) -> dict:
    """Everything a coding agent needs about a requirement as one Markdown document (requirement, tasks, test cases, implementation brief, matching code, tickets,
    attached images listed) plus the structured parts. The pictures themselves come from `/attachments/{id}/content` or the MCP tool `get_requirement_context`."""
    ctx = svc.requirement_context(project_id, ref)
    return camelize({**ctx, "attachments": [{**a, "url": f"/api/projects/{project_id}/attachments/{a['id']}/content"} for a in ctx["attachments"]]})


@router.get("/projects/{project_id}/attachments/{attachment_id}/content", tags=["attachments"])
def attachment_content(project_id: str, attachment_id: str, max_dimension: int | None = Query(None, alias="maxDimension", ge=16, le=4096), svc: AnalysisService = Svc):
    """The image. `maxDimension` scales it down (thumbnails, or an agent-sized copy). Served inline with `nosniff`, never as HTML."""
    a, data, ctype = svc.attachment_content(project_id, attachment_id, max_dimension)
    return Response(content=data, media_type=ctype, headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff",
                                                              "Content-Disposition": f'inline; filename="{a.filename}"'})


@router.patch("/projects/{project_id}/attachments/{attachment_id}", tags=["attachments"])
def update_attachment(project_id: str, attachment_id: str, body: CaptionIn, svc: AnalysisService = Svc) -> dict:
    return _attachment_out(project_id, svc.set_attachment_caption(project_id, attachment_id, body.caption).model_dump())


@router.delete("/projects/{project_id}/attachments/{attachment_id}", status_code=204, tags=["attachments"])
def delete_attachment(project_id: str, attachment_id: str, svc: AnalysisService = Svc):
    svc.delete_attachment(project_id, attachment_id)


@router.get("/projects/{project_id}/code/classes", tags=["repository analysis"])
def list_classes(project_id: str, repository_id: str | None = Query(None, alias="repositoryId"), category: str | None = None, q: str = "",
                 limit: int = Query(200, ge=1, le=2000), svc: AnalysisService = Svc) -> dict:
    """The project's classes with their purpose: category, one-line summary, operations (embedded by purpose when a repository is scanned)."""
    return camelize(svc.list_classes(project_id, repository_id=repository_id, category=category, q=q, limit=limit))


@router.get("/projects/{project_id}/code/classes/requirements", tags=["repository analysis"])
def requirements_for_class(project_id: str, name: str, path: str | None = None, limit: int = Query(8, ge=1, le=30), min_score: float = Query(0.0, alias="minScore"),
                           svc: AnalysisService = Svc) -> dict:
    """Requirements of the current backlog whose embedding is closest to a class's purpose (`score` = cosine, `relevance` = standard deviations above the rest)."""
    return camelize(svc.requirements_for_class(project_id, name, path, limit=limit, min_score=min_score))


@router.get("/projects/{project_id}/requirements/{ref}/related-code", tags=["repository analysis"])
def related_code(project_id: str, ref: str, limit: int = Query(8, ge=1, le=30), min_score: float = Query(0.0, alias="minScore"), category: str | None = None,
                 include_tests: bool = Query(False, alias="includeTests"), svc: AnalysisService = Svc) -> dict:
    """Classes whose purpose matches a requirement (internal or external id), best first, by embedding similarity."""
    return camelize(svc.related_code(project_id, ref, limit=limit, min_score=min_score, category=category, include_tests=include_tests))


@router.get("/projects/{project_id}/traceability", tags=["repository analysis"])
def traceability(project_id: str, min_relevance: float | None = Query(None, alias="minRelevance"), min_score: float | None = Query(None, alias="minScore"),
                 per_requirement: int = Query(3, alias="perRequirement", ge=1, le=10), include_tests: bool = Query(False, alias="includeTests"),
                 svc: AnalysisService = Svc) -> dict:
    """Requirement -> classes matrix over the backlog, with the requirements no class matches. A match needs `relevance` >= minRelevance (default 3), or cosine >= minScore for tiny projects."""
    return camelize(svc.traceability(project_id, min_relevance=min_relevance, min_score=min_score, per_requirement=per_requirement, include_tests=include_tests))


@router.post("/projects/{project_id}/repositories/{repo_id}/purposes/describe", tags=["repository analysis"])
def describe_repository(project_id: str, repo_id: str, svc: AnalysisService = Svc) -> dict:
    """Rebuild the class-purpose embeddings from the repository's code graph without rescanning (local embeddings, no LLM, only changed classes are embedded)."""
    return camelize(svc.describe_repository(project_id, repo_id))


@router.post("/projects/{project_id}/repositories/{repo_id}/purposes/refine", response_model=JobOut, status_code=202, tags=["repository analysis"])
def refine_purposes(project_id: str, repo_id: str, limit: int = Query(120, ge=1, le=500), svc: AnalysisService = Svc):
    """OPTIONAL, costs tokens: the LLM writes one-line purposes for classes without a docstring (batched, capped by `limit`, names and operations only; the Impact Analysis Agent's model)."""
    return JobOut.of(svc.start_refine_purposes(project_id, repo_id, limit=limit))


@router.get("/projects/{project_id}/requirements/summary", response_model=SummaryOut, tags=["requirements"])
def requirements_summary(project_id: str, run_id: str = Query("latest", alias="runId"), svc: AnalysisService = Svc):
    return summary_out(svc.get_run(project_id, run_id) if svc.list_runs(project_id) else None)


@router.get("/projects/{project_id}/requirements/{req_id}", response_model=RequirementOut, tags=["requirements"])
def get_requirement(project_id: str, req_id: str, run_id: str = Query("latest", alias="runId"), svc: AnalysisService = Svc):
    """`req_id` may be the internal (REQ-AAE-07) or the external id (M1)."""
    run, ranked = svc.ranked(project_id, run_id)
    req_id = svc.resolve_requirement_id(project_id, req_id, run.run_id)
    progress = svc.delivery_progress(project_id)
    return next(requirement_out(run, s, n, progress) for n, s in enumerate(ranked, 1) if s.id == req_id)


@router.patch("/projects/{project_id}/requirements/{req_id}/priority", response_model=RequirementOut, tags=["requirements"])
def adjust_priority(project_id: str, req_id: str, body: PriorityIn, svc: AnalysisService = Svc):
    """Human override of the agent's priority and/or rank (`clear=true` restores the agent's judgement)."""
    sub = svc.adjust(project_id, req_id, run_id=body.run_id, priority=body.priority, rank=body.rank, note=body.note,
                     by=body.by, clear=body.clear)
    run, ranked = svc.ranked(project_id, body.run_id)
    req_id = sub.id
    progress = svc.delivery_progress(project_id)
    return next(requirement_out(run, s, n, progress) for n, s in enumerate(ranked, 1) if s.id == req_id)


@router.patch("/projects/{project_id}/requirements/{req_id}/status", response_model=RequirementOut, tags=["requirements"])
def set_requirement_status(project_id: str, req_id: str, body: StatusIn, svc: AnalysisService = Svc):
    """Move a requirement to a lifecycle status: In Review, Approved, In Progress, Implemented or Deferred. Every change is kept in `statusHistory`.
    `suggestedStatus` says what the progress of its Task tickets points to; it is never applied automatically."""
    run0 = svc.get_run(project_id, body.run_id)
    resolved = svc.resolve_requirement_id(project_id, req_id, run0.run_id)
    svc.set_status(project_id, resolved, body.status, note=body.note, by=body.by)
    run, ranked = svc.ranked(project_id, body.run_id)
    progress = svc.delivery_progress(project_id)
    return next(requirement_out(run, s, n, progress) for n, s in enumerate(ranked, 1) if s.id == resolved)


# ---- knowledge ---------------------------------------------------------------------------
@router.get("/knowledge/search", tags=["knowledge"])
def search_knowledge(q: str, op: list[str] = Query(default=[]), limit: int = Query(5, ge=1, le=20),
                     svc: AnalysisService = Svc) -> list[dict]:
    return svc.search_knowledge(q, op, limit)


class IngestIn(BaseModel):
    recreate: bool = False


@router.post("/knowledge/ingest", tags=["knowledge"])
def ingest_knowledge(body: IngestIn, svc: AnalysisService = Svc) -> dict:
    """Load the bundled business-analysis knowledge base into Qdrant (what `aae ingest` calls while the server is running)."""
    from requirements_analysis.ingestion.load import ingest_knowledge as ingest

    return ingest(svc.kb, recreate=body.recreate)


def create_app(service: AnalysisService | None = None, auto_sync: bool = False) -> FastAPI:
    """`auto_sync=True` starts a background thread that rescans repositories (with auto-sync on) whose git state changed."""
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        svc = None
        if auto_sync:
            svc = app.state.service or AnalysisService()
            app.state.service = svc
            svc.start_auto_sync(float(os.getenv("AAE_AUTO_SYNC_SECONDS", "60")))
        yield
        if svc:
            svc.stop_auto_sync()

    app = FastAPI(title="AAE API - Agentic Architecture Evolution", version="0.1.0", lifespan=lifespan)
    app.state.service = service
    origins = os.getenv("AAE_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(ServiceError)
    @app.exception_handler(StandardsError)
    @app.exception_handler(RepoError)
    @app.exception_handler(TicketError)
    @app.exception_handler(SettingsError)
    @app.exception_handler(AttachmentError)
    async def _service_error(_: Request, exc: ServiceError | StandardsError | RepoError | TicketError | SettingsError | AttachmentError):
        return JSONResponse({"detail": str(exc)}, status_code=exc.status)

    app.include_router(router)
    app.include_router(standards_router)
    app.include_router(settings_router)
    return app


app = create_app(auto_sync=os.getenv("AAE_AUTO_SYNC", "1") != "0")
