from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Source = Literal[
    "impact_effort_matrix", "babok_v2", "ibm_get_it_right",
    "iiba_core_standard", "moscow", "wiegers_prioritization",
    "test_analysis_reference",
]
Operation = Literal[
    "impact_scoring", "effort_estimation", "prioritization", "quality_check",
    "modularization", "module_breakdown", "subtask_decomposition",
    "coding_agent_handoff", "functional_decomposition", "work_breakdown_structure",
    "test_case_generation", "test_impact_analysis", "test_data",
]
OPERATIONS: tuple[str, ...] = Operation.__args__  # type: ignore[attr-defined]
DecompositionLevel = Literal["high_level", "module", "sub_module", "sub_task"]


class ChunkMetadata(BaseModel):
    knowledge_area: str
    technique: str
    operation: list[Operation]
    priority_for_agent: Literal["high", "medium", "low"]
    page_range: str = ""
    parent_section: str | None = None
    decomposition_level: DecompositionLevel | None = None
    supports_token_effort: bool = False
    # bookkeeping (kept inside metadata so the top-level shape matches the spec)
    parent_id: str | None = None
    is_parent: bool = False
    intact: bool = False
    token_count: int = 0


class Chunk(BaseModel):
    chunk_id: str
    source: Source
    section_title: str
    text: str
    metadata: ChunkMetadata
