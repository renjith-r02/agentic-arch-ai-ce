"""TSK-AAE-110: the standards documents are added when a new installation is set up."""
from __future__ import annotations

from pathlib import Path

import pytest

from requirements_analysis.config import settings
from requirements_analysis.standards import Rule, StandardsStore
from requirements_analysis.standards_documents import read_document, technology_of
from requirements_analysis.standards_import import parse_rules


@pytest.fixture(scope="module")
def fresh() -> StandardsStore:
    """The standards of a new installation, from the documents the project ships."""
    return StandardsStore(":memory:", default_documents=settings.standards_dir)


def _titles(store: StandardsStore, standard_id: str) -> list[str]:
    return [r.title for r in store.latest_published(standard_id).content.rules]


def test_a_new_installation_gets_the_shipped_documents_published_for_every_category(fresh) -> None:
    published = {o["id"] for o in fresh.published_options()}
    assert {f"{c}-{t}" for c in ("coding", "security", "architecture", "testing") for t in ("python", "react", "react-native")} <= published
    assert {"security", "architecture", "testing", "coding-java"} <= published  # next to the starter standards
    assert fresh.get("coding-react-native").title == "React Native Coding Standards"
    assert [i["standard"].id for i in fresh.list() if i["has_draft"]] == ["coding-spring-boot"]  # nothing is left as a draft


def test_the_starter_rules_of_a_technology_are_kept(fresh) -> None:
    titles = _titles(fresh, "coding-python")
    assert "Format and lint with ruff" in titles and "7. Naming Conventions" in titles
    latest = fresh.latest_published("coding-python")
    assert latest.version == "1.1" and "PYTHON_CODING_STANDARDS.md" in latest.version_notes


@pytest.mark.parametrize(("title", "standard_id"), [
    ("Project structure", "architecture-react"), ("Accessibility", "coding-react"), ("Styling and the design system", "coding-react"), ("Testing", "testing-react"),
    ("Security", "security-react"), ("Data, offline behaviour and storage", "architecture-react-native"), ("15.1 Prohibited constructs", "security-python"), ("24.3 Rules", "testing-python")])
def test_sections_are_filed_under_the_standard_they_are_about(fresh, title: str, standard_id: str) -> None:
    assert title in _titles(fresh, standard_id)


def test_only_rules_are_taken_from_the_documents(fresh) -> None:
    titles = " | ".join(t for o in fresh.published_options() for t in _titles(fresh, o["id"]))
    for noise in ("Table of Contents", "Appendix", "Requirement Levels", "❌", "Mypy", "Conflict resolutions", "pre-commit"):
        assert noise not in titles


def test_standards_that_exist_are_never_changed_by_a_later_start(tmp_path: Path) -> None:
    database = tmp_path / "aae.db"
    StandardsStore(database).create("coding", "Go")
    again = StandardsStore(database, default_documents=settings.standards_dir)
    assert "coding-react" not in {i["standard"].id for i in again.list()} and len(_titles(again, "coding-python")) == 6


def test_setting_up_twice_adds_nothing(tmp_path: Path) -> None:
    first = StandardsStore(tmp_path / "aae.db", default_documents=settings.standards_dir)
    before = [(i["standard"].id, i["latest_published"]) for i in first.list()]
    second = StandardsStore(tmp_path / "aae.db", default_documents=settings.standards_dir)
    assert [(i["standard"].id, i["latest_published"]) for i in second.list()] == before


def test_another_document_is_picked_up_and_an_unusable_one_does_not_stop_the_setup(tmp_path: Path, caplog) -> None:
    (tmp_path / "GO_CODING_STANDARDS.md").write_text("# Go\n\n## Errors\n\nErrors must be wrapped.\n\n## Names\n\nShould be short.\n", encoding="utf-8")
    (tmp_path / "BAD_CODING_STANDARDS.md").write_bytes(b"\xff\xfe\xfa")
    (tmp_path / "notes.md").write_text("# Not a standard", encoding="utf-8")
    store = StandardsStore(":memory:", default_documents=tmp_path)
    assert _titles(store, "coding-go") == ["Errors", "Names"] and "BAD_CODING_STANDARDS.md" in caplog.text
    assert store.latest_published("coding-go").content.metadata.applies_to == "All Go code"


def test_a_missing_folder_still_gives_the_starter_standards(tmp_path: Path) -> None:
    assert StandardsStore(":memory:", default_documents=tmp_path / "nope").latest_published("security") is not None


def test_the_service_sets_up_the_shipped_documents(monkeypatch, svc) -> None:
    from requirements_analysis import service

    asked = []

    def store(**kwargs):
        asked.append(kwargs)
        return svc.standards

    monkeypatch.setattr(service, "StandardsStore", store)
    service.AnalysisService(knowledge=svc.kb, results=svc.results, projects=svc.projects, repos=svc.repos, briefs=svc.briefs, tickets=svc.tickets, models=svc.models,
                            attachments=svc.attachments, views=svc.views)
    assert asked == [{"default_documents": settings.standards_dir}] and list(settings.standards_dir.glob("*_CODING_STANDARDS.md"))


def test_the_technology_comes_from_the_file_name() -> None:
    assert technology_of(Path("REACT_NATIVE_CODING_STANDARDS.md")) == "React Native" and technology_of(Path("GO_CODING_STANDARDS.md")) == "Go"


def test_a_comment_in_a_code_block_is_not_a_heading() -> None:
    text = "## Functions\nMust be short.\n```python\n# wrong\nx = 1\n```\n## Names\nMust be clear.\n~~~\n# also code\n```\n# still code\n~~~\n## Last\nMust work."
    assert [r.title for r in parse_rules(text).rules] == ["Functions", "Names", "Last"]
    assert [r.title for r in read_document(text + "\n## Appendix A\nx")] == ["Functions", "Names", "Last"]
