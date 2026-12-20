"""What the LLM returns when it designs test cases, and the result of a test analysis."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from ..agent.models import Level, TestCase, TestDataSet, TestLevel, TestPath, now

MAX_CASES = 30


class DesignedCase(BaseModel):
    """One test case as designed by the LLM; the system assigns the id of a new one."""

    existing_id: str = Field(
        default="",
        description="Id of the existing test case this one keeps or updates (exactly as listed); empty for a new one",
    )
    change_reason: str = Field(
        default="", description="Why the existing case is updated or kept, or why the new one is needed"
    )
    title: str = Field(description="The single behaviour it verifies")
    criterion_number: int = Field(
        default=0, description="Number of the acceptance criterion it verifies; 0 when it verifies something else"
    )
    traces_to: list[str] = Field(
        default_factory=list, description="Task ids, architect constraints or components it also verifies"
    )
    path: TestPath = "positive"
    level: TestLevel = "integration"
    priority: Level = "Medium"
    preconditions: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    expected_results: list[str] = Field(min_length=1, description="Observable, specific outcomes")
    postconditions: str = Field(default="", description="State or cleanup afterwards; empty if none")
    techniques: list[str] = Field(
        min_length=1,
        description='e.g. "Equivalence Partitioning", "Boundary Value Analysis", "Decision Table", "State Transition"',
    )
    coverage_items: list[str] = Field(
        default_factory=list, description="Partitions, boundaries, rules or transitions it covers"
    )
    test_data: list[TestDataSet] = Field(default_factory=list, description="Exact input values")


class RetiredCase(BaseModel):
    """An existing test case that no longer applies."""

    id: str
    reason: str


class TestAnalysisLLM(BaseModel):
    """The whole answer of the LLM."""

    __test__ = False  # not a pytest class

    summary: str = Field(description="1-3 sentences: the test approach and the main risks it addresses")
    test_conditions: list[str] = Field(default_factory=list, description="What has to be tested")
    cases: list[DesignedCase] = Field(min_length=1, max_length=MAX_CASES)
    retired: list[RetiredCase] = Field(default_factory=list)
    open_questions: list[str] = Field(
        default_factory=list, description="Contradictions, missing rules and untestable criteria"
    )


CaseAction = Literal["new", "updated", "unchanged", "retired"]


class CaseImpact(BaseModel):
    """What the analysis did to one test case."""

    id: str
    title: str
    action: CaseAction
    reason: str = ""


class TestAnalysisRecord(BaseModel):
    """The analysis as saved with the run; the test cases themselves are saved on the requirement."""

    __test__ = False  # not a pytest class

    revision: str = Field(default_factory=lambda: uuid.uuid4().hex[:10])
    generated_at: str = Field(default_factory=now)
    model: str = ""
    source: Literal["llm", "criteria"] = "llm"
    summary: str = ""
    test_conditions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    impacts: list[CaseImpact] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    standards: list[str] = Field(default_factory=list, description='"<id> v<version>" of the standards applied')
    knowledge_refs: list[str] = Field(default_factory=list)
    basis: str = Field(default="", description="Digest of the requirement the cases were designed from")
    inputs_revision: int = 0
    architecture: str | None = Field(default=None, description="Change plan and diagrams used; None = not recorded")


class TestAnalysis(BaseModel):
    """The test cases of a requirement and how they came about."""

    __test__ = False  # not a pytest class

    cases: list[TestCase]
    record: TestAnalysisRecord
