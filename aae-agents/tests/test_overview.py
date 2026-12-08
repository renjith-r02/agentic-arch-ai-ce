import pytest

from requirements_analysis.repos.store import Repository


@pytest.fixture
def portfolio(svc):
    """Two projects: 'aae' with two scanned repos + an analyzed requirement; 'stylesync' empty."""
    svc.repos.store.add(Repository(id="aae-api", project_id="aae", name="aae-api", path="/code/aae-api", stacks=["python", "docker"], status="scanned", branch="main", last_scan_at="2026-11-16T10:00:00+00:00",
                                   visibility="private", auto_sync=True, summary={"totalNodes": 686, "totalRelationships": 965, "codeIndex": {"points": 180}, "nodes": {"Function": 90},
                                                                                    "cgc": {"Files by extension": ".py (python): 8, .md (generic): 1"}}))
    svc.repos.store.add(Repository(id="aae-ui", project_id="aae", name="aae-ui", path="/code/aae-ui", stacks=["node"], status="registered"))
    svc.wait(svc.add_requirement("aae", title="Pay with gift cards", external_id="M1", analyze_impact=False).id, 30)
    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    return svc


def test_totals_and_projects(portfolio):
    o = portfolio.overview()
    t = o["totals"]
    assert t["projects"] == 2 and t["projects_by_status"] == {"Active": 2} and t["repositories"] == 2 and t["repositories_scanned"] == 1
    assert t["graph_nodes"] == 686 and t["code_index_points"] == 180 and t["requirements"] == 1 and t["requirements_analyzed"] == 1 and t["briefs"] == 1
    assert sum(t["by_moscow"].values()) == 1 and set(t["by_moscow"]) == {"Must", "Should", "Could", "Won't"} and t["stacks"] == ["docker", "node", "python"]
    names = [p["project"]["name"] for p in o["projects"]]
    assert names == sorted(names, key=str.lower)
    aae = next(p for p in o["projects"] if p["project"]["id"] == "aae")
    assert aae["requirements"]["total"] == 1 and aae["requirements"]["analyzed"] == 1 and aae["requirements"]["with_diagrams"] == 1 and aae["briefs"] == 1
    assert "business" not in aae["requirements"] and aae["requirements"]["estimated_effort_tokens"] > 0 and aae["requirements"]["last_updated"]
    other = next(p for p in o["projects"] if p["project"]["id"] == "stylesync")
    assert other["requirements"]["total"] == 0 and other["repositories"] == [] and other["briefs"] == 0 and other["requirements"]["run_name"] is None


def test_knowledge_repositories_per_project(portfolio):
    aae = next(p for p in portfolio.overview()["projects"] if p["project"]["id"] == "aae")
    api, ui = sorted(aae["repositories"], key=lambda r: r["name"])
    assert (api["name"], api["status"], api["graph_nodes"], api["graph_relationships"], api["code_index_points"], api["visibility"], api["auto_sync"]) == ("aae-api", "scanned", 686, 965, 180, "private", True)
    assert api["stacks"] == ["python", "docker"] and api["readiness"] >= 50 and api["last_scan_at"]
    assert ui["status"] == "registered" and ui["graph_nodes"] == 0 and ui["code_index_points"] == 0 and ui["readiness"] == 40  # estimate before the first scan


def test_standards_and_where_they_apply(portfolio):
    o = portfolio.overview()
    by_id = {s["id"]: s for s in o["standards"]}
    assert {"security", "architecture", "testing", "coding-python", "coding-spring-boot", "coding-java", "coding-unix"} <= set(by_id)
    py = by_id["coding-python"]
    assert py["category"] == "coding" and py["category_label"] == "Coding Standards" and py["tech_stack"] == "Python" and py["latest_published"] == "1.0" and py["rule_count"] > 0
    assert py["applies_to"] == ["aae"]  # only the project with a Python repository
    assert by_id["coding-java"]["applies_to"] == [] and set(by_id["security"]["applies_to"]) == {"aae", "stylesync"}  # security applies to every project
    t = o["totals"]
    assert t["standards"] == len(o["standards"]) == 7 and t["standards_published"] == 7
    aae = next(p for p in o["projects"] if p["project"]["id"] == "aae")
    assert [s["id"] for s in aae["standards"]] == ["coding-python", "security", "architecture", "testing"]
    assert aae["standards"][0] == {"id": "coding-python", "title": "Python Coding Standards", "category": "coding", "tech_stack": "Python", "version": "1.0"}
    stylesync = next(p for p in o["projects"] if p["project"]["id"] == "stylesync")
    assert [s["id"] for s in stylesync["standards"]] == ["security", "architecture", "testing"]
