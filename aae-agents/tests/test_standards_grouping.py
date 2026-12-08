import pytest

from requirements_analysis.standards import StandardsStore
from requirements_analysis.standards_import import classify_category, parse_rules, to_rule

TEXT = """- Encrypt all traffic with TLS 1.2 or newer: never send credentials in clear text.
- Every public function must have type hints and a docstring.
- Unit tests must cover at least 80% of new code.
- Services must not call each other's databases: use the API gateway or events.
- Passwords must be hashed with a salt.
"""


@pytest.mark.parametrize("title,desc,expected", [
    ("Encrypt data in transit", "use TLS", "security"),
    ("Hash passwords", "", "security"),
    ("Cover new code with unit tests", "", "testing"),
    ("Test authentication flows", "", "testing"),       # tie between testing and security goes to the more specific one: the title is about tests
    ("Keep layers separate", "the domain must not depend on infrastructure", "architecture"),
    ("Use type hints", "", "coding"),
    ("Be nice", "", "coding"),                          # nothing recognisable: coding
])
def test_classify_category(title, desc, expected):
    assert classify_category(title, desc) == expected


def test_a_section_heading_names_the_category_when_the_rule_is_unclear():
    assert classify_category("Rotate every 90 days", "", hint="Security") == "security"
    assert classify_category("Cover new code with unit tests", "", hint="Security") == "testing"  # a clear rule keeps its own category


def test_parser_sets_a_category_on_every_rule():
    res = parse_rules(TEXT)
    assert [r.category for r in res.rules] == ["security", "coding", "testing", "architecture", "security"]


def test_headings_that_only_group_give_their_category_to_the_rules_below():
    res = parse_rules("# Security\n## Rotate keys\nEvery 90 days.\n## Review access\nQuarterly.\n# Testing\n## Keep suites fast\nUnder ten minutes.")
    assert [(r.title, r.category) for r in res.rules] == [("Rotate keys", "security"), ("Review access", "security"), ("Keep suites fast", "testing")]


@pytest.fixture
def st():
    return StandardsStore(":memory:")


def test_import_grouped_files_rules_under_each_category_for_a_technology(st):
    rules = [(r.category, to_rule(r)) for r in parse_rules(TEXT).rules]
    out = st.import_grouped(rules, "Python", by="ann")
    by = {g["category"]: g for g in out["groups"]}
    assert set(by) == {"security", "coding", "testing", "architecture"} and out["unplaced"] == []
    assert by["security"]["standard_id"] == "security-python" and by["security"]["created"] and by["security"]["added"] == 2
    assert by["coding"]["standard_id"] == "coding-python" and not by["coding"]["created"]
    titles = lambda sid: [r.title for r in st.draft(sid).content.rules]
    assert len(titles("security-python")) == 2 and any("Unit tests" in t for t in titles("testing-python"))
    assert st.latest_published("security-python") is None  # nothing was published
    again = st.import_grouped(rules, "Python")
    assert all(g["added"] == 0 and g["skipped_duplicates"] > 0 for g in again["groups"])


def test_import_grouped_without_a_technology_uses_general_standards_and_leaves_coding_unplaced(st):
    rules = [(r.category, to_rule(r)) for r in parse_rules(TEXT).rules]
    out = st.import_grouped(rules)
    assert {g["standard_id"] for g in out["groups"]} == {"security", "testing", "architecture"}
    assert out["unplaced"] == ["Every public function must have type hints and a docstring"]
