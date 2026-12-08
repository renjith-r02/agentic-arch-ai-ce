import pytest

from requirements_analysis.standards import (Content, Rule, StandardConflict, StandardNotFound, StandardsError,
                                              StandardsStore, bump, diff_counts)


@pytest.fixture
def st():
    return StandardsStore(":memory:")


def test_bump():
    assert bump(None, "Minor") == "1.0"
    assert (bump("1.4", "Major"), bump("1.4", "Minor"), bump("1.4", "Patch"), bump("1.4.1", "Patch")) == ("2.0", "1.5", "1.4.1", "1.4.2")


def test_seed_has_all_categories_and_tech_stacks(st):
    ids = {i["standard"].id for i in st.list()}
    assert {"security", "architecture", "testing", "coding-python", "coding-spring-boot", "coding-java", "coding-unix"} <= ids
    assert {i["standard"].id for i in st.list("coding")} == {"coding-python", "coding-spring-boot", "coding-java", "coding-unix"}
    assert all(i["latest_published"] == "1.0" for i in st.list())
    assert [i["standard"].id for i in st.list() if i["has_draft"]] == ["coding-spring-boot"]
    assert {o["id"] for o in st.published_options()} >= {"coding-python", "security"}


def test_new_tech_stack_and_validation(st):
    s = st.create("coding", "Go", by="me")
    assert s.id == "coding-go" and s.title == "Go Coding Standards"
    with pytest.raises(StandardConflict):
        st.create("coding", "go")
    with pytest.raises(StandardsError):
        st.create("coding")
    with pytest.raises(StandardsError):
        st.create("bogus")
    assert st.latest_published("coding-go") is None and st.target_version("coding-go", "Minor") == "1.0"


def test_draft_edit_publish_cycle(st):
    base = st.latest_published("coding-python")
    d = st.start_draft("coding-python", by="ann")
    assert d.base_version == "1.0" and d.version is None and len(d.content.rules) == 6
    with pytest.raises(StandardConflict):
        st.start_draft("coding-python")
    with pytest.raises(StandardsError):  # no changes yet
        st.publish("coding-python")
    c = d.content.model_copy(deep=True)
    c.rules[0].level = "Recommended"
    c.rules.append(Rule(title="New rule", description="d"))
    c.rules.pop(1)
    d = st.save_draft("coding-python", c, change_type="Minor", version_notes="n", reviewers=["u-amit"], by="bob")
    assert d.updated_by == "bob" and d.created_by == "ann" and all(r.id for r in d.content.rules)
    assert diff_counts(st.base_content(d), d.content) == {"added": 1, "updated": 1, "removed": 1, "other": 0, "total": 3}
    v = st.publish("coding-python", "carl", change_type="Major")
    assert v.version == "2.0" and v.published_by == "carl" and v.status == "published"
    assert [x.version for x in st.versions("coding-python")] == ["2.0", "1.0"]
    assert st.draft("coding-python") is None
    assert [r.id for r in base.content.rules] == [r.id for r in st.version("coding-python", base.id).content.rules]  # v1.0 untouched


def test_rollback_draft_from_old_version_and_discard(st):
    c = st.latest_published("security").content.model_copy(deep=True)
    c.rules.append(Rule(title="Extra"))
    st.save_draft("security", c)
    st.publish("security")
    old = next(v for v in st.versions("security") if v.version == "1.0")
    d = st.start_draft("security", from_version=old.id)
    assert d.base_version == "1.0" and len(d.content.rules) == 6
    st.discard_draft("security")
    with pytest.raises(StandardNotFound):
        st.discard_draft("security")
    with pytest.raises(StandardNotFound):
        st.get("nope")


def test_cannot_publish_empty(st):
    st.create("coding", "Rust")
    st.save_draft("coding-rust", Content())
    with pytest.raises(StandardsError):
        st.publish("coding-rust")
    st.save_draft("coding-rust", Content(rules=[Rule(title="One")]))
    assert st.publish("coding-rust").version == "1.0"
