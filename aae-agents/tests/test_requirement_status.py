import pytest

from requirements_analysis.agent.models import STATUSES
from requirements_analysis.requirement_status import delivery, suggest
from requirements_analysis.service import NotFound, ServiceError


@pytest.fixture
def backlog(svc):
    svc.wait(svc.add_requirement("stylesync", title="Pay with gift cards", description="pay", external_id="M1", analyze_impact=False).id, 30)
    svc.wait(svc.start_requirement_plan("stylesync", "M1").id, 60)
    return svc


def test_ticket_progress_suggests_a_status_but_never_applies_it():
    p = lambda done, total, started: {"done": done, "total": total, "started": started}  # noqa: E731
    assert suggest("Approved", p(0, 3, 1)) == "In Progress" and suggest("In Review", p(1, 3, 2)) == "In Progress"
    assert suggest("In Progress", p(3, 3, 3)) == "Implemented" and suggest("Approved", p(3, 3, 3)) == "Implemented"
    assert suggest("Implemented", p(3, 3, 3)) is None and suggest("In Progress", p(1, 3, 2)) is None  # already there
    assert suggest("Deferred", p(3, 3, 3)) is None and suggest("In Review", p(0, 3, 0)) is None and suggest("In Review", None) is None and suggest("In Review", p(0, 0, 0)) is None


def test_status_defaults_to_in_review_is_changed_with_history_and_survives_reloads(backlog):
    svc = backlog
    req = svc.get_run("stylesync").requirements[0]
    assert req.id == "REQ-SW-01" and req.status == "In Review" and req.status_history == [] and STATUSES == ("In Review", "Approved", "In Progress", "Implemented", "Deferred")
    changed = svc.set_status("stylesync", "REQ-SW-01", "Approved", note="agreed in review", by="ann")
    assert (changed.status, changed.status_updated_by) == ("Approved", "ann") and changed.status_updated_at
    reloaded = svc.get_run("stylesync").requirements[0]
    assert reloaded.status == "Approved" and [(h.previous, h.status, h.by, h.note) for h in reloaded.status_history] == [("In Review", "Approved", "ann", "agreed in review")]
    svc.set_status("stylesync", "M1", "Approved")  # same status: no new history entry; external id works
    assert len(svc.get_run("stylesync").requirements[0].status_history) == 1
    svc.set_status("stylesync", "REQ-SW-01", "Deferred", by="bob")
    assert [h.status for h in svc.get_run("stylesync").requirements[0].status_history] == ["Approved", "Deferred"]
    for gone in ("Draft", "Rejected", "Done"):
        with pytest.raises(ServiceError, match="status must be one of"):
            svc.set_status("stylesync", "REQ-SW-01", gone)
    with pytest.raises(NotFound):
        svc.set_status("stylesync", "ghost", "Approved")


def test_legacy_statuses_are_mapped_when_a_record_is_read():
    from requirements_analysis.agent.models import BusinessRequirement

    assert BusinessRequirement.model_validate({"title": "t", "status": "Draft"}).status == "In Review"
    assert BusinessRequirement.model_validate({"title": "t", "status": "Rejected"}).status == "Deferred"
    assert BusinessRequirement.model_validate({"title": "t", "status": "Approved"}).status == "Approved"


def test_status_of_requirement_reports_status_and_ticket_progress(backlog):
    svc = backlog
    assert svc.status_of_requirement("stylesync", "M1")["status"] == "In Review"
    svc.set_status("stylesync", "M1", "In Progress")
    st = svc.status_of_requirement("stylesync", "M1")
    assert st["status"] == "In Progress" and st["progress"]["total"] == len(svc.get_run("stylesync").requirements[0].tasks) and st["progress"]["done"] == 0


def test_delivery_progress_comes_from_the_briefs_task_tickets(backlog):
    svc = backlog
    tickets = svc.tickets.list("stylesync")
    prog = delivery(tickets)
    tasks = [t for t in tickets if t.type == "task"]
    assert tasks and sum(p["total"] for p in prog.values()) == len(tasks) and all(p["done"] == 0 and p["started"] == 0 for p in prog.values())
    req_id, first = next((t.source["requirement_id"], t) for t in tasks)
    assert req_id == "REQ-SW-01" and "sub_requirement_id" not in first.source
    svc.tickets.transition("stylesync", first.key, "in-progress")
    assert svc.delivery_progress("stylesync")[req_id]["started"] == 1 and suggest("Approved", svc.delivery_progress("stylesync")[req_id]) == "In Progress"
    for t in tasks:
        svc.tickets.transition("stylesync", t.key, "in-progress") if t.status != "in-progress" else None
        svc.tickets.transition("stylesync", t.key, "done")
    done = svc.delivery_progress("stylesync")[req_id]
    assert done["done"] == done["total"] and suggest("In Progress", done) == "Implemented"


def test_status_is_in_the_exports_and_the_agent_context(backlog):
    svc = backlog
    svc.set_status("stylesync", "REQ-SW-01", "Approved")
    md, _ = svc.export("stylesync", fmt="md")
    assert "| Status |" in md and "| Approved |" in md
    csv_text, _ = svc.export("stylesync", fmt="csv")
    assert ",status," in csv_text.splitlines()[0] and ",Approved," in csv_text
    for ref in ("REQ-SW-01", "M1"):
        ctx = svc.requirement_context("stylesync", ref)
        assert "**Status: Approved**" in ctx["markdown"] and ctx["requirement"]["status"] == "Approved" and ctx["requirement"]["kind"] == "requirement"
