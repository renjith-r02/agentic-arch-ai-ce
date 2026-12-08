import pytest
from test_agent import FakeLLM

from requirements_analysis.diagrams import heuristic_diagrams, plan_digest, sanitize_mermaid
from requirements_analysis.service import NotFound, ServiceError

PLAN = {"overview": "o", "changes": [{"component": "app/orders.py:create_order", "kind": "modify", "layer": "service", "description": "Accept gift cards", "details": ["add param"],
                                      "evidence": ["Called by checkout_view (views.py), admin_create (admin.py)"]},
                                     {"component": "app/gift_cards.py", "kind": "create", "layer": "service", "description": "Redeem", "details": [], "evidence": []}],
        "data_model_changes": ["gift_cards table"], "api_changes": ["POST /orders"], "steps": [{"title": "Model"}, {"title": "Wire"}]}


def test_sanitize_mermaid():
    assert sanitize_mermaid("```mermaid\nflowchart LR\n a-->b\n```") == "flowchart LR\n a-->b"
    assert sanitize_mermaid("%% note\nsequenceDiagram\n A->>B: hi").startswith("%% note")
    assert sanitize_mermaid("erDiagram\n A ||--o{ B : has") and sanitize_mermaid("graph TD;\n a-->b")
    assert sanitize_mermaid("not a diagram") is None and sanitize_mermaid("") is None
    assert sanitize_mermaid("flowchart LR\n" + "a-->b\n" * 200) is None  # too long to render sensibly
    assert "“" not in sanitize_mermaid("flowchart LR\n a[“x”]")


def test_heuristic_diagram_reflects_plan_and_architect_inputs():
    d = heuristic_diagrams("Pay with gift cards", "JIRA-42", PLAN, {"decisions": "Use the existing payment gateway", "constraints": "No direct DB calls from the UI"})[0]["mermaid"]
    assert d.startswith("flowchart LR") and 'req["JIRA-42: Pay with gift cards"]' in d
    import re

    assert "create_order" in d and re.search(r"class c\d+ new;", d) and re.search(r"class c\d+ mod;", d) and "checkout_view" in d and "admin_create" in d
    assert 'arch_decisions["Decision: Use the existing payment gateway"]' in d and 'arch_constraints["Constraint: No direct DB calls from the UI"]' in d
    assert sanitize_mermaid(d)
    nasty = heuristic_diagrams('He said "hi" [x] (y) {z} <b>', None, {"changes": [{"component": 'a"b[c]:d(e)', "kind": "modify", "evidence": []}]}, {})[0]["mermaid"]
    assert all(ch not in nasty.split("req[")[1].split("\n")[0].strip('"]') for ch in '[]{}<>') and "<b>" not in nasty


def test_plan_digest_has_the_essentials():
    t = plan_digest(PLAN)
    assert "MODIFY app/orders.py:create_order" in t and "evidence: Called by checkout_view" in t and "Data model changes: gift_cards table" in t and "Steps: Model -> Wire" in t


@pytest.fixture
def backlog(svc):
    job = svc.wait(svc.add_requirement("aae", title="Pay with gift cards", description="pay by card", external_id="M1", analyze_impact=False).id, 30)
    assert job.status == "succeeded"
    return svc


def test_diagrams_are_generated_after_the_analysis_and_use_architect_inputs(backlog):
    svc = backlog
    assert svc.get_diagrams("aae", "M1") == {"items": [], "generated_at": None, "source": None, "warnings": [], "stale": False, "stale_reasons": [], "plan_available": False}
    with pytest.raises(ServiceError, match="analyze the requirement first"):
        svc.start_diagrams("aae", "M1")
    svc.save_architect_inputs("aae", "M1", decisions="Use Stripe for gift cards", constraints="No direct DB access from controllers", rationale="Reuse the gateway", by="ann")
    llm = FakeLLM()
    svc._llm_factory = lambda p=None, m=None: llm
    job = svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    assert job.status == "succeeded" and any("architecture diagram" in l for l in job.progress)
    d = svc.get_diagrams("aae", "M1")
    assert d["plan_available"] and d["source"] == "llm" and not d["stale"]
    assert [x["title"] for x in d["items"]] == ["Component view", "Payment flow"]  # the invalid one was dropped
    assert d["items"][0]["mermaid"] == 'flowchart LR\n  orders1["create_order"] --> gc1["GiftCardService"]' and all(x["id"] and x["generated_at"] for x in d["items"])
    assert any("Dropped diagram 'Broken'" in w for w in d["warnings"])
    assert "Use Stripe for gift cards" in llm.diagram_user and "No direct DB access from controllers" in llm.diagram_user and "app/orders.py:create_order" in llm.diagram_user
    # view by any id of the requirement
    assert svc.get_diagrams("aae", svc.get_run("aae").requirements[0].id)["items"] == d["items"]

    # editing the architect inputs makes the diagrams stale; regenerating (without re-planning) applies them
    svc.save_architect_inputs("aae", "M1", decisions="Use Adyen instead", constraints="", rationale="")
    stale = svc.get_diagrams("aae", "M1")
    assert stale["stale"] and "architect inputs" in stale["stale_reasons"][0]
    regen = svc.wait(svc.start_diagrams("aae", "M1").id, 60)
    assert regen.status == "succeeded" and "Use Adyen instead" in llm.diagram_user
    fresh = svc.get_diagrams("aae", "M1")
    assert not fresh["stale"] and fresh["items"][0]["id"] != d["items"][0]["id"]
    # re-analyzing the requirement regenerates diagrams too, so they never lag behind the plan
    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    assert not svc.get_diagrams("aae", "M1")["stale"]
    assert svc.get_architect_inputs("aae", "M1")["decisions"] == "Use Adyen instead"
    project = svc.list_project_diagrams("aae")
    assert [p["requirement"]["external_id"] for p in project] == ["M1"] and len(project[0]["items"]) == 2


def test_plan_change_marks_diagrams_stale(backlog):
    svc = backlog
    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    run = svc.get_run("aae")
    br = run.requirements[0]
    run.plans[br.id]["revision"] = "another-revision"  # simulate a newer plan
    svc.results.save_run(run)
    assert "change plan was updated" in svc.get_diagrams("aae", "M1")["stale_reasons"][0]


def test_diagram_llm_failure_falls_back_to_a_plan_based_diagram(backlog):
    svc = backlog

    class Flaky(FakeLLM):
        def generate(self, system, user, schema, *a):
            from requirements_analysis.diagrams import DiagramSetLLM

            if schema is DiagramSetLLM:
                raise RuntimeError("llm down")
            return super().generate(system, user, schema, *a)

    svc._llm_factory = lambda p=None, m=None: Flaky()
    job = svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    assert job.status == "succeeded"  # a diagram problem never fails the analysis
    d = svc.get_diagrams("aae", "M1")
    assert d["source"] == "heuristic" and d["items"][0]["mermaid"].startswith("flowchart LR") and any("LLM diagram generation failed" in w for w in d["warnings"])
    with pytest.raises(NotFound):
        svc.get_diagrams("aae", "ghost")


def test_combine_merges_requirement_diagrams_into_a_saved_view(backlog):
    svc = backlog
    svc._llm_factory = lambda p=None, m=None: FakeLLM()
    with pytest.raises(ServiceError, match="no requirement has architecture diagrams"):
        svc.start_combine_diagrams("aae")
    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    svc.wait(svc.add_requirement("aae", title="Refund gift cards", description="refund", external_id="M2", analyze_impact=False).id, 30)
    with pytest.raises(ServiceError, match="no diagrams yet for: M2"):
        svc.start_combine_diagrams("aae", ["M1", "M2"])
    svc.wait(svc.start_requirement_plan("aae", "M2").id, 60)

    job = svc.wait(svc.start_combine_diagrams("aae").id, 60)
    assert job.status == "succeeded", job.error
    v = job.result
    assert v["name"] == "Whole project" and v["scope"] == {"all": True} and sorted(v["requirement_ids"]) == sorted(
        r.id for r in svc.get_run("aae").requirements) and not v["stale"]
    merged = v["items"][0]["mermaid"]
    assert v["items"][0]["title"] == "Combined architecture" and merged.startswith("flowchart") and sanitize_mermaid(merged)
    assert merged.count('"create_order"') == 1 and "%% n1: M1, M2" in merged  # the shared component is one node touched by both requirements

    # same name updates the view; a subset gets its own; stale when a source's diagrams are regenerated
    assert svc.wait(svc.start_combine_diagrams("aae").id, 60).result["id"] == v["id"] and len(svc.list_architecture_views("aae")) == 1
    sub = svc.wait(svc.start_combine_diagrams("aae", ["M1"]).id, 60).result
    assert sub["scope"] == {"all": False} and sub["name"] == "Selected: M1" and len(svc.list_architecture_views("aae")) == 2
    svc.wait(svc.start_diagrams("aae", "M2").id, 60)
    views = {x["id"]: x for x in svc.list_architecture_views("aae")}
    assert views[v["id"]]["stale"] and "M2" in views[v["id"]]["stale_reasons"][0] and not views[sub["id"]]["stale"]
    svc.delete_architecture_view("aae", sub["id"])
    with pytest.raises(NotFound):
        svc.get_architecture_view("aae", sub["id"])


def test_combine_with_llm_consolidation_is_validated(backlog):
    from requirements_analysis.diagrams import DiagramLLM, DiagramSetLLM

    svc = backlog
    llm = FakeLLM()
    svc._llm_factory = lambda p=None, m=None: llm
    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    v = svc.wait(svc.start_combine_diagrams("aae", name="llm", use_llm=True).id, 60).result
    assert v["source"] == "llm" and [i["title"] for i in v["items"]][:2] == ["Combined architecture", "Consolidated architecture (LLM)"]

    class Drops(FakeLLM):  # a consolidation that loses the components is rejected; the merged diagram stands
        def generate(self, system, user, schema, *a, **k):
            if "Merged flowchart" in user:
                return DiagramSetLLM(diagrams=[DiagramLLM(title="x", kind="component", description="", mermaid='flowchart LR\n  a["Nothing"] --> b["Else"]')])
            return super().generate(system, user, schema, *a, **k)

    svc._llm_factory = lambda p=None, m=None: Drops()
    v = svc.wait(svc.start_combine_diagrams("aae", name="llm", use_llm=True).id, 60).result
    assert v["source"] == "merge" and any("dropped too many" in w for w in v["warnings"]) and len(v["items"]) == 1


def test_er_and_flowchart_merge_helpers():
    from requirements_analysis.architecture import merge_er, merge_flowcharts, parse_flowchart

    a = 'flowchart LR\n  subgraph UI["aae-ui"]\n    p["Page"]\n  end\n  p -->|calls| s["Service"]\n  class p mod;'
    b = 'flowchart LR\n  x["Page"] --> y["Other"]\n  class x new;'
    m = merge_flowcharts([("A", parse_flowchart(a)), ("B", parse_flowchart(b))])
    assert m.count('"Page"') == 1 and "class n1 mod;" in m and 'subgraph' in m and "|calls|" in m and "%% n1: A, B" in m
    er = merge_er(["erDiagram\n  A ||--o{ B : has\n  A {\n    int id\n  }", "erDiagram\n  A {\n    int id\n    string name\n  }"])
    assert er.count("A {") == 1 and "string name" in er and "A ||--o{ B : has" in er
