"""Domain models for the analysis pipeline."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, computed_field, model_validator

from ..architect_inputs import merge_inputs
from ..config import settings

Level = Literal["High", "Medium", "Low"]
MoSCoW = Literal["Must", "Should", "Could", "Wont"]
LEVEL_ORDER = {"High": 3, "Medium": 2, "Low": 1}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class SubTask(BaseModel):
    """One task of a requirement (a requirement has one to many)."""
    id: str = Field(default="", description="Leave empty: the system assigns the internal task id (TSK-<project acronym>-01)")
    title: str
    description: str = Field(description="Coding-ready: what to build, inputs/outputs, files or interfaces touched")
    est_coding_tokens: int = Field(ge=200, description="Output tokens a coding agent needs to implement + test this task")
    layers: list[str] = Field(default_factory=list, description='Layers of the system this task changes, from: "ui" (screens, components, front end) and "service" (back-end services, APIs, business logic). Leave empty if it touches neither. Used to tag the task.')


class GeneratedTasks(BaseModel):
    """What the LLM returns when it writes tasks (implementation tasks from the architecture, or quality-engineering tasks)."""
    tasks: list[SubTask] = Field(min_length=1, max_length=15, description="One to many coding-ready tasks, in the order they should be done")


class RequirementAnalysis(BaseModel):
    """What the LLM returns for one requirement: its refinement, scoring, acceptance criteria and tasks."""
    statement: str = Field(description='The requirement as one atomic, verifiable statement, e.g. "The system shall ..."')
    module: str
    sub_module: str
    tasks: list[SubTask] = Field(min_length=1, description="One to many coding-ready tasks that together implement the requirement")
    impact: Level
    impact_rationale: str
    benefit: int = Field(ge=1, le=9, description="Wiegers relative benefit 1-9")
    penalty: int = Field(ge=1, le=9, description="Wiegers relative penalty if absent 1-9")
    cost: int = Field(ge=1, le=9, description="Wiegers relative cost 1-9")
    risk: int = Field(ge=1, le=9, description="Wiegers relative technical risk 1-9")
    moscow: MoSCoW
    acceptance_criteria: list[str] = Field(default_factory=list)
    quality_issues: list[str] = Field(default_factory=list, description="IBM criteria violated by the source text, if any")
    source_quality_issues: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


# ---- stage 2 -------------------------------------------------------------------------
class PriorityItem(BaseModel):
    id: str
    priority: Level
    rank: int = Field(ge=1, description="1 = implement first; unique across all items")
    moscow: MoSCoW
    rationale: str


class PrioritizationResult(BaseModel):
    items: list[PriorityItem]
    summary: str = ""


# ---- persisted ----------------------------------------------------------------------
def effort_bucket(tokens: int) -> Level:
    if tokens <= settings.effort_low_max_tokens:
        return "Low"
    return "Medium" if tokens <= settings.effort_medium_max_tokens else "High"


def quadrant(impact: Level, effort: Level) -> str:
    """Effort-Impact matrix. Medium impact is treated as 'worth doing only if cheap'."""
    if impact == "High":
        return "major_project" if effort == "High" else "quick_win"
    if impact == "Medium":
        return {"Low": "quick_win", "Medium": "fill_in"}.get(effort, "hard_slog")
    return "fill_in" if effort == "Low" else "hard_slog"


W_BENEFIT, W_PENALTY, W_COST, W_RISK = 2.0, 1.0, 1.0, 0.5  # Wiegers' sample spreadsheet weights


def apply_wiegers(subs: "list[BusinessRequirement]") -> None:
    """Wiegers priority = value% / (cost% * wc + risk% * wr), percentages taken over the whole set. Imported requirements have no scores and do not count."""
    subs = [s for s in subs if not s.imported]
    if not subs:
        return
    value = {s.id: s.benefit * W_BENEFIT + s.penalty * W_PENALTY for s in subs}
    tv, tc, tr = sum(value.values()), sum(s.cost for s in subs), sum(s.risk for s in subs)
    for s in subs:
        denom = (s.cost / tc) * W_COST + (s.risk / tr) * W_RISK
        s.wiegers_score = round((value[s.id] / tv) / denom, 3)


Status = Literal["In Review", "Approved", "In Progress", "Implemented", "Deferred"]
STATUSES: tuple[str, ...] = ("In Review", "Approved", "In Progress", "Implemented", "Deferred")
DEFAULT_STATUS: Status = "In Review"
LEGACY_STATUS = {"Draft": "In Review", "Rejected": "Deferred"}  # statuses of earlier versions, mapped when an old record is read


class StatusChange(BaseModel):
    at: str
    by: str
    previous: str
    status: str
    note: str = ""


class PriorityChange(BaseModel):
    at: str
    by: str
    priority: Level | None
    rank: int | None
    note: str = ""


TestPath = Literal["positive", "negative", "edge"]
TestLevel = Literal["unit", "integration", "contract", "e2e", "non-functional"]
CaseStatus = Literal["passed", "failed", "error", "skipped", "not_implemented"]


class TestInput(BaseModel):
    __test__ = False  # not a pytest class
    name: str
    value: str


class TestDataSet(BaseModel):
    """One set of exact input values of a test case."""
    __test__ = False  # not a pytest class
    coverage_item: str = Field(default="", description="The partition, boundary, rule or transition it exercises")
    technique: str = ""
    valid_invalid: Literal["valid", "invalid"] = "valid"
    inputs: list[TestInput] = Field(default_factory=list)
    expected_outcome: str
    source: str = Field(default="", description="How the data is made, e.g. rule-based, pairwise, Faker with seed 42")
    notes: str = ""


class TestCaseResult(BaseModel):
    """The last execution of the automated tests of a test case."""
    __test__ = False  # not a pytest class
    status: CaseStatus
    at: str = Field(default_factory=now)
    tests: list[str] = Field(default_factory=list)  # names of the tests that carry the id of the case
    duration_seconds: float = 0.0
    message: str = ""


class TestCase(BaseModel):
    """A test case of a requirement, designed by the test analysis agent; `id` is TC-<project acronym>-01. `criterion` is the acceptance criterion it
    verifies (empty when it verifies something else, see `traces_to`). Cases made without the agent only have the first three fields."""
    __test__ = False  # not a pytest class
    id: str
    title: str
    criterion: str
    path: TestPath = "positive"
    level: TestLevel = "integration"
    priority: Level = "Medium"
    traces_to: list[str] = Field(default_factory=list)
    preconditions: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    expected_results: list[str] = Field(default_factory=list)
    postconditions: str = ""
    techniques: list[str] = Field(default_factory=list)
    coverage_items: list[str] = Field(default_factory=list)
    test_data: list[TestDataSet] = Field(default_factory=list)
    last_result: TestCaseResult | None = None


class BusinessRequirement(BaseModel):
    """A requirement: the unit that is analysed, scored, ranked, given a status and implemented through one to many tasks. `id` is the identifier given in the
    input (the *external* id) until an analysis runs, when it becomes the system-generated internal id (e.g. REQ-AAE-07) and the original is kept in `external_id`.
    The analysis fields have neutral defaults until the requirement has been analysed."""
    id: str = ""
    external_id: str | None = None
    title: str
    description: str = ""
    stakeholder: str | None = None
    run_id: str = ""
    statement: str = ""
    module: str = ""
    sub_module: str = ""
    tasks: list[SubTask] = Field(default_factory=list)
    impact: Level = "Medium"
    impact_rationale: str = ""
    benefit: int = 5
    penalty: int = 5
    cost: int = 5
    risk: int = 5
    wiegers_score: float = 0.0
    moscow: MoSCoW = "Should"
    acceptance_criteria: list[str] = Field(default_factory=list)
    test_cases: list[TestCase] = Field(default_factory=list)  # at least one per acceptance criterion
    quality_issues: list[str] = Field(default_factory=list)
    knowledge_refs: list[str] = Field(default_factory=list)
    # agent (LLM) judgement
    llm_priority: Level = "Medium"
    llm_rank: int = 0
    priority_rationale: str = ""
    # human override
    human_priority: Level | None = None
    human_rank: int | None = None
    history: list[PriorityChange] = Field(default_factory=list)
    # lifecycle status (human-managed; delivery progress from the tickets is shown next to it, and suggests a status)
    status: Status = DEFAULT_STATUS
    status_updated_at: str | None = None
    status_updated_by: str | None = None
    status_history: list[StatusChange] = Field(default_factory=list)
    # Imported as already implemented: it was never analysed, so its scores and priority are only the neutral defaults
    imported: bool = False
    # Who the requirement is assigned to: a person or a coding agent. An agent works all its tasks and test cases.
    assignee: str | None = None
    assignee_type: Literal["user", "agent"] | None = None

    @model_validator(mode="before")
    @classmethod
    def _legacy(cls, data):
        if isinstance(data, dict) and data.get("status") in LEGACY_STATUS:
            data = {**data, "status": LEGACY_STATUS[data["status"]]}
        return data

    @computed_field  # type: ignore[misc]
    @property
    def effort_tokens(self) -> int:
        return sum(t.est_coding_tokens for t in self.tasks)

    @computed_field  # type: ignore[misc]
    @property
    def effort(self) -> Level:
        return effort_bucket(self.effort_tokens)

    @computed_field  # type: ignore[misc]
    @property
    def quadrant(self) -> str:
        return quadrant(self.impact, self.effort)

    @computed_field  # type: ignore[misc]
    @property
    def effective_priority(self) -> Level:
        return self.human_priority or self.llm_priority

    @computed_field  # type: ignore[misc]
    @property
    def effective_rank(self) -> int:
        return self.human_rank if self.human_rank is not None else self.llm_rank

    @computed_field  # type: ignore[misc]
    @property
    def overridden(self) -> bool:
        return self.human_priority is not None or self.human_rank is not None

    def sort_key(self) -> tuple:
        # imported (already implemented) ones come last; then priority level, then rank (agent ranks are global 1..N; a human rank uses the same scale and
        # wins ties against agent-ranked items), then id for stability
        return (self.imported, -LEVEL_ORDER[self.effective_priority], self.effective_rank,
                0 if self.human_rank is not None else 1, self.id)


class ExtractedRequirements(BaseModel):
    product_summary: str = Field(default="", description="2-3 sentences: what the product/document is about")
    requirements: list[BusinessRequirement] = Field(min_length=1)


class ImpactComponent(BaseModel):
    repository: str = ""
    path: str
    symbol: str = ""
    kind: str = "function"  # function | class | endpoint | doc | asset
    relation: str = "similar"  # similar (semantic match) | caller | subclass | endpoint
    why: str = ""
    change_needed: str = ""
    score: float = 0.0
    line: int | None = None


class ImpactAnalysis(BaseModel):
    """Impact of a business requirement on the project's existing code (Qdrant semantic search + FalkorDB graph)."""
    requirement_id: str  # internal requirement id
    requirement_external_id: str | None = None
    generated_at: str = Field(default_factory=now)
    risk: Literal["Low", "Medium", "High", "Unknown"] = "Unknown"
    summary: str = ""
    components: list[ImpactComponent] = Field(default_factory=list)
    endpoints: list[str] = Field(default_factory=list)
    files: list[str] = Field(default_factory=list)
    tests_to_update: list[str] = Field(default_factory=list)
    new_components: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    context: dict = Field(default_factory=dict)  # qdrant_hits, graph_expansions, repositories
    source: Literal["llm", "heuristic"] = "heuristic"


class AnalysisRun(BaseModel):
    run_id: str
    project_id: str | None = None
    name: str
    created_at: str = Field(default_factory=now)
    model: str = ""
    requirements: list[BusinessRequirement] = Field(default_factory=list)
    summary: str = ""
    document_summary: str = ""
    assumptions: dict[str, list[str]] = Field(default_factory=dict)
    source_issues: dict[str, list[str]] = Field(default_factory=dict)
    impacts: dict[str, ImpactAnalysis] = Field(default_factory=dict)  # by requirement internal id
    architect_inputs: dict[str, dict] = Field(default_factory=dict)  # {decisions, constraints, rationale, updated_at, updated_by} by requirement id
    diagrams: dict[str, dict] = Field(default_factory=dict)  # {items:[{id,title,kind,description,mermaid,generated_at}], generated_at, source, based_on, warnings} by requirement id
    plans: dict[str, dict] = Field(default_factory=dict)  # saved change plans (ChangePlan dumps) by requirement internal id
    test_analyses: dict[str, dict] = Field(default_factory=dict)  # how the test cases were designed (TestAnalysisRecord dumps) by requirement internal id
    # The project's default architect inputs. Set by the service when it loads the run; never saved with it.
    project_architect_inputs: dict = Field(default_factory=dict, exclude=True)

    def inputs_for(self, req_id: str) -> dict:
        """The architect inputs that apply to a requirement: its own, completed by the project's defaults."""
        return merge_inputs(self.project_architect_inputs, self.architect_inputs.get(req_id))

    def ranked(self) -> list[BusinessRequirement]:
        return sorted(self.requirements, key=BusinessRequirement.sort_key)
