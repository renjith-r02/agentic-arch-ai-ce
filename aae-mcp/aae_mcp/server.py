"""MCP server for AAE (Agentic Architecture Evolution). Tools let an AI assistant run and review requirements analysis for a project.

stdio (default):   uv run aae-mcp
HTTP (streamable): uv run aae-mcp --transport streamable-http --port 8001
"""
from __future__ import annotations

import argparse
import json
from typing import Annotated, Literal

import base64
from pathlib import Path

from mcp.server.mcpserver import Image, MCPServer
from pydantic import Field

from requirements_analysis.agent.models import BusinessRequirement
from requirements_analysis.service import AnalysisService, ServiceError

INSTRUCTIONS = """AAE (Agentic Architecture Evolution) requirements-analysis tools. Typical flow: list_projects -> analyze_requirements (pass the whole \
requirements document as `text`) -> list_prioritized_requirements -> adjust_requirement_priority when the user \
disagrees with the agent. Analysis calls an LLM per requirement and can take several minutes; use wait=false and \
poll get_analysis_job for large documents. Effort is measured in coding tokens (what a coding agent needs to write \
and test the work).

To IMPLEMENT a requirement, call get_requirement_context first: it returns the full context (requirement, tasks, test cases, implementation brief, matching code, \
tickets) and the attached screenshots / mock-ups as images."""

_service: AnalysisService | None = None


def service() -> AnalysisService:
    global _service
    if _service is None:
        _service = AnalysisService()
    return _service


def set_service(svc: AnalysisService | None) -> None:
    """Inject a service (tests, embedding)."""
    global _service
    _service = svc


def _brief(s: BusinessRequirement, rank: int) -> dict:
    return {"rank": rank, "id": s.id, "externalId": s.external_id, "title": s.title, "priority": s.effective_priority, "moscow": s.moscow,
            "impact": s.impact, "effortTokens": s.effort_tokens, "effort": s.effort, "quadrant": s.quadrant,
            "module": f"{s.module} / {s.sub_module}", "wiegersScore": s.wiegers_score,
            "overriddenByHuman": s.overridden, "status": s.status}


def _full(s: BusinessRequirement, rank: int) -> dict:
    return {**_brief(s, rank), "statement": s.statement or s.description, "impactRationale": s.impact_rationale,
            "priorityRationale": s.priority_rationale, "agentPriority": s.llm_priority, "agentRank": s.llm_rank,
            "humanPriority": s.human_priority, "humanRank": s.human_rank, "acceptanceCriteria": s.acceptance_criteria,
            "qualityIssues": s.quality_issues, "tasks": [t.model_dump() for t in s.tasks],
            "wiegers": {"benefit": s.benefit, "penalty": s.penalty, "cost": s.cost, "risk": s.risk},
            "history": [h.model_dump() for h in s.history], "statusHistory": [h.model_dump() for h in s.status_history]}


def _job(j) -> dict:
    return {"jobId": j.id, "projectId": j.project_id, "status": j.status, "runId": j.run_id, "error": j.error,
            "progress": j.progress[-10:]}


def build_server() -> MCPServer:
    mcp = MCPServer("aae-requirements", instructions=INSTRUCTIONS)

    @mcp.tool()
    def get_portfolio_overview() -> dict:
        """Portfolio overview: totals (projects, repositories, graph nodes, requirements, analyzed, briefs, standards), every project with its knowledge
        repositories (stacks, scan status, graph/code-index sizes, readiness), requirement counts and the standards that apply, and all standards."""
        return service().overview()

    @mcp.tool()
    def list_projects(search: str = "") -> list[dict]:
        """List AAE projects (id, name, status, team)."""
        return [{"id": p.id, "name": p.name, "status": p.status, "team": p.team, "description": p.description}
                for p in service().projects.list(search=search)]

    @mcp.tool()
    def create_project(name: str, description: str = "", owner_id: str | None = None,
                       tech_stack: list[str] | None = None, repository_url: str = "", acronym: str = "") -> dict:
        """Create a project to attach analyses to. Fails if the name already exists. `acronym` (2-8 letters/digits, derived from the name when empty) prefixes
        its internal ids: REQ-<acronym>-01 requirements, TC-<acronym>-01 test cases, TSK-<acronym>-01 tasks."""
        from requirements_analysis.projects import ProjectExists

        try:
            p = service().projects.create(name=name, description=description, owner_id=owner_id,
                                          tech_stack=tech_stack, repository_url=repository_url, acronym=acronym)
        except ProjectExists as e:
            raise ValueError(str(e)) from e
        return {"id": p.id, "name": p.name, "acronym": p.acronym}

    @mcp.tool()
    def get_project_deletion_preview(project_id: str) -> dict:
        """What deleting a project would remove: counts of requirements, analysis runs, tickets, briefs, views, repositories, code chunks and graph nodes, the
        repositories involved and any running jobs. Show it to the user before calling delete_project."""
        return service().project_footprint(project_id)

    @mcp.tool()
    def delete_project(project_id: str, confirm_name: str) -> dict:
        """PERMANENTLY delete a project and everything linked to it (requirements, analysis runs, code index and graph, repositories, tickets, briefs, architecture
        views, files AAE generated). IRREVERSIBLE: only call it after the user has explicitly asked for this project to be deleted, and pass the
        project's exact name as confirm_name. The user's own repository folders are kept."""
        return service().delete_project(project_id, confirm_name)

    @mcp.tool()
    def analyze_requirements(
        project_id: str,
        text: Annotated[str | None, Field(description="Whole requirements document (BRD/PRD/notes). Requirements are extracted automatically")] = None,
        requirements: Annotated[list[dict] | None, Field(description="Alternative to text: [{id,title,description}] where id is YOUR (external) id; the system assigns internal ids")] = None,
        name: str | None = None,
        wait: Annotated[bool, Field(description="Block until finished (up to timeout_seconds); false returns a job id immediately")] = True,
        timeout_seconds: int = 900,
        top: Annotated[int, Field(description="How many top-ranked items to include when waiting")] = 15,
    ) -> dict:
        """Analyse business requirements for a project: break each into tasks, score impact and effort
        (coding tokens), prioritise (MoSCoW/Wiegers/effort-impact) and store the result."""
        svc = service()
        reqs = [BusinessRequirement(**r) for r in requirements] if requirements else None
        job = svc.start_analysis(project_id, text=text, requirements=reqs, mode="list" if reqs and not text else "document", name=name)
        if not wait:
            return _job(job)
        job = svc.wait(job.id, timeout_seconds)
        out = _job(job)
        if job.status == "succeeded":
            run, ranked = svc.ranked(project_id, job.run_id)
            out.update(summary=run.summary, total=len(ranked), topRequirements=[_brief(s, n) for n, s in enumerate(ranked[:top], 1)])
        elif job.status == "failed":
            raise ValueError(job.error)
        return out

    @mcp.tool()
    def import_implemented_requirements(
        project_id: str,
        text: Annotated[str, Field(description="The requirements, in `format`")],
        format: Annotated[Literal["json", "csv", "lines", "document"], Field(description="json: list of {id, title, description, module, acceptance_criteria}; csv: the same as columns; lines: one per line; document: free text (CALLS AN LLM once)")] = "json",
        by: str = "mcp-user", timeout_seconds: int = 600) -> dict:
        """Import requirements that are ALREADY IMPLEMENTED (e.g. of an existing system): they join the backlog with the status Implemented and are not analysed (no tasks,
        tickets or scores). Ones the backlog already has (same id, or same title without an id) are skipped. Returns the new internal ids and what was skipped."""
        svc = service()
        job = svc.wait(svc.import_requirements(project_id, text, format, by=by).id, timeout_seconds)
        if job.status != "succeeded":
            raise ValueError(job.error or f"the import did not finish ({job.status})")
        return {**(job.result or {}), "log": job.progress}

    @mcp.tool()
    def add_requirement(
        project_id: str, title: str, description: str = "",
        external_id: Annotated[str | None, Field(description="Your own reference (e.g. JIRA-123); must be unique in the project. Optional")] = None,
        stakeholder: str | None = None, analyze_impact: bool = True, wait: bool = True, timeout_seconds: int = 600) -> dict:
        """Add ONE requirement to a project's backlog: it is analysed into a scored requirement with one to many tasks (internal id REQ-<acronym>-07,
        plus your external id), and the whole backlog is re-prioritised (human overrides are kept)."""
        svc = service()
        try:
            before = {s.id for s in svc.ranked(project_id)[1]}
        except ServiceError:
            before = set()  # no backlog yet
        job = svc.add_requirement(project_id, title=title, description=description, external_id=external_id, stakeholder=stakeholder,
                                  analyze_impact=analyze_impact)
        if not wait:
            return _job(job)
        job = svc.wait(job.id, timeout_seconds)
        out = _job(job)
        if job.status == "failed":
            raise ValueError(job.error)
        if job.status == "succeeded":
            run, ranked = svc.ranked(project_id, job.run_id)
            out["added"] = [_brief(s, n) for n, s in enumerate(ranked, 1) if s.id not in before]
            out["total"] = len(ranked)
            imp = svc.get_impact(project_id, external_id or next((s.id for s in ranked if s.id not in before), ""))
            if imp:
                out["impact"] = {"risk": imp.risk, "summary": imp.summary, "files": imp.files[:15], "endpoints": imp.endpoints}
        return out

    @mcp.tool()
    def analyze_requirement_changes(
        project_id: str, title: str, description: str = "",
        external_id: Annotated[str | None, Field(description="Your own reference, only shown in the plan")] = None,
        stakeholder: str | None = None, format: Literal["markdown", "json"] = "markdown", timeout_seconds: int = 600) -> str | dict:
        """'Just analyze': a detailed description of the changes required to implement a candidate requirement, WITHOUT adding it to the backlog.
        Inputs: similar requirements in the backlog (Qdrant requirements index), related code (Qdrant code index + FalkorDB graph: callers,
        endpoints) and the project's standards. Returns the plan as Markdown (files/symbols to modify or create, API/data/config/test changes,
        implementation steps, risks, effort) or as JSON."""
        svc = service()
        job = svc.wait(svc.analyze_changes(project_id, title=title, description=description, external_id=external_id, stakeholder=stakeholder).id, timeout_seconds)
        if job.status != "succeeded" or not job.result:
            raise ValueError(job.error or f"analysis did not finish ({job.status})")
        return job.result["markdown"] if format == "markdown" else job.result["plan"]

    @mcp.tool()
    def get_requirement_change_plan(project_id: str, requirement_id: str, rerun: bool = False, format: Literal["markdown", "json"] = "markdown", timeout_seconds: int = 600) -> str | dict:
        """The saved change plan of a requirement already in the backlog (accepts an internal or external id).
        If none exists, or rerun=true, it is generated now from the requirements index, code index, code graph and standards, and SAVED
        against the project."""
        svc = service()
        saved = None if rerun else svc.get_plan(project_id, requirement_id)
        if saved is None:
            job = svc.wait(svc.start_requirement_plan(project_id, requirement_id).id, timeout_seconds)
            if job.status != "succeeded":
                raise ValueError(job.error or f"analysis did not finish ({job.status})")
            saved = svc.get_plan(project_id, requirement_id)
        return saved["markdown"] if format == "markdown" else saved["plan"]

    @mcp.tool()
    def get_implementation_brief(
        project_id: str, requirement_id: str, format: Literal["prompt", "markdown", "json"] = "prompt", version: int | None = None, refresh: bool = False) -> str | dict:
        """The saved implementation brief of a requirement, for CODE GENERATION: requirement with its tasks and acceptance criteria,
        binding architect inputs, change plan (files/symbols to change), impact, Mermaid diagrams, applicable standards and the current source of the
        code to modify. format=prompt returns instructions for a coding LLM followed by the brief (use this to implement the requirement);
        markdown returns only the brief; json the structured content. refresh=true first saves a new version from the latest generated items.
        A brief is saved automatically after every analysis (get_requirement_change_plan)."""
        svc = service()
        if refresh:
            svc.build_brief(project_id, requirement_id, by="mcp-user")
        rec, status = svc.get_brief(project_id, requirement_id, version)
        if rec is None:
            raise ValueError("no implementation brief yet: analyze the requirement first (get_requirement_change_plan)")
        header = f"<!-- brief v{rec.version} saved {rec.created_at}{' — OUT OF DATE: ' + ' '.join(status['reasons']) if status['stale'] else ''} -->\n"
        return {"prompt": header + rec.prompt, "markdown": header + rec.markdown, "json": {**rec.content, "version": rec.version, "stale": status["stale"]}}[format]

    @mcp.tool()
    def list_implementation_briefs(project_id: str) -> list[dict]:
        """Requirements of the project that have a saved implementation brief (latest version of each)."""
        return [{"requirementId": r.requirement_id, "externalId": r.external_id, "version": r.version, "createdAt": r.created_at, "createdBy": r.created_by}
                for r in service().list_project_briefs(project_id)]

    @mcp.tool()
    def save_architect_inputs(project_id: str, requirement_id: str, decisions: str = "", constraints: str = "", rationale: str = "", by: str = "mcp-user",
                             stacks: list[str] | None = None) -> dict:
        """Record the architect's decisions, constraints and rationale for a requirement. They steer its architecture diagrams
        (existing diagrams become stale until regenerated with get_requirement_diagrams rerun=true). `stacks` lists coding standard stacks
        (e.g. ["Spring Boot", "React Native"]) whose published coding standards are added to the implementation brief; omit to keep the saved ones."""
        return service().save_architect_inputs(project_id, requirement_id, decisions=decisions, constraints=constraints, rationale=rationale, by=by, stacks=stacks)

    @mcp.tool()
    def get_project_architect_inputs(project_id: str) -> dict:
        """The project's default architect inputs (decisions, constraints, rationale, stacks), saved once and used by every requirement for the
        fields it leaves empty. All empty when none were saved."""
        return service().get_project_architect_inputs(project_id)

    @mcp.tool()
    def save_project_architect_inputs(project_id: str, decisions: str = "", constraints: str = "", rationale: str = "", by: str = "mcp-user",
                                      stacks: list[str] | None = None) -> dict:
        """Save the architect inputs ONCE for the whole project, so they need not be entered again for each requirement: the change plan, impact analysis,
        diagrams and implementation brief of every requirement use them for the fields the requirement leaves empty (its own inputs win; the stacks are
        combined). Replaces the saved defaults; plans, diagrams and briefs built with the old ones become out of date."""
        return service().save_project_architect_inputs(project_id, decisions=decisions, constraints=constraints, rationale=rationale, stacks=stacks, by=by)

    @mcp.tool()
    def get_requirement_diagrams(project_id: str, requirement_id: str, rerun: bool = False, timeout_seconds: int = 600) -> dict:
        """Mermaid architecture diagrams of a requirement (component / sequence / data views), generated from its saved change plan and the
        architect inputs. `stale` says whether the plan or the architect inputs changed since. rerun=true regenerates them (the requirement must
        have been analyzed; use get_requirement_change_plan first)."""
        svc = service()
        if rerun:
            job = svc.wait(svc.start_diagrams(project_id, requirement_id).id, timeout_seconds)
            if job.status != "succeeded":
                raise ValueError(job.error or f"generation did not finish ({job.status})")
        return svc.get_diagrams(project_id, requirement_id)

    @mcp.tool()
    def combine_requirement_diagrams(project_id: str, requirement_ids: list[str] | None = None, name: str | None = None, use_llm: bool = False,
                                     timeout_seconds: int = 600) -> dict:
        """Combine the saved Mermaid diagrams of several requirements (all of the project when requirement_ids is omitted) into one architecture
        view of the system and save it under `name`. Components with the same name merge; use_llm=true adds a consolidated layered diagram.
        Returns the saved view (`items[].mermaid`)."""
        svc = service()
        job = svc.wait(svc.start_combine_diagrams(project_id, requirement_ids, name, use_llm, by="mcp-user").id, timeout_seconds)
        if job.status != "succeeded":
            raise ValueError(job.error or f"combining did not finish ({job.status})")
        return job.result

    @mcp.tool()
    def get_project_architecture(project_id: str) -> list[dict]:
        """Saved combined architecture views of a project (Mermaid in `items[].mermaid`), each with `stale` / `stale_reasons` when the source
        requirement diagrams changed since. Empty until combine_requirement_diagrams has been run."""
        return service().list_architecture_views(project_id)

    @mcp.tool()
    def list_tickets(project_id: str, status: str | None = None, type: str | None = None, assignee: str | None = None, query: str = "",
                     parent_key: str | None = None, assignee_type: str | None = None) -> list[dict]:
        """Tickets of a project (AAE ticketing), newest first. status: incoming | triaged | in-progress | awaiting-input | done. type:
        architecture-change-request, impact-analysis-task, governance-review, task, bug. The tasks of every
        analysed requirement's implementation brief are created as Task tickets automatically."""
        svc = service()
        return [svc.ticket_summary(t) for t in svc.list_tickets(project_id, status=status, type=type, assignee=assignee, q=query, parent_key=parent_key, assignee_type=assignee_type)]

    @mcp.tool()
    def list_agents() -> list[dict]:
        """The AI agents that tickets can be assigned to (id, name, description, the ticket types each works on, enabled)."""
        return [a.model_dump() for a in service().tickets.agents()]

    @mcp.tool()
    def create_agent(name: str, description: str = "", ticket_types: list[str] | None = None) -> dict:
        """Register a new agent that can be assigned tickets. ticket_types (e.g. ["task", "bug"]) says what it works on; empty = any."""
        return service().tickets.create_agent(name, description, ticket_types).model_dump()

    @mcp.tool()
    def get_agent_work(project_id: str, agent: str, include_done: bool = False) -> list[dict]:
        """The work queue of an agent in a project, oldest first: the tickets assigned to it (by agent id or name) AND the task / quality tickets of every
        requirement assigned to it (`assigned_via` = "requirement"), each with the requirement it belongs to.
        Work a ticket with get_ticket (description, parent, links and its saved `analysis` when `has_analysis` is true), get_implementation_brief, then update_ticket (status / comment) with by=<agent name>."""
        svc = service()
        return svc.agent_work(project_id, agent, include_done)

    @mcp.tool()
    def get_agent_requirements(project_id: str, agent: str) -> list[dict]:
        """The requirements assigned to a coding agent (by id or name), each with its status and task progress. Work one with get_requirement_work."""
        return service().agent_requirements(project_id, agent)

    @mcp.tool()
    def assign_requirement(project_id: str, requirement_id: str, assignee: str | None = None, assignee_type: Literal["user", "agent"] | None = None) -> dict:
        """Assign a requirement (internal or external id) to a person or a coding agent (assignee empty = nobody). A coding agent assigned a requirement works ALL its
        tasks and test cases: they show up in its get_agent_work queue."""
        req = service().assign_requirement(project_id, requirement_id, assignee, assignee_type)
        return {"id": req.id, "external_id": req.external_id, "assignee": req.assignee, "assignee_type": req.assignee_type}

    @mcp.tool()
    def get_requirement_work(project_id: str, requirement_id: str) -> dict:
        """The work package of a requirement, to implement it completely: the requirement with its acceptance criteria, its implementation `tasks` and
        `quality_tasks` (tickets with their status), its `test_cases` (implement and run them), the `progress` and the steps to follow. Call
        get_requirement_context for the architect decisions, change plan and standards, and get_ticket for a task's own analysis."""
        return service().requirement_work_package(project_id, requirement_id)

    @mcp.tool()
    def get_test_cases(project_id: str, requirement_id: str) -> dict:
        """The test cases of a requirement in full (steps, test data, expected results, techniques, last result), how the test analysis agent designed them (`analysis`)
        and whether that is out of date (`stale`). Automate a case by putting its id in the name of the test: `def test_tc_aae_01_...` (pytest), `it('TC-AAE-01 ...')` (Vitest)."""
        return service().test_case_overview(project_id, requirement_id)

    @mcp.tool()
    def design_test_cases(project_id: str, requirement_id: str, timeout_seconds: int = 600) -> dict:
        """(Re)design the test cases of a requirement with the test analysis agent, from the requirement, its architecture (architect inputs, change plan, diagrams) and the testing standards.
        Existing cases are updated, kept or retired, and the quality-engineering tickets (one per test level) follow. Returns the same as get_test_cases. CALLS AN LLM AND COSTS MONEY: get_test_cases returns the saved ones."""
        svc = service()
        job = svc.wait(svc.start_design_test_cases(project_id, requirement_id).id, timeout_seconds)
        if job.status != "succeeded":
            raise ValueError(job.error or f"the design did not finish ({job.status})")
        return svc.test_case_overview(project_id, requirement_id)

    @mcp.tool()
    def run_test_cases(project_id: str, requirement_id: str, case_ids: list[str] | None = None, timeout_seconds: int = 900) -> dict:
        """Run the automated tests whose name carries the id of a test case, in the project's repositories, and save the results on the cases (`case_ids` empty = all).
        EXECUTES THE REPOSITORIES' CODE on the AAE machine: refused unless RA_TEST_EXECUTION_ENABLED is set there."""
        svc = service()
        job = svc.wait(svc.start_run_test_cases(project_id, requirement_id, case_ids).id, timeout_seconds)
        if job.status != "succeeded":
            raise ValueError(job.error or f"the run did not finish ({job.status})")
        return {**(job.result or {}), "log": job.progress}

    @mcp.tool()
    def complete_requirement_tasks(project_id: str, requirement_id: str, keys: list[str], by: str = "mcp-user", comment: str = "") -> dict:
        """Mark the finished tasks of a requirement as done (`keys` = their ticket keys; only tickets of this requirement can be named). Call it as soon as a task's
        code and tests are done. The result lists `completed`, `already_done` and `failed`, the `progress`, and `requirement_ready` = true when every task is
        done: then call set_requirement_status with Implemented."""
        return service().complete_requirement_tasks(project_id, requirement_id, keys, by=by, comment=comment)

    @mcp.tool()
    def get_ticket(project_id: str, key: str) -> dict:
        """One ticket (e.g. AAE-12) with parent, children, links, comments, audit activity and the transitions allowed from its status. `standards` are the standards
        tagged on it, each at the tagged version with its rules (`outdated` = a newer version exists), and `standards_markdown` is the same as a section to follow while implementing.
        `analysis` is the saved result of "Analyze" (empty until the ticket was analyzed): `analysis.markdown` describes what implementing the ticket changes (related code,
        endpoints, standards, steps, risks), `analysis.plan` is the same as JSON. Use it to implement the ticket; run analyze_ticket first when it is empty."""
        return service().ticket_detail(project_id, key)

    @mcp.tool()
    def analyze_ticket(project_id: str, key: str, timeout_seconds: int = 600) -> dict:
        """Analyze a Task or Bug ticket (what implementing it would change: related code, endpoints, standards, steps, risks) and SAVE the result on the ticket, replacing the
        previous one. Returns `{key, analysis}` with `analysis.markdown` / `analysis.plan`. CALLS AN LLM AND COSTS MONEY: check get_ticket first, it already returns a saved `analysis`."""
        svc = service()
        job = svc.wait(svc.start_ticket_analysis(project_id, key).id, timeout_seconds)
        if job.status != "succeeded":
            raise ValueError(job.error or f"analysis did not finish ({job.status})")
        return {"key": key, "analysis": svc.ticket_detail(project_id, key)["analysis"]}

    @mcp.tool()
    def create_ticket(project_id: str, type: str, title: str, description: str = "", priority: str = "Medium", assignee: str | None = None,
                      parent_key: str | None = None, labels: list[str] | None = None, by: str = "mcp-user", assignee_type: str | None = None,
                      standards: list[dict] | None = None) -> dict:
        """Create a ticket. Task / Bug may go under an AAE type (Architecture Change Request, Impact Analysis Task, Governance Review) or stand alone;
        priority: Highest | High | Medium | Low | Lowest. `standards` tags standards on it as [{"id": "security", "version": "1.1"}] (a published version; no version = the latest);
        get_ticket then returns their rules at that version for whoever implements the ticket."""
        return service().create_ticket(project_id, type=type, title=title, description=description, priority=priority, assignee=assignee, assignee_type=assignee_type, parent_key=parent_key,
                                       labels=labels or [], standards=standards or [], reporter=by).model_dump()

    @mcp.tool()
    def update_ticket(project_id: str, key: str, status: str | None = None, title: str | None = None, description: str | None = None,
                      priority: str | None = None, assignee: str | None = None, comment: str | None = None, by: str = "mcp-user",
                      assignee_type: str | None = None, standards: list[dict] | None = None, labels: list[str] | None = None) -> dict:
        """Edit a ticket, assign it to a user or an agent (assignee "" unassigns), move it through the workflow (status) and/or add a comment. Illegal transitions (e.g. incoming -> awaiting-input) and closing a
        ticket with open child tickets are rejected. `standards` REPLACES the tagged standards: [{"id", "version"}] (published versions; [] clears them).
        `labels` REPLACES the tags of the ticket (send the existing ones too): auto tags such as layer:ui / layer:service plus custom ones like sprint:24 or release:2026-12-15 ([] clears them)."""
        svc = service()
        svc.update_ticket(project_id, key, actor=by, title=title, description=description, priority=priority, assignee=assignee, assignee_type=assignee_type, standards=standards, labels=labels)
        if status:
            svc.tickets.transition(project_id, key, status, actor=by)
        if comment:
            svc.tickets.add_comment(project_id, key, by, comment)
        return svc.ticket_detail(project_id, key)

    def _images(svc, project_id: str, attachments: list[dict], max_images: int, max_dimension: int) -> list:
        """The attached pictures as MCP image content, scaled so the longest side is at most `max_dimension` (the originals stay stored untouched)."""
        out = []
        for a in attachments[:max_images]:
            _, data, ctype = svc.attachment_content(project_id, a["id"], max_dimension)
            out.append(Image(data=data, format=ctype.split("/")[-1].replace("jpeg", "jpg")))
        return out

    @mcp.tool()
    def get_requirement_context(project_id: str, requirement_id: str, include_images: bool = True, max_images: int = 6, max_dimension: int = 1568) -> list:
        """EVERYTHING needed to implement a requirement, in one call: a Markdown document (the requirement with acceptance criteria, tasks and test
        cases and their ids, the implementation brief with architect inputs / change plan / impact / diagrams / standards / current source, existing code that matches
        by purpose, the tickets, and the list of attached images) FOLLOWED BY the attached screenshots and images themselves (mock-ups, designs), so you can see what
        to build. requirement_id: internal (REQ-AAE-09) or external id.
        max_dimension scales big screenshots down (default 1568 px on the longest side); max_images caps how many are returned (the rest are listed in the text:
        fetch one with get_attachment)."""
        svc = service()
        ctx = svc.requirement_context(project_id, requirement_id)
        text = ctx["markdown"]
        shown = ctx["attachments"][:max_images] if include_images else []
        if include_images and len(ctx["attachments"]) > len(shown):
            text += f"\nNote: {len(ctx['attachments']) - len(shown)} more image(s) are attached; fetch them with get_attachment.\n"
        return [text, *(_images(svc, project_id, shown, max_images, max_dimension) if include_images else [])]

    @mcp.tool()
    def list_requirement_attachments(project_id: str, requirement_id: str) -> list[dict]:
        """The screenshots / images attached to a requirement :
        id, filename, caption, size, dimensions, scope. Use get_attachment to see one, or get_requirement_context to get them all with the full context."""
        return [{k: v for k, v in a.items() if k != "sha256"} for a in service().list_attachments(project_id, requirement_id)]

    @mcp.tool()
    def get_attachment(project_id: str, attachment_id: str, max_dimension: int = 1568) -> list:
        """One attached screenshot / image as an image (scaled so the longest side is at most max_dimension), with its caption."""
        svc = service()
        a, data, ctype = svc.attachment_content(project_id, attachment_id, max_dimension)
        return [f"{a.filename} ({a.width}x{a.height}) attached to {a.requirement_id}" + (f": {a.caption}" if a.caption else ""), Image(data=data, format=ctype.split("/")[-1].replace("jpeg", "jpg"))]

    @mcp.tool()
    def add_requirement_attachment(project_id: str, requirement_id: str, caption: str = "", image_base64: str | None = None, file_path: str | None = None,
                                   filename: str = "", by: str = "mcp-user") -> dict:
        """Attach a screenshot / image (PNG, JPEG, GIF or WebP, up to 10 MB) to a requirement, from base64 data or from a local file path. It is
        validated by decoding it; anything that is not a real image is refused."""
        if bool(image_base64) == bool(file_path):
            raise ValueError("pass exactly one of image_base64 or file_path")
        if file_path:
            p = Path(file_path).expanduser()
            if not p.is_file():
                raise ValueError(f"{file_path} is not a file")
            data, name = p.read_bytes(), filename or p.name
        else:
            try:
                data = base64.b64decode(image_base64 or "", validate=False)
            except ValueError as e:
                raise ValueError("image_base64 is not valid base64") from e
            name = filename or "image"
        a, created = service().add_attachment(project_id, requirement_id, name, data, caption, by)
        return {**{k: v for k, v in a.model_dump().items() if k != "sha256"}, "created": created}

    @mcp.tool()
    def find_related_code(project_id: str, requirement_id: str, limit: int = 8, category: str | None = None) -> dict:
        """Classes whose PURPOSE matches a requirement (internal or external id): the code that serves it or that it would touch.
        Uses the embeddings of the requirement and of every class (embedded by purpose when a repository is scanned). Each class has a cosine `score` and a `relevance`
        (standard deviations above the requirement's score on all classes: >= 3 is a good match, >= 4 strong). category: api, service, data-access, model, dto, ui-component ..."""
        return service().related_code(project_id, requirement_id, limit=limit, category=category)

    @mcp.tool()
    def find_requirements_for_class(project_id: str, class_name: str, path: str | None = None, limit: int = 8) -> dict:
        """Requirements of the current backlog that a class serves, by embedding similarity between its purpose and the requirements (path narrows duplicate class names)."""
        return service().requirements_for_class(project_id, class_name, path, limit=limit)

    @mcp.tool()
    def get_traceability(project_id: str, min_relevance: float = 3.0, per_requirement: int = 3) -> dict:
        """Traceability of the backlog to the code: for every requirement its best matching classes, which requirements no class matches (gaps) and the coverage.
        Requires the repositories to be scanned (their classes are described and embedded by purpose during the scan)."""
        return service().traceability(project_id, min_relevance=min_relevance, per_requirement=per_requirement)

    @mcp.tool()
    def list_classes_by_purpose(project_id: str, category: str | None = None, query: str = "", repository_id: str | None = None, limit: int = 100) -> dict:
        """The project's classes with their purpose (category and one-line summary), optionally filtered by category, text or repository."""
        return service().list_classes(project_id, repository_id=repository_id, category=category, q=query, limit=limit)

    @mcp.tool()
    def refine_class_purposes(project_id: str, repository_id: str, limit: int = 120, timeout_seconds: int = 600) -> dict:
        """OPTIONAL and token-costly: have the LLM write better one-line purposes for classes without a docstring (batched, capped by `limit`; names and operations
        only, never source code), then re-embed only those. Skip it unless the matches look poor: the default purposes are built free from names, docstrings and operations."""
        svc = service()
        job = svc.wait(svc.start_refine_purposes(project_id, repository_id, limit=limit).id, timeout_seconds)
        if job.status != "succeeded":
            raise ValueError(job.error or f"refinement did not finish ({job.status})")
        return job.result

    @mcp.tool()
    def get_requirement_impact(project_id: str, requirement_id: str, rerun: bool = False, timeout_seconds: int = 300) -> dict:
        """Impact of a requirement on the project's EXISTING code: semantically related components (Qdrant code index), their callers /
        subclasses / endpoints (FalkorDB graph), risk, what must change, new components and tests to update. Accepts an
        internal or external requirement id. rerun=true recomputes it (e.g. after rescanning a repository)."""
        svc = service()
        imp = None if rerun else svc.get_impact(project_id, requirement_id)
        if imp is None:
            job = svc.wait(svc.start_impact(project_id, requirement_id).id, timeout_seconds)
            if job.status == "failed":
                raise ValueError(job.error)
            imp = svc.get_impact(project_id, requirement_id)
        return imp.model_dump() if imp else {}

    @mcp.tool()
    def search_code(project_id: str, query: str, limit: int = 10, kinds: list[str] | None = None) -> list[dict]:
        """Semantic search over the project's indexed code (kinds: function, class, endpoint, doc, asset). Needs a scanned repository."""
        return [{k: h[k] for k in ("score", "repository", "kind", "name", "path", "line")} | {"snippet": (h.get("text") or "")[:600]}
                for h in service().search_code(project_id, query, limit, kinds)]

    @mcp.tool()
    def get_analysis_job(job_id: str) -> dict:
        """Status and recent progress of an analysis started with wait=false."""
        return _job(service().get_job(job_id))

    @mcp.tool()
    def list_prioritized_requirements(
        project_id: str, run_id: str = "latest", min_priority: Literal["High", "Medium", "Low"] = "Low",
        moscow: list[Literal["Must", "Should", "Could", "Wont"]] | None = None, limit: int = 50,
        status: list[Literal["In Review", "Approved", "In Progress", "Implemented", "Deferred"]] | None = None) -> dict:
        """Ranked requirements of a project's analysis run (human overrides applied), each with its lifecycle `status`; `status` filters by it
        (e.g. ["Approved"] for the work that is ready to build)."""
        order = {"High": 3, "Medium": 2, "Low": 1}
        run, ranked = service().ranked(project_id, run_id)
        rows = [_brief(s, n) for n, s in enumerate(ranked, 1)
                if order[s.effective_priority] >= order[min_priority] and (not moscow or s.moscow in moscow) and (not status or s.status in status)]
        return {"runId": run.run_id, "name": run.name, "summary": run.summary, "total": len(ranked),
                "returned": len(rows[:limit]), "requirements": rows[:limit]}

    @mcp.tool()
    def get_requirement(project_id: str, requirement_id: str, run_id: str = "latest") -> dict:
        """Full detail of one requirement (internal id REQ-<acronym>-07 or external id M1): statement, rationale, tasks with
        token estimates, acceptance criteria, history."""
        svc = service()
        run, ranked = svc.ranked(project_id, run_id)
        rid = svc.resolve_requirement_id(project_id, requirement_id, run.run_id)
        return next(_full(s, n) for n, s in enumerate(ranked, 1) if s.id == rid)

    @mcp.tool()
    def set_requirement_status(project_id: str, requirement_id: str, status: Literal["In Review", "Approved", "In Progress", "Implemented", "Deferred"],
                               note: str = "", by: str = "mcp-user") -> dict:
        """Set the lifecycle status of a requirement (internal REQ-<acronym>-07 or external M1). Statuses: In Review, Approved, In Progress, Implemented, Deferred.
        A coding agent should move a requirement to In Progress when it starts and to Implemented when the work is done (the history records who and why).
        Returns the requirement's status and the progress of its Task tickets."""
        svc = service()
        req = svc.set_status(project_id, requirement_id, status, note=note, by=by)
        return {"updated": [{"id": req.id, "externalId": req.external_id, "title": req.title, "status": req.status}],
                "requirement": svc.status_of_requirement(project_id, requirement_id)}

    @mcp.tool()
    def adjust_requirement_priority(
        project_id: str, requirement_id: str, priority: Literal["High", "Medium", "Low"] | None = None,
        rank: Annotated[int | None, Field(ge=1, description="1 = first; wins ties against agent ranks")] = None,
        note: str = "", by: str = "mcp-user", clear: bool = False, run_id: str = "latest") -> dict:
        """Human override of the agent's priority and/or rank for a requirement (clear=true reverts to the agent's judgement)."""
        svc = service()
        sub = svc.adjust(project_id, requirement_id, run_id=run_id, priority=priority, rank=rank, note=note, by=by, clear=clear)
        _, ranked = svc.ranked(project_id, run_id)
        return next(_full(s, n) for n, s in enumerate(ranked, 1) if s.id == sub.id)

    @mcp.tool()
    def export_backlog(project_id: str, format: Literal["json", "md", "csv"] = "md", run_id: str = "latest") -> str:
        """The whole prioritised backlog as markdown, JSON or CSV (for handing to coding agents)."""
        return service().export(project_id, run_id, format)[0]

    @mcp.tool()
    def search_knowledge(query: str, operations: list[str] | None = None, limit: int = 5) -> list[dict]:
        """Search the BA reference base (BABOK, IIBA, IBM, MoSCoW, Wiegers, Effort-Impact) - useful to explain a priority."""
        hits = service().search_knowledge(query, operations, limit)
        return [{**h, "text": h["text"][:1200]} for h in hits]

    @mcp.tool()
    def list_standards(category: Literal["security", "coding", "architecture", "testing"] | None = None) -> list[dict]:
        """Organizational standards (security, coding per technology, architecture, testing) with their latest published version."""
        return [{"id": i["standard"].id, "category": i["standard"].category, "techStack": i["standard"].tech_stack,
                 "title": i["standard"].title, "latestPublished": i["latest_published"], "hasDraft": i["has_draft"],
                 "ruleCount": i["rule_count"]} for i in service().standards.list(category)]

    @mcp.tool()
    def create_standard(category: Literal["security", "coding", "architecture", "testing"], tech_stack: str | None = None, by: str = "mcp-user") -> dict:
        """Create a standard. A coding standard needs a technology (Python, Spring Boot, Go ...). Security, architecture and testing standards are general when
        tech_stack is empty, or set for one technology (e.g. security + "Python" = security-python): it then also applies to projects whose repositories use that
        technology, next to the general one. Fill it with import_standard_rules, then it must be published in the UI."""
        from requirements_analysis.standards import StandardsError

        try:
            s = service().standards.create(category, tech_stack, by=by)
        except StandardsError as e:
            raise ValueError(str(e)) from e
        return {"id": s.id, "category": s.category, "techStack": s.tech_stack, "title": s.title}

    @mcp.tool()
    def import_standard_rules(standard_id: str, text: str, replace: bool = False, use_ai: bool = False, by: str = "mcp-user") -> dict:
        """Turn pasted text into rules and add them to a standard's DRAFT (nothing is published). The free parser reads bullets, numbering, Markdown headings,
        [Required] / [Recommended] / [Optional] tags and must / should / may wording; duplicates (same title) are skipped; replace=true swaps all existing rules.
        use_ai=true lets the LLM structure free-form prose instead (costs tokens: only when the parser result is poor). Returns what was added."""
        from requirements_analysis.standards import StandardsError
        from requirements_analysis.standards_import import extract_rules_with_llm, parse_rules, to_rule

        svc = service()
        res = extract_rules_with_llm(text, svc._llm_factory(None, None)) if use_ai else parse_rules(text)
        if not res.rules:
            raise ValueError("; ".join(res.warnings) or "No rules could be read from the text.")
        try:
            stats = svc.standards.import_rules(standard_id, [to_rule(r) for r in res.rules], replace=replace, by=by)
        except StandardsError as e:
            raise ValueError(str(e)) from e
        return {**stats, "method": res.method, "warnings": res.warnings, "rules": [{"title": r.title, "level": r.level} for r in res.rules]}

    @mcp.tool()
    def import_standard_rules_grouped(text: str, tech_stack: str | None = None, replace: bool = False, use_ai: bool = False, by: str = "mcp-user") -> dict:
        """Turn pasted text into rules and FILE EACH ONE under its category - coding, security, architecture or testing - in the DRAFT of that category's standard
        (the technology's when tech_stack is given, e.g. "Python" -> security-python; else the general standard; created when missing). The category of each rule is
        recognised from its wording (free; use_ai=true asks the LLM instead and costs tokens). Coding standards exist per technology only, so coding rules need
        tech_stack: without it they are returned in `unplaced`. Nothing is published. Returns, per category, what was added."""
        from requirements_analysis.standards import StandardsError
        from requirements_analysis.standards_import import extract_rules_with_llm, parse_rules, to_rule

        svc = service()
        res = extract_rules_with_llm(text, svc._llm_factory(None, None)) if use_ai else parse_rules(text)
        if not res.rules:
            raise ValueError("; ".join(res.warnings) or "No rules could be read from the text.")
        try:
            out = svc.standards.import_grouped([(r.category, to_rule(r)) for r in res.rules], tech_stack, replace=replace, by=by)
        except StandardsError as e:
            raise ValueError(str(e)) from e
        return {**out, "method": res.method, "warnings": res.warnings}

    @mcp.tool()
    def delete_standard_rules(standard_id: str, rule_ids: list[str] | None = None, delete_all: bool = False, by: str = "mcp-user") -> dict:
        """Remove rules from a standard's DRAFT: the listed rule ids, or every rule with delete_all=true (one of the two is required). Published versions are not
        touched: publish the draft to make the change count, or discard it to get the rules back. Ask the user before deleting all."""
        from requirements_analysis.standards import StandardsError

        if bool(rule_ids) == delete_all:
            raise ValueError("pass rule_ids, or delete_all=true (not both, not neither)")
        try:
            return service().standards.delete_rules(standard_id, None if delete_all else rule_ids, by=by)
        except StandardsError as e:
            raise ValueError(str(e)) from e

    @mcp.tool()
    def get_standard(standard_id: str) -> dict:
        """The latest PUBLISHED rules of a standard (e.g. 'coding-python', 'coding-spring-boot', 'security'). Drafts are not returned."""
        from requirements_analysis.standards import StandardsError

        st = service().standards
        try:
            std, pub = st.get(standard_id), st.latest_published(standard_id)
        except StandardsError as e:
            raise ValueError(str(e)) from e
        if pub is None:
            raise ValueError(f"'{standard_id}' has no published version yet")
        return {"id": std.id, "title": std.title, "version": pub.version, "publishedAt": pub.published_at,
                "appliesTo": pub.content.metadata.applies_to, "owner": pub.content.metadata.owner,
                "rules": [{"title": r.title, "description": r.description, "level": r.level} for r in pub.content.rules],
                "notes": pub.content.notes}

    def _repo(r) -> dict:
        return {"id": r.id, "name": r.name, "path": r.path, "branch": r.branch, "stacks": r.stacks, "status": r.status,
                "lastScanAt": r.last_scan_at, "lastScanError": r.last_scan_error, "graphNodes": r.summary.get("totalNodes", 0),
                "nodeLabels": r.summary.get("nodes", {}), "readiness": service().repos.readiness(r)["score"]}

    @mcp.tool()
    def list_repositories(project_id: str) -> list[dict]:
        """Repositories onboarded to a project, with detected stacks and scan status."""
        service().project(project_id)
        return [_repo(r) for r in service().repos.list(project_id)]

    @mcp.tool()
    def add_repository(
        project_id: str, location: Annotated[str, Field(description="Local directory path or git URL (cloned into the AAE workspace)")],
        name: str | None = None, branch: str | None = None,
        stacks: Annotated[list[str] | None, Field(description="spring-boot, java, python, node, go, docker, unix; omit to auto-detect")] = None,
        description: str = "", visibility: Literal["internal", "private", "public"] = "internal",
        index_markdown: bool = True, include_subdirectories: bool = True, auto_sync: bool = False, scan: bool = False) -> dict:
        """Onboard a repository to a project. Writes `.aae-repo.config` (with the project id) into the repository and, with
        scan=true, starts scanning it into the project's FalkorDB graph."""
        repo, job = service().add_repository(project_id, location, name=name, branch=branch, stacks=stacks, scan=scan, description=description,
                                             visibility=visibility, index_markdown=index_markdown, include_subdirectories=include_subdirectories,
                                             auto_sync=auto_sync)
        return {"repository": _repo(repo), "configFile": repo.config_path, "scanJob": _job(job) if job else None}

    @mcp.tool()
    def scan_repository(project_id: str, repository_id: str, wait: bool = True, timeout_seconds: int = 900) -> dict:
        """(Re)scan a repository with CodeGraphContext plus AAE's Docker / shell / Spring / dependency scanners and load the
        result into the project's FalkorDB graph."""
        svc = service()
        job = svc.start_scan(project_id, repository_id)
        if wait:
            job = svc.wait(job.id, timeout_seconds)
            if job.status == "failed":
                raise ValueError(job.error)
        out = _job(job)
        if job.status == "succeeded":
            out["repository"] = _repo(svc.repos.get(project_id, repository_id))
        return out

    @mcp.tool()
    def generate_repository_markdown(project_id: str, repository_id: str) -> str:
        """Structured Markdown overview of a scanned repository (files, classes, endpoints, dependencies, Docker, scripts, Spring config),
        generated from its knowledge graph. Also saved under ~/.aae/docs/<project>/."""
        text, _ = service().repos.markdown(project_id, repository_id)
        return text

    @mcp.tool()
    def query_code_graph(project_id: str, cypher: str, limit: int = 50) -> dict:
        """Run a READ-ONLY Cypher query on the project's code graph. Labels: Repository, File, Function, Class, Module, Variable,
        Parameter + AAE assets (AaeEndpoint, AaeDockerfile, AaeComposeService, AaeScript, AaeDependency, AaeSpringConfig,
        AaeSpringComponent, AaeBuildFile, AaeStack, AaeImage). Relationships: CONTAINS, CALLS, IMPORTS, INHERITS, HAS_ASSET,
        IMPLEMENTED_BY, BASED_ON, DEPENDS_ON, USES_STACK."""
        svc = service()
        svc.project(project_id)
        try:
            rows = svc.repos.graph.query(project_id, cypher, None, limit)
        except ValueError as e:
            raise ValueError(str(e)) from e
        return {"count": len(rows), "rows": rows}

    @mcp.resource("aae://projects")
    def projects_resource() -> str:
        """All projects as JSON."""
        return json.dumps([p.model_dump() for p in service().projects.list()], indent=2)

    @mcp.resource("aae://projects/{project_id}/backlog")
    def backlog_resource(project_id: str) -> str:
        """The latest prioritised backlog of a project (markdown)."""
        return service().export(project_id, "latest", "md")[0]

    return mcp


mcp = build_server()


def main() -> None:
    ap = argparse.ArgumentParser(description="AAE MCP server")
    ap.add_argument("--transport", choices=["stdio", "sse", "streamable-http"], default="stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8001)
    a = ap.parse_args()
    if a.transport == "stdio":
        mcp.run("stdio")
    else:
        mcp.run(a.transport, host=a.host, port=a.port)


if __name__ == "__main__":
    main()
