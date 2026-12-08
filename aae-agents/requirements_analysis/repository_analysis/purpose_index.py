"""Qdrant index of class purposes: one vector per class, the embedding of its purpose description (see `purpose.py`).

It uses the same embedder as the requirements index (the local jina model by default: no API cost), so a requirement and a class live in one vector space and can be
matched directly. Re-scans only embed classes that are new or whose description changed; a purpose refined by the LLM is kept while the class source is unchanged."""
from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Callable, Sequence

from qdrant_client import QdrantClient, models as qm

from ..config import settings
from ..embeddings import Embedder
from ..knowledge_store import check_collection_dim
from ..repos.code_index import _rel
from ..repos.store import Repository
from ..agent.models import now
from .purpose import ClassPurpose, describe_classes

if TYPE_CHECKING:
    import numpy as np

_NS = uuid.UUID("7c1d6e52-3b0a-4f55-9d7e-2a5b8c4f1e09")
BATCH = 64


def _pid(repo_id: str, path: str, name: str) -> str:
    return str(uuid.uuid5(_NS, f"{repo_id}|{path}|{name}"))


class ClassPurposeIndex:
    def __init__(self, client: QdrantClient, embedder: Embedder, collection: str | None = None):
        self.client, self.embedder = client, embedder
        self.collection = collection or settings.class_purpose_collection

    # ---- collection ----------------------------------------------------------------------------------
    def ensure_collection(self) -> None:
        if self.client.collection_exists(self.collection):
            check_collection_dim(self.client, self.collection, self.embedder.dim)
            return
        self.client.create_collection(self.collection, vectors_config=qm.VectorParams(size=self.embedder.dim, distance=qm.Distance.COSINE))
        for f in ("project_id", "repository_id", "category", "name"):
            self.client.create_payload_index(self.collection, f, "keyword")

    @staticmethod
    def _filter(project_id: str, repository_id: str | None = None, category: str | None = None, name: str | None = None) -> qm.Filter:
        must = [qm.FieldCondition(key="project_id", match=qm.MatchValue(value=project_id))]
        for key, val in (("repository_id", repository_id), ("category", category), ("name", name)):
            if val:
                must.append(qm.FieldCondition(key=key, match=qm.MatchValue(value=val)))
        return qm.Filter(must=must)

    def _scroll(self, flt: qm.Filter, vectors: bool = False) -> list:
        if not self.client.collection_exists(self.collection):
            return []
        out, offset = [], None
        while True:
            pts, offset = self.client.scroll(self.collection, scroll_filter=flt, limit=256, offset=offset, with_payload=True, with_vectors=vectors)
            out += pts
            if offset is None:
                return out

    def count(self, project_id: str, repository_id: str | None = None) -> int:
        if not self.client.collection_exists(self.collection):
            return 0
        return self.client.count(self.collection, exact=True, count_filter=self._filter(project_id, repository_id)).count

    # ---- write ---------------------------------------------------------------------------------------
    def index_units(self, repo: Repository, units: list[dict], log: Callable[[str], None] = lambda _: None) -> dict:
        """Describe the classes of a scanned repository by purpose and store their embeddings. -> {classes, embedded, unchanged, removed}."""
        return self.upsert(repo, describe_classes(units, repo.path), log)

    def upsert(self, repo: Repository, purposes: Sequence[ClassPurpose], log: Callable[[str], None] = lambda _: None, *, replace: bool = True) -> dict:
        """Store purposes. Only new / changed descriptions are embedded. `replace` also removes classes that are no longer in `purposes` (a full rescan)."""
        self.ensure_collection()
        existing = {str(p.id): p.payload for p in self._scroll(self._filter(repo.project_id, repo.id))}
        todo: list[tuple[str, ClassPurpose]] = []
        moved: list[tuple[str, ClassPurpose]] = []
        seen: set[str] = set()
        for p in purposes:
            pid = _pid(repo.id, _rel(repo.path, p.path), p.name)
            seen.add(pid)
            ex = existing.get(pid)
            if ex and ex.get("refined") and not p.refined and ex.get("source_hash") == p.source_hash:
                moved.append((pid, p))  # keep the LLM's description while the class source is unchanged
            elif ex and ex.get("purpose_hash") == p.purpose_hash and bool(ex.get("refined")) == p.refined:
                moved.append((pid, p))
            else:
                todo.append((pid, p))
        for i in range(0, len(todo), BATCH):
            part = todo[i:i + BATCH]
            vecs = self.embedder.embed([p.text for _, p in part])
            self.client.upsert(self.collection, points=[qm.PointStruct(id=pid, vector=v, payload=self._payload(repo, p)) for (pid, p), v in zip(part, vecs)])
        for pid, p in moved:  # same description: only the position may have changed
            ex = existing[pid]
            if (ex.get("line"), ex.get("end_line"), ex.get("abs_path")) != (p.line, p.end_line, p.path):
                self.client.set_payload(self.collection, payload={"line": p.line, "end_line": p.end_line, "abs_path": p.path, "path": _rel(repo.path, p.path)}, points=[pid])
        removed = [pid for pid in existing if pid not in seen] if replace else []
        if removed:
            self.client.delete(self.collection, points_selector=qm.PointIdsList(points=removed))
        stats = {"classes": len(purposes), "embedded": len(todo), "unchanged": len(moved), "removed": len(removed), "collection": self.collection}
        log(f"class purposes: {stats['classes']} classes, {stats['embedded']} embedded, {stats['unchanged']} unchanged, {stats['removed']} removed")
        return stats

    def _payload(self, repo: Repository, p: ClassPurpose) -> dict:
        return {"project_id": repo.project_id, "repository_id": repo.id, "repository": repo.name, "name": p.name, "path": _rel(repo.path, p.path), "abs_path": p.path,
                "line": p.line, "end_line": p.end_line, "lang": p.lang, "category": p.category, "summary": p.summary, "text": p.text, "methods": p.methods,
                "purpose_hash": p.purpose_hash, "source_hash": p.source_hash, "refined": p.refined, "indexed_at": now()}

    def delete_repository(self, project_id: str, repository_id: str) -> None:
        if self.client.collection_exists(self.collection):
            self.client.delete(self.collection, points_selector=qm.FilterSelector(filter=self._filter(project_id, repository_id)))

    def delete_project(self, project_id: str) -> None:
        if self.client.collection_exists(self.collection):
            self.client.delete(self.collection, points_selector=qm.FilterSelector(filter=self._filter(project_id)))

    # ---- read ----------------------------------------------------------------------------------------
    def search(self, project_id: str, text: str | None = None, *, vector: Sequence[float] | None = None, limit: int = 10, min_score: float = 0.0,
               category: str | None = None, repository_id: str | None = None) -> list[dict]:
        """Classes whose purpose is closest to a text (embedded here) or to a ready vector (e.g. a stored requirement vector)."""
        if not self.client.collection_exists(self.collection):
            return []
        vec = list(vector) if vector is not None else self.embedder.embed([(text or "")[:4000]])[0]
        pts = self.client.query_points(self.collection, query=vec, limit=limit, with_payload=True, query_filter=self._filter(project_id, repository_id, category)).points
        return [{**self._public(p.payload), "score": round(p.score, 4)} for p in pts if p.score >= min_score]

    @staticmethod
    def _public(payload: dict) -> dict:
        return {k: v for k, v in payload.items() if k not in ("text", "purpose_hash", "source_hash", "indexed_at")}

    def list_classes(self, project_id: str, *, repository_id: str | None = None, category: str | None = None, q: str = "", limit: int = 200) -> list[dict]:
        rows = [self._public(p.payload) for p in self._scroll(self._filter(project_id, repository_id, category))]
        term = q.strip().lower()
        if term:
            rows = [r for r in rows if term in f"{r['name']} {r['path']} {r['summary']}".lower()]
        return sorted(rows, key=lambda r: (r["category"], r["name"].lower()))[:limit]

    def categories(self, project_id: str, repository_id: str | None = None) -> dict[str, int]:
        out: dict[str, int] = {}
        for p in self._scroll(self._filter(project_id, repository_id)):
            out[p.payload["category"]] = out.get(p.payload["category"], 0) + 1
        return dict(sorted(out.items(), key=lambda kv: -kv[1]))

    def matrix(self, project_id: str, *, exclude_categories: Sequence[str] = ("test",)) -> tuple[list[dict], "np.ndarray"]:
        """(classes, unit-length purpose vectors) of a project, for exact local similarity (matching, relevance scoring). Tests are left out by default."""
        import numpy as np

        pts = [p for p in self._scroll(self._filter(project_id), vectors=True) if p.payload.get("category") not in exclude_categories]
        if not pts:
            return [], np.zeros((0, self.embedder.dim))
        m = np.array([p.vector for p in pts], dtype=float)
        return [self._public(p.payload) for p in pts], m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-12)

    def get(self, project_id: str, name: str, path: str | None = None) -> tuple[dict, list[float]] | None:
        """One class with its stored purpose vector (by name, optionally narrowed by its path relative to the repository)."""
        for p in self._scroll(self._filter(project_id, name=name), vectors=True):
            if path is None or p.payload.get("path") == path or p.payload.get("abs_path") == path:
                return self._public(p.payload), list(p.vector)  # type: ignore[arg-type]
        return None
