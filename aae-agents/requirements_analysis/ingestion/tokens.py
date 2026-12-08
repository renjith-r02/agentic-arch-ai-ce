"""Cheap, dependency-free token estimator (English prose averages ~4 chars/token)."""
import math


def count_tokens(text: str) -> int:
    return math.ceil(len(text) / 4)
