"""
Values of which an attribute of a match pattern takes exactly one, for a model to weigh
against each other.
"""

from __future__ import annotations

from dataclasses import dataclass

from typing_extensions import Any


@dataclass(kw_only=True)
class AlternativeValues:
    """
    The values an attribute of a match pattern may take, of which it takes exactly one,
    such as the alternative structures of a collection.

    A model grounds such a pattern into a mixture over the patterns of each value; the
    pattern itself is never resolved into conditions.
    """

    values: tuple[Any, ...]
    """
    The values, each one the attribute could be assigned on its own.
    """
