"""Moved to `requirements_analysis.repository_analysis.impact` (the repository analysis agent). Kept so existing imports keep working."""
from .repository_analysis.impact import *  # noqa: F401,F403
from .repository_analysis.impact import CodeContext, ComponentNote, EXPAND_TOP, ImpactAnalyzer, ImpactLLM, MAX_SEMANTIC, heuristic_risk  # noqa: F401
