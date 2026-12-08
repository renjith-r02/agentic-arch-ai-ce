import pytest

from requirements_analysis.briefs import standards_for
from requirements_analysis.repos.store import Repository
from requirements_analysis.standards import Rule, StandardConflict, StandardsStore, stack_keys, tech_key


@pytest.fixture
def st():
    return StandardsStore(":memory:")


def test_security_architecture_and_testing_standards_can_be_set_for_a_technology(st):
    for cat, label in (("security", "Security Standards"), ("architecture", "Architecture Standards"), ("testing", "Testing Standards")):
        s = st.create(cat, "Spring Boot", by="ann")
        assert (s.id, s.title, s.tech_stack, s.category) == (f"{cat}-spring-boot", f"Spring Boot {label}", "Spring Boot", cat) and s.description == f"{label} for Spring Boot."
        with pytest.raises(StandardConflict):
            st.create(cat, "spring boot")  # one per category and technology
    assert st.get("security").tech_stack is None and st.get("security-spring-boot").tech_stack == "Spring Boot"  # the general ones are untouched
    with pytest.raises(Exception, match="technology is required for coding"):
        st.create("coding")  # coding standards still need a technology


def test_technology_names_match_however_they_are_written():
    assert tech_key("Spring Boot") == tech_key("spring-boot") == tech_key("SpringBoot") == "springboot" and tech_key("Node.js") == "nodejs"
    assert {"node", "typescript", "react", "reactnative"} <= stack_keys({"node"})  # a Node / TypeScript / React stack answers to those names
    assert {"springboot", "spring"} <= stack_keys({"spring-boot"}) and "shell" in stack_keys({"unix"}) and stack_keys({"unknown-stack"}) == {"unknownstack"}
    assert stack_keys(set(), ["Go", " ", "React Native"]) == {"go", "reactnative"}


def test_applicable_standards_are_the_ones_for_the_technology_then_the_general_one_per_category(st):
    assert st.applicable_ids({"python"}) == ["coding-python", "security", "architecture", "testing"]  # as before: nothing was set per technology yet
    st.create("security", "Python")
    st.create("testing", "Python")
    st.create("testing", "React")
    st.create("architecture", "Go")
    assert st.applicable_ids({"python"}) == ["coding-python", "security-python", "security", "architecture", "testing-python", "testing"]
    assert st.applicable_ids({"node"}) == ["security", "architecture", "testing-react", "testing"]  # a React standard applies to a Node / TypeScript / React stack
    assert st.applicable_ids({"python", "go"}) == ["coding-python", "security-python", "security", "architecture-go", "architecture", "testing-python", "testing"]
    assert st.applicable_ids({"docker"}) == ["security", "architecture", "testing"] and st.applicable_ids(set()) == ["security", "architecture", "testing"]
    assert st.applicable_ids(set(), ["react native"]) == ["security", "architecture", "testing"]  # no standard for that exact technology: only the general ones
    assert "testing-react" in st.applicable_ids(set(), ["React"])  # technologies chosen by hand count too


def repo(*stacks):
    return Repository(id="r", project_id="p", name="r", path="/r", stacks=list(stacks))


def test_the_implementation_brief_carries_the_technology_specific_standards(st):
    st.create("security", "Python")
    st.create("testing", "Python")
    for sid, rule in (("security-python", "Pin Python dependencies"), ("testing-python", "Use pytest fixtures"), ("security", "No secrets in code")):
        if not st.draft(sid):
            st.start_draft(sid, by="t")
        st.import_rules(sid, [Rule(title=rule)], by="t")
        st.publish(sid, by="t")
    got = standards_for(st, [repo("python")])
    assert [s["id"] for s in got if s["id"] in ("coding-python", "security-python", "security", "testing-python", "testing", "architecture")] == ["coding-python", "security-python", "security", "architecture", "testing-python", "testing"]
    by_id = {s["id"]: s for s in got}
    assert [r["title"] for r in by_id["security-python"]["rules"]] == ["Pin Python dependencies"] and by_id["testing-python"]["title"] == "Python Testing Standards"
    assert "security-python" not in [s["id"] for s in standards_for(st, [repo("go")])]  # not for repositories in other technologies
    assert [s["id"] for s in standards_for(st, [repo("python"), repo("docker")]) if s["id"] != "coding-python"][0] == "security-python"


def test_standards_the_architect_picks_by_technology_are_marked_and_may_be_of_any_category(st):
    st.create("security", "Spring Boot")
    st.start_draft("security-spring-boot", by="t")
    st.import_rules("security-spring-boot", [Rule(title="Use Spring Security")], by="t")
    st.publish("security-spring-boot", by="t")
    got = {s["id"]: s for s in standards_for(st, [repo("python")], ["spring boot"])}
    assert got["coding-spring-boot"]["selected_by"] == "architect" and got["security-spring-boot"]["selected_by"] == "architect"
    assert got["security-spring-boot"]["tech_stack"] == "Spring Boot" and "selected_by" not in got["coding-python"] and "selected_by" not in got["security"]
    assert "security-spring-boot" not in standards_for(st, [repo("python")])


def test_overview_and_change_plans_use_the_technology_specific_standards(svc):
    svc.standards.create("security", "Python")
    svc.standards.start_draft("security-python", by="t")
    svc.standards.import_rules("security-python", [Rule(title="Pin Python dependencies")], by="t")
    svc.standards.publish("security-python", by="t")
    svc.repos.store.add(Repository(id="r1", project_id="stylesync", name="shop", path="/shop", stacks=["python"], last_scan_at="2026-11-23T00:00:00+00:00", status="scanned"))
    svc.repos.store.add(Repository(id="r2", project_id="aae", name="web", path="/web", stacks=["node"], last_scan_at="2026-11-23T00:00:00+00:00", status="scanned"))
    ov = svc.overview()
    by_project = {p["project"]["id"]: [s["id"] for s in p["standards"]] for p in ov["projects"]}
    assert "security-python" in by_project["stylesync"] and "security-python" not in by_project["aae"]  # only the project that uses Python
    row = next(s for s in ov["standards"] if s["id"] == "security-python")
    assert row["tech_stack"] == "Python" and row["category"] == "security" and row["applies_to"] == ["stylesync"]
    text, used = svc.changes._standards({"python"})
    assert [u.split(" v")[0] for u in used][:3] == ["coding-python", "security-python", "security"] and "Pin Python dependencies" in text
