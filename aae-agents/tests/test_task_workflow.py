"""TSK-AAE-103: tasks written from the architecture."""
from __future__ import annotations

import pytest
from test_agent import FakeLLM
from test_diagrams import backlog  # noqa: F401 -- fixture

from requirements_analysis.errors import ServiceError


def _planned(svc, llm: FakeLLM) -> None:
    """The requirement analysed up to its architecture: architect inputs, change plan, diagrams, brief."""
    svc._llm_factory = lambda p=None, m=None: llm
    svc.save_architect_inputs("aae", "M1", decisions="Use Stripe for gift cards", constraints="No direct DB access from controllers", rationale="", by="ann")
    assert svc.wait(svc.start_requirement_plan("aae", "M1").id, 60).status == "succeeded"


def _titles(svc) -> list[str]:
    return [t.title for t in svc.get_run("aae").requirements[0].tasks]


def test_creating_tasks_needs_the_architecture(backlog) -> None:  # noqa: F811
    with pytest.raises(ServiceError, match="analyze the requirement first"):
        backlog.start_generate_tasks("aae", "M1")


def test_tasks_are_rewritten_from_the_architecture_and_their_tickets_follow(backlog) -> None:  # noqa: F811
    svc, llm = backlog, FakeLLM()
    _planned(svc, llm)
    drafts = [t for t in svc.list_tickets("aae") if t.source.get("kind") in ("analysis", "brief")]
    assert drafts  # the analysis' draft tasks were ticketed

    job = svc.wait(svc.start_generate_tasks("aae", "M1").id, 60)

    assert job.status == "succeeded" and job.kind == "tasks"
    assert _titles(svc) == ["Add gift card model", "Gift card checkout screen"]
    assert "Use Stripe for gift cards" in llm.tasks_user and "No direct DB access" in llm.tasks_user  # the architect's inputs
    assert "Gift cards are a new payment method" in llm.tasks_user  # the change plan
    assert "Component view" in llm.tasks_user  # the diagrams
    assert "t0" in llm.tasks_user  # the draft tasks
    tickets = {t.title: t for t in svc.list_tickets("aae") if t.type == "task"}
    assert set(tickets) == {"Add gift card model", "Gift card checkout screen"}  # the unstarted drafts are gone
    assert tickets["Add gift card model"].labels[-1] == "layer:service" and tickets["Gift card checkout screen"].labels[-1] == "layer:ui"
    run_tasks = svc.get_run("aae").requirements[0].tasks
    assert all(t.id.startswith("TSK-AAE-") for t in run_tasks) and {t.id for t in run_tasks} == {t.key for t in tickets.values()}
    assert svc.get_run("aae").requirements[0].effort_tokens == 7000
    assert any("implementation brief" in line for line in job.progress)


def test_a_task_with_an_unchanged_title_keeps_its_id_and_ticket(backlog) -> None:  # noqa: F811
    svc, llm = backlog, FakeLLM()
    _planned(svc, llm)
    svc.wait(svc.start_generate_tasks("aae", "M1").id, 60)
    before = {t.title: t.id for t in svc.get_run("aae").requirements[0].tasks}
    svc.wait(svc.start_generate_tasks("aae", "M1").id, 60)
    assert {t.title: t.id for t in svc.get_run("aae").requirements[0].tasks} == before
    assert len([t for t in svc.list_tickets("aae") if t.type == "task"]) == 2


def test_started_draft_tickets_are_kept_when_the_architecture_drops_their_task(backlog) -> None:  # noqa: F811
    svc, llm = backlog, FakeLLM()
    _planned(svc, llm)
    started = next(t for t in svc.list_tickets("aae") if t.source.get("kind") in ("analysis", "brief"))
    svc.tickets.transition("aae", started.key, "in-progress", actor="bob")

    svc.wait(svc.start_generate_tasks("aae", "M1").id, 60)

    assert svc.tickets.get("aae", started.key).status == "in-progress"  # work in progress is never deleted


def test_an_llm_failure_is_reported_through_the_job(backlog) -> None:  # noqa: F811
    svc, llm = backlog, FakeLLM()
    _planned(svc, llm)

    class Broken(FakeLLM):
        def generate(self, system, user, schema, tool_name, desc):
            raise RuntimeError("llm down")

    svc._llm_factory = lambda p=None, m=None: Broken()
    job = svc.wait(svc.start_generate_tasks("aae", "M1").id, 60)
    assert job.status == "failed" and "llm down" in job.error
    assert _titles(svc)  # the existing tasks are untouched
