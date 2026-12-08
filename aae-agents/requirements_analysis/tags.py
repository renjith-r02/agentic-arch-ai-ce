"""Tags (ticket labels) of the tasks an analysis creates.

Two kinds share one list of labels:

* **Auto tags** such as ``layer:ui`` / ``layer:service``, set from the layers a task touches (the analysis LLM
  names them; a keyword scan of the task text is the fallback when it gave none).
* **Custom tags** added by people, conventionally ``key:value`` (``sprint:24``, ``release:2026-12-15``).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Final

LAYER_PREFIX: Final = "layer:"
AUTO_TAG_LAYERS: Final = ("ui", "service")  # the layers that get an automatic tag
MAX_TAG_LENGTH: Final = 50

_LAYER_KEYWORDS: Final[Mapping[str, re.Pattern[str]]] = {
    "ui": re.compile(
        r"\b(ui|ux|screen|page|button|form|dialog|modal|frontend|front-end|component|react|widget|layout|menu|tab)s?\b",
        re.I,
    ),
    "service": re.compile(
        r"\b(service|api|endpoint|backend|back-end|handler|controller|business logic|repository|job|worker|rest)s?\b",
        re.I,
    ),
}


def layer_tag(layer: str) -> str:
    """The auto tag of a layer: ``ui`` -> ``layer:ui``."""
    return f"{LAYER_PREFIX}{layer}"


def detect_layers(title: str, description: str) -> list[str]:
    """Fallback when the analysis named no layer: the auto-tag layers whose keywords occur in the task text."""
    text = f"{title}. {description}"
    return [layer for layer in AUTO_TAG_LAYERS if _LAYER_KEYWORDS[layer].search(text)]


def task_layer_tags(layers: Iterable[str], title: str = "", description: str = "") -> list[str]:
    """Auto tags (``layer:ui``, ``layer:service``) of a task.

    They come from the layers the analysis named or, failing that, from the task text.
    """
    named = [layer.strip().lower() for layer in layers]
    chosen = [layer for layer in AUTO_TAG_LAYERS if layer in named] or (
        [] if any(named) else detect_layers(title, description)
    )
    return [layer_tag(layer) for layer in chosen]


def normalize_tags(tags: Iterable[str] | None) -> list[str]:
    """Trim tags, drop empty ones, cut them to `MAX_TAG_LENGTH` and remove duplicates.

    Duplicates are found case-insensitively; the first spelling and the order are kept.
    """
    seen: set[str] = set()
    out: list[str] = []
    for raw in tags or []:
        tag = " ".join(str(raw).split())[:MAX_TAG_LENGTH].strip()
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    return out
