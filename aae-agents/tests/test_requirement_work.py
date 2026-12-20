"""TSK-AAE-107: a coding agent assigned a requirement works all its tasks and test cases, and marks the finished tasks done."""
from __future__ import annotations

import pytest
from test_agent import FakeLLM
from test_diagrams import backlog  # noqa: F401 -- fixture

from requirements_analysis.errors import ServiceError
from requirements_analysis.tickets import TicketError


def _task_keys(svc, ref: str = "M1") -> list[str]:
    return [t["key"] for t in svc.requirement_work_package("aae", ref)["tasks"]]


class TestAssigningARequirement:
    def test_a_requirement_can_be_assigned_to_a_coding_agent_by_name_or_id_and_cleared(self, backlog) -> None:  # noqa: F811
        svc = backlog
        assert svc.assign_requirement("aae", "M1", "Claude").assignee_type == "agent"
        again = svc.assign_requirement("aae", "M1", "github-copilot")  # an id resolves to the agent's name
        assert (again.assignee, again.assignee_type) == ("GitHub Copilot", "agent")
        saved = svc.get_run("aae").requirements[0]  # read back from the store
        assert (saved.assignee, saved.assignee_type) == ("GitHub Copilot", "agent")
        cleared = svc.assign_requirement("aae", "M1", None)
        assert (cleared.assignee, cleared.assignee_type) == (None, None)

    def test_it_can_be_assigned_to_a_person_and_a_disabled_or_unknown_agent_is_refused(self, backlog) -> None:  # noqa: F811
        svc = backlog
        person = svc.assign_requirement("aae", "M1", "Ann", "user")
        assert (person.assignee, person.assignee_type) == ("Ann", "user")
        svc.tickets.update_agent("antigravity", enabled=False)
        with pytest.raises(ServiceError, match="disabled"):
            svc.assign_requirement("aae", "M1", "Antigravity", "agent")
        with pytest.raises(ServiceError):
            svc.assign_requirement("aae", "M1", "Nobody", "agent")
        with pytest.raises(ServiceError, match="assigneeType"):
            svc.assign_requirement("aae", "M1", "Claude", "robot")


class TestWhatAnAgentPulls:
    def test_the_agents_queue_gets_the_underlying_tasks_when_the_requirement_is_assigned(self, backlog) -> None:  # noqa: F811
        svc = backlog
        keys = _task_keys(svc)
        assert keys and svc.agent_work("aae", "Claude") == []  # nothing yet: the task tickets themselves are unassigned
        svc.assign_requirement("aae", "M1", "Claude")
        queue = svc.agent_work("aae", "Claude")
        assert [r["key"] for r in queue] == keys
        assert all(r["assigned_via"] == "requirement" and r["requirement_id"] for r in queue)
        assert "analysis" not in queue[0] and "has_analysis" in queue[0]
        assert svc.agent_work("aae", "github-copilot") == []  # other agents do not get them

    def test_a_ticket_assigned_directly_is_listed_once_and_finished_tasks_leave_the_queue(self, backlog) -> None:  # noqa: F811
        svc = backlog
        keys = _task_keys(svc)
        svc.update_ticket("aae", keys[0], assignee="Claude")
        svc.assign_requirement("aae", "M1", "Claude")
        queue = {r["key"]: r for r in svc.agent_work("aae", "Claude")}
        assert list(queue) == keys and queue[keys[0]]["assigned_via"] == "ticket"  # the direct assignment is kept as it is
        svc.tickets.transition("aae", keys[0], "done")
        assert keys[0] not in {r["key"] for r in svc.agent_work("aae", "Claude")}
        assert keys[0] in {r["key"] for r in svc.agent_work("aae", "Claude", include_done=True)}

    def test_the_agent_can_list_the_requirements_assigned_to_it_with_their_progress(self, backlog) -> None:  # noqa: F811
        svc = backlog
        assert svc.agent_requirements("aae", "Claude") == []
        svc.assign_requirement("aae", "M1", "Claude")
        (mine,) = svc.agent_requirements("aae", "Claude")
        assert mine["external_id"] == "M1" and mine["progress"]["done"] == 0 and mine["progress"]["total"] == len(_task_keys(svc))

    def test_the_work_package_has_the_tasks_the_test_cases_the_quality_tasks_and_the_steps(self, backlog) -> None:  # noqa: F811
        svc = backlog
        svc._llm_factory = lambda p=None, m=None: FakeLLM()
        assert svc.wait(svc.start_design_test_cases("aae", "M1").id, 60).status == "succeeded"
        package = svc.requirement_work_package("aae", "M1")
        assert package["requirement"]["external_id"] == "M1" and package["requirement"]["acceptance_criteria"]
        assert [t["title"] for t in package["quality_tasks"]] == ["Test: integration tests of Pay with gift cards"]
        assert package["tasks"] and all(t["key"].startswith("TSK-") and t["status"] == "incoming" for t in package["tasks"])
        assert package["test_cases"] and package["test_cases"][0]["id"].startswith("TC-")
        assert package["progress"]["total"] == len(package["tasks"]) + 1 and package["progress"]["all_done"] is False
        assert any("Mark each finished task" in step for step in package["how_to"])


class TestMarkingTasksDone:
    def test_finished_tasks_are_marked_done_with_who_and_why_and_the_requirement_becomes_ready(self, backlog) -> None:  # noqa: F811
        svc = backlog
        keys = _task_keys(svc)
        first = svc.complete_requirement_tasks("aae", "M1", keys[:1], by="Claude", comment="implemented with tests")
        assert first["completed"] == keys[:1] and first["failed"] == [] and first["requirement_ready"] is False
        ticket = svc.ticket_detail("aae", keys[0])
        assert ticket["status"] == "done" and ticket["comments"][0]["author"] == "Claude" and ticket["comments"][0]["body"] == "implemented with tests"
        assert ticket["activity"][0]["actor"] == "Claude"
        rest = svc.complete_requirement_tasks("aae", "M1", keys, by="Claude")  # the first one is already done
        assert rest["already_done"] == keys[:1] and rest["completed"] == keys[1:]
        assert rest["requirement_ready"] is True and rest["progress"]["done"] == len(keys) and rest["progress"]["open"] == []
        assert svc.status_of_requirement("aae", "M1")["progress"]["done"] == len(keys)  # the requirement's own progress follows

    def test_a_key_in_any_case_works_and_a_ticket_of_another_requirement_is_refused(self, backlog) -> None:  # noqa: F811
        svc = backlog
        svc.wait(svc.add_requirement("aae", title="Wishlist", description="d", external_id="M2", analyze_impact=False).id, 30)
        mine, other = _task_keys(svc, "M1"), _task_keys(svc, "M2")
        assert svc.complete_requirement_tasks("aae", "M1", [mine[0].lower()], by="Claude")["completed"] == [mine[0]]
        with pytest.raises(ServiceError, match="not tasks of M1"):
            svc.complete_requirement_tasks("aae", "M1", [other[0]], by="Claude")
        assert svc.tickets.get("aae", other[0]).status == "incoming"

    def test_nothing_is_done_when_no_ticket_is_named(self, backlog) -> None:  # noqa: F811
        with pytest.raises(ServiceError, match="name the tickets"):
            backlog.complete_requirement_tasks("aae", "M1", [], by="Claude")

    def test_a_ticket_that_cannot_be_completed_is_reported_and_the_others_still_are(self, backlog, monkeypatch) -> None:  # noqa: F811
        svc = backlog
        keys = _task_keys(svc)
        real = svc.tickets.transition

        def flaky(project_id, key, status, actor="human"):
            if key == keys[0]:
                raise TicketError("finish the child tickets first")
            return real(project_id, key, status, actor=actor)

        monkeypatch.setattr(svc.tickets, "transition", flaky)
        result = svc.complete_requirement_tasks("aae", "M1", keys, by="Claude")
        assert result["failed"] == [{"key": keys[0], "reason": "finish the child tickets first"}]
        assert result["completed"] == keys[1:] and result["requirement_ready"] is False
