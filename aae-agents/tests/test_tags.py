"""Tags of tasks: auto layer tags from the analysis and custom tags (sprint, release ...) on tickets."""
from __future__ import annotations

import pytest

from requirements_analysis.tags import detect_layers, normalize_tags, task_layer_tags
from requirements_analysis.tickets import TicketStore


@pytest.fixture
def st() -> TicketStore:
    return TicketStore(":memory:")


@pytest.mark.parametrize(("layers", "expected"), [
    (["ui"], ["layer:ui"]),
    (["service"], ["layer:service"]),
    (["service", "ui"], ["layer:ui", "layer:service"]),
    ([" UI "], ["layer:ui"]),
    (["data"], []),  # the analysis named a layer that is not auto-tagged: no keyword guessing
])
def test_task_layer_tags_uses_the_layers_the_analysis_named(layers: list[str], expected: list[str]) -> None:
    assert task_layer_tags(layers, "Add endpoint", "a new UI screen") == expected


def test_task_layer_tags_falls_back_to_the_task_text_when_no_layer_was_named() -> None:
    assert task_layer_tags([], "Gift card screen", "Build the page and button") == ["layer:ui"]
    assert task_layer_tags([], "Redeem endpoint", "REST API that validates the code") == ["layer:service"]
    assert task_layer_tags([], "Gift card UI", "calls the redeem API") == ["layer:ui", "layer:service"]
    assert task_layer_tags([], "Migrate data", "rewrite the csv exports") == []
    assert detect_layers("", "") == []


def test_normalize_tags_trims_dedupes_and_limits_length() -> None:
    assert normalize_tags([" sprint:24 ", "Sprint:24", "", "  ", "release:2026-12-15", "a  b"]) == ["sprint:24", "release:2026-12-15", "a b"]
    assert normalize_tags(None) == []
    assert len(normalize_tags(["x" * 200])[0]) == 50


def test_ticket_labels_are_normalized_on_create_and_update(st: TicketStore) -> None:
    t = st.create("aae", type="task", title="x", labels=["M1", "m1", " layer:ui "])
    assert t.labels == ["M1", "layer:ui"]
    t = st.update("aae", t.key, labels=["layer:ui", "sprint:24", "release:2026-12-15", "SPRINT:24"])
    assert t.labels == ["layer:ui", "sprint:24", "release:2026-12-15"]
    assert st.update("aae", t.key, title="renamed").labels == t.labels  # other edits leave the tags alone
    assert st.update("aae", t.key, labels=[]).labels == []  # an empty list clears them
    assert [x.key for x in st.list("aae", q="release:2026")] == []  # cleared


def test_custom_tags_can_be_searched(st: TicketStore) -> None:
    t = st.create("aae", type="task", title="x", labels=["sprint:24"])
    st.create("aae", type="task", title="y", labels=["sprint:25"])
    assert [x.key for x in st.list("aae", q="sprint:24")] == [t.key]


def test_analysis_tags_task_tickets_by_layer_and_keeps_custom_tags(svc) -> None:
    svc.wait(svc.add_requirement("aae", title="Pay with gift cards", description="d", external_id="M1", analyze_impact=False).id, 30)
    run = svc.get_run("aae")
    first, second = run.requirements[0].tasks[0], run.requirements[0].tasks[1] if len(run.requirements[0].tasks) > 1 else None
    first.layers = ["ui", "service"]
    for ticket in svc.list_tickets("aae"):
        svc.tickets.delete("aae", ticket.key)
    assert svc.sync_analysis_tickets("aae", run) == len(run.requirements[0].tasks)
    by_key = {t.key: t for t in svc.list_tickets("aae")}
    assert by_key[first.id].labels[:2] == ["M1", "Orders"] and by_key[first.id].labels[2:] == ["layer:ui", "layer:service"]
    if second:
        assert not any(label.startswith("layer:") for label in by_key[second.id].labels)

    svc.update_ticket("aae", first.id, labels=[*by_key[first.id].labels, "sprint:24", "release:2026-12-15"])
    svc.sync_analysis_tickets("aae", run)  # re-running never touches the people's tags
    assert svc.tickets.get("aae", first.id).labels[-2:] == ["sprint:24", "release:2026-12-15"]
