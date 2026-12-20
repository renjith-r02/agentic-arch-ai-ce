"""TSK-AAE-108: the test analysis agent (design, impact on existing cases, test data, execution)."""
from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

import pytest
from test_agent import FakeLLM
from test_diagrams import backlog  # noqa: F401 -- fixture

from requirements_analysis.agent import models as m
from requirements_analysis.agent.analyzer import RequirementsAnalysisAgent
from requirements_analysis.config import settings
from requirements_analysis.errors import NotFound, ServiceError
from requirements_analysis.knowledge_store import KnowledgeStore, make_client
from requirements_analysis.repos.store import Repository
from requirements_analysis.test_analysis import design, execution, knowledge, models, render


def _ids():
    numbers = iter(range(10, 100))
    return lambda: f"TC-AAE-{next(numbers)}"


def _designed(title: str, **fields) -> models.DesignedCase:
    return models.DesignedCase(**{"title": title, "techniques": ["Decision Table"], "expected_results": ["402 returned"], **fields})


def _answer(*cases: models.DesignedCase, **fields) -> models.TestAnalysisLLM:
    return models.TestAnalysisLLM(summary="s", cases=list(cases), **fields)


# ---- the reference document ---------------------------------------------------------------------------------------
class TestReference:
    def test_every_subsection_becomes_one_tagged_chunk_and_the_link_lists_are_left_out(self) -> None:
        chunks = {c.metadata.technique: c for c in knowledge.load_reference()}
        assert {"Equivalence Partitioning", "Boundary Value Analysis", "Decision Table Testing", "State Transition Testing",
                "Good test case characteristics", "Test data recommendation"} <= set(chunks)
        assert len({c.chunk_id for c in chunks.values()}) == len(chunks) == 12
        assert "data_set_id,coverage_item" in chunks["Test data recommendation"].text
        assert not any("glossary.istqb.org" in c.text for c in chunks.values())

    def test_a_heading_inside_a_code_fence_does_not_split_a_section(self) -> None:
        (chunk,) = knowledge.parse_reference("## 2. Good\nbefore\n```\n# comment\n```\nafter\n## 5. Links\nx")
        assert "# comment" in chunk.text and "after" in chunk.text

    def test_the_guidance_comes_from_the_knowledge_base_when_it_was_ingested(self, embedder) -> None:
        kb = KnowledgeStore(make_client(":memory:"), embedder)
        kb.ensure_collection()
        kb.upsert([c for c in knowledge.load_reference() if c.metadata.technique == "Decision Table Testing"])
        _, refs = knowledge.design_context(kb, "discount rules")
        assert refs == ["test_analysis_reference::4-2-3-decision-table-testing::01"]

    def test_the_document_is_used_when_the_knowledge_base_lacks_it_or_is_down(self, embedder) -> None:
        empty = KnowledgeStore(make_client(":memory:"), embedder)
        with_collection = KnowledgeStore(make_client(":memory:"), embedder)
        with_collection.ensure_collection()
        for kb in (empty, with_collection):
            text, refs = knowledge.design_context(kb, "x")
            assert "Boundary Value Analysis" in text and len(refs) == 12


# ---- merging the answer with the existing cases --------------------------------------------------------------------
class TestMerge:
    old = [m.TestCase(id="TC-AAE-01", title="Verify: a", criterion="a"), m.TestCase(id="TC-AAE-02", title="Verify: b", criterion="b"),
           m.TestCase(id="TC-AAE-03", title="Verify: c", criterion="c")]

    def test_cases_are_updated_retired_kept_and_added_with_traceable_ids(self) -> None:
        answer = _answer(_designed("Pays a", existing_id="TC-AAE-01", criterion_number=1, change_reason="full case"), _designed("Refuses a", criterion_number=1, path="negative"),
                         retired=[models.RetiredCase(id="TC-AAE-02", reason="b was dropped")])
        cases, impacts = design.merge_cases(answer, ["a", "c"], self.old, _ids())
        assert [(c.id, c.title, c.criterion) for c in cases] == [("TC-AAE-01", "Pays a", "a"), ("TC-AAE-10", "Refuses a", "a"), ("TC-AAE-03", "Verify: c", "c")]
        assert [(i.id, i.action) for i in impacts] == [("TC-AAE-01", "updated"), ("TC-AAE-10", "new"), ("TC-AAE-02", "retired"), ("TC-AAE-03", "unchanged")]
        assert impacts[0].reason == "full case" and impacts[2].reason == "b was dropped"

    def test_an_invented_or_repeated_id_makes_a_new_case_and_repeated_titles_are_dropped(self) -> None:
        answer = _answer(_designed("One", existing_id="TC-AAE-99"), _designed("Two", existing_id="TC-AAE-01"), _designed("Three", existing_id="TC-AAE-01"), _designed(" two "))
        cases, _ = design.merge_cases(answer, ["a"], self.old[:1], _ids())
        assert [(c.id, c.title) for c in cases] == [("TC-AAE-10", "One"), ("TC-AAE-01", "Two"), ("TC-AAE-11", "Three")]

    def test_an_unchanged_case_keeps_its_last_result_and_a_changed_one_loses_it(self) -> None:
        cases, _ = design.merge_cases(_answer(_designed("Pays a", criterion_number=1)), ["a"], [], _ids())
        cases[0].last_result = m.TestCaseResult(status="passed")
        same = _designed("Pays a", criterion_number=1, existing_id=cases[0].id)
        (kept,), (impact,) = design.merge_cases(_answer(same), ["a"], cases, _ids())
        assert kept.last_result is not None and impact.action == "unchanged"
        (changed,), _ = design.merge_cases(_answer(same.model_copy(update={"steps": ["pay"]})), ["a"], cases, _ids())
        assert changed.last_result is None

    @pytest.mark.parametrize("number", [-1, 0, 2])
    def test_a_criterion_number_out_of_range_is_not_traced(self, number: int) -> None:
        (case,), _ = design.merge_cases(_answer(_designed("x", criterion_number=number)), ["a"], [], _ids())
        assert case.criterion == ""

    def test_uncovered_criteria_get_a_placeholder_and_gaps_are_reported(self) -> None:
        cases, impacts = design.merge_cases(_answer(_designed("Pays a", criterion_number=1)), ["a", "b"], [], _ids())
        warnings = design.fill_gaps(cases, impacts, ["a", "b"], _ids())
        assert cases[-1].title == "Verify: b" and impacts[-1].action == "new"
        assert any("'b'" in w for w in warnings) and any("no negative" in w for w in warnings)


    def test_implementation_tasks_without_a_case_are_reported(self) -> None:
        cases, impacts = design.merge_cases(_answer(_designed("Pays", criterion_number=1, traces_to=["covers tsk-aae-01", "TSK-AAE-020"])), ["a"], [], _ids())
        tasks = [m.SubTask(id=f"TSK-AAE-{n}", title="t", description="d", est_coding_tokens=500) for n in ("01", "02")]
        assert "No test case names these tasks: TSK-AAE-02." in design.fill_gaps(cases, impacts, ["a"], _ids(), tasks)


# ---- text and CSV ----------------------------------------------------------------------------------------------------
def test_the_data_csv_has_the_reference_schema_and_one_column_per_input() -> None:
    data = [m.TestDataSet(coverage_item="0 < x", technique="BVA", inputs=[m.TestInput(name="amount", value="1")], expected_outcome="ok", source="rule-based"),
            m.TestDataSet(valid_invalid="invalid", inputs=[m.TestInput(name="code", value="a,b")], expected_outcome="400")]
    rows = list(csv.reader(io.StringIO(render.data_csv([m.TestCase(id="TC-AAE-01", title="t", criterion="", test_data=data)]))))
    assert rows == [["data_set_id", "coverage_item", "technique", "valid_invalid", "input_amount", "input_code", "expected_outcome", "source", "notes"],
                    ["TC-AAE-01-D1", "0 < x", "BVA", "valid", "1", "", "ok", "rule-based", ""], ["TC-AAE-01-D2", "", "", "invalid", "", "a,b", "400", "", ""]]


def test_a_placeholder_case_renders_as_before() -> None:
    content = render.case_content(m.TestCase(id="TC-AAE-01", title="Verify: a", criterion="a"))
    assert content == {"id": "TC-AAE-01", "title": "Verify: a"} and render.case_lines(content) == []


# ---- the analysis uses the agent ----------------------------------------------------------------------------------
class TestDesignJob:
    def test_the_analysis_designs_the_cases_according_to_the_standards_and_the_reference(self, svc) -> None:
        llm = FakeLLM()
        svc._llm_factory = lambda p=None, m=None: llm
        svc.save_project_architect_inputs("aae", constraints="Refunds never exceed the order total")
        svc.wait(svc.add_requirement("aae", title="Pay with gift cards", external_id="M1", analyze_impact=False).id, 30)
        req = svc.get_run("aae").requirements[0]
        assert [(c.id, c.path) for c in req.test_cases] == [("TC-AAE-01", "positive"), ("TC-AAE-02", "negative")]
        assert "Refunds never exceed the order total" in llm.design_user  # the architect's inputs
        assert "Unit test coverage threshold" in llm.design_user and "No secrets in source control" not in llm.design_user  # testing standards only
        assert "Boundary Value Analysis" in llm.design_user  # the reference
        record = svc.test_case_overview("aae", "M1")["analysis"]
        assert record["standards"] == ["testing v1.0"] and record["knowledge_refs"] and record["source"] == "llm"

    def test_a_failing_design_does_not_fail_the_analysis(self, svc) -> None:
        class NoDesign(FakeLLM):
            def generate(self, system, user, schema, tool_name, desc):
                if schema is models.TestAnalysisLLM:
                    raise RuntimeError("llm down")
                return super().generate(system, user, schema, tool_name, desc)

        svc._llm_factory = lambda p=None, m=None: NoDesign()
        job = svc.wait(svc.add_requirement("aae", title="Pay", external_id="M1", analyze_impact=False).id, 30)
        view = svc.test_case_overview("aae", "M1")
        assert job.status == "succeeded" and [c["title"] for c in view["test_cases"]] == ["Verify: Pay works as specified"]
        assert view["analysis"]["source"] == "criteria" and "llm down" in view["analysis"]["warnings"][0]

    def test_the_model_mapped_to_the_test_analysis_agent_is_used(self, svc, monkeypatch) -> None:
        asked = []
        svc._llm_factory = lambda p=None, m=None: (asked.append((p, m)), FakeLLM())[1]
        monkeypatch.setattr(svc.models, "assignment", lambda role: ("gemini", "g") if role == "test-analyst" else (None, None))
        svc.wait(svc.add_requirement("aae", title="Pay", external_id="M1", analyze_impact=False).id, 30)
        assert ("gemini", "g") in asked

    def test_designing_again_updates_the_cases_and_clears_the_out_of_date_flag(self, backlog) -> None:  # noqa: F811
        svc, llm = backlog, FakeLLM()
        svc._llm_factory = lambda p=None, m=None: llm
        assert svc.test_case_overview("aae", "M1")["stale"] is False
        svc.save_architect_inputs("aae", "M1", decisions="Use Stripe", by="ann")
        assert "architect inputs" in svc.test_case_overview("aae", "M1")["stale_reasons"][0]
        llm.designed = _answer(_designed("Pays through Stripe", existing_id="TC-AAE-01", criterion_number=1), retired=[models.RetiredCase(id="TC-AAE-02", reason="covered")])
        job = svc.wait(svc.start_design_test_cases("aae", "M1").id, 30)
        view = svc.test_case_overview("aae", "M1")
        assert job.status == "succeeded" and job.kind == "test-cases" and not view["stale"]
        assert [(c["id"], c["title"]) for c in view["test_cases"]] == [("TC-AAE-01", "Pays through Stripe")]
        assert "Use Stripe" in llm.design_user and "TC-AAE-02" in llm.design_user  # inputs and existing cases

    def test_a_failed_redesign_leaves_the_cases_alone(self, backlog) -> None:  # noqa: F811
        svc = backlog
        before = svc.test_case_overview("aae", "M1")

        class Broken(FakeLLM):
            def generate(self, *args, **kwargs):
                raise RuntimeError("llm down")

        svc._llm_factory = lambda p=None, m=None: Broken()
        assert "llm down" in svc.wait(svc.start_design_test_cases("aae", "M1").id, 30).error
        assert svc.test_case_overview("aae", "M1") == before

    def test_briefs_and_context_carry_the_designed_cases(self, backlog) -> None:  # noqa: F811
        svc, llm = backlog, FakeLLM()
        svc._llm_factory = lambda p=None, m=None: llm
        svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
        brief, status = svc.get_brief("aae", "M1")
        assert "rejected with 400" in brief.markdown and not status["stale"]
        assert "rejected with 400" in svc.requirement_context("aae", "M1")["markdown"]
        svc.wait(svc.start_design_test_cases("aae", "M1").id, 60)
        again, status = svc.get_brief("aae", "M1")
        assert not status["stale"] and "Gift cards are a new payment method" in llm.design_user  # rebuilt; designed from the plan
        assert again.based_on["tests"]
        assert "Diagram Component view (component)" in llm.design_user and "GiftCardService" in llm.design_user  # and from the diagrams

    def test_a_new_architecture_marks_the_cases_out_of_date_until_they_are_designed_from_it(self, backlog) -> None:  # noqa: F811
        svc = backlog
        svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
        assert any("architecture" in r for r in svc.test_case_overview("aae", "M1")["stale_reasons"])
        svc.wait(svc.start_design_test_cases("aae", "M1").id, 60)
        assert svc.test_case_overview("aae", "M1")["stale"] is False

    def test_cases_designed_before_the_architecture_was_recorded_are_not_flagged(self, backlog) -> None:  # noqa: F811
        svc = backlog
        run = svc.get_run("aae")
        del run.test_analyses[run.requirements[0].id]["architecture"]
        svc.results.save_run(run)
        svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
        assert svc.test_case_overview("aae", "M1")["stale"] is False

    def test_an_unknown_requirement_is_not_found(self, backlog) -> None:  # noqa: F811
        with pytest.raises(NotFound):
            backlog.start_design_test_cases("aae", "ghost")


def test_without_the_agent_every_criterion_still_gets_a_case(svc) -> None:
    numbers = iter(range(1, 99))
    agent = RequirementsAnalysisAgent(FakeLLM(), svc.kb, new_id=lambda kind: f"{kind}-{next(numbers)}")
    run = agent.run([m.BusinessRequirement(title="Pay")])
    assert [c.title for c in run.requirements[0].test_cases] == ["Verify: Pay works as specified"] and not run.test_analyses


# ---- execution -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("name", "matches"), [("test_tc_aae_01_pays", True), ("TC-AAE-01 pays", True), ("test_tc_aae_010", False), ("test_xtc_aae_01", False), ("TestTC_AAE_01", False)])
def test_an_id_is_recognised_in_a_test_name(name: str, matches: bool) -> None:
    assert bool(execution.id_pattern("TC-AAE-01").search(name)) is matches


def test_reports_are_parsed_and_unsafe_or_broken_ones_refused() -> None:
    xml = ('<testsuites><testsuite><testcase classname="c" name="a" time="0.5"/><testcase name="b"><failure message="boom"/></testcase>'
           '<testcase name="d" time="x"><skipped/></testcase><testcase name="e"><error>bad</error></testcase></testsuite></testsuites>')
    assert execution.parse_report(xml) == [("c a", "passed", 0.5, ""), ("b", "failed", 0.0, "boom"), ("d", "skipped", 0.0, ""), ("e", "error", 0.0, "bad")]
    for bad in ('<!DOCTYPE x [<!ENTITY a "b">]><x/>', "<x"):
        with pytest.raises(execution.ExecutionError):
            execution.parse_report(bad)


SUITE = '''
import os
import pytest

def test_tc_aae_01_pays():
    assert "ANTHROPIC_API_KEY" not in os.environ and "RA_DATABASE_URL" not in os.environ

@pytest.mark.parametrize("n", [1, 2])
def test_tc_aae_02_refuses(n):
    assert n == 1, "limit ignored"

def test_unrelated():
    raise RuntimeError("must not run")
'''


def _repo(root: Path, suite: str) -> Repository:
    """A repository whose .venv runs this interpreter."""
    python = root / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
    python.chmod(0o755)
    (root / "test_pay.py").write_text(suite, encoding="utf-8")
    return Repository(id="r", project_id="aae", name="shop", path=str(root))


class TestExecution:
    def test_only_the_tests_of_the_cases_run_without_the_platforms_secrets(self, tmp_path, monkeypatch) -> None:
        monkeypatch.setenv("ANTHROPIC_API_KEY", "secret")
        monkeypatch.setenv("RA_DATABASE_URL", "secret")
        results = execution.TestExecutor(60).run([_repo(tmp_path, SUITE)], ["TC-AAE-01", "TC-AAE-02", "TC-AAE-03"], lambda _: None)
        assert [r.status for r in results.values()] == ["passed", "failed", "not_implemented"]
        assert len(results["TC-AAE-02"].tests) == 2 and "limit ignored" in results["TC-AAE-02"].message

    def test_a_suite_that_cannot_be_imported_is_an_error_not_a_missing_test(self, tmp_path) -> None:
        results = execution.TestExecutor(60).run([_repo(tmp_path, "import nope_missing\ndef test_tc_aae_01_x(): ...\n")], ["TC-AAE-01", "TC-AAE-02"], lambda _: None)
        assert results["TC-AAE-01"].status == "error" and results["TC-AAE-02"].status == "not_implemented"

    def test_a_hanging_test_is_stopped(self, tmp_path) -> None:
        suite = "import time\ndef test_tc_aae_01_x():\n    time.sleep(60)\n"
        results = execution.TestExecutor(2).run([_repo(tmp_path, suite)], ["TC-AAE-01"], lambda _: None)
        assert results["TC-AAE-01"].status == "error" and "stopped after 2 seconds" in results["TC-AAE-01"].message

    def test_vitest_results_are_read_and_a_missing_environment_is_logged(self, tmp_path) -> None:
        vitest = tmp_path / "node_modules" / ".bin" / "vitest"
        vitest.parent.mkdir(parents=True)
        vitest.write_text('#!/bin/sh\nfor a in "$@"; do case "$a" in --outputFile=*) out="${a#--outputFile=}";; esac; done\n'
                          'echo \'<testsuites><testcase classname="web/a.test.ts" name="cart &gt; TC-AAE-01 pays"/></testsuites>\' > "$out"\n', encoding="utf-8")
        vitest.chmod(0o755)
        (tmp_path / "a.test.ts").write_text("it('TC-AAE-01 pays', () => {})", encoding="utf-8")
        (tmp_path / "test_b.py").write_text("def test_tc_aae_01_x(): ...", encoding="utf-8")
        log: list[str] = []
        results = execution.TestExecutor(60).run([Repository(id="r", project_id="aae", name="web", path=str(tmp_path))], ["TC-AAE-01"], log.append)
        assert results["TC-AAE-01"].status == "passed" and any("no .venv" in line for line in log)

    def test_the_run_job_is_off_by_default_and_saves_the_results_when_enabled(self, backlog, tmp_path, monkeypatch) -> None:  # noqa: F811
        svc = backlog
        with pytest.raises(ServiceError, match="RA_TEST_EXECUTION_ENABLED"):
            svc.start_run_test_cases("aae", "M1")
        monkeypatch.setattr(settings, "test_execution_enabled", True)
        with pytest.raises(ServiceError, match="no repository"):
            svc.start_run_test_cases("aae", "M1")
        repo = _repo(tmp_path, SUITE)
        monkeypatch.setattr(svc.repos.store, "list", lambda project_id=None: [repo])
        with pytest.raises(ServiceError, match="TC-AAE-77"):
            svc.start_run_test_cases("aae", "M1", ["TC-AAE-77"])
        job = svc.wait(svc.start_run_test_cases("aae", "M1").id, 60)
        assert job.status == "succeeded" and job.kind == "test-run", job.error
        assert svc.test_case_overview("aae", "M1")["results"] == {"passed": 1, "failed": 1}
        svc.wait(svc.start_run_test_cases("aae", "M1", ["tc-aae-01"]).id, 60)
        assert svc.test_case_overview("aae", "M1")["results"] == {"passed": 1, "failed": 1}  # the other result stays
