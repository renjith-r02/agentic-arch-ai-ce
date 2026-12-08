"""Standalone runner, prioritizer and retrieval modules of the requirements-analysis agent."""
from __future__ import annotations

from pathlib import Path

import pytest
from test_agent import REQS, FakeLLM, kb  # noqa: F401 -- kb is a fixture

from requirements_analysis.agent.models import BusinessRequirement
from requirements_analysis.agent.prioritizer import Prioritizer, fallback_key
from requirements_analysis.agent.retrieval import format_context
from requirements_analysis.agent.runner import AnalysisMode, KnowledgeBaseEmptyError, run_analysis
from requirements_analysis.knowledge_store import KnowledgeStore, make_client


def test_run_analysis_lines_file_returns_ranked_run(kb, tmp_path: Path) -> None:
    source = tmp_path / "reqs.json"
    source.write_text('[{"id": "BR-001", "title": "Online ordering", "description": "Order online."}]', encoding="utf-8")

    run = run_analysis(source, llm=FakeLLM(), knowledge=kb, name="demo")

    assert run.name == "demo"
    assert [r.id for r in run.requirements] == ["BR-001"]
    assert run.requirements[0].llm_rank == 1


def test_run_analysis_document_mode_extracts_requirements(kb, tmp_path: Path) -> None:
    source = tmp_path / "doc.txt"
    source.write_text("Users sign in. Users reset passwords.", encoding="utf-8")
    llm = FakeLLM()

    run = run_analysis(source, mode=AnalysisMode.AUTO, llm=llm, knowledge=kb)

    assert len(run.requirements) == 2
    assert "Users sign in" in llm.extract_user


def test_run_analysis_empty_knowledge_base_raises(tmp_path: Path) -> None:
    empty = KnowledgeStore(make_client(":memory:"))
    source = tmp_path / "doc.txt"
    source.write_text("x", encoding="utf-8")

    with pytest.raises(KnowledgeBaseEmptyError):
        run_analysis(source, llm=FakeLLM(), knowledge=empty)


def test_prioritizer_llm_failure_falls_back_to_rule_based_order(kb) -> None:
    reqs = [BusinessRequirement(id=f"BR-{n}", title="t", moscow=m) for n, m in enumerate(["Could", "Must"])]
    logs: list[str] = []

    summary = Prioritizer(FakeLLM(fail_prioritize=True), kb, logs.append).prioritize(reqs)

    assert summary.startswith("Rule-based fallback")
    assert sorted(reqs, key=lambda r: r.llm_rank)[0].moscow == "Must"
    assert logs and "rule-based fallback" in logs[0]


def test_prioritizer_empty_backlog_returns_empty_summary(kb) -> None:
    assert Prioritizer(FakeLLM(), kb).prioritize([]) == ""


def test_fallback_key_orders_must_before_could() -> None:
    must = BusinessRequirement(id="a", title="t", moscow="Must")
    could = BusinessRequirement(id="b", title="t", moscow="Could")
    assert fallback_key(must) < fallback_key(could)


def test_format_context_respects_budget_and_dedupes() -> None:
    hit = {"chunk_id": "c1", "text": "word " * 10, "source": "s", "section_title": "t", "score": 1.0,
           "priority_for_agent": "high"}
    text, ids = format_context([hit, dict(hit)], budget=1000)
    assert ids == ["c1"] and text.startswith("[1] s | t")
    assert format_context([hit], budget=1) == ("", [])
