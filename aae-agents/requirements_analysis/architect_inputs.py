"""The architect's inputs of a requirement (decisions, constraints, rationale, stacks) as text for the analysis prompts.

The change plan, the impact analysis and the diagrams all read the same inputs through here, so the architect's word is
applied the same way everywhere.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

_FIELDS = (("decisions", "Decisions"), ("constraints", "Constraints"), ("rationale", "Rationale"))
_TEXT_KEYS = tuple(key for key, _ in _FIELDS)


def architect_text(inputs: Mapping[str, Any] | None) -> str:
    """The inputs as `Decisions: ...` lines (plus the stacks); empty when the architect gave none."""
    inputs = inputs or {}
    lines = [
        f"{label}: {str(inputs[key]).strip()}"
        for key, label in _FIELDS
        if str(inputs.get(key) or "").strip()
    ]
    stacks = [str(s).strip() for s in inputs.get("stacks") or [] if str(s).strip()]
    if stacks:
        lines.append("Stacks: " + ", ".join(stacks))
    return "\n".join(lines)


def architect_section(inputs: Mapping[str, Any] | None) -> str:
    """A prompt section with the inputs, or an empty string when there are none."""
    text = architect_text(inputs)
    if not text:
        return ""
    return (
        "# Architect inputs (authoritative: follow the decisions, respect the constraints)\n"
        + text
        + "\n\n"
    )


def clean_stacks(stacks: Any, limit: int = 20) -> list[str]:
    """Trim stack names, drop empty and duplicate ones (case-insensitive) and keep at most `limit`."""
    seen: dict[str, str] = {}
    for stack in stacks or []:
        name = str(stack).strip()
        if name:
            seen.setdefault(name.lower(), name)
    return list(seen.values())[:limit]


def merge_inputs(
    project: Mapping[str, Any] | None, requirement: Mapping[str, Any] | None
) -> dict[str, Any]:
    """The inputs that apply to a requirement: its own, completed by the project's defaults.

    A text field the requirement left empty is taken from the project; the stacks of both are
    combined. `revision` is the sum of both revisions, so it grows when either one is saved, and
    `inherited` lists the fields that came from the project. With no project defaults the
    requirement's own inputs are returned unchanged.

    Args:
        project: The project-level defaults, or None.
        requirement: The inputs saved on the requirement itself, or None.

    Returns:
        The effective inputs (an empty dict when there are none at all).
    """
    own = dict(requirement or {})
    if not project or not project.get("revision"):
        return own
    merged: dict[str, Any] = {**own}
    inherited: list[str] = []
    for key in _TEXT_KEYS:
        if not str(own.get(key) or "").strip() and str(project.get(key) or "").strip():
            merged[key] = project[key]
            inherited.append(key)
    merged["stacks"] = clean_stacks([*(project.get("stacks") or []), *(own.get("stacks") or [])])
    merged["revision"] = int(project.get("revision") or 0) + int(own.get("revision") or 0)
    merged["inherited"] = inherited
    if not own.get("revision"):  # nothing saved on the requirement: the project's stamp applies
        merged["updated_at"], merged["updated_by"] = (
            project.get("updated_at"),
            project.get("updated_by"),
        )
    return merged
