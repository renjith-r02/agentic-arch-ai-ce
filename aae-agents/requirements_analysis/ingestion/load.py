"""Load the knowledge base (the bundled ``ra_knowledge_base.md`` and testing reference, or another file in the same format) into Qdrant."""
from __future__ import annotations

from pathlib import Path

from ..config import settings
from .markdown_kb import load_markdown


def ingest_knowledge(store=None, *, recreate: bool = False, file: Path | None = None) -> dict:
    """Embed the chunks locally and store them in the knowledge collection. Returns {indexed, total, collection}."""
    from ..knowledge_store import KnowledgeStore
    from ..test_analysis.knowledge import load_reference

    chunks = load_markdown(file or settings.knowledge_file)
    if file is None:
        chunks += load_reference()  # the testing reference of the test analysis agent
    store = store or KnowledgeStore()
    store.ensure_collection(recreate=recreate)
    n = store.upsert(chunks)
    return {"indexed": n, "total": store.count(), "collection": store.collection}
