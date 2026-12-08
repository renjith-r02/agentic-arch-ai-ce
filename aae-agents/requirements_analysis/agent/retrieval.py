"""Knowledge retrieval for the requirements-analysis agent.

Turns a requirement (or a backlog) into searches against the knowledge base and packs the best hits
into a prompt-sized context block. Pure functions: no LLM, no persistence.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from ..ingestion.tokens import count_tokens
from ..knowledge_store import KnowledgeStore

CONTEXT_BUDGET_TOKENS: Final = 7000
PRIORITIZE_BUDGET_TOKENS: Final = 4500
MAX_QUERY_CHARS: Final = 1500

QueryPlan = Sequence[tuple[str, list[str]]]  # (query template, operations filter)

ANALYZE_OPS: Final[QueryPlan] = [
    ("decompose requirement into modules, sub-modules and sub-tasks functional decomposition",
     ["functional_decomposition", "module_breakdown", "subtask_decomposition"]),
    ("criteria for a good requirement, ambiguity, testable, atomic", ["quality_check"]),
    ("estimate implementation effort size complexity of requirement", ["effort_estimation"]),
    ("classify requirement impact high medium low business value", ["impact_scoring"]),
    ("work breakdown structure coding-ready handoff", ["work_breakdown_structure", "coding_agent_handoff"]),
]
PRIORITIZE_QUERIES: Final[QueryPlan] = [
    ("MoSCoW Must Should Could Won't rules and 60% effort limit", ["prioritization"]),
    ("value cost risk relative priority scoring", ["prioritization", "impact_scoring"]),
    ("effort impact matrix quick wins major projects fill-ins hard slogs", ["effort_estimation", "impact_scoring"]),
]


def format_context(hits: list[dict[str, Any]], budget: int = CONTEXT_BUDGET_TOKENS) -> tuple[str, list[str]]:
    """Dedupe hits and keep the most relevant within a token budget.

    Args:
        hits: Knowledge-base search results.
        budget: Maximum number of tokens of context to return.

    Returns:
        The context text and the ids of the chunks it contains.
    """
    seen: set[str] = set()
    parts: list[str] = []
    ids: list[str] = []
    used = 0
    for hit in sorted(hits, key=lambda h: (h["priority_for_agent"] != "high", -h["score"])):
        if hit["chunk_id"] in seen:
            continue
        tokens = count_tokens(hit["text"])
        if used + tokens > budget:
            continue
        seen.add(hit["chunk_id"])
        ids.append(hit["chunk_id"])
        used += tokens
        parts.append(f"[{len(parts) + 1}] {hit['source']} | {hit['section_title']}\n{hit['text']}")
    return "\n\n---\n\n".join(parts), ids


def retrieve(kb: KnowledgeStore, text: str, plan: QueryPlan, per_query: int = 3) -> list[dict[str, Any]]:
    """Run every query of `plan` against the knowledge base, seeded with `text`."""
    hits: list[dict[str, Any]] = []
    for query, operations in plan:
        hits += kb.search(f"{query}. {text}"[:MAX_QUERY_CHARS], operations=operations, limit=per_query,
                          min_priority="medium")
    return hits
