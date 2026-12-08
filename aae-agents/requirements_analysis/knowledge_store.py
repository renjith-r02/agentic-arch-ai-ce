"""Qdrant-backed knowledge base of chunked BA reference material."""
from __future__ import annotations

import atexit
import threading
import uuid
from typing import Sequence

from qdrant_client import QdrantClient, models as qm

from .config import settings
from .embeddings import Embedder, default_embedder
from .ingestion.models import Chunk

_NS = uuid.UUID("6f1d5a0e-3b0a-4c43-9d57-8d1f0a9e51aa")
PRIORITY_RANK = {"high": 3, "medium": 2, "low": 1}


def point_id(chunk_id: str) -> str:
    return str(uuid.uuid5(_NS, chunk_id))


class EmbeddingMismatch(RuntimeError):
    pass


def check_collection_dim(client: QdrantClient, collection: str, dim: int) -> None:
    """An existing collection keeps the vector size it was created with: refuse to mix in vectors of another embedding model."""
    vectors = client.get_collection(collection).config.params.vectors
    size = vectors.size if hasattr(vectors, "size") else next(iter(vectors.values())).size
    if size != dim:
        raise EmbeddingMismatch(f"Qdrant collection '{collection}' holds {size}-dimensional vectors but the current embedding model produces {dim}. "
                                "Re-index (delete the collection and re-run the analysis / repository scans) or switch the embedding model back in Settings.")


class QdrantLocked(RuntimeError):
    """The embedded Qdrant folder is open in another process (usually the running `aae start` server)."""


_EMBEDDED: dict[str, QdrantClient] = {}
_EMBEDDED_LOCK = threading.Lock()


@atexit.register
def _close_embedded() -> None:
    """Close the embedded store while Python is still fully alive (flushes it and releases the folder lock)."""
    for client in _EMBEDDED.values():
        try:
            client.close()
        except Exception:
            pass
    _EMBEDDED.clear()


def make_client(url: str | None = None) -> QdrantClient:
    """``:memory:`` (tests), a Qdrant server when RA_QDRANT_URL is set, else the embedded Qdrant in RA_QDRANT_PATH (no server needed).
    The embedded store can be opened by one process only, so every caller in this process shares one client."""
    url = url or settings.qdrant_url
    if url == ":memory:":
        return QdrantClient(":memory:")
    if url:
        return QdrantClient(url=url)
    path = str(settings.qdrant_path)
    with _EMBEDDED_LOCK:
        if path not in _EMBEDDED:
            settings.qdrant_path.mkdir(parents=True, exist_ok=True)
            try:
                _EMBEDDED[path] = QdrantClient(path=path)
            except RuntimeError as e:
                if "already accessed" in str(e):
                    raise QdrantLocked(f"The local Qdrant store {path} is in use by another process (is `aae start` running?). "
                                       "Run the command through the server, or stop it first with `aae stop`.") from e
                raise
        return _EMBEDDED[path]


def embedding_text(c: Chunk) -> str:
    m = c.metadata
    return f"{c.section_title}\nTechnique: {m.technique}\nOperations: {', '.join(m.operation)}\n\n{c.text}"


class KnowledgeStore:
    def __init__(self, client: QdrantClient | None = None, embedder: Embedder | None = None,
                 collection: str | None = None):
        self.client = client or make_client()
        self._embedder = embedder
        self.collection = collection or settings.knowledge_collection

    @property
    def embedder(self) -> Embedder:
        if self._embedder is None:
            self._embedder = default_embedder()
        return self._embedder

    def ensure_collection(self, recreate: bool = False) -> None:
        exists = self.client.collection_exists(self.collection)
        if exists and recreate:
            self.client.delete_collection(self.collection)
            exists = False
        if exists:
            check_collection_dim(self.client, self.collection, self.embedder.dim)
        else:
            self.client.create_collection(
                self.collection,
                vectors_config=qm.VectorParams(size=self.embedder.dim, distance=qm.Distance.COSINE))
            for field, schema in [("source", "keyword"), ("operation", "keyword"), ("priority_for_agent", "keyword"),
                                  ("is_parent", "bool"), ("decomposition_level", "keyword"),
                                  ("supports_token_effort", "bool"), ("chunk_id", "keyword")]:
                self.client.create_payload_index(self.collection, field, schema)

    def upsert(self, chunks: Sequence[Chunk], batch: int = 16) -> int:
        for i in range(0, len(chunks), batch):
            part = chunks[i:i + batch]
            vecs = self.embedder.embed([embedding_text(c) for c in part])
            self.client.upsert(self.collection, points=[
                qm.PointStruct(id=point_id(c.chunk_id), vector=v, payload=self._payload(c))
                for c, v in zip(part, vecs)])
        return len(chunks)

    @staticmethod
    def _payload(c: Chunk) -> dict:
        md = c.metadata.model_dump(mode="json")
        return {"chunk_id": c.chunk_id, "source": c.source, "section_title": c.section_title,
                "text": c.text, **md}

    def count(self) -> int:
        return self.client.count(self.collection, exact=True).count

    def search(self, query: str, *, operations: Sequence[str] | None = None, sources: Sequence[str] | None = None,
               min_priority: str | None = None, limit: int = 5, include_parents: bool = False,
               with_parent_text: bool = False) -> list[dict]:
        must: list[qm.Condition] = []
        if operations:
            must.append(qm.FieldCondition(key="operation", match=qm.MatchAny(any=list(operations))))
        if sources:
            must.append(qm.FieldCondition(key="source", match=qm.MatchAny(any=list(sources))))
        if min_priority:
            ok = [p for p, r in PRIORITY_RANK.items() if r >= PRIORITY_RANK[min_priority]]
            must.append(qm.FieldCondition(key="priority_for_agent", match=qm.MatchAny(any=ok)))
        if not include_parents:
            must.append(qm.FieldCondition(key="is_parent", match=qm.MatchValue(value=False)))
        vec = self.embedder.embed([query])[0]
        res = self.client.query_points(self.collection, query=vec, limit=limit, with_payload=True,
                                       query_filter=qm.Filter(must=must) if must else None).points
        hits = [{**p.payload, "score": p.score} for p in res]
        if with_parent_text:
            for h in hits:
                if h.get("parent_id"):
                    got = self.client.retrieve(self.collection, [point_id(h["parent_id"])], with_payload=True)
                    h["parent_text"] = got[0].payload["text"] if got else None
        return hits
