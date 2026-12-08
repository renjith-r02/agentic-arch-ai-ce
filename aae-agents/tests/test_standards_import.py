import pytest

from requirements_analysis.standards import Rule, StandardNotFound, StandardsStore
from requirements_analysis.standards_import import ExtractedRule, ExtractedRules, MAX_RULES, detect_level, extract_rules_with_llm, parse_rules


def rules(text):
    return [(r.level, r.title, r.description) for r in parse_rules(text).rules]


def test_levels_come_from_tags_first_then_modal_words():
    assert detect_level("[Recommended] Services must not log secrets") == "Recommended"  # an explicit tag wins over the wording
    assert detect_level("Optional: add a CHANGELOG") == "Optional"
    assert detect_level("Code must pass lint") == "Required" and detect_level("Passwords shall never be logged") == "Required"
    assert detect_level("Teams should review dependencies") == "Recommended"
    assert detect_level("Authors may add examples") == "Optional"
    assert detect_level("Use TLS everywhere") == "Required"  # nothing signalled: required


def test_the_apps_own_bullet_format_round_trips():
    got = rules("- **[Required]** Format and lint with ruff: Code must pass `ruff format` and `ruff check`.\n- **[Recommended]** Use logging, not print: Use the `logging` module.\n- [Optional] Prefer dataclasses")
    assert got == [("Required", "Format and lint with ruff", "Code must pass ruff format and ruff check."), ("Recommended", "Use logging, not print", "Use the logging module."), ("Optional", "Prefer dataclasses", "")]


def test_numbered_lists_split_title_and_description_and_ignore_the_introduction():
    res = parse_rules("Coding standard\n\n1. Name tests after behaviour: tests must describe the behaviour they check.\n2. Keep functions short - functions should stay under 40 lines.\n3) Comments may explain why, not what.")
    assert [(r.level, r.title, r.description) for r in res.rules] == [("Required", "Name tests after behaviour", "tests must describe the behaviour they check."),
                                                                       ("Recommended", "Keep functions short", "functions should stay under 40 lines."), ("Optional", "Comments may explain why, not what", "Comments may explain why, not what.")]
    assert any("introduction" in w for w in res.warnings)


def test_markdown_headings_make_one_rule_each_and_section_titles_are_skipped():
    got = rules("# Security\n\n## Encrypt data in transit\nAll network traffic must use TLS 1.2 or newer.\n\n## Rotate keys\nKeys should be rotated every 90 days.\n")
    assert got == [("Required", "Encrypt data in transit", "All network traffic must use TLS 1.2 or newer."), ("Recommended", "Rotate keys", "Keys should be rotated every 90 days.")]


def test_a_short_first_line_with_indented_detail_is_a_title_and_a_description():
    assert rules("- Validate all input\n  Validate and sanitise every external input on the server side.\n- Authenticate every request\n  Deny by default.") == [
        ("Required", "Validate all input", "Validate and sanitise every external input on the server side."), ("Required", "Authenticate every request", "Deny by default.")]


def test_plain_prose_becomes_a_rule_per_obligation_sentence():
    res = parse_rules("Passwords must never be logged. Services should retry failed calls with backoff. Teams may add extra checks.")
    assert [(r.level, r.title) for r in res.rules] == [("Required", "Passwords must never be logged"), ("Recommended", "Services should retry failed calls with backoff"), ("Optional", "Teams may add extra checks")]
    assert any("free-form" in w for w in res.warnings)


def test_long_sentences_get_a_short_title_duplicates_collapse_and_limits_hold():
    long = "Every service that stores customer data in a relational database must encrypt the database volume at rest using the managed key service of the platform provider"
    r = parse_rules(f"- {long}\n- Use TLS\n- use tls")
    assert len(r.rules) == 2 and len(r.rules[0].title) <= 101 and r.rules[0].title.endswith("…") and r.rules[0].description == long  # the full statement is kept as the description
    assert parse_rules("").rules == [] and parse_rules("   ").warnings == ["There is no text to read."]
    assert parse_rules("???").warnings[-1] == "No rules could be read from the text."
    many = "\n".join(f"- Rule number {n} must hold" for n in range(MAX_RULES + 30))
    res = parse_rules(many)
    assert len(res.rules) == MAX_RULES and any("Only the first" in w for w in res.warnings)


def test_ai_extraction_is_a_single_bounded_call():
    calls = []

    class LLM:
        def generate(self, system, user, schema, *a):
            calls.append(user)
            return ExtractedRules(rules=[ExtractedRule(title="Hash passwords", description="Use bcrypt.", level="Required"), ExtractedRule(title="x", level="Optional")])

    res = extract_rules_with_llm("Passwords need hashing. " * 5000, LLM())
    assert len(calls) == 1 and len(calls[0]) < 31_000 + 500  # the text is cut to bound the cost
    assert res.method == "llm" and [(r.title, r.level) for r in res.rules] == [("Hash passwords", "Required")]  # a 1-character title is dropped
    assert extract_rules_with_llm("   ", LLM()).rules == [] and len(calls) == 1


@pytest.fixture
def st():
    return StandardsStore(":memory:")


def test_importing_adds_to_the_draft_without_publishing(st):
    sid = "coding-python"
    published = [r.title for r in st.latest_published(sid).content.rules]
    out = st.import_rules(sid, [Rule(title="Use type hints", description="d", level="Recommended"), Rule(title="FORMAT AND LINT WITH RUFF", description="a duplicate")], by="ann")
    assert out == {"added": 1, "skipped_duplicates": 1, "removed": 0, "total": len(published) + 1}
    draft = st.draft(sid)
    assert draft is not None and draft.updated_by == "ann" and [r.title for r in draft.content.rules][-1] == "Use type hints" and all(r.id for r in draft.content.rules)
    assert [r.title for r in st.latest_published(sid).content.rules] == published  # the published version is untouched
    again = st.import_rules(sid, [Rule(title="Use type hints")], by="ann")
    assert again["added"] == 0 and again["skipped_duplicates"] == 1  # importing the same text twice adds nothing
    replaced = st.import_rules(sid, [Rule(title="Only rule", level="Optional")], replace=True)
    assert replaced == {"added": 1, "skipped_duplicates": 0, "removed": len(published) + 1, "total": 1} and [r.title for r in st.draft(sid).content.rules] == ["Only rule"]


def test_deleting_one_several_or_all_rules_edits_the_draft(st):
    sid = "coding-python"
    n = len(st.latest_published(sid).content.rules)
    st.start_draft(sid, by="ann")
    st.save_draft(sid, st.draft(sid).content, change_type="Major", version_notes="cleanup", by="ann")
    ids = [r.id for r in st.draft(sid).content.rules]
    assert st.delete_rules(sid, [ids[0]], by="bob") == {"removed": 1, "total": n - 1}
    d = st.draft(sid)
    assert ids[0] not in [r.id for r in d.content.rules] and (d.change_type, d.version_notes) == ("Major", "cleanup")  # the draft's own settings are kept
    assert st.delete_rules(sid, ids[1:3]) == {"removed": 2, "total": n - 3}
    with pytest.raises(StandardNotFound, match="unknown rule id"):
        st.delete_rules(sid, ["nope"])
    assert st.delete_rules(sid) == {"removed": n - 3, "total": 0} and st.draft(sid).content.rules == []
    assert st.delete_rules(sid) == {"removed": 0, "total": 0}  # nothing left: a no-op
    assert len(st.latest_published(sid).content.rules) == n  # published untouched; discarding the draft brings every rule back
    st.discard_draft(sid)
    assert st.draft(sid) is None


def test_a_standard_without_a_published_version_can_be_filled_by_import(st):
    s = st.create("coding", "Go", by="ann")
    assert st.latest_published(s.id) is None
    assert st.import_rules(s.id, [Rule(title="gofmt everything")], by="ann")["total"] == 1 and len(st.draft(s.id).content.rules) == 1
