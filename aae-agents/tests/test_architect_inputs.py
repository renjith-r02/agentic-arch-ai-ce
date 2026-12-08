"""BUG-AAE-02: the analyses (change plan, impact, diagrams) take the architect's inputs into account."""
from __future__ import annotations

import pytest
from test_agent import FakeLLM
from test_change_plan import world  # noqa: F401 -- fixture
from test_diagrams import backlog  # noqa: F401 -- fixture
from test_impact import REQ, FakeGraph, analyzer, index  # noqa: F401 -- fixtures/helpers

from requirements_analysis.architect_inputs import architect_section, architect_text

INPUTS = {"decisions": "Use Stripe for gift cards", "constraints": "No direct DB access from controllers", "rationale": "Reuse the gateway",
          "stacks": ["Spring Boot", "Python"], "revision": 1}


def test_architect_text_lists_the_inputs_and_stacks() -> None:
    text = architect_text(INPUTS)
    assert text.splitlines() == ["Decisions: Use Stripe for gift cards", "Constraints: No direct DB access from controllers",
                                 "Rationale: Reuse the gateway", "Stacks: Spring Boot, Python"]


@pytest.mark.parametrize("inputs", [None, {}, {"decisions": "  ", "constraints": "", "stacks": []}])
def test_no_architect_inputs_gives_no_text_and_no_section(inputs: dict | None) -> None:
    assert architect_text(inputs) == "" and architect_section(inputs) == ""


def test_section_says_the_inputs_are_authoritative() -> None:
    section = architect_section(INPUTS)
    assert section.startswith("# Architect inputs (authoritative") and "Use Stripe" in section and section.endswith("\n\n")


def test_change_plan_prompt_contains_the_architect_inputs(world) -> None:  # noqa: F811
    analyzer_, _ = world
    llm = FakeLLM()
    analyzer_.analyze("aae", "Pay orders with gift cards", "pay by gift card", llm=llm, architect_inputs=INPUTS)
    assert "Architect inputs (authoritative" in llm.plan_user
    assert "Use Stripe for gift cards" in llm.plan_user and "No direct DB access from controllers" in llm.plan_user


def test_change_plan_prompt_has_no_architect_section_without_inputs(world) -> None:  # noqa: F811
    analyzer_, _ = world
    llm = FakeLLM()
    analyzer_.analyze("aae", "Pay orders with gift cards", "pay by gift card", llm=llm)
    assert "Architect inputs" not in llm.plan_user


def test_impact_prompt_contains_the_architect_inputs(index, tmp_path) -> None:  # noqa: F811
    a, _ = analyzer(index, tmp_path, graph=FakeGraph())
    llm = FakeLLM()
    a.analyze("aae", REQ, llm, architect_inputs=INPUTS)
    assert "Architect inputs (authoritative" in llm.impact_user and "Use Stripe for gift cards" in llm.impact_user
    plain = FakeLLM()
    a.analyze("aae", REQ, plain)
    assert "Architect inputs" not in plain.impact_user


def test_analysis_uses_the_saved_inputs_and_flags_plans_written_before_they_changed(backlog) -> None:  # noqa: F811
    svc = backlog
    llm = FakeLLM()
    svc._llm_factory = lambda p=None, m=None: llm
    svc.save_architect_inputs("aae", "M1", decisions="Use Stripe for gift cards", constraints="No direct DB access from controllers", rationale="", by="ann")

    job = svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    assert job.status == "succeeded" and "using the architect inputs" in job.progress
    assert "Use Stripe for gift cards" in llm.plan_user  # the change plan
    assert "Use Stripe for gift cards" in llm.diagram_user  # the diagrams
    assert "works as specified" in llm.diagram_user  # ... and the requirement itself (acceptance criteria), not only its description
    assert svc.get_plan("aae", "M1")["stale"] is False

    svc.save_architect_inputs("aae", "M1", decisions="Use Adyen instead", constraints="", rationale="", by="ann")
    stale = svc.get_plan("aae", "M1")
    assert stale["stale"] is True and "architect inputs changed" in stale["stale_reasons"][0]

    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    assert "Use Adyen instead" in llm.plan_user and svc.get_plan("aae", "M1")["stale"] is False


def test_a_plan_without_architect_inputs_is_never_stale(backlog) -> None:  # noqa: F811
    svc = backlog
    svc._llm_factory = lambda p=None, m=None: FakeLLM()
    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    plan = svc.get_plan("aae", "M1")
    assert plan["stale"] is False and plan["stale_reasons"] == []
