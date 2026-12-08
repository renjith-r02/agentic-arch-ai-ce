"""Semantic index of a project's code in Qdrant (functions, classes, endpoints, docs, stack assets).
Built from the FalkorDB graph (`source` of every function/class) plus Markdown files on disk; searched by the impact analysis."""
from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Sequence

from qdrant_client import QdrantClient, models as qm

from ..config import settings
from ..embeddings import Embedder
from .store import Repository

_NS = uuid.UUID("5d0e8a3a-5a6e-4d52-9d0e-7a0f2f6c1b11")
MAX_TEXT = 1600  # characters embedded / kept per chunk
DOC_CHUNK = 1200


def _pid(*parts) -> str:
    return str(uuid.uuid5(_NS, "|".join(str(p) for p in parts)))


def _rel(repo_path: str, path: str) -> str:
    return path[len(repo_path):].lstrip("/") if path and path.startswith(repo_path) else (path or "")


def _asset_text(u: dict) -> tuple[str, str, str]:
    """(name, path, text) for a stack asset node."""
    p = u["props"]
    label = u["label"]
    if label == "AaeEndpoint":
        return f"{p.get('method')} {p.get('route')}", p.get("path", ""), f"HTTP endpoint {p.get('method')} {p.get('route')} handled by {p.get('handler')} ({p.get('framework', '')})"
    if label == "AaeDockerfile":
        return p.get("name", "Dockerfile"), p.get("path", ""), (f"Dockerfile {p.get('name')}: base images {p.get('base_images')}, exposes {p.get('exposed_ports')}, "
                                                              f"user {p.get('user') or 'root'}, healthcheck {p.get('has_healthcheck')}")
    if label == "AaeComposeService":
        return p.get("name", ""), p.get("path", ""), f"Compose service {p.get('name')} image {p.get('image')} ports {p.get('ports')} env keys {p.get('env_keys')}"
    if label == "AaeScript":
        return p.get("name", ""), p.get("path", ""), f"Shell script {p.get('name')} functions {p.get('functions')} strict={p.get('strict_mode')} sudo={p.get('uses_sudo')}"
    if label == "AaeSpringConfig":
        return p.get("name", ""), p.get("path", ""), f"Spring configuration {p.get('name')} profile {p.get('profile')} keys {', '.join((p.get('keys') or [])[:60])}"
    return p.get("name", ""), p.get("path", ""), f"Build file {p.get('name')} ({p.get('tool')}) artifact {p.get('artifact', '')} frameworks {p.get('frameworks', '')}"


def _markdown_chunks(text: str) -> list[str]:
    """Split Markdown into ~DOC_CHUNK character chunks at headings/paragraphs."""
    parts, cur = [], ""
    for block in re.split(r"\n(?=#{1,4} )|\n\n", text):
        if cur and (len(cur) + len(block) > DOC_CHUNK or (block.startswith("#") and len(cur) > 400)):
            parts.append(cur.strip())
            cur = ""
        cur += block + "\n\n"
    if cur.strip():
        parts.append(cur.strip())
    return [p for p in parts if len(p) > 40]


class CodeIndex:
    def __init__(self, client: QdrantClient, embedder: Embedder, collection: str | None = None):
        self.client, self.embedder = client, embedder
        self.collection = collection or settings.code_collection

    def ensure_collection(self) -> None:
        if self.client.collection_exists(self.collection):
            from ..knowledge_store import check_collection_dim

            check_collection_dim(self.client, self.collection, self.embedder.dim)
        else:
            self.client.create_collection(self.collection, vectors_config=qm.VectorParams(size=self.embedder.dim, distance=qm.Distance.COSINE))
            for f in ("project_id", "repository_id", "kind"):
                self.client.create_payload_index(self.collection, f, "keyword")

    def count(self, project_id: str, repository_id: str | None = None) -> int:
        if not self.client.collection_exists(self.collection):
            return 0
        return self.client.count(self.collection, exact=True, count_filter=self._filter(project_id, repository_id)).count

    @staticmethod
    def _filter(project_id: str, repository_id: str | None = None, kinds: Sequence[str] | None = None) -> qm.Filter:
        must = [qm.FieldCondition(key="project_id", match=qm.MatchValue(value=project_id))]
        if repository_id:
            must.append(qm.FieldCondition(key="repository_id", match=qm.MatchValue(value=repository_id)))
        if kinds:
            must.append(qm.FieldCondition(key="kind", match=qm.MatchAny(any=list(kinds))))
        return qm.Filter(must=must)

    def delete_repository(self, project_id: str, repository_id: str) -> None:
        if self.client.collection_exists(self.collection):
            self.client.delete(self.collection, points_selector=qm.FilterSelector(filter=self._filter(project_id, repository_id)))

    def delete_project(self, project_id: str) -> None:
        if self.client.collection_exists(self.collection):
            self.client.delete(self.collection, points_selector=qm.FilterSelector(filter=self._filter(project_id)))

    def build_items(self, repo: Repository, units: list[dict]) -> list[dict]:
        items: list[dict] = []
        for u in units:
            if u["kind"] in ("function", "class"):
                src = (u["source"] or "")[:MAX_TEXT]
                doc = f"\n{u['doc']}" if u.get("doc") else ""
                items.append({"kind": u["kind"], "name": u["name"], "path": u["path"], "line": u.get("line"), "end_line": u.get("end_line"),
                              "text": f"{u['kind']} {u['name']} in {_rel(repo.path, u['path'])}{doc}\n{src}"})
            else:
                name, path, text = _asset_text(u)
                items.append({"kind": u["kind"], "name": name, "path": path, "line": None, "end_line": None, "text": text[:MAX_TEXT]})
        if repo.index_markdown:  # documentation lives on disk, not in the graph's code nodes
            root = Path(repo.path)
            for f in sorted(root.rglob("*.md"))[:300] if root.is_dir() else []:
                if any(part in {"node_modules", ".venv", "venv", ".git", "dist", "build", "target"} for part in f.parts):
                    continue
                try:
                    content = f.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                for i, chunk in enumerate(_markdown_chunks(content)):
                    items.append({"kind": "doc", "name": f"{f.name} #{i + 1}", "path": str(f), "line": None, "end_line": None, "text": f"Documentation {_rel(repo.path, str(f))}\n{chunk}"[:MAX_TEXT]})
        return items

    def index_repository(self, repo: Repository, units: list[dict], batch: int = 24) -> int:
        """Replace the repository's points. Returns the number of chunks indexed."""
        self.ensure_collection()
        self.delete_repository(repo.project_id, repo.id)
        items = self.build_items(repo, units)
        for i in range(0, len(items), batch):
            part = items[i:i + batch]
            vecs = self.embedder.embed([it["text"] for it in part])
            self.client.upsert(self.collection, points=[
                qm.PointStruct(id=_pid(repo.id, it["kind"], it["path"], it["name"], it.get("line")), vector=v, payload={
                    "project_id": repo.project_id, "repository_id": repo.id, "repository": repo.name, "kind": it["kind"], "name": it["name"],
                    "path": _rel(repo.path, it["path"]), "abs_path": it["path"], "line": it.get("line"), "end_line": it.get("end_line"), "text": it["text"]})
                for it, v in zip(part, vecs)])
        return len(items)

    def search(self, project_id: str, query: str, *, limit: int = 12, kinds: Sequence[str] | None = None, repository_id: str | None = None,
               min_score: float = 0.0) -> list[dict]:
        if not self.client.collection_exists(self.collection):
            return []
        vec = self.embedder.embed([query[:4000]])[0]
        res = self.client.query_points(self.collection, query=vec, limit=limit, with_payload=True,
                                       query_filter=self._filter(project_id, repository_id, kinds)).points
        return [{**p.payload, "score": round(p.score, 4)} for p in res if p.score >= min_score]
