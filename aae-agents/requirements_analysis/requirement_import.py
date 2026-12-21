"""Importing requirements that are already implemented.

They join the project's backlog with the status Implemented and are not analysed (no tasks, tickets, test cases or
scores), because the work is done. A JSON, CSV or line list is read without an LLM; a free-form document takes one LLM
call to split it.
Every new analysis starts a new backlog, so `carry_over` takes the imported requirements along.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import re
import uuid
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Final, Literal, get_args

from pydantic import BaseModel, Field, ValidationError, field_validator

from .agent.llm import StructuredLLM
from .agent.models import AnalysisRun, BusinessRequirement, StatusChange, now
from .errors import ServiceError, Unavailable

if TYPE_CHECKING:
    from .service import AnalysisService, Job

logger = logging.getLogger(__name__)

ImportFormat = Literal["document", "lines", "json", "csv"]

MAX_CHARS: Final = 1_000_000
MAX_ITEMS: Final = 1000
_TITLE_MAX: Final = 200
_STATUS: Final = "Implemented"
_NOTE: Final = "Imported as already implemented"
_BULLET: Final = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
# What a field may be called in a file (letters and digits only, lower case); the first one with a value wins.
_ALIASES: Final[dict[str, tuple[str, ...]]] = {
    "external_id": ("externalid", "id", "key", "ref"),
    "title": ("title", "name", "requirement", "summary"),
    "description": ("description", "statement", "details", "text"),
    "stakeholder": ("stakeholder", "owner"),
    "module": ("module",),
    "sub_module": ("submodule",),
    "acceptance_criteria": ("acceptancecriteria", "criteria"),
}


class ImportItem(BaseModel):
    """One requirement to import."""

    external_id: str = Field(default="", max_length=80)
    title: str = Field(min_length=1)
    description: str = Field(default="", max_length=20_000)
    stakeholder: str = Field(default="", max_length=120)
    module: str = Field(default="", max_length=200)
    sub_module: str = Field(default="", max_length=200)
    acceptance_criteria: list[str] = Field(default_factory=list)

    @field_validator("acceptance_criteria", mode="before")
    @classmethod
    def _split(cls, value: object) -> object:
        """A CSV cell holds the criteria separated by semicolons or new lines."""
        return [c.strip() for c in re.split(r"[;\n]", value) if c.strip()] if isinstance(value, str) else value


def _item(row: Mapping[Any, Any], number: int) -> ImportItem:
    values = {re.sub(r"[^a-z0-9]", "", str(k).lower()): v for k, v in row.items()}
    fields: dict[str, Any] = {}
    for field, names in _ALIASES.items():
        found = next((values[n] for n in names if values.get(n) not in (None, "")), None)
        if found is not None:
            fields[field] = found if isinstance(found, list) else str(found).strip()
    fields["title"] = fields.get("title") or fields.get("description", "")
    try:
        return ImportItem.model_validate(fields)
    except ValidationError as exc:
        error = exc.errors()[0]
        name = error["loc"][0] if error["loc"] else "requirement"
        raise ServiceError(f"requirement {number}: {name}: {error['msg']}") from exc


def _json_rows(text: str) -> list[Mapping[Any, Any]]:
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ServiceError(f"the file is not valid JSON: {exc}") from exc
    if isinstance(data, dict):
        data = data.get("requirements")
    if not isinstance(data, list):
        raise ServiceError('the JSON must be a list of requirements, or an object with a "requirements" list')
    rows = [{"title": d} if isinstance(d, str) else d for d in data]
    if not all(isinstance(r, dict) for r in rows):
        raise ServiceError("every requirement in the JSON must be an object or a text")
    return rows


def _csv_rows(text: str) -> list[Mapping[Any, Any]]:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    names = {re.sub(r"[^a-z0-9]", "", (h or "").lower()) for h in reader.fieldnames or []}
    if not names & {*_ALIASES["title"], *_ALIASES["description"]}:
        raise ServiceError("the CSV needs a header row with at least a title or description column")
    return [r for r in reader if any(isinstance(v, str) and v.strip() for v in r.values())]


def parse_items(text: str, fmt: ImportFormat) -> list[ImportItem]:
    """The requirements in a structured list (every format but "document").

    Raises:
        ServiceError: The text cannot be read, or holds no or too many requirements.
    """
    rows: Iterable[Mapping[Any, Any]]
    if fmt == "json":
        rows = _json_rows(text)
    elif fmt == "csv":
        rows = _csv_rows(text)
    else:
        rows = [{"title": _BULLET.sub("", line).strip()} for line in text.splitlines() if _BULLET.sub("", line).strip()]
    items = [_item(row, n) for n, row in enumerate(rows, 1)]
    if not items:
        raise ServiceError("no requirements found")
    if len(items) > MAX_ITEMS:
        raise ServiceError(f"{len(items)} requirements found: import at most {MAX_ITEMS} at a time")
    return items


def _key(text: str) -> str:
    return " ".join(text.lower().split())


def split_known(
    items: Sequence[ImportItem], backlog: Sequence[BusinessRequirement]
) -> tuple[list[ImportItem], list[str]]:
    """(new items, labels of the skipped ones): an item is known when the backlog or the import has its id or title.

    Titles only count for an item without an id of its own.
    """
    ids = {_key(i) for r in backlog for i in (r.id, r.external_id) if i}
    titles = {_key(r.title) for r in backlog}
    new: list[ImportItem] = []
    skipped: list[str] = []
    for item in items:
        known = _key(item.external_id) in ids if item.external_id else _key(item.title[:_TITLE_MAX]) in titles
        if known:
            skipped.append(item.external_id or item.title[:80])
            continue
        if item.external_id:
            ids.add(_key(item.external_id))
        titles.add(_key(item.title[:_TITLE_MAX]))
        new.append(item)
    return new, skipped


def to_requirement(item: ImportItem, *, req_id: str, run_id: str, by: str) -> BusinessRequirement:
    """The backlog entry of an imported requirement, already Implemented."""
    at = now()
    return BusinessRequirement(
        id=req_id,
        external_id=item.external_id or None,
        run_id=run_id,
        title=item.title[:_TITLE_MAX],
        description=item.description or item.title,
        statement=item.description or item.title,
        stakeholder=item.stakeholder or None,
        module=item.module,
        sub_module=item.sub_module,
        acceptance_criteria=item.acceptance_criteria,
        imported=True,
        status=_STATUS,
        status_updated_at=at,
        status_updated_by=by,
        status_history=[StatusChange(at=at, by=by, previous="Imported", status=_STATUS, note=_NOTE)],
    )


def rank_after_backlog(run: AnalysisRun) -> None:
    """Imported requirements are done, so they are numbered after the ones still to be ranked."""
    first = sum(not r.imported for r in run.requirements) + 1
    for rank, req in enumerate((r for r in run.requirements if r.imported), first):
        req.llm_rank = rank


def carry_over(previous: AnalysisRun | None, run: AnalysisRun) -> list[BusinessRequirement]:
    """Move the imported requirements of the backlog that `run` replaces into `run`, with everything saved about them.

    Returns:
        The requirements that were carried over.
    """
    carried = (
        [r.model_copy(update={"run_id": run.run_id}) for r in previous.requirements if r.imported] if previous else []
    )
    if previous is None or not carried:
        return []
    run.requirements += carried
    for name in ("impacts", "architect_inputs", "diagrams", "plans", "test_analyses"):
        old, new = getattr(previous, name), getattr(run, name)
        new.update({r.id: old[r.id] for r in carried if r.id in old})
    if run.created_at <= previous.created_at:  # the newest run is the backlog: an import may have started one meanwhile
        run.created_at = (datetime.fromisoformat(previous.created_at) + timedelta(seconds=1)).isoformat(
            timespec="seconds"
        )
    rank_after_backlog(run)
    return carried


class RequirementImport:
    """The "Import existing requirements" job."""

    def __init__(self, host: AnalysisService) -> None:
        self._host = host

    def start(self, project_id: str, text: str, fmt: ImportFormat, *, by: str = "human") -> Job:
        """Check the input and queue the import.

        Raises:
            ServiceError: The text is empty, too long, or not in the given format.
            Unavailable: A document needs an LLM and none is configured.
        """
        host = self._host
        host.project(project_id)
        if fmt not in get_args(ImportFormat):
            raise ServiceError(f"format must be one of {', '.join(get_args(ImportFormat))}")
        if not text.strip():
            raise ServiceError("there is nothing to import")
        if len(text) > MAX_CHARS:
            raise ServiceError(f"the text is longer than {MAX_CHARS:,} characters")
        items: list[ImportItem] = []
        llm: StructuredLLM | None = None
        if fmt == "document":
            try:
                llm = host._llm("requirements-analyst", None, None)
            except (RuntimeError, ValueError) as exc:
                raise Unavailable(str(exc)) from exc
        else:
            items = parse_items(text, fmt)
        return host.submit_job(host.new_job(project_id, kind="import", mode="import"), self._run, items, text, llm, by)

    def _run(self, job: Job, items: list[ImportItem], text: str, llm: StructuredLLM | None, by: str) -> None:
        job.status = "running"
        try:
            if llm is not None:
                items = self._extract(job, text, llm)
            run, added, skipped = self._save(job.project_id, items, by)
            job.progress.append(f"{len(added)} requirement(s) imported as {_STATUS}")
            if skipped:
                job.progress.append(f"{len(skipped)} skipped, already in the backlog: {', '.join(skipped[:20])}")
            job.result = {"imported": [r.id for r in added], "skipped": skipped}
            job.run_id, job.status = run.run_id if run else None, "succeeded"
        except Exception as exc:  # noqa: BLE001 -- process boundary: the failure is reported through the job
            logger.exception("importing requirements into %s failed", job.project_id)
            job.status, job.error = "failed", f"{type(exc).__name__}: {exc}"
        finally:
            job.finished_at = now()

    def _extract(self, job: Job, text: str, llm: StructuredLLM) -> list[ImportItem]:
        job.progress.append(f"reading the document ({len(text):,} characters) and extracting its requirements…")
        found = self._host._agent(job, llm).extract_requirements(text).requirements
        return [
            _item({"id": r.id, "title": r.title, "description": r.description, "stakeholder": r.stakeholder}, n)
            for n, r in enumerate(found, 1)
        ]

    def _save(
        self, project_id: str, items: Sequence[ImportItem], by: str
    ) -> tuple[AnalysisRun | None, list[BusinessRequirement], list[str]]:
        host = self._host
        with host._project_lock(project_id):
            run = host._latest_run(project_id)
            new, skipped = split_known(items, run.requirements if run else [])
            if not new:
                return run, [], skipped
            run = run or AnalysisRun(run_id=uuid.uuid4().hex[:12], project_id=project_id, name="Backlog")
            added = [
                to_requirement(i, req_id=host.projects.next_ref(project_id, "requirement"), run_id=run.run_id, by=by)
                for i in new
            ]
            run.requirements += added
            rank_after_backlog(run)
            host.results.save_run(run)
        return run, added, skipped


__all__ = ["ImportFormat", "ImportItem", "RequirementImport", "carry_over", "parse_items"]
