"""Match requirements and classes through their embeddings.

Requirements are embedded (title + statement) in the requirements index and classes by purpose in the class-purpose index, both with the same model, so the cosine
similarity between a requirement and a class's purpose says how closely the class serves the requirement. This works both ways: the classes behind a requirement,
the requirements a class serves, and the whole traceability matrix with its gaps (requirements no class matches).

A small embedding model scores *everything* high (jina v2 small: 0.77-0.88 for unrelated and related pairs alike), so a raw cosine cannot tell a match from noise.
Each match therefore also carries its **relevance**: how many standard deviations its similarity lies above the requirement's similarity to all the project's classes
(and, the other way round, a class's similarity to all requirements). Relevance is only defined with at least MIN_POPULATION candidates; for tiny projects the raw
cosine against `min_score` decides. On a real project, relevance >= 3 marks a good match and >= 4 a strong one."""
from __future__ import annotations

import numpy as np

from ..agent.models import AnalysisRun
from ..agent.result_store import ResultStore
from .purpose_index import ClassPurposeIndex

DEFAULT_MIN_RELEVANCE = 3.0
DEFAULT_MIN_SCORE = 0.5  # raw cosine, used only when there are too few candidates for a relevance
MIN_POPULATION = 20


class MatchError(Exception):
    status = 404


def relevance(scores: np.ndarray) -> np.ndarray | None:
    """z-score of every similarity within its own population; None when the population is too small (or flat) to say."""
    if len(scores) < MIN_POPULATION or float(scores.std()) < 1e-9:
        return None
    return (scores - scores.mean()) / scores.std()


def _unit(v) -> np.ndarray:
    a = np.asarray(v, dtype=float)
    return a / max(float(np.linalg.norm(a)), 1e-12)


def _is_match(score: float, rel: float | None, min_relevance: float, min_score: float) -> bool:
    return rel >= min_relevance if rel is not None else score >= min_score


class RequirementMatcher:
    def __init__(self, results: ResultStore, purposes: ClassPurposeIndex | None):
        self.results, self.purposes = results, purposes

    def _need_purposes(self) -> ClassPurposeIndex:
        if self.purposes is None:
            raise MatchError("the class-purpose index is not configured")
        return self.purposes

    def _rank_classes(self, project_id: str, vec, *, limit: int, category: str | None, min_score: float, include_tests: bool) -> list[dict]:
        classes, m = self._need_purposes().matrix(project_id, exclude_categories=() if include_tests else ("test",))
        if not classes:
            return []
        sims = m @ _unit(vec)
        rel = relevance(sims)
        order = [i for i in np.argsort(-sims) if (category is None or classes[i]["category"] == category) and sims[i] >= min_score][:limit]
        return [{**classes[i], "score": round(float(sims[i]), 4), "relevance": None if rel is None else round(float(rel[i]), 2)} for i in order]

    # ---- requirement -> classes ------------------------------------------------------------------------
    def classes_for_requirement(self, project_id: str, run: AnalysisRun, ref: str, *, limit: int = 8, min_score: float = 0.0, category: str | None = None,
                                include_tests: bool = False) -> dict:
        """Classes whose purpose is closest to a requirement, matched with its stored embedding. Best match first, each with its cosine `score` and `relevance`."""
        index, low = self._need_purposes(), ref.lower()
        br = next((r for r in run.requirements if r.id.lower() == low or (r.external_id or "").lower() == low), None)
        if br is not None:
            vec = self.results.vector_of(run.run_id, br.id) or index.embedder.embed([f"{br.title}. {br.statement or br.description}"[:4000]])[0]
            what = {"id": br.id, "external_id": br.external_id, "title": br.title, "kind": "requirement"}
        else:
            raise MatchError(f"requirement '{ref}' not found")
        return {"requirement": what, "classes": self._rank_classes(project_id, vec, limit=limit, category=category, min_score=min_score, include_tests=include_tests)}

    # ---- class -> requirements -------------------------------------------------------------------------
    def requirements_for_class(self, project_id: str, name: str, path: str | None = None, *, limit: int = 8, min_score: float = 0.0) -> dict:
        """Requirements of the current backlog closest to a class's stored purpose vector (cosine `score` and `relevance` among all requirements)."""
        got = self._need_purposes().get(project_id, name, path)
        if got is None:
            raise MatchError(f"class '{name}' has no stored purpose (scan its repository first)")
        info, vec = got
        backlog = self.results.backlog_vectors(project_id)
        if not backlog:
            return {"class": info, "requirements": []}
        m = np.array([_unit(v) for _, v in backlog])
        sims = m @ _unit(vec)
        rel = relevance(sims)
        keep = ("id", "external_id", "title", "statement", "module", "sub_module", "moscow", "impact")
        out = [{**{k: backlog[i][0].get(k) for k in keep}, "priority": backlog[i][0].get("human_priority") or backlog[i][0].get("llm_priority"),
                "score": round(float(sims[i]), 4), "relevance": None if rel is None else round(float(rel[i]), 2)}
               for i in np.argsort(-sims) if sims[i] >= min_score][:limit]
        return {"class": info, "requirements": out}

    # ---- both ways: the traceability matrix -----------------------------------------------------------------
    def traceability(self, project_id: str, *, min_relevance: float = DEFAULT_MIN_RELEVANCE, min_score: float = DEFAULT_MIN_SCORE, per_requirement: int = 3,
                     include_tests: bool = False) -> dict:
        """For every requirement of the backlog its best classes; `covered` when the best one is a real match (relevance >= min_relevance, or cosine >= min_score for tiny projects)."""
        index = self._need_purposes()
        classes, m = index.matrix(project_id, exclude_categories=() if include_tests else ("test",))
        backlog = sorted(self.results.backlog_vectors(project_id), key=lambda x: x[0].get("id", ""))
        rows, matched = [], set()
        for payload, vec in backlog:
            sims = m @ _unit(vec) if len(classes) else np.zeros(0)
            rel = relevance(sims) if len(classes) else None
            top = [int(i) for i in np.argsort(-sims)[:per_requirement]] if len(classes) else []
            hits = [{**classes[i], "score": round(float(sims[i]), 4), "relevance": None if rel is None else round(float(rel[i]), 2),
                     "match": _is_match(float(sims[i]), None if rel is None else float(rel[i]), min_relevance, min_score)} for i in top]
            good = [h for h in hits if h["match"]]
            matched |= {(h["repository_id"], h["path"], h["name"]) for h in good}
            rows.append({"id": payload["id"], "external_id": payload.get("external_id"), "title": payload.get("title"),
                         "covered": bool(good), "best_score": hits[0]["score"] if hits else 0.0, "best_relevance": hits[0]["relevance"] if hits else None, "classes": hits})
        covered = [r for r in rows if r["covered"]]
        return {"min_relevance": min_relevance, "min_score": min_score, "requirements": rows,
                "summary": {"requirements": len(rows), "covered": len(covered), "uncovered": [r["id"] for r in rows if not r["covered"]], "classes": len(classes),
                            "classes_matched": len(matched), "coverage": round(len(covered) / len(rows), 3) if rows else 0.0}}
