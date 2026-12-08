"""Qdrant-backed store for analysis runs and human priority adjustments."""
from __future__ import annotations

import uuid
from typing import Sequence

from qdrant_client import QdrantClient, models as qm

from ..config import settings
from ..embeddings import Embedder, default_embedder
from ..knowledge_store import check_collection_dim, make_client
from .models import LEVEL_ORDER, STATUSES, AnalysisRun, BusinessRequirement, Level, PriorityChange, StatusChange, now

_NS = uuid.UUID("0b0c5f60-5d57-4a89-8c4c-6e6d4a1d2f10")


def _pid(*parts: str) -> str:
    return str(uuid.uuid5(_NS, "|".join(parts)))


class ResultStore:
    """Payload layout: kind='run' (one per run, holds the run envelope) or kind='req' (one per
    requirement, embedded so similar requirements can be found)."""

    def __init__(self, client: QdrantClient | None = None, embedder: Embedder | None = None,
                 collection: str | None = None):
        self.client = client or make_client()
        self._embedder = embedder
        self.collection = collection or settings.analysis_collection

    @property
    def embedder(self) -> Embedder:
        if self._embedder is None:
            self._embedder = default_embedder()
        return self._embedder

    def ensure_collection(self) -> None:
        if self.client.collection_exists(self.collection):
            check_collection_dim(self.client, self.collection, self.embedder.dim)
        else:
            self.client.create_collection(
                self.collection, vectors_config=qm.VectorParams(size=self.embedder.dim, distance=qm.Distance.COSINE))
            for f in ("kind", "run_id", "id", "project_id"):
                self.client.create_payload_index(self.collection, f, "keyword")

    # ---- write ----------------------------------------------------------------------
    def save_run(self, run: AnalysisRun) -> None:
        self.ensure_collection()
        env = run.model_dump(mode="json", exclude={"requirements"})
        unit = [1.0] + [0.0] * (self.embedder.dim - 1)
        pts = [qm.PointStruct(id=_pid("run", run.run_id), vector=unit,
                              payload={"kind": "run", "run_id": run.run_id, "requirement_count": len(run.requirements), "requirement_order": [r.id for r in run.requirements], **env})]
        subs = run.requirements
        vecs = self.embedder.embed([f"{s.title}. {s.statement or s.description}" for s in subs]) if subs else []
        for s, v in zip(subs, vecs):
            pts.append(qm.PointStruct(id=_pid("req", run.run_id, s.id), vector=v,
                                      payload={"kind": "req", **s.model_dump(mode="json")}))
        self.client.upsert(self.collection, points=pts)

    def _write_req(self, s: BusinessRequirement) -> None:
        self.client.set_payload(self.collection, payload={"kind": "req", **s.model_dump(mode="json")},
                                points=[_pid("req", s.run_id, s.id)])

    def delete_project(self, project_id: str) -> int:
        """Remove every run and requirement of a project from Qdrant. Returns the number of runs."""
        if not self.client.collection_exists(self.collection):
            return 0
        run_ids = [r["run_id"] for r in self.list_runs(project_id)]
        if run_ids:  # the requirement points carry the run id, not the project id
            self.client.delete(self.collection, points_selector=qm.FilterSelector(filter=qm.Filter(must=[qm.FieldCondition(key="run_id", match=qm.MatchAny(any=run_ids))])))
        self.client.delete(self.collection, points_selector=qm.FilterSelector(filter=qm.Filter(must=[qm.FieldCondition(key="project_id", match=qm.MatchValue(value=project_id))])))
        return len(run_ids)

    # ---- read -----------------------------------------------------------------------
    def _scroll(self, flt: qm.Filter) -> list[dict]:
        out, offset = [], None
        while True:
            pts, offset = self.client.scroll(self.collection, scroll_filter=flt, limit=256, offset=offset,
                                             with_payload=True)
            out += [p.payload for p in pts]
            if offset is None:
                return out

    def list_runs(self, project_id: str | None = None) -> list[dict]:
        if not self.client.collection_exists(self.collection):
            return []
        must = [qm.FieldCondition(key="kind", match=qm.MatchValue(value="run"))]
        if project_id is not None:
            must.append(qm.FieldCondition(key="project_id", match=qm.MatchValue(value=project_id)))
        runs = self._scroll(qm.Filter(must=must))
        return sorted(runs, key=lambda r: r["created_at"], reverse=True)

    def load_run(self, run_id: str, project_id: str | None = None) -> AnalysisRun:
        run_id = self.resolve_run_id(run_id, project_id)
        env = self._scroll(qm.Filter(must=[qm.FieldCondition(key="kind", match=qm.MatchValue(value="run")),
                                            qm.FieldCondition(key="run_id", match=qm.MatchValue(value=run_id))]))
        if not env:
            raise KeyError(f"unknown run {run_id}")
        reqs = self._scroll(qm.Filter(must=[qm.FieldCondition(key="kind", match=qm.MatchValue(value="req")),
                                             qm.FieldCondition(key="run_id", match=qm.MatchValue(value=run_id))]))
        if project_id is not None and env[0].get("project_id") != project_id:
            raise KeyError(f"run {run_id} does not belong to project {project_id}")
        data = {k: v for k, v in env[0].items() if k not in ("kind",)}
        order = {rid: n for n, rid in enumerate(env[0].get("requirement_order", []))}  # the points come back in no particular order
        data["requirements"] = sorted((BusinessRequirement.model_validate({k: v for k, v in s.items() if k != "kind"}) for s in reqs), key=lambda r: order.get(r.id, len(order)))
        return AnalysisRun.model_validate(data)

    def resolve_run_id(self, run_id: str, project_id: str | None = None) -> str:
        if run_id in ("latest", ""):
            runs = self.list_runs(project_id)
            if not runs:
                raise KeyError("no analysis runs stored yet")
            return runs[0]["run_id"]
        return run_id

    # ---- human adjustment -----------------------------------------------------------
    def adjust(self, run_id: str, req_id: str, *, project_id: str | None = None, priority: Level | None = None, rank: int | None = None,
               note: str = "", by: str = "human", clear: bool = False) -> BusinessRequirement:
        """Override the agent's priority and/or position. `clear=True` reverts to the agent's judgement."""
        run = self.load_run(run_id, project_id)
        sub = next((s for s in run.requirements if s.id == req_id), None)
        if sub is None:
            raise KeyError(f"unknown requirement {req_id} in run {run.run_id}")
        if clear:
            sub.human_priority = sub.human_rank = None
        else:
            if priority is None and rank is None:
                raise ValueError("give a priority and/or a rank (or clear=True)")
            if priority is not None:
                if priority not in LEVEL_ORDER:
                    raise ValueError(f"priority must be one of {list(LEVEL_ORDER)}")
                sub.human_priority = priority
            if rank is not None:
                if rank < 1:
                    raise ValueError("rank must be >= 1")
                sub.human_rank = rank
        sub.history.append(PriorityChange(at=now(), by=by, priority=None if clear else sub.human_priority,
                                          rank=None if clear else sub.human_rank,
                                          note=("reverted to agent judgement. " if clear else "") + note))
        self._write_req(sub)
        return sub

    def set_status(self, run_id: str, req_id: str, status: str, *, project_id: str | None = None, note: str = "", by: str = "human") -> BusinessRequirement:
        """Move a requirement to a lifecycle status (any status to any other; every change is kept in its status history)."""
        if status not in STATUSES:
            raise ValueError(f"status must be one of {list(STATUSES)}")
        run = self.load_run(run_id, project_id)
        sub = next((s for s in run.requirements if s.id == req_id), None)
        if sub is None:
            raise KeyError(f"unknown requirement {req_id} in run {run.run_id}")
        if sub.status != status:
            sub.status_history.append(StatusChange(at=now(), by=by, previous=sub.status, status=status, note=note.strip()))
            sub.status, sub.status_updated_at, sub.status_updated_by = status, now(), by
            self._write_req(sub)
        return sub

    def set_assignee(self, run_id: str, req_id: str, assignee: str | None, assignee_type: str | None, *, project_id: str | None = None) -> BusinessRequirement:
        """Assign a requirement to a person or an agent (None clears it)."""
        run = self.load_run(run_id, project_id)
        sub = next((s for s in run.requirements if s.id == req_id), None)
        if sub is None:
            raise KeyError(f"unknown requirement {req_id} in run {run.run_id}")
        sub.assignee, sub.assignee_type = assignee, assignee_type  # type: ignore[assignment] -- validated by the caller
        self._write_req(sub)
        return sub

    def similar_requirements(self, project_id: str, text: str, limit: int = 8, exclude: set[str] | None = None) -> list[dict]:
        """Requirements of the project's current backlog (latest run) most similar to `text`, from the Qdrant requirements index."""
        runs = self.list_runs(project_id)
        if not runs:
            return []
        vec = self.embedder.embed([text[:4000]])[0]
        flt = qm.Filter(must=[qm.FieldCondition(key="kind", match=qm.MatchValue(value="req")),
                              qm.FieldCondition(key="run_id", match=qm.MatchValue(value=runs[0]["run_id"]))])
        pts = self.client.query_points(self.collection, query=vec, limit=limit + len(exclude or ()), query_filter=flt, with_payload=True).points
        pts = [p for p in pts if p.payload.get("id") not in (exclude or set())][:limit]
        keep = ("id", "external_id", "title", "statement", "module", "sub_module", "moscow", "impact")
        return [{**{k: p.payload.get(k) for k in keep}, "priority": p.payload.get("human_priority") or p.payload.get("llm_priority"),
                 "score": round(p.score, 4)} for p in pts]

    def _current_req_filter(self, project_id: str) -> qm.Filter | None:
        runs = self.list_runs(project_id)
        if not runs:
            return None
        return qm.Filter(must=[qm.FieldCondition(key="kind", match=qm.MatchValue(value="req")), qm.FieldCondition(key="run_id", match=qm.MatchValue(value=runs[0]["run_id"]))])

    def similar_by_vector(self, project_id: str, vector: list[float], limit: int = 8, min_score: float = 0.0) -> list[dict]:
        """Requirements of the project's current backlog closest to a ready vector (e.g. the purpose vector of a class)."""
        flt = self._current_req_filter(project_id)
        if flt is None or not self.client.collection_exists(self.collection):
            return []
        pts = self.client.query_points(self.collection, query=vector, limit=limit, query_filter=flt, with_payload=True).points
        keep = ("id", "external_id", "title", "statement", "module", "sub_module", "moscow", "impact")
        return [{**{k: p.payload.get(k) for k in keep}, "priority": p.payload.get("human_priority") or p.payload.get("llm_priority"), "score": round(p.score, 4)}
                for p in pts if p.score >= min_score]

    def backlog_vectors(self, project_id: str) -> list[tuple[dict, list[float]]]:
        """(payload, stored embedding) of every requirement of the project's current backlog."""
        flt = self._current_req_filter(project_id)
        if flt is None:
            return []
        out, offset = [], None
        while True:
            pts, offset = self.client.scroll(self.collection, scroll_filter=flt, limit=256, offset=offset, with_payload=True, with_vectors=True)
            out += [(p.payload, list(p.vector)) for p in pts]  # type: ignore[arg-type]
            if offset is None:
                return out

    def vector_of(self, run_id: str, req_id: str) -> list[float] | None:
        """The stored embedding of one requirement (no re-embedding)."""
        got = self.client.retrieve(self.collection, ids=[_pid("req", run_id, req_id)], with_vectors=True)
        return list(got[0].vector) if got else None  # type: ignore[arg-type]

    def find_similar(self, text: str, limit: int = 5) -> list[dict]:
        vec = self.embedder.embed([text])[0]
        flt = qm.Filter(must=[qm.FieldCondition(key="kind", match=qm.MatchValue(value="req"))])
        return [{**p.payload, "score": p.score} for p in
                self.client.query_points(self.collection, query=vec, limit=limit, query_filter=flt,
                                         with_payload=True).points]
