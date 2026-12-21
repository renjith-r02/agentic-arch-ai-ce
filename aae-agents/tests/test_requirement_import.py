"""TSK-AAE-111: importing requirements that are already implemented."""
from __future__ import annotations

import json

import pytest
from test_agent import FakeLLM

from requirements_analysis.agent import models as m
from requirements_analysis.errors import NotFound, ServiceError, Unavailable
from requirements_analysis.requirement_import import MAX_ITEMS, carry_over, parse_items


class NoLLM(FakeLLM):
    def generate(self, *args, **kwargs):
        raise AssertionError("no LLM call expected")


def _import(svc, text: str, fmt: str = "lines", **kwargs):
    job = svc.wait(svc.import_requirements("aae", text, fmt, **kwargs).id, 30)
    assert job.status == "succeeded", job.error
    return job


class TestParsing:
    def test_a_json_list_with_the_usual_names_is_read(self) -> None:
        rows = [{"id": "M1", "title": "Sign in", "description": "By email", "acceptance_criteria": ["Works"], "status": "Deferred"}, "Sign out", {"externalId": "M3", "id": "REQ-X-09", "statement": "Shall pay"}]
        for text in (json.dumps(rows), json.dumps({"requirements": rows})):
            a, b, c = parse_items(text, "json")
            assert (a.external_id, a.title, a.description, a.acceptance_criteria) == ("M1", "Sign in", "By email", ["Works"])
            assert (b.title, b.external_id) == ("Sign out", "") and (c.external_id, c.title, c.description) == ("M3", "Shall pay", "Shall pay")

    def test_a_csv_with_any_header_spelling_is_read(self) -> None:
        (item,) = parse_items('\ufeffExternal ID,Title,Sub-Module,Acceptance Criteria\nM1,"Pay, by card",API,Works; Is fast\n,,,\n', "csv")
        assert (item.external_id, item.title, item.sub_module, item.acceptance_criteria) == ("M1", "Pay, by card", "API", ["Works", "Is fast"])

    def test_lines_lose_their_bullets_but_not_their_numbers(self) -> None:
        assert [i.title for i in parse_items("- Sign in\n\n2. Sign out\n* Pay\n24 hour support", "lines")] == ["Sign in", "Sign out", "Pay", "24 hour support"]

    @pytest.mark.parametrize(("text", "fmt", "message"), [
        ("{", "json", "not valid JSON"), ('{"a": 1}', "json", "must be a list"), ("[1]", "json", "object or a text"), ("[]", "json", "no requirements"), ('[{"id": "M1"}]', "json", "requirement 1: title"),
        ("a,b\n1,2", "csv", "header row"), ("title\n", "csv", "no requirements"), ("- \n", "lines", "no requirements"), ("x\n" * (MAX_ITEMS + 1), "lines", "at most")])
    def test_unusable_input_is_refused_with_the_reason(self, text: str, fmt: str, message: str) -> None:
        with pytest.raises(ServiceError, match=message):
            parse_items(text, fmt)


class TestImport:
    def test_they_join_the_backlog_as_implemented_without_llm_tickets_or_tasks(self, svc) -> None:
        svc._llm_factory = lambda p=None, m=None: NoLLM()
        job = _import(svc, '[{"id": "M1", "title": "Sign in", "module": "Accounts"}, {"title": "Sign out"}]', "json", by="ann")
        first, second = svc.get_run("aae").requirements
        assert job.kind == "import" and job.result == {"imported": ["REQ-AAE-01", "REQ-AAE-02"], "skipped": []}
        assert (first.external_id, first.status, first.module, first.imported) == ("M1", "Implemented", "Accounts", True) and second.external_id is None
        assert first.status_history[0].by == "ann" and "already implemented" in first.status_history[0].note
        assert not first.tasks and not svc.list_tickets("aae")

    def test_a_document_is_split_with_one_llm_call(self, svc) -> None:
        llm = FakeLLM()
        svc._llm_factory = lambda p=None, m=None: llm
        _import(svc, "The product lets people sign in.", "document")
        assert [name for name, _ in llm.calls] == ["submit_requirements"] and [r.external_id for r in svc.get_run("aae").requirements] == ["M1", "M1-2"]

    def test_importing_again_skips_what_the_backlog_has_and_changes_nothing(self, svc) -> None:
        svc.wait(svc.add_requirement("aae", title="Pay", external_id="M1", analyze_impact=False).id, 30)
        _import(svc, "Sign in\nSign in")
        before = svc.get_run("aae")
        job = _import(svc, '[{"id": "m1", "title": "Other title"}, {"title": "sign  IN"}, {"id": "REQ-AAE-01", "title": "By internal id"}]', "json")
        assert job.result == {"imported": [], "skipped": ["m1", "sign  IN", "REQ-AAE-01"]} and svc.get_run("aae") == before
        assert [(r.title, r.status) for r in before.requirements] == [("Pay", "In Review"), ("Sign in", "Implemented")]

    def test_an_item_with_its_own_id_is_imported_even_when_a_title_repeats(self, svc) -> None:
        _import(svc, '[{"id": "A", "title": "Login"}, {"id": "B", "title": "Login"}]', "json")
        assert len(svc.get_run("aae").requirements) == 2

    def test_refusals_come_before_a_job_is_started(self, svc) -> None:
        for text, fmt in ((" ", "lines"), ("x", "xml"), ("{", "json")):
            with pytest.raises(ServiceError):
                svc.import_requirements("aae", text, fmt)
        with pytest.raises(NotFound):
            svc.import_requirements("ghost", "x", "lines")

        def no_key(p=None, m=None):
            raise RuntimeError("No API key found")

        svc._llm_factory = no_key
        with pytest.raises(Unavailable):
            svc.import_requirements("aae", "text", "document")
        _import(svc, "Sign in")  # a list needs no key


class TestTheBacklog:
    def test_imported_requirements_are_not_prioritised_and_come_last(self, svc) -> None:
        _import(svc, "Sign in\nSign out")
        llm = FakeLLM()
        svc._llm_factory = lambda p=None, m=None: llm
        svc.wait(svc.add_requirement("aae", title="Pay", external_id="M1", analyze_impact=False).id, 30)
        _, ranked = svc.ranked("aae")
        assert [(r.title, r.llm_rank) for r in ranked] == [("Pay", 1), ("Sign in", 2), ("Sign out", 3)]
        backlog = next(user for name, user in llm.calls if name == "submit_prioritization")
        assert "Pay" in backlog and "Sign in" not in backlog
        assert ranked[0].wiegers_score > 0 and ranked[1].wiegers_score == 0

    def test_a_new_analysis_keeps_them_with_what_was_saved_about_them(self, svc) -> None:
        _import(svc, "Sign in")
        kept = svc.get_run("aae").requirements[0].id
        svc.save_architect_inputs("aae", kept, decisions="Use OAuth", by="ann")
        job = svc.wait(svc.start_analysis("aae", text="M1 Pay").id, 60)
        run = svc.get_run("aae")
        assert run.run_id == job.run_id and [r.imported for r in run.requirements] == [False, False, True] and any("kept 1 imported" in line for line in job.progress)
        assert run.requirements[-1].id == kept and run.requirements[-1].status == "Implemented" and run.inputs_for(kept)["decisions"] == "Use OAuth"
        assert svc.set_status("aae", kept, "In Progress").status == "In Progress"  # still editable in the new backlog

    def test_only_imported_requirements_are_carried_over(self, svc) -> None:
        svc.wait(svc.add_requirement("aae", title="Pay", external_id="OLD", analyze_impact=False).id, 30)
        job = svc.wait(svc.start_analysis("aae", text="M1 Pay").id, 60)
        assert len(svc.get_run("aae", job.run_id).requirements) == 2  # as before: an analysis replaces the analysed ones

    def test_the_carrying_run_is_always_the_newest(self) -> None:
        old = m.AnalysisRun(run_id="a", name="Backlog", created_at="2026-12-20T10:00:05+00:00", requirements=[m.BusinessRequirement(id="R1", title="x", imported=True)])
        new = m.AnalysisRun(run_id="b", name="n", created_at="2026-12-20T10:00:00+00:00")
        assert len(carry_over(old, new)) == 1 and new.created_at > old.created_at and carry_over(None, new) == []
