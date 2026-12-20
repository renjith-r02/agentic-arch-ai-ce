"""The testing reference (ISTQB-based, open sources only) as knowledge-base chunks, and its retrieval.

`requirements_analysis/knowledge/test_analysis_agent_open_sources_reference.md` is split into one chunk per subsection, as the
document recommends. `aae ingest` stores the chunks in the same Qdrant collection as the business-analysis references.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from ..agent.retrieval import QueryPlan, format_context, retrieve
from ..config import settings
from ..ingestion.models import Chunk, ChunkMetadata, Operation
from ..ingestion.tokens import count_tokens
from ..knowledge_store import KnowledgeStore

logger = logging.getLogger(__name__)

SOURCE: Final = "test_analysis_reference"
CONTEXT_BUDGET_TOKENS: Final = 4500

DESIGN_QUERIES: Final[QueryPlan] = [
    ("black-box test techniques partitions boundaries decision table state transition", ["test_case_generation"]),
    ("characteristics of good test cases and test case structure", ["test_case_generation"]),
    ("impact of a requirement change on existing test cases", ["test_impact_analysis"]),
    ("test data valid invalid boundary values CSV", ["test_data"]),
]

_HEADING = re.compile(r"^(#{1,4})\s+(.*\S)\s*$")


@dataclass(frozen=True, slots=True)
class _Topic:
    """How a section of the reference is tagged."""

    pattern: str  # matched against the heading
    technique: str
    operations: tuple[Operation, ...]


_TOPICS: Final = (
    _Topic(r"^4\.1 ", "Test technique selection", ("test_case_generation",)),
    _Topic(r"^4\.2\.1 ", "Equivalence Partitioning", ("test_case_generation", "test_data")),
    _Topic(r"^4\.2\.2 ", "Boundary Value Analysis", ("test_case_generation", "test_data")),
    _Topic(r"^4\.2\.3 ", "Decision Table Testing", ("test_case_generation", "test_data")),
    _Topic(r"^4\.2\.4 ", "State Transition Testing", ("test_case_generation", "test_data")),
    _Topic(r"^4\.3 ", "White-box techniques", ("test_case_generation",)),
    _Topic(r"^4\.4 ", "Experience-based techniques", ("test_case_generation",)),
    _Topic(r"^4\.5 ", "Acceptance criteria and ATDD", ("test_case_generation",)),
    _Topic(r"^2\. ", "Good test case characteristics", ("test_case_generation", "test_impact_analysis")),
    _Topic(r"^3\. ", "Test case structure", ("test_case_generation", "test_impact_analysis")),
    _Topic(r"^4\. ", "Test data recommendation", ("test_data",)),
    _Topic(r"^Agent Behavior", "Test analysis process", ("test_case_generation", "test_impact_analysis")),
)


def _sections(text: str) -> list[tuple[str, str]]:
    """(heading, body) of every section; a `#` inside a code fence is not a heading."""
    sections: list[tuple[str, list[str]]] = []
    fenced = False
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        heading = None if fenced else _HEADING.match(line)
        if heading:
            sections.append((heading.group(2), []))
        elif sections and line.strip() != "---":
            sections[-1][1].append(line)
    return [(title, "\n".join(body).strip()) for title, body in sections]


def parse_reference(text: str) -> list[Chunk]:
    """Split the reference into tagged chunks; sections without guidance (links, notes) are left out."""
    chunks: list[Chunk] = []
    for title, body in _sections(text):
        topic = next((t for t in _TOPICS if re.search(t.pattern, title)), None)
        if topic is None or not body:
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48]
        metadata = ChunkMetadata(
            knowledge_area="Test Analysis and Design",
            technique=topic.technique,
            operation=list(topic.operations),
            priority_for_agent="high",
            token_count=count_tokens(body),
        )
        chunks.append(
            Chunk(chunk_id=f"{SOURCE}::{slug}::01", source=SOURCE, section_title=title, text=body, metadata=metadata)
        )
    return chunks


def load_reference(path: Path | None = None) -> list[Chunk]:
    """The chunks of the reference document (empty when the file is missing)."""
    path = path or settings.test_reference_path
    if not path.exists():
        logger.warning("testing reference not found: %s", path)
        return []
    return parse_reference(path.read_text(encoding="utf-8"))


def _as_hits(chunks: list[Chunk]) -> list[dict[str, Any]]:
    return [
        {
            "chunk_id": c.chunk_id,
            "source": c.source,
            "section_title": c.section_title,
            "text": c.text,
            "priority_for_agent": c.metadata.priority_for_agent,
            "score": 1.0,
        }
        for c in chunks
    ]


def design_context(kb: KnowledgeStore, text: str) -> tuple[str, list[str]]:
    """The testing guidance for a requirement: (prompt text, chunk ids).

    Falls back to the document itself when the knowledge base was ingested before the reference was added, or is down.
    """
    hits: list[dict[str, Any]] = []
    try:
        hits = retrieve(kb, text, DESIGN_QUERIES, per_query=4)
    except Exception:  # noqa: BLE001 -- vendor boundary: Qdrant or the embedder; the document is the fallback
        logger.warning("testing guidance not retrieved, reading the reference document", exc_info=True)
    return format_context(hits or _as_hits(load_reference()), CONTEXT_BUDGET_TOKENS)
