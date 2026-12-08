"""Standalone entry point of the requirements-analysis agent.

`run_analysis` is the one call that reads a requirements file, builds the agent and returns the run. The
CLI (`ra analyze`) uses it directly, and any other front end (API, scripts) can do the same without
touching the agent's internals.
"""
from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum
from pathlib import Path

from ..knowledge_store import KnowledgeStore
from .analyzer import RequirementsAnalysisAgent
from .io import is_document, load_document, load_requirements
from .llm import StructuredLLM, make_llm
from .models import AnalysisRun


class AnalysisMode(StrEnum):
    """How the source file is read."""

    AUTO = "auto"  # .txt/.md are one document, everything else is a list
    DOCUMENT = "document"  # requirements are extracted from the whole text
    LINES = "lines"  # one requirement per line


class KnowledgeBaseEmptyError(RuntimeError):
    """The reference knowledge base has not been ingested yet."""


def ensure_knowledge_ready(kb: KnowledgeStore) -> None:
    """Raise `KnowledgeBaseEmptyError` unless the knowledge base holds indexed chunks."""
    if not kb.client.collection_exists(kb.collection) or kb.count() == 0:
        raise KnowledgeBaseEmptyError("knowledge base is empty - run `aae ingest` first")


def run_analysis(
    source: Path,
    *,
    mode: AnalysisMode = AnalysisMode.AUTO,
    name: str | None = None,
    llm: StructuredLLM | None = None,
    provider: str | None = None,
    model: str | None = None,
    knowledge: KnowledgeStore | None = None,
    progress: Callable[[str], None] | None = None,
) -> AnalysisRun:
    """Analyse the requirements in `source` and return the prioritised run (not persisted).

    Args:
        source: A .json / .csv / .txt / .md file.
        mode: How to read the file (see `AnalysisMode`).
        name: Optional run name.
        llm: A ready LLM; built from `provider` / `model` when omitted.
        provider: LLM provider override ("anthropic", "gemini", ...).
        model: Model name override.
        knowledge: Knowledge base; the default one is used when omitted.
        progress: Receives human-readable progress messages.

    Returns:
        The analysis run with tasks, scores and ranking.

    Raises:
        KnowledgeBaseEmptyError: The knowledge base has not been ingested.
        ValueError: The source file is empty or unreadable as requirements.
    """
    kb = knowledge or KnowledgeStore()
    ensure_knowledge_ready(kb)
    agent = RequirementsAnalysisAgent(llm or make_llm(provider, model), kb, progress=progress)
    if mode is AnalysisMode.DOCUMENT or (mode is AnalysisMode.AUTO and is_document(source)):
        return agent.run_document(load_document(source), name=name)
    return agent.run(load_requirements(source, per_line=True), name=name)
