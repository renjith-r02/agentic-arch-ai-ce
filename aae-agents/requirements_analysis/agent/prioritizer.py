"""Stage 2 of the requirements-analysis agent: rank a backlog (LLM first, rule-based fallback)."""
from __future__ import annotations

import logging
from collections.abc import Callable

from ..knowledge_store import KnowledgeStore
from . import prompts
from .llm import StructuredLLM
from .models import BusinessRequirement, PrioritizationResult
from .retrieval import PRIORITIZE_BUDGET_TOKENS, PRIORITIZE_QUERIES, format_context, retrieve

logger = logging.getLogger(__name__)

_MOSCOW_ORDER = {"Must": 0, "Should": 1, "Could": 2, "Wont": 3}
_QUADRANT_ORDER = {"quick_win": 0, "major_project": 1, "fill_in": 2, "hard_slog": 3}
_FALLBACK_PRIORITY = {"Must": "High", "Should": "Medium"}
_FALLBACK_RATIONALE = "Rule-based: MoSCoW + effort-impact quadrant + Wiegers score."
_FALLBACK_SUMMARY = "Rule-based fallback ordering (MoSCoW, quadrant, Wiegers score); LLM prioritisation failed."


def fallback_key(req: BusinessRequirement) -> tuple[int, int, float, str]:
    """Sort key of the rule-based ordering: MoSCoW, effort-impact quadrant, Wiegers score, id."""
    return (_MOSCOW_ORDER[req.moscow], _QUADRANT_ORDER[req.quadrant], -req.wiegers_score, req.id)


def _backlog_text(reqs: list[BusinessRequirement]) -> str:
    return "\n".join(
        f"- {s.id} | {s.title} | module={s.module}/{s.sub_module} | impact={s.impact} | "
        f"effort={s.effort_tokens} tokens ({s.effort}) | quadrant={s.quadrant} | moscow={s.moscow} | "
        f"W={s.wiegers_score}" for s in reqs)


class Prioritizer:
    """Assigns priority, MoSCoW, rank and rationale to a backlog; never loses the analysis on LLM failure."""

    def __init__(self, llm: StructuredLLM, knowledge: KnowledgeStore,
                 progress: Callable[[str], None] | None = None) -> None:
        self._llm = llm
        self._kb = knowledge
        self._log = progress or (lambda message: None)

    def prioritize(self, reqs: list[BusinessRequirement]) -> str:
        """Rank `reqs` in place (llm_priority / llm_rank / moscow / rationale) and return the summary.

        Imported requirements are already implemented: they are not prioritised, only numbered after the others.
        """
        imported = [s for s in reqs if s.imported]
        reqs = [s for s in reqs if not s.imported]
        for rank, req in enumerate(imported, len(reqs) + 1):
            req.llm_rank = rank
        if not reqs:
            return ""
        by_id = {s.id: s for s in reqs}
        ranked_ids, summary = self._ask_llm(reqs, by_id)
        missing = sorted((s for s in reqs if s.id not in ranked_ids), key=fallback_key)
        for req in missing:  # anything the LLM skipped goes after, ordered by rule-based score
            if not req.priority_rationale:
                req.llm_priority = _FALLBACK_PRIORITY.get(req.moscow, "Low")  # type: ignore[assignment] -- Level literal
                req.priority_rationale = _FALLBACK_RATIONALE
        for rank, req_id in enumerate(ranked_ids + [s.id for s in missing], 1):
            by_id[req_id].llm_rank = rank
        return summary

    def _ask_llm(self, reqs: list[BusinessRequirement], by_id: dict[str, BusinessRequirement]) -> tuple[list[str], str]:
        context, _ = format_context(retrieve(self._kb, "prioritise backlog", PRIORITIZE_QUERIES, per_query=2),
                                    PRIORITIZE_BUDGET_TOKENS)
        user = prompts.PRIORITIZE_USER.format(n=len(reqs), backlog=_backlog_text(reqs), context=context)
        try:
            result: PrioritizationResult = self._llm.generate(
                prompts.PRIORITIZE_SYSTEM, user, PrioritizationResult, "submit_prioritization",
                "Submit priority, MoSCoW, rank and rationale for every requirement.")
        except Exception as exc:  # noqa: BLE001 -- boundary: an LLM failure must not lose the analysis
            logger.warning("prioritisation LLM failed: %s", exc)
            self._log(f"prioritisation LLM failed ({exc}); using rule-based fallback")
            return [], _FALLBACK_SUMMARY
        seen: set[str] = set()
        ordered = []
        for item in sorted(result.items, key=lambda i: i.rank):
            if item.id in by_id and item.id not in seen:
                seen.add(item.id)
                ordered.append(item)
        for item in ordered:
            req = by_id[item.id]
            req.llm_priority, req.moscow, req.priority_rationale = item.priority, item.moscow, item.rationale
        return [item.id for item in ordered], result.summary
