import pytest
from test_agent import FakeLLM

from requirements_analysis.briefs import BriefStore, content_hash
from requirements_analysis.service import NotFound, ServiceError


@pytest.fixture
def analyzed(svc):
    svc.wait(svc.add_requirement("aae", title="Pay with gift cards", description="Customers can pay an order with a gift card", external_id="M1", analyze_impact=True).id, 30)
    svc.save_architect_inputs("aae", "M1", decisions="Use Stripe for gift cards", constraints="No direct DB access from controllers", rationale="Reuse the gateway", by="ann")
    job = svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    assert job.status == "succeeded"
    return svc, job


def test_analysis_saves_a_brief_against_the_project_and_requirement(analyzed):
    svc, job = analyzed
    assert any("implementation brief v1 saved" in l for l in job.progress)
    rec, status = svc.get_brief("aae", "M1")
    assert rec.version == 1 and rec.project_id == "aae" and rec.requirement_id.startswith("REQ-AAE-") and rec.external_id == "M1" and rec.created_by == "analysis"
    assert status == {"stale": False, "reasons": [], "latest_version": 1, "plan_available": True}
    c = rec.content
    assert c["project"]["id"] == "aae" and c["requirement"]["external_id"] == "M1" and len(c["requirement"]["tasks"]) == 2 and c["requirement"]["acceptance_criteria"] and "sub_requirements" not in c
    assert c["architect_inputs"]["decisions"] == "Use Stripe for gift cards"
    assert c["change_plan"]["changes"][0]["component"] == "app/orders.py:create_order" and c["change_plan"]["steps"] and "revision" not in c["change_plan"]
    assert [d["title"] for d in c["diagrams"]] == ["Component view", "Payment flow"] and c["diagrams"][0]["mermaid"].startswith("flowchart LR")
    assert c["standards"] and any(s["id"] == "security" for s in c["standards"]) and all(x["rules"] for x in c["standards"])
    assert c["impact"]["risk"] in ("Low", "Medium", "High", "Unknown")
    # reachable from any id of the requirement
    assert svc.get_brief("aae", svc.get_run("aae").requirements[0].id)[0].version == 1


def test_markdown_and_prompt_contain_everything_a_coding_llm_needs(analyzed):
    svc, _ = analyzed
    rec, _ = svc.get_brief("aae", "M1")
    md = rec.markdown
    for needle in ("# Implementation brief: Pay with gift cards (M1)", "## 1. Requirement", "### Tasks to implement", "### Acceptance criteria",
                   "## 2. Architect inputs (binding)", "**Decisions:** Use Stripe for gift cards", "**Constraints:** No direct DB access from controllers",
                   "## 3. Change plan", "**MODIFY** `app/orders.py:create_order`", "### API changes", "### Implementation order", "## 5. Architecture diagrams",
                   "```mermaid", "flowchart LR", "sequenceDiagram", "## 6. Standards to follow", "**[Required]**"):
        assert needle in md, needle
    assert rec.prompt.startswith("You are a senior software engineer implementing ONE requirement") and rec.prompt.endswith(md) and "binding" in rec.prompt


def test_unchanged_content_is_not_saved_twice_and_changes_make_a_new_version(analyzed):
    svc, _ = analyzed
    same, created = svc.build_brief("aae", "M1", by="ann")
    assert created is False and same.version == 1 and len(svc.list_brief_versions("aae", "M1")) == 1
    svc.save_architect_inputs("aae", "M1", decisions="Use Adyen instead", constraints="x", rationale="y", by="bob")
    _, status = svc.get_brief("aae", "M1")
    assert status["stale"] and "architect inputs changed" in status["reasons"][0]
    v2, created = svc.build_brief("aae", "M1", by="bob")
    assert created and v2.version == 2 and v2.created_by == "bob" and "Use Adyen instead" in v2.markdown
    assert svc.get_brief("aae", "M1")[1]["stale"] is False
    old, status = svc.get_brief("aae", "M1", version=1)
    assert old.version == 1 and "Use Stripe" in old.markdown and status["stale"] and "newer version (v2)" in status["reasons"][0]  # history is immutable
    assert [r.version for r in svc.list_brief_versions("aae", "M1")] == [2, 1]
    with pytest.raises(NotFound):
        svc.get_brief("aae", "M1", version=9)
    # a human priority change on the requirement also invalidates it
    first = svc.get_run("aae").requirements[0]
    svc.adjust("aae", first.id, priority="Low" if first.effective_priority != "Low" else "High", note="n", by="ann")  # must actually change
    assert "requirement changed" in svc.get_brief("aae", "M1")[1]["reasons"][0]


def test_requires_an_analysis_and_lists_project_briefs(svc):
    svc.wait(svc.add_requirement("aae", title="Not analyzed", external_id="N1", analyze_impact=False).id, 30)
    assert svc.get_brief("aae", "N1")[0] is None and svc.get_brief("aae", "N1")[1]["plan_available"] is False
    with pytest.raises(ServiceError, match="analyze the requirement first"):
        svc.build_brief("aae", "N1")
    svc.wait(svc.add_requirement("aae", title="Analyzed", external_id="A1", analyze_impact=False).id, 30)
    svc.wait(svc.start_requirement_plan("aae", "A1").id, 60)
    assert [b.external_id for b in svc.list_project_briefs("aae")] == ["A1"] and svc.list_project_briefs("stylesync") == []


def test_store_versions_are_per_requirement_and_hash_ignores_timestamps():
    st = BriefStore(":memory:")
    a = st.add("p", "BR-1", "X", {"k": 1, "generated_at": "t1"}, "md", "pr", {}, "me")
    b = st.add("p", "BR-1", "X", {"k": 2}, "md", "pr", {}, "me")
    c = st.add("p", "BR-2", None, {"k": 1}, "md", "pr", {}, "me")
    assert (a.version, b.version, c.version) == (1, 2, 1) and st.latest("p", "BR-1").version == 2
    assert content_hash({"k": 1, "generated_at": "t1"}) == content_hash({"k": 1, "generated_at": "t2"}) != content_hash({"k": 2})
    assert {r.requirement_id for r in st.latest_for_project("p")} == {"BR-1", "BR-2"}


def test_current_source_of_planned_changes_is_included(analyzed, tmp_path):
    svc, _ = analyzed
    from requirements_analysis.repos.store import Repository

    root = str(tmp_path)
    svc.repos.store.add(Repository(id="aae-shop", project_id="aae", name="shop", path=root, stacks=["python"], last_scan_at="t", status="scanned"))

    class G:
        def symbol_source(self, pid, abs_path, name):
            return {"source": "def create_order(cart):\n    return 1", "lang": "python", "line": 10} if abs_path == f"{root}/app/orders.py" and name == "create_order" else None

    svc.repos._graph = G()
    rec, created = svc.build_brief("aae", "M1")
    assert created and rec.content["code_context"] == [{"repository": "shop", "path": "app/orders.py", "symbol": "create_order", "lang": "python", "line": 10, "source": "def create_order(cart):\n    return 1"}]
    assert "## 7. Current source of the code to change" in rec.markdown and "def create_order(cart):" in rec.markdown and "```python" in rec.markdown


def test_architect_chosen_stacks_add_their_coding_standards_to_the_brief(analyzed):
    svc, _ = analyzed
    before, _ = svc.get_brief("aae", "M1")
    assert not any(s.get("selected_by") for s in before.content["standards"]) and "stacks" not in before.content["architect_inputs"]
    saved = svc.save_architect_inputs("aae", "M1", decisions="Use Stripe", stacks=["spring boot", "Spring Boot", " React Native ", ""])
    assert saved["stacks"] == ["Spring Boot", "React Native"]  # trimmed, de-duplicated
    assert svc.save_architect_inputs("aae", "M1", decisions="Use Stripe")["stacks"] == ["Spring Boot", "React Native"]  # omitted = kept
    assert svc.get_brief("aae", "M1")[1]["stale"]
    v, created = svc.build_brief("aae", "M1")
    assert created
    chosen = [s for s in v.content["standards"] if s.get("selected_by") == "architect"]
    assert [s["id"] for s in chosen] == ["coding-spring-boot"] and chosen[0]["rules"]
    assert "Coding standard stacks (binding):** Spring Boot, React Native" in v.markdown and "(chosen by the architect)" in v.markdown
    assert "No published coding standard exists for: React Native" in v.markdown
    assert svc.save_architect_inputs("aae", "M1", decisions="Use Stripe", stacks=[])["stacks"] == []  # cleared
