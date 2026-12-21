"""Wire formats. camelCase JSON, matching the types in aae-ui/src/types."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from requirements_analysis.agent.models import STATUSES, AnalysisRun, BusinessRequirement
from requirements_analysis.projects import Project
from requirements_analysis.tags import task_layer_tags
from requirements_analysis.service import Job

Level = Literal["High", "Medium", "Low"]
QUADRANT_CODE = {"quick_win": "Q1", "major_project": "Q2", "fill_in": "Q3", "hard_slog": "Q4"}
QUADRANT_LABEL = {"quick_win": "Quick win (high impact, low effort)", "major_project": "Major project (high impact, high effort)",
                  "fill_in": "Fill-in (low impact, low effort)", "hard_slog": "Hard slog (low impact, high effort)"}


def camelize(v):
    """Deep camelCase of dict keys (job results are plain dicts built by the agents layer)."""
    if isinstance(v, dict):
        return {to_camel(k) if isinstance(k, str) and "_" in k else k: camelize(x) for k, x in v.items()}  # data keys like "Won't" stay as they are
    if isinstance(v, list):
        return [camelize(x) for x in v]
    return v


class Camel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# ---- projects ----------------------------------------------------------------------
class ProjectOut(Camel):
    id: str
    name: str
    description: str
    status: str
    team: str
    updated_at: str
    updated_by: str
    icon: str
    accent: str
    acronym: str = ""  # prefix of the internal ids: REQ-<acronym>-01, TSK-<acronym>-01 ...

    @classmethod
    def of(cls, p: Project) -> "ProjectOut":
        return cls(**p.model_dump(include=set(cls.model_fields)))


class RepositoryIn(Camel):
    location: str = Field(min_length=1, max_length=1000, description="Local path or git URL (cloned into the AAE workspace)")
    name: str | None = Field(default=None, max_length=120)
    branch: str | None = Field(default=None, max_length=200)
    stacks: list[str] | None = Field(default=None, description="Stack ids to scan; omit to auto-detect")


class AddRepositoryIn(RepositoryIn):
    description: str = Field(default="", max_length=500)
    visibility: Literal["internal", "private", "public"] = "internal"
    index_markdown: bool = True
    include_subdirectories: bool = True
    auto_sync: bool = False
    scan: bool = False


class RepositorySettingsIn(Camel):
    """Any subset; ingestion settings apply on the next scan."""
    name: str | None = Field(default=None, max_length=120)
    branch: str | None = None
    stacks: list[str] | None = None
    description: str | None = Field(default=None, max_length=500)
    visibility: Literal["internal", "private", "public"] | None = None
    index_markdown: bool | None = None
    include_subdirectories: bool | None = None
    auto_sync: bool | None = None


class InspectIn(Camel):
    location: str


class GraphQueryIn(Camel):
    cypher: str = Field(min_length=1, max_length=4000)
    params: dict = Field(default_factory=dict)
    limit: int = Field(default=100, ge=1, le=1000)


class OnboardingIn(Camel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    owner_id: str | None = None
    tech_stack: list[str] = Field(default_factory=list)
    repositories: list[RepositoryIn] = Field(default_factory=list)
    validate_access: bool = False
    scan_mode: Literal["now", "later"] = "later"
    standard_id: str = ""
    acronym: str = Field(default="", max_length=8, description="Optional id prefix (2-8 letters/digits); derived from the name when empty")


# ---- analysis ----------------------------------------------------------------------
class RequirementIn(Camel):
    id: str = Field(description="Your own (external) id for this requirement, e.g. M1 or JIRA-123")
    title: str
    description: str = ""
    stakeholder: str | None = None


class AnalysisIn(Camel):
    text: str | None = Field(default=None, description="Whole document (BRD/PRD/notes); requirements are extracted")
    requirements: list[RequirementIn] | None = Field(default=None, description="Explicit list (mode=list)")
    mode: Literal["document", "list"] | None = None
    name: str | None = None
    provider: Literal["anthropic", "gemini", "auto"] | None = None
    model: str | None = None

    def resolved_mode(self) -> str:
        return self.mode or ("list" if self.requirements and not self.text else "document")

    def business_requirements(self) -> list[BusinessRequirement] | None:
        return [BusinessRequirement(**r.model_dump()) for r in self.requirements] if self.requirements else None


class AddRequirementIn(Camel):
    external_id: str | None = Field(default=None, max_length=80, description="Your own reference; the system assigns the internal ids")
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=20000)
    stakeholder: str | None = Field(default=None, max_length=120)
    analyze_impact: bool = Field(default=True, description="Also assess the impact on the project's existing code (Qdrant code index + FalkorDB graph)")
    provider: Literal["anthropic", "gemini", "auto"] | None = None
    model: str | None = None


class ImportRequirementsIn(Camel):
    text: str = Field(min_length=1, max_length=1_000_000, description="The requirements, in `format`")
    format: Literal["document", "lines", "json", "csv"] = Field(default="document", description="document = free text, split with one LLM call; the others use no LLM")
    by: str = Field(default="ui-user", max_length=120)


class StackOut(Camel):
    id: str
    label: str
    description: str = ""
    cgc_parsed: bool = False
    extra_scanner: str = ""


class RepositoryOut(Camel):
    id: str
    project_id: str
    name: str
    path: str
    remote_url: str
    branch: str
    source: str
    stacks: list[StackOut]
    status: str
    config_path: str
    created_at: str
    last_scan_at: str | None
    last_scan_seconds: float | None
    last_scan_error: str | None
    summary: dict
    graph: str
    description: str = ""
    visibility: str = "internal"
    index_markdown: bool = True
    include_subdirectories: bool = True
    auto_sync: bool = False
    readiness: dict = Field(default_factory=dict)

    @classmethod
    def of(cls, r) -> "RepositoryOut":
        from requirements_analysis.repos.graph import graph_name
        from requirements_analysis.repos.readiness import readiness
        from requirements_analysis.repos.stacks import STACKS

        return cls(**r.model_dump(exclude={"stacks", "last_scan_fingerprint"}), graph=graph_name(r.project_id), readiness=readiness(r),
                   stacks=[StackOut(id=s, label=STACKS[s].label if s in STACKS else s, description=STACKS[s].description if s in STACKS else "",
                                    cgc_parsed=STACKS[s].cgc_parsed if s in STACKS else False,
                                    extra_scanner=STACKS[s].extra_scanner if s in STACKS else "") for s in r.stacks])


class AnalyzeOnlyIn(Camel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=20000)
    external_id: str | None = Field(default=None, max_length=80)
    stakeholder: str | None = Field(default=None, max_length=120)
    provider: Literal["anthropic", "gemini", "auto"] | None = None
    model: str | None = None


class ArchitectInputsIn(Camel):
    decisions: str = Field(default="", max_length=8000)
    constraints: str = Field(default="", max_length=8000)
    rationale: str = Field(default="", max_length=8000)
    stacks: list[str] | None = Field(default=None, max_length=20)  # coding standard stacks for the brief; omit to keep the saved ones
    by: str = "ui-user"


class JobOut(Camel):
    id: str
    project_id: str
    status: str
    created_at: str
    finished_at: str | None
    progress: list[str]
    run_id: str | None
    error: str | None
    kind: str = "analysis"
    repository_id: str | None = None
    requirement_ref: str | None = None
    result: dict | None = None

    @classmethod
    def of(cls, j: Job) -> "JobOut":
        data = j.model_dump(include=set(cls.model_fields))
        data["result"] = camelize(data.get("result"))
        return cls(**data)


class StatusIn(Camel):
    status: Literal["In Review", "Approved", "In Progress", "Implemented", "Deferred"]
    note: str = Field(default="", max_length=500)
    by: str = "human"
    run_id: str = "latest"


class PriorityIn(Camel):
    priority: Level | None = None
    rank: int | None = Field(default=None, ge=1)
    note: str = ""
    by: str = "human"
    clear: bool = False
    run_id: str = "latest"


# ---- requirements (UI shape + extras) ---------------------------------------------------
class Wiegers(Camel):
    score: float
    band: Level
    benefit: int
    penalty: int
    cost: int
    risk: int


class TestCaseOut(Camel):
    """A test case in the requirement lists; `GET .../test-cases` returns the full specification."""
    id: str
    title: str
    criterion: str
    path: str = "positive"
    level: str = "integration"


class RunTestCasesIn(Camel):
    case_ids: list[str] = Field(default_factory=list, max_length=200)  # empty = every case of the requirement


class SubTaskOut(Camel):
    id: str = ""  # TSK-<acronym>-01 (empty on older runs)
    title: str
    description: str
    est_coding_tokens: int
    tags: list[str] = Field(default_factory=list)  # auto tags from the layers the task changes: layer:ui, layer:service


class RequirementOut(Camel):
    id: str  # internal id (REQ-AAE-07): stable, project-unique
    external_id: str  # traceable id from the source (M1, JIRA-42); equals id when none was given
    title: str
    moscow: Literal["Must", "Should", "Could", "Won't"]
    priority: Level
    impact: Level
    effort: Level
    quadrant: Literal["Q1", "Q2", "Q3", "Q4"]
    summary: str
    module: str
    owner: str
    wiegers: Wiegers
    tasks: list[str]
    acceptance_criteria: list[str]
    spec_id: str | None = None
    # analysis extras
    run_id: str
    rank: int
    statement: str
    sub_module: str
    effort_tokens: int
    quadrant_label: str
    task_details: list[SubTaskOut]
    test_cases: list[TestCaseOut] = []  # TC-<acronym>-01, at least one per acceptance criterion
    impact_rationale: str
    priority_rationale: str
    agent_priority: Level
    agent_rank: int
    human_priority: Level | None
    human_rank: int | None
    overridden: bool
    quality_issues: list[str]
    history: list[dict]
    # lifecycle status (human-managed) and the delivery progress of its Task tickets
    status: Literal["In Review", "Approved", "In Progress", "Implemented", "Deferred"] = "In Review"
    status_updated_at: str | None = None
    status_updated_by: str | None = None
    status_history: list[dict] = []
    assignee: str | None = None  # a person or a coding agent: an agent works all the requirement's tasks
    assignee_type: Literal["user", "agent"] | None = None
    tasks_done: int = 0
    tasks_total: int = 0
    imported: bool = False  # already implemented when it was imported: never analysed, so the scores, priority and effort are only defaults
    suggested_status: str | None = None  # what the ticket progress points to; never applied automatically


def wiegers_band(score: float) -> Level:
    return "High" if score >= 1.15 else "Medium" if score >= 0.85 else "Low"


def requirement_out(run: AnalysisRun, s: BusinessRequirement, position: int, progress: dict | None = None) -> RequirementOut:
    from requirements_analysis.requirement_status import suggest

    prog = (progress or {}).get(s.id)
    return RequirementOut(
        id=s.id, external_id=s.external_id or s.id, title=s.title, moscow="Won't" if s.moscow == "Wont" else s.moscow, priority=s.effective_priority,
        impact=s.impact, effort=s.effort, quadrant=QUADRANT_CODE[s.quadrant], summary=s.statement or s.description,
        module=s.module, owner=s.stakeholder or "Unassigned",
        wiegers=Wiegers(score=s.wiegers_score, band=wiegers_band(s.wiegers_score), benefit=s.benefit,
                        penalty=s.penalty, cost=s.cost, risk=s.risk),
        tasks=[t.title for t in s.tasks], acceptance_criteria=s.acceptance_criteria,
        run_id=run.run_id, rank=position, statement=s.statement, sub_module=s.sub_module,
        effort_tokens=s.effort_tokens, quadrant_label=QUADRANT_LABEL[s.quadrant],
        task_details=[SubTaskOut(id=t.id, title=t.title, description=t.description, est_coding_tokens=t.est_coding_tokens,
                                tags=task_layer_tags(t.layers, t.title, t.description))
                      for t in s.tasks],
        test_cases=[TestCaseOut(id=c.id, title=c.title, criterion=c.criterion, path=c.path, level=c.level) for c in s.test_cases],
        impact_rationale=s.impact_rationale, priority_rationale=s.priority_rationale, agent_priority=s.llm_priority,
        agent_rank=s.llm_rank, human_priority=s.human_priority, human_rank=s.human_rank, overridden=s.overridden,
        quality_issues=s.quality_issues,
        history=[h.model_dump() for h in s.history],
        status=s.status, imported=s.imported, assignee=s.assignee, assignee_type=s.assignee_type, status_updated_at=s.status_updated_at, status_updated_by=s.status_updated_by, status_history=[h.model_dump() for h in s.status_history],
        tasks_done=prog["done"] if prog else 0, tasks_total=prog["total"] if prog else 0, suggested_status=suggest(s.status, prog))


class SummaryOut(Camel):
    run_id: str | None
    run_name: str | None
    total: int
    by_moscow: dict[str, int]
    by_status: dict[str, int] = {}
    avg_wiegers: float
    high_impact: int
    estimated_effort: int
    estimated_effort_unit: str = "coding tokens"
    overridden: int
    last_updated: str | None
    summary: str = ""
    document_summary: str = ""
    assumptions: dict[str, list[str]] = Field(default_factory=dict)
    source_issues: dict[str, list[str]] = Field(default_factory=dict)


def summary_out(run: AnalysisRun | None) -> SummaryOut:
    by = {"Must": 0, "Should": 0, "Could": 0, "Won't": 0}
    if run is None:
        return SummaryOut(run_id=None, run_name=None, total=0, by_moscow=by, avg_wiegers=0, high_impact=0,
                          estimated_effort=0, overridden=0, last_updated=None)
    by_status = {st: 0 for st in STATUSES}
    for s in run.requirements:
        by_status[s.status] += 1
    subs = [s for s in run.requirements if not s.imported]  # imported ones have no scores: they only count in the total and by status
    for s in subs:
        by["Won't" if s.moscow == "Wont" else s.moscow] += 1
    stamps = [run.created_at] + [h.at for s in subs for h in s.history] + [s.status_updated_at for s in run.requirements if s.imported and s.status_updated_at]
    return SummaryOut(
        run_id=run.run_id, run_name=run.name, total=len(run.requirements), by_moscow=by, by_status=by_status,
        avg_wiegers=round(sum(s.wiegers_score for s in subs) / len(subs), 2) if subs else 0,
        high_impact=sum(s.impact == "High" for s in subs), estimated_effort=sum(s.effort_tokens for s in subs),
        overridden=sum(s.overridden for s in subs), last_updated=max(stamps), summary=run.summary,
        document_summary=run.document_summary, assumptions=run.assumptions, source_issues=run.source_issues)


# ---- impact analysis -------------------------------------------------------------------
class ImpactComponentOut(Camel):
    repository: str
    path: str
    symbol: str
    kind: str
    relation: str
    why: str
    change_needed: str
    score: float
    line: int | None


class ImpactOut(Camel):
    requirement_id: str
    requirement_external_id: str | None
    generated_at: str
    risk: Literal["Low", "Medium", "High", "Unknown"]
    summary: str
    components: list[ImpactComponentOut]
    endpoints: list[str]
    files: list[str]
    tests_to_update: list[str]
    new_components: list[str]
    risks: list[str]
    warnings: list[str]
    context: dict
    source: str


# ---- implementation briefs ----------------------------------------------------------------
class BriefMetaOut(Camel):
    version: int
    requirement_id: str
    external_id: str | None
    created_at: str
    created_by: str
    content_hash: str


class BriefOut(BriefMetaOut):
    project_id: str
    markdown: str
    prompt: str
    content: dict
    stale: bool
    stale_reasons: list[str]
    latest_version: int | None
    created: bool | None = None  # only on POST: false when nothing changed since the latest version


class CombineDiagramsIn(Camel):
    requirement_ids: list[str] | None = None  # omit for every requirement of the project that has diagrams
    name: str | None = None  # saving under an existing name updates that view
    use_llm: bool = False  # also produce a consolidated, layered diagram with the LLM
    provider: str | None = None
    model: str | None = None
    by: str = "human"


class StandardTag(Camel):
    id: str
    version: str | None = None  # a published version; omitted = the latest published


class TicketIn(Camel):
    type: str
    title: str = Field(min_length=1, max_length=300)
    description: str = Field(default="", max_length=20000)
    priority: str = "Medium"
    assignee: str | None = None
    assignee_type: str | None = None  # "user" | "agent"; omitted = inferred (a name matching an agent is that agent)
    parent_key: str | None = None
    labels: list[str] = Field(default_factory=list, max_length=30)
    architecture: dict = Field(default_factory=dict)
    artifacts: list[dict] = Field(default_factory=list, max_length=30)
    standards: list[StandardTag] = Field(default_factory=list, max_length=20)  # tagged standards (id + published version) pulled in when the ticket is implemented
    by: str = "ui-user"


class TicketPatch(Camel):
    title: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=20000)
    priority: str | None = None
    assignee: str | None = None  # null / "" unassigns
    assignee_type: str | None = None
    labels: list[str] | None = Field(default=None, max_length=30)  # replaces the tags: auto (layer:ui) and custom (sprint:24, release:2026-12-15)
    architecture: dict | None = None
    artifacts: list[dict] | None = None
    standards: list[StandardTag] | None = None  # replaces the tagged standards
    by: str = "ui-user"


class TicketTransitionIn(Camel):
    status: str
    by: str = "ui-user"


class TicketCommentIn(Camel):
    body: str = Field(min_length=1, max_length=8000)
    by: str = "ui-user"


class TicketLinkIn(Camel):
    key: str
    type: str = "relates to"
    by: str = "ui-user"


class TicketSuggestIn(Camel):
    type: str = "task"
    description: str = Field(default="", max_length=20000)


class AgentIn(Camel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=1000)
    ticket_types: list[str] = Field(default_factory=list)


class RequirementAssigneeIn(Camel):
    assignee: str | None = Field(default=None, max_length=120)  # null / "" = nobody
    assignee_type: Literal["user", "agent"] | None = None
    by: str = "ui-user"


class CompleteTasksIn(Camel):
    keys: list[str] = Field(min_length=1, max_length=100)  # tickets of the requirement that are finished
    by: str = "ui-user"
    comment: str = Field(default="", max_length=2000)


class CodingAgentIn(Camel):
    name: str = Field(min_length=1, max_length=80)
    client: str = Field(min_length=1, max_length=20)  # claude | copilot | antigravity | other
    description: str = Field(default="", max_length=1000)
    ticket_types: list[str] = Field(default_factory=lambda: ["task", "bug"], max_length=10)


class CodingAgentPatch(Camel):
    client: str | None = Field(default=None, min_length=1, max_length=20)
    description: str | None = Field(default=None, max_length=1000)
    ticket_types: list[str] | None = Field(default=None, max_length=10)
    enabled: bool | None = None


class ProjectCodingAgentsIn(Camel):
    agent_ids: list[str] | None = Field(max_length=50)  # null = every enabled coding agent
    by: str = "ui-user"


class AgentPatch(Camel):
    description: str | None = Field(default=None, max_length=1000)
    ticket_types: list[str] | None = None
    enabled: bool | None = None


class CaptionIn(Camel):
    caption: str = Field(default="", max_length=500)


class AcronymIn(Camel):
    acronym: str = Field(min_length=2, max_length=8)
