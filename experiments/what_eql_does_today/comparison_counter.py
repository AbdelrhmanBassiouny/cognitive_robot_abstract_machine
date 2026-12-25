"""
Watches an evaluation and counts.
"""

from __future__ import annotations

from dataclasses import dataclass

from krrood.entity_query_language.evaluation_context import EvaluationObserver
from krrood.entity_query_language.operators.comparator import Comparator
from typing_extensions import Any


@dataclass(kw_only=True)
class ComparisonCounter(EvaluationObserver):
    """
    Counts the comparisons an evaluation makes.
    """

    counted: int = 0
    """
    How many so far.
    """

    def on_result_yielded(self, *, expression: Any, result: Any) -> None:
        if isinstance(expression, Comparator):
            self.counted += 1
