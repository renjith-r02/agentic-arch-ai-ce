"""TSK-AAE-104: architect inputs saved once for the project and reused by its requirements."""
from __future__ import annotations

import pytest
from test_agent import FakeLLM
from test_diagrams import backlog  # noqa: F401 -- fixture

from requirements_analysis.architect_inputs import merge_inputs
from requirements_analysis.projects import ProjectStore

PROJECT = {"decisions": "Use Stripe", "constraints": "PCI DSS", "rationale": "", "stacks": ["Python"], "revision": 2,
           "updated_at": "2026-11-27T10:00:00+00:00", "updated_by": "amit"}


class TestMergeInputs:
    def test_without_project_defaults_the_requirements_own_inputs_are_returned_unchanged(self) -> None:
        own = {"decisions": "mine", "revision": 3}
        assert merge_inputs(None, own) == own
        assert merge_inputs({}, own) == own
        assert merge_inputs({"decisions": "x", "revision": 0}, own) == own  # never saved: nothing to inherit
        assert merge_inputs(None, None) == {}

    def test_empty_fields_are_taken_from_the_project_and_own_values_win(self) -> None:
        merged = merge_inputs(PROJECT, {"decisions": "Use Adyen", "constraints": "  ", "rationale": "", "stacks": [], "revision": 1})
        assert merged["decisions"] == "Use Adyen" and merged["constraints"] == "PCI DSS"
        assert merged["inherited"] == ["constraints"]

    def test_stacks_of_both_are_combined_without_duplicates(self) -> None:
        merged = merge_inputs(PROJECT, {"stacks": ["python", "React"], "revision": 1})
        assert merged["stacks"] == ["Python", "React"]

    def test_the_revision_grows_when_either_side_is_saved(self) -> None:
        assert merge_inputs(PROJECT, {"revision": 1})["revision"] == 3
        assert merge_inputs({**PROJECT, "revision": 3}, {"revision": 1})["revision"] == 4
        assert merge_inputs(PROJECT, None)["revision"] == 2

    def test_a_requirement_with_nothing_saved_inherits_everything_and_the_project_stamp(self) -> None:
        merged = merge_inputs(PROJECT, None)
        assert merged["decisions"] == "Use Stripe" and merged["inherited"] == ["decisions", "constraints"]
        assert merged["updated_by"] == "amit"


def test_the_project_store_saves_replaces_and_forgets_the_defaults() -> None:
    store = ProjectStore(":memory:")
    assert store.architect_inputs("aae") is None
    first = store.save_architect_inputs("aae", decisions="d", constraints="c", rationale="r", stacks=["Python"], by="ann")
    assert first["revision"] == 1 and first["updated_by"] == "ann"
    second = store.save_architect_inputs("aae", decisions="d2", constraints="", rationale="", stacks=[], by="bob")
    assert second["revision"] == 2 and store.architect_inputs("aae") == second
    assert store.architect_inputs("other") is None  # per project
    store.delete("aae")
    assert store.architect_inputs("aae") is None


def _plan_with(svc, llm: FakeLLM) -> None:
    svc._llm_factory = lambda p=None, m=None: llm
    assert svc.wait(svc.start_requirement_plan("aae", "M1").id, 60).status == "succeeded"


def test_requirements_use_the_project_defaults_in_their_plan_diagrams_and_brief(backlog) -> None:  # noqa: F811
    svc, llm = backlog, FakeLLM()
    svc.save_project_architect_inputs("aae", decisions="Use Stripe for gift cards", constraints="No direct DB access", stacks=["Python"], by="amit")
    assert svc.get_architect_inputs("aae", "M1")["decisions"] == ""  # nothing entered on the requirement itself
    _plan_with(svc, llm)
    assert "Use Stripe for gift cards" in llm.plan_user and "No direct DB access" in llm.plan_user
    assert "Use Stripe for gift cards" in llm.diagram_user
    brief = svc.get_brief("aae", "M1")[0].content["architect_inputs"]
    assert brief["decisions"] == "Use Stripe for gift cards" and brief["stacks"] == ["Python"]


def test_the_requirements_own_inputs_win_over_the_project_defaults(backlog) -> None:  # noqa: F811
    svc, llm = backlog, FakeLLM()
    svc.save_project_architect_inputs("aae", decisions="Use Stripe", constraints="PCI DSS")
    svc.save_architect_inputs("aae", "M1", decisions="Use Adyen", constraints="", rationale="", by="ann")
    _plan_with(svc, llm)
    assert "Use Adyen" in llm.plan_user and "Use Stripe" not in llm.plan_user  # its own decision replaces the default
    assert "PCI DSS" in llm.plan_user  # ... while the constraint it left empty is inherited


def test_changing_the_project_defaults_marks_plans_diagrams_and_briefs_out_of_date(backlog) -> None:  # noqa: F811
    svc, llm = backlog, FakeLLM()
    svc.save_project_architect_inputs("aae", decisions="Use Stripe")
    _plan_with(svc, llm)
    assert svc.get_plan("aae", "M1")["stale"] is False and svc.get_diagrams("aae", "M1")["stale"] is False
    assert svc.get_brief("aae", "M1")[1]["stale"] is False

    svc.save_project_architect_inputs("aae", decisions="Use Adyen")

    assert svc.get_plan("aae", "M1")["stale"] is True
    assert svc.get_diagrams("aae", "M1")["stale"] is True
    assert svc.get_brief("aae", "M1")[1]["stale"] is True
    _plan_with(svc, llm)
    assert "Use Adyen" in llm.plan_user and svc.get_plan("aae", "M1")["stale"] is False


def test_the_defaults_are_never_copied_into_the_saved_run(backlog) -> None:  # noqa: F811
    svc = backlog
    svc.save_project_architect_inputs("aae", decisions="Use Stripe", stacks=["Python"])
    svc.save_architect_inputs("aae", "M1", decisions="", constraints="", rationale="note", by="ann")
    stored = svc.results.load_run("latest", "aae")
    own = next(iter(stored.architect_inputs.values()))
    assert own["decisions"] == "" and own["stacks"] == [] and not stored.project_architect_inputs  # only what the requirement saved itself
    svc.save_project_architect_inputs("aae", decisions="Use Adyen")
    assert svc.get_run("aae").inputs_for(stored.requirements[0].id)["decisions"] == "Use Adyen"  # so later changes still apply


def test_the_project_inputs_are_read_saved_validated_and_deleted_with_the_project(backlog) -> None:  # noqa: F811
    svc = backlog
    empty = svc.get_project_architect_inputs("aae")
    assert empty["revision"] == 0 and empty["decisions"] == "" and empty["stacks"] == []
    saved = svc.save_project_architect_inputs("aae", decisions="  Use Stripe  ", stacks=[" Python ", "python", ""], by="amit")
    assert saved["decisions"] == "Use Stripe" and saved["stacks"] == ["Python"] and saved["updated_by"] == "amit"
    assert svc.get_architect_inputs("aae", "M1")["project"]["decisions"] == "Use Stripe"
    with pytest.raises(Exception, match="not found"):
        svc.get_project_architect_inputs("ghost")
