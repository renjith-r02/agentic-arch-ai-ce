"""Organizational standards endpoints (/api/standards)."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import Field

from requirements_analysis.config import local_user
from requirements_analysis.service import AnalysisService, ServiceError, Unavailable
from requirements_analysis.standards_import import MAX_CHARS, ImportedRule, extract_rules_with_llm, parse_rules, to_rule
from requirements_analysis.standards import (CATEGORIES, TECH_STACK_SUGGESTIONS, Content, Metadata, Rule, Standard,
                                              StandardsStore, Version, diff_counts)

from .schemas import Camel


def get_standards(request: Request) -> StandardsStore:
    svc: AnalysisService | None = request.app.state.service
    if svc is None:
        svc = request.app.state.service = AnalysisService()
    return svc.standards


Std = Depends(get_standards)


def _read_rules(request: Request, text: str, use_ai: bool):
    """Parse the text (free), or have the model structure it (costs tokens; needs a configured LLM)."""
    if not use_ai:
        return parse_rules(text)
    svc: AnalysisService | None = request.app.state.service
    if svc is None:
        svc = request.app.state.service = AnalysisService()
    try:
        llm = svc._llm_factory(None, None)
    except (RuntimeError, ValueError) as e:
        raise Unavailable(f"AI structuring needs an LLM key (Settings): {e}") from e
    return extract_rules_with_llm(text, llm)
router = APIRouter(prefix="/api/standards", tags=["standards"])


class RuleIO(Camel):
    id: str = ""
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    level: Literal["Required", "Recommended", "Optional"] = "Required"
    tags: list[str] = Field(default_factory=list)


class MetadataIO(Camel):
    owner: str = ""
    applies_to: str = ""
    tags: list[str] = Field(default_factory=list)


class ContentIO(Camel):
    rules: list[RuleIO] = Field(default_factory=list)
    metadata: MetadataIO = Field(default_factory=MetadataIO)
    notes: str = Field(default="", max_length=20000)

    def to_domain(self) -> Content:
        return Content(rules=[Rule(**r.model_dump()) for r in self.rules],
                       metadata=Metadata(owner=self.metadata.owner, applies_to=self.metadata.applies_to, tags=self.metadata.tags),
                       notes=self.notes)

    @classmethod
    def of(cls, c: Content) -> "ContentIO":
        return cls(rules=[RuleIO(**r.model_dump()) for r in c.rules],
                   metadata=MetadataIO(owner=c.metadata.owner, applies_to=c.metadata.applies_to, tags=c.metadata.tags), notes=c.notes)


class DraftIn(Camel):
    content: ContentIO
    change_type: Literal["Major", "Minor", "Patch"] = "Minor"
    version_notes: str = Field(default="", max_length=500)
    reviewers: list[str] = Field(default_factory=list)
    by: str = "ui-user"


class ImportIn(Camel):
    text: str = Field(min_length=1, max_length=MAX_CHARS)
    use_ai: bool = False  # let the model structure free-form prose: costs tokens (default: the free parser)
    replace: bool = False  # replace the existing rules instead of adding to them
    by: str = "ui-user"


class GroupedRuleIn(Camel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    level: Literal["Required", "Recommended", "Optional"] = "Required"
    category: Literal["security", "coding", "architecture", "testing"]


class GroupedImportIn(Camel):
    """Either `text` (read here) or `rules` (already read and reviewed in the preview, each with its category)."""
    text: str | None = Field(default=None, max_length=MAX_CHARS)
    rules: list[GroupedRuleIn] | None = None
    use_ai: bool = False
    tech_stack: str | None = None  # file the rules under this technology's standards (needed for coding rules); empty = the general standards
    replace: bool = False
    by: str = "ui-user"


class ImportedRuleOut(Camel):
    title: str
    description: str
    level: Literal["Required", "Recommended", "Optional"]
    category: Literal["security", "coding", "architecture", "testing"] = "coding"  # the kind of standard the rule was recognised as belonging to
    exists: bool = False  # a rule with this title is already in the standard


class ImportPreviewOut(Camel):
    rules: list[ImportedRuleOut]
    warnings: list[str]
    method: Literal["parser", "llm"]


class RuleIdsIn(Camel):
    rule_ids: list[str] = Field(min_length=1, max_length=500)
    by: str = "ui-user"


class PublishIn(Camel):
    change_type: Literal["Major", "Minor", "Patch"] | None = None
    version_notes: str | None = Field(default=None, max_length=500)
    reviewers: list[str] | None = None
    by: str = "ui-user"


class StandardCreateIn(Camel):
    category: Literal["security", "coding", "architecture", "testing"]
    tech_stack: str | None = None
    title: str | None = None
    description: str = ""
    by: str = "ui-user"


class DraftFromIn(Camel):
    from_version: int | None = None
    by: str = "ui-user"


class Person(Camel):
    id: str
    name: str
    role: str


class StandardOut(Camel):
    id: str
    category: str
    category_label: str
    tech_stack: str | None
    title: str
    description: str
    latest_published: str | None
    has_draft: bool
    rule_count: int
    updated_at: str


class Changes(Camel):
    added: int
    updated: int
    removed: int
    other: int
    total: int


class VersionOut(Camel):
    id: int
    standard_id: str
    version: str | None
    target_version: str
    status: Literal["draft", "published"]
    change_type: str
    version_notes: str
    reviewers: list[Person]
    content: ContentIO
    base_version: str | None
    changes: Changes | None
    created_at: str
    created_by: str
    updated_at: str
    updated_by: str
    published_at: str | None
    published_by: str | None


class DetailOut(Camel):
    standard: StandardOut
    versions: list[VersionOut]
    current: VersionOut | None


def _standard_out(s: Standard, store: StandardsStore) -> StandardOut:
    vs = store.versions(s.id)
    pub = next((v for v in vs if v.status == "published"), None)
    dr = next((v for v in vs if v.status == "draft"), None)
    cur = dr or pub
    return StandardOut(id=s.id, category=s.category, category_label=CATEGORIES[s.category]["label"], tech_stack=s.tech_stack,
                       title=s.title, description=s.description, latest_published=pub.version if pub else None,
                       has_draft=dr is not None, rule_count=len(cur.content.rules) if cur else 0,
                       updated_at=max((v.updated_at for v in vs), default=s.created_at))


def _version_out(v: Version, store: StandardsStore) -> VersionOut:
    changes = None
    if v.status == "draft":
        changes = Changes(**diff_counts(store.base_content(v), v.content)) if v.base_version else Changes(
            added=len(v.content.rules), updated=0, removed=0, other=0, total=len(v.content.rules))
    people = [Person(id=r, name=local_user()["name"] if r == local_user()["id"] else r, role="Developer" if r == local_user()["id"] else "") for r in v.reviewers]
    return VersionOut(id=v.id, standard_id=v.standard_id, version=v.version,
                      target_version=v.version or store.target_version(v.standard_id, v.change_type), status=v.status,
                      change_type=v.change_type, version_notes=v.version_notes, reviewers=people,
                      content=ContentIO.of(v.content), base_version=v.base_version, changes=changes,
                      created_at=v.created_at, created_by=v.created_by, updated_at=v.updated_at, updated_by=v.updated_by,
                      published_at=v.published_at, published_by=v.published_by)


def _detail(standard_id: str, store: StandardsStore) -> DetailOut:
    s = store.get(standard_id)
    vs = store.versions(standard_id)
    cur = next((v for v in vs if v.status == "draft"), None) or next((v for v in vs if v.status == "published"), None)
    return DetailOut(standard=_standard_out(s, store), versions=[_version_out(v, store) for v in vs],
                     current=_version_out(cur, store) if cur else None)


@router.get("/meta")
def meta() -> dict:
    return {"categories": [{"id": k, **v} for k, v in CATEGORIES.items()], "techStackSuggestions": TECH_STACK_SUGGESTIONS,
            "levels": ["Required", "Recommended", "Optional"], "changeTypes": ["Major", "Minor", "Patch"], "users": [local_user()]}


@router.get("", response_model=list[StandardOut])
def list_standards(category: str | None = None, store: StandardsStore = Std):
    return [_standard_out(i["standard"], store) for i in store.list(category)]


@router.post("", response_model=DetailOut, status_code=201)
def create_standard(body: StandardCreateIn, store: StandardsStore = Std):
    s = store.create(body.category, body.tech_stack, body.title, body.description, body.by)
    return _detail(s.id, store)


@router.get("/{standard_id}", response_model=DetailOut)
def get_standard(standard_id: str, store: StandardsStore = Std):
    return _detail(standard_id, store)


@router.get("/{standard_id}/versions/{version_id}", response_model=VersionOut)
def get_version(standard_id: str, version_id: int, store: StandardsStore = Std):
    return _version_out(store.version(standard_id, version_id), store)


@router.put("/{standard_id}/draft", response_model=DetailOut)
def save_draft(standard_id: str, body: DraftIn, store: StandardsStore = Std):
    """Create or update the working draft (full content). The draft starts from the latest published version."""
    store.save_draft(standard_id, body.content.to_domain(), change_type=body.change_type, version_notes=body.version_notes,
                     reviewers=body.reviewers, by=body.by)
    return _detail(standard_id, store)


@router.post("/{standard_id}/draft", response_model=DetailOut, status_code=201)
def start_draft(standard_id: str, body: DraftFromIn | None = None, store: StandardsStore = Std):
    """Open a draft from the latest (or a chosen older) published version."""
    body = body or DraftFromIn()
    store.start_draft(standard_id, body.from_version, body.by)
    return _detail(standard_id, store)


@router.delete("/{standard_id}/draft", response_model=DetailOut)
def discard_draft(standard_id: str, store: StandardsStore = Std):
    store.discard_draft(standard_id)
    return _detail(standard_id, store)


@router.post("/import-grouped", tags=["standards"])
def import_grouped(body: GroupedImportIn, request: Request, store: StandardsStore = Std) -> dict:
    """Read rules from text (or take reviewed `rules`) and file each one under its category - coding, security, architecture or testing - in the DRAFT of that
    category's standard (the technology's when `techStack` is given, else the general one; created when missing). Coding rules need a technology: without one they
    come back as `unplaced`. Nothing is published."""
    warnings: list[str] = []
    method = "reviewed"
    if body.rules is not None:
        found = [(r.category, Rule(title=r.title, description=r.description, level=r.level)) for r in body.rules]
    elif body.text and body.text.strip():
        res = _read_rules(request, body.text, body.use_ai)
        found, warnings, method = [(r.category, to_rule(r)) for r in res.rules], res.warnings, res.method
    else:
        raise ServiceError("send the text or the rules to import")
    if not found:
        raise ServiceError("; ".join(warnings) or "No rules could be read from the text.")
    out = store.import_grouped(found, body.tech_stack, replace=body.replace, by=body.by)
    return {"method": method, "warnings": warnings, "unplaced": out["unplaced"],
            "groups": [{("standardId" if k == "standard_id" else "skippedDuplicates" if k == "skipped_duplicates" else k): v for k, v in g.items()} for g in out["groups"]]}


@router.post("/{standard_id}/import/preview", response_model=ImportPreviewOut)
def preview_import(standard_id: str, body: ImportIn, request: Request, store: StandardsStore = Std):
    """Read rules from pasted text WITHOUT saving anything. With `useAi` the model structures free-form prose (costs tokens); otherwise the free parser reads bullets,
    numbering, headings, [Required] tags and must / should / may wording. `exists` marks rules whose title is already in the standard."""
    store.get(standard_id)
    cur = store.draft(standard_id) or store.latest_published(standard_id)
    have = {store._key(r.title) for r in cur.content.rules} if cur else set()
    res = _read_rules(request, body.text, body.use_ai)
    return ImportPreviewOut(rules=[ImportedRuleOut(**r.model_dump(), exists=store._key(r.title) in have) for r in res.rules], warnings=res.warnings, method=res.method)


@router.post("/{standard_id}/import", tags=["standards"])
def import_rules(standard_id: str, body: ImportIn, request: Request, store: StandardsStore = Std) -> dict:
    """Read rules from text and add them to the standard's DRAFT (opened from the latest published version if none): new titles are appended, duplicates are skipped,
    `replace` swaps all rules. Nothing is published. Returns what changed."""
    res = _read_rules(request, body.text, body.use_ai)
    if not res.rules:
        raise ServiceError("; ".join(res.warnings) or "No rules could be read from the text.")
    stats = store.import_rules(standard_id, [to_rule(r) for r in res.rules], replace=body.replace, by=body.by)
    return {**{("skippedDuplicates" if k == "skipped_duplicates" else k): v for k, v in stats.items()}, "method": res.method, "warnings": res.warnings}


@router.delete("/{standard_id}/draft/rules/{rule_id}", response_model=DetailOut)
def delete_rule(standard_id: str, rule_id: str, by: str = "ui-user", store: StandardsStore = Std):
    """Remove one rule from the draft (404 if it is not there). Publish to make it count; discard the draft to get it back."""
    store.delete_rules(standard_id, [rule_id], by=by)
    return _detail(standard_id, store)


@router.delete("/{standard_id}/draft/rules", response_model=DetailOut)
def delete_rules(standard_id: str, body: RuleIdsIn | None = None, by: str = "ui-user", store: StandardsStore = Std):
    """Remove the listed rules from the draft, or ALL rules when no body is sent."""
    store.delete_rules(standard_id, body.rule_ids if body else None, by=body.by if body else by)
    return _detail(standard_id, store)


@router.post("/{standard_id}/publish", response_model=DetailOut)
def publish(standard_id: str, body: PublishIn, store: StandardsStore = Std):
    store.publish(standard_id, body.by, change_type=body.change_type, version_notes=body.version_notes, reviewers=body.reviewers)
    return _detail(standard_id, store)
