"""Test cases as text for briefs, prompts and coding agents, and their test data as CSV."""

from __future__ import annotations

import csv
import io
from collections.abc import Mapping, Sequence
from typing import Any, Final

from ..agent.models import TestCase

_FIXED_BEFORE: Final = ("data_set_id", "coverage_item", "technique", "valid_invalid")
_FIXED_AFTER: Final = ("expected_outcome", "source", "notes")
_LISTS: Final = (
    ("traces_to", "Also verifies"),
    ("techniques", "Techniques"),
    ("coverage_items", "Coverage"),
    ("preconditions", "Preconditions"),
    ("steps", "Steps"),
    ("expected_results", "Expected"),
)


def case_content(case: TestCase) -> dict[str, Any]:
    """The specification of a case without its empty fields and its result.

    A case that was never designed (no expected results) is just its id and title.
    """
    if not case.expected_results:
        return {"id": case.id, "title": case.title}
    data = case.model_dump(mode="json", exclude={"last_result"})
    return {k: v for k, v in data.items() if v not in ("", [], None)}


def _data_line(data: Mapping[str, Any]) -> str:
    inputs = ", ".join(f"{i['name']}={i['value']!r}" for i in data["inputs"]) or "no input"
    return f"{data['valid_invalid']}: {inputs} -> {data['expected_outcome']}"


def case_lines(content: Mapping[str, Any]) -> list[str]:
    """The details of a case (see `case_content`) as nested Markdown bullets; none for an undesigned case."""
    if not content.get("expected_results"):
        return []
    lines = [f"  - {content['path']} · {content['level']} · {content['priority']} priority"]
    for key, label in _LISTS:
        if content.get(key):
            lines.append(f"  - {label}: " + "; ".join(content[key]))
    lines += [f"  - Data ({_data_line(d)})" for d in content.get("test_data", [])]
    if content.get("postconditions"):
        lines.append(f"  - Afterwards: {content['postconditions']}")
    return lines


def data_csv(cases: Sequence[TestCase]) -> str:
    """The test data of the cases in the reference's CSV schema, one column per input field."""
    names = list(dict.fromkeys(i.name for c in cases for d in c.test_data for i in d.inputs))
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([*_FIXED_BEFORE, *(f"input_{n}" for n in names), *_FIXED_AFTER])
    for case in cases:
        for number, data in enumerate(case.test_data, 1):
            values = {i.name: i.value for i in data.inputs}
            writer.writerow(
                [f"{case.id}-D{number}", data.coverage_item, data.technique, data.valid_invalid]
                + [values.get(n, "") for n in names]
                + [data.expected_outcome, data.source, data.notes]
            )
    return buffer.getvalue()
