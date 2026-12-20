"""Default standards from Markdown documents, added once when a new installation is set up.

Every `<TECHNOLOGY>_CODING_STANDARDS.md` in the folder is read with the free import parser. Its sections become rules of
that technology's coding, security, architecture and testing standards, which are published so they apply right away.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Final

from .standards import StandardsError, StandardsStore
from .standards_import import ImportedRule, parse_rules, to_rule

logger = logging.getLogger(__name__)

_SUFFIX: Final = "_CODING_STANDARDS.md"
_ACTOR: Final = "system"
_OWNER: Final = "Architecture Team"
_APPENDIX: Final = re.compile(r"^##\s+Appendix\b", re.MULTILINE)  # reference material, not rules
_NUMBER: Final = re.compile(r"^\d+(\.\d+)*\.?\s+")

# Sections about the document itself.
_NOT_RULES: Final = frozenset(
    {"enterprise python coding standards", "table of contents", "purpose, goals & scope", "requirement levels"}
)
# Sections whose words point the keyword classifier to the wrong standard.
_CATEGORIES: Final[dict[str, str]] = {
    "accessibility": "coding",
    "builds, releases and over-the-air updates": "architecture",
    "data, offline behaviour and storage": "architecture",
    "definition of done for agent-written code": "coding",
    "module docstrings": "coding",
    "navigation and deep linking": "architecture",
    "notebooks": "coding",
    "performance": "coding",
    "practices to avoid": "coding",
    "project structure": "architecture",
    "styling and the design system": "coding",
    "tooling and quality gates": "coding",
    "ui, styling and layout": "coding",
}


def technology_of(path: Path) -> str:
    """The technology a document is for, from its name: REACT_NATIVE_CODING_STANDARDS.md is "React Native"."""
    return path.name.removesuffix(_SUFFIX).replace("_", " ").title()


def read_document(text: str) -> list[ImportedRule]:
    """The rules of a standards document, each with the category of the standard it belongs to."""
    appendix = _APPENDIX.search(text)
    rules: list[ImportedRule] = []
    for rule in parse_rules(text[: appendix.start()] if appendix else text).rules:
        section = _NUMBER.sub("", rule.title).lower()
        if section not in _NOT_RULES:
            rules.append(rule.model_copy(update={"category": _CATEGORIES.get(section, rule.category)}))
    return rules


def add_default_documents(store: StandardsStore, folder: Path) -> list[str]:
    """Add the documents in `folder` to the standards and publish them.

    A document that cannot be used is logged and skipped: it must not keep the platform from starting.

    Returns:
        The ids of the standards that were published.
    """
    published: list[str] = []
    for path in sorted(folder.glob(f"*{_SUFFIX}")):
        try:
            published += _add_document(store, path)
        except (OSError, ValueError, StandardsError) as exc:
            logger.warning("default standards not added from %s: %s", path.name, exc)
    if not published:
        logger.warning("no default standards documents were added from %s", folder)
    return published


def _add_document(store: StandardsStore, path: Path) -> list[str]:
    technology = technology_of(path)
    rules = read_document(path.read_text(encoding="utf-8"))
    groups = store.import_grouped([(r.category, to_rule(r)) for r in rules], technology, by=_ACTOR)["groups"]
    published: list[str] = []
    for group in groups:
        standard_id: str = group["standard_id"]
        draft = store.draft(standard_id)
        if draft is None or not group["added"]:
            continue
        content = draft.content
        content.metadata.owner = content.metadata.owner or _OWNER
        content.metadata.applies_to = content.metadata.applies_to or f"All {technology} code"
        store.save_draft(standard_id, content, version_notes=f"Added from {path.name}", by=_ACTOR)
        store.publish(standard_id, by=_ACTOR)
        published.append(standard_id)
    return published
