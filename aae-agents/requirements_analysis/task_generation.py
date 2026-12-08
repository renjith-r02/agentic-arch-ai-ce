"""LLM-written tasks of a requirement: implementation tasks from the architecture, and quality-engineering tasks.

Both generators only build the prompt and validate the answer; saving the tasks and creating their tickets is the job of
`task_workflow`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from . import architect_inputs
from .agent import prompts
from .agent.llm import StructuredLLM
from .agent.models import BusinessRequirement, GeneratedTasks, SubTask
from .diagrams import plan_digest

_TOOL = "submit_tasks"


class NoTasksError(ValueError):
    """The LLM returned no usable task."""


def _bullets(lines: Sequence[str], empty: str) -> str:
    return "\n".join(f"- {line}" for line in lines) or empty


def _requirement_fields(req: BusinessRequirement) -> dict[str, str]:
    """The parts of the prompt every generator shares: header, statement and acceptance criteria."""
    return {
        "ext": f" {req.external_id}" if req.external_id and req.external_id != req.id else "",
        "title": req.title,
        "statement": req.statement or req.description or req.title,
        "criteria": _bullets(req.acceptance_criteria, "(none)"),
    }


def _diagram_lines(diagrams: Sequence[Mapping[str, Any]]) -> str:
    return _bullets(
        [
            f"{d.get('title', '')} ({d.get('kind', '')}): {d.get('description', '')}"
            for d in diagrams
        ],
        "(none yet)",
    )


def _clean(result: GeneratedTasks) -> list[SubTask]:
    """Drop blank and duplicate titles; the ids are assigned by the caller."""
    seen: set[str] = set()
    tasks: list[SubTask] = []
    for task in result.tasks:
        title = task.title.strip()
        if title and title.lower() not in seen:
            seen.add(title.lower())
            tasks.append(task.model_copy(update={"id": "", "title": title}))
    if not tasks:
        raise NoTasksError("the model returned no usable task")
    return tasks


def generate_tasks(
    llm: StructuredLLM,
    req: BusinessRequirement,
    inputs: Mapping[str, Any] | None,
    plan: Mapping[str, Any],
    diagrams: Sequence[Mapping[str, Any]],
) -> list[SubTask]:
    """Write the implementation tasks of `req`.

    They are written from the architect's inputs, the change plan and the architecture diagrams.

    Raises:
        NoTasksError: The model returned no usable task.
    """
    user = prompts.TASKS_USER.format(
        **_requirement_fields(req),
        architect=architect_inputs.architect_section(inputs),
        plan=plan_digest(dict(plan)),
        diagrams=_diagram_lines(diagrams),
        drafts=_bullets([f"{t.title}: {t.description}" for t in req.tasks], "(none)"),
    )
    result = llm.generate(
        prompts.TASKS_SYSTEM,
        user,
        GeneratedTasks,
        _TOOL,
        "Submit the implementation tasks of the requirement.",
    )
    return _clean(result)


def generate_quality_tasks(
    llm: StructuredLLM, req: BusinessRequirement, inputs: Mapping[str, Any] | None
) -> list[SubTask]:
    """Write the quality-engineering (testing) tasks of `req` from the architect's inputs and its implementation tasks.

    Raises:
        NoTasksError: The model returned no usable task.
    """
    tasks = _bullets(
        [f"{t.id + ': ' if t.id else ''}{t.title}: {t.description}" for t in req.tasks], "(none)"
    )
    user = prompts.QE_USER.format(
        **_requirement_fields(req),
        architect=architect_inputs.architect_section(inputs),
        tasks=tasks,
    )
    result = llm.generate(
        prompts.QE_SYSTEM,
        user,
        GeneratedTasks,
        _TOOL,
        "Submit the quality-engineering tasks of the requirement.",
    )
    return _clean(result)
