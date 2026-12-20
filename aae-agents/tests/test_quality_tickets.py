"""TSK-AAE-109: the quality-engineering tickets follow the test cases."""
from __future__ import annotations

import pytest
from test_diagrams import backlog  # noqa: F401 -- fixture

from requirements_analysis.agent import models as m
from requirements_analysis.quality_tickets import SyncResult
from requirements_analysis.tickets import TicketError


def _case(number: int, level: str, title: str = "pays") -> m.TestCase:
    return m.TestCase(id=f"TC-AAE-{number:02d}", title=title, criterion="Paid", level=level, expected_results=["201 returned"])


@pytest.fixture
def req(backlog) -> m.BusinessRequirement:  # noqa: F811
    found = backlog.get_run("aae").requirements[0]
    found.test_cases = [_case(1, "unit"), _case(2, "unit"), _case(3, "e2e")]
    return found


def _tickets(svc, req):
    return svc.quality_tickets.of_requirement("aae", req.id)


def test_every_case_is_in_the_ticket_of_its_level_with_its_specification(backlog, req) -> None:  # noqa: F811
    assert backlog.quality_tickets.sync("aae", req) == SyncResult(created=2)
    unit, e2e = _tickets(backlog, req)
    assert (unit.title, e2e.title) == ("Test: unit tests of Pay with gift cards", "Test: end-to-end tests of Pay with gift cards")
    assert "TC-AAE-01" in unit.description and "TC-AAE-02" in unit.description and "201 returned" in unit.description and "TC-AAE-03" not in unit.description
    assert unit.key.startswith("TSK-AAE-") and unit.labels == ["qe", "M1", "level:unit"]


def test_syncing_again_changes_nothing(backlog, req) -> None:  # noqa: F811
    backlog.quality_tickets.sync("aae", req)
    before = _tickets(backlog, req)
    assert backlog.quality_tickets.sync("aae", req) == SyncResult() and _tickets(backlog, req) == before


def test_untouched_tickets_are_rewritten_and_removed_with_their_cases(backlog, req) -> None:  # noqa: F811
    backlog.quality_tickets.sync("aae", req)
    unit = _tickets(backlog, req)[0]
    req.test_cases = [_case(1, "unit", "pays twice")]
    assert backlog.quality_tickets.sync("aae", req) == SyncResult(updated=1, removed=1)
    (left,) = _tickets(backlog, req)
    assert left.key == unit.key and "pays twice" in left.description and "TC-AAE-02" not in left.description


@pytest.mark.parametrize("touch", [
    lambda t, key: t.transition("aae", key, "in-progress", actor="claude"),
    lambda t, key: t.transition("aae", key, "done", actor="claude"),
    lambda t, key: t.update("aae", key, actor="ann", assignee="Ann"),
    lambda t, key: t.update("aae", key, actor="ann", description="my own plan"),
    lambda t, key: t.add_comment("aae", key, "ann", "working on it"),
], ids=["started", "done", "assigned", "edited", "commented"])
def test_a_ticket_somebody_touched_is_kept_and_only_new_or_changed_cases_get_a_follow_up(backlog, req, touch) -> None:  # noqa: F811
    backlog.quality_tickets.sync("aae", req)
    key = _tickets(backlog, req)[0].key
    touch(backlog.tickets, key)
    kept = backlog.tickets.get("aae", key)
    req.test_cases = [_case(1, "unit"), _case(2, "unit", "changed"), _case(3, "e2e"), _case(4, "unit", "new")]
    assert backlog.quality_tickets.sync("aae", req).created == 1
    assert backlog.tickets.get("aae", key) == kept
    follow_up = _tickets(backlog, req)[-1]
    assert set(follow_up.source["cases"]) == {"TC-AAE-02", "TC-AAE-04"}
    assert backlog.quality_tickets.sync("aae", req) == SyncResult()


def test_work_in_progress_is_told_about_a_retired_case(backlog, req) -> None:  # noqa: F811
    backlog.quality_tickets.sync("aae", req)
    unit, e2e = _tickets(backlog, req)
    backlog.tickets.transition("aae", unit.key, "in-progress", actor="claude")
    req.test_cases = [_case(1, "unit"), _case(3, "e2e")]
    backlog.quality_tickets.sync("aae", req, retired=["TC-AAE-02"])
    (comment,) = backlog.tickets.comments("aae", unit.key)
    assert "TC-AAE-02" in comment.body and not backlog.tickets.comments("aae", e2e.key)


def test_tickets_planned_before_they_followed_the_cases_are_replaced_unless_started(backlog, req) -> None:  # noqa: F811
    made = [backlog.tickets.create("aae", type="task", title=t, reporter="analysis", source={"kind": "quality", "requirement_id": req.id}) for t in ("Test: old", "Test: started")]
    backlog.tickets.transition("aae", made[1].key, "in-progress", actor="ann")
    assert backlog.quality_tickets.sync("aae", req) == SyncResult(created=2, removed=1)
    assert [t.title for t in _tickets(backlog, req)][0] == "Test: started"


def test_a_ticketing_problem_is_reported_but_keeps_the_designed_cases(backlog, monkeypatch) -> None:  # noqa: F811
    def broken(*args, **kwargs):
        raise TicketError("no tickets today")

    monkeypatch.setattr(backlog.quality_tickets, "sync", broken)
    job = backlog.wait(backlog.start_design_test_cases("aae", "M1").id, 30)
    assert job.status == "succeeded" and any("no tickets today" in line for line in job.progress)
