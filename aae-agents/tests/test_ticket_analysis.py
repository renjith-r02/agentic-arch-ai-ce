"""BUG-AAE-03: the "Analyze" of a ticket is saved on the ticket."""
from __future__ import annotations

import pytest
from test_agent import FakeLLM
from test_diagrams import backlog  # noqa: F401 -- fixture

from requirements_analysis.errors import ServiceError
from requirements_analysis.tickets import TicketNotFound


def _analyse(svc, key: str, llm: FakeLLM | None = None):
    svc._llm_factory = lambda p=None, m=None: llm or FakeLLM()
    return svc.wait(svc.start_ticket_analysis("aae", key).id, 60)


def test_the_analysis_is_saved_on_the_ticket_and_comes_back_with_it(svc) -> None:
    ticket = svc.create_ticket("aae", type="task", title="Accept gift cards", description="Pay with a gift card")
    assert ticket.analysis == {}

    job = _analyse(svc, ticket.key)

    assert job.status == "succeeded" and job.kind == "ticket-analysis" and "analysis saved on the ticket" in job.progress
    saved = svc.tickets.get("aae", ticket.key).analysis  # read back from the store, as after a page refresh
    assert saved["plan"]["title"] == "Accept gift cards" and saved["plan"]["external_id"] == ticket.key
    assert saved["plan"]["changes"] and saved["markdown"].startswith("# Change plan: Accept gift cards")
    assert saved["model"] == "fake" and saved["source"] == "llm" and saved["generated_at"]
    detail = svc.ticket_detail("aae", ticket.key)
    assert detail["analysis"]["markdown"] == saved["markdown"]  # what the API and MCP return
    assert [a["action"] for a in detail["activity"]][0] == "analyzed"
    assert job.result["markdown"] == saved["markdown"]


def test_analyzing_again_replaces_the_saved_analysis(svc) -> None:
    ticket = svc.create_ticket("aae", type="bug", title="Rounding error", description="d")
    _analyse(svc, ticket.key)
    first = svc.tickets.get("aae", ticket.key).analysis
    svc.tickets.update("aae", ticket.key, title="Rounding error in totals")
    _analyse(svc, ticket.key)
    second = svc.tickets.get("aae", ticket.key).analysis
    assert second["plan"]["title"] == "Rounding error in totals" and second["generated_at"] >= first["generated_at"]


def test_only_tasks_and_bugs_can_be_analyzed_and_the_ticket_must_exist(svc) -> None:
    review = svc.create_ticket("aae", type="governance-review", title="Review")
    with pytest.raises(ServiceError, match="only Task and Bug"):
        svc.start_ticket_analysis("aae", review.key)
    with pytest.raises(TicketNotFound):
        svc.start_ticket_analysis("aae", "TSK-AAE-999")


def test_the_architect_inputs_of_the_project_and_of_its_requirement_steer_the_analysis(backlog) -> None:  # noqa: F811
    svc = backlog
    svc.save_project_architect_inputs("aae", decisions="Use Stripe", constraints="PCI DSS")
    svc.save_architect_inputs("aae", "M1", decisions="Use Adyen", constraints="", rationale="", by="ann")
    standalone = svc.create_ticket("aae", type="task", title="Standalone task")
    linked = svc.create_ticket("aae", type="task", title="Linked task", source={"kind": "analysis", "requirement_id": svc.get_run("aae").requirements[0].id})

    llm = FakeLLM()
    _analyse(svc, standalone.key, llm)
    assert "Use Stripe" in llm.plan_user and "PCI DSS" in llm.plan_user  # the project's defaults

    llm = FakeLLM()
    _analyse(svc, linked.key, llm)
    assert "Use Adyen" in llm.plan_user and "Use Stripe" not in llm.plan_user and "PCI DSS" in llm.plan_user  # the requirement's own win


class _Broken(FakeLLM):
    def generate(self, system, user, schema, tool_name, desc):
        raise RuntimeError("llm down")


def test_a_failed_llm_analysis_never_replaces_a_saved_llm_analysis(svc) -> None:
    ticket = svc.create_ticket("aae", type="task", title="Accept gift cards")
    _analyse(svc, ticket.key)
    saved = svc.tickets.get("aae", ticket.key).analysis

    job = _analyse(svc, ticket.key, _Broken())

    assert job.status == "failed" and "previous analysis was kept" in job.error and "llm down" in job.error
    assert svc.tickets.get("aae", ticket.key).analysis == saved


def test_a_ticket_without_an_analysis_still_gets_the_structural_result_when_the_llm_fails(svc) -> None:
    ticket = svc.create_ticket("aae", type="task", title="Accept gift cards")
    job = _analyse(svc, ticket.key, _Broken())
    assert job.status == "succeeded"
    saved = svc.tickets.get("aae", ticket.key).analysis
    assert saved["source"] != "llm" and any("llm down" in w for w in saved["plan"]["warnings"])  # saved, and it says why it is only structural
