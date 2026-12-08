"""
Classes whose instances may lack a part, so a pattern on that part has to tell an
owner holding the part apart from one holding ``None`` in its place.
"""

from __future__ import annotations

from dataclasses import dataclass

# %% an owner and the part it may lack


@dataclass(kw_only=True, eq=False)
class OptionalPart:
    """
    A part that its owner may or may not have.
    """

    size: float = 1.0
    """
    How large the part is, for patterns that constrain the part.
    """


@dataclass(kw_only=True, eq=False)
class OwnerOfAnOptionalPart:
    """
    An owner whose part is declared optional, of exactly the type a pattern on it names.
    """

    name: str
    """
    The name telling owners apart in test results.
    """

    part: OptionalPart | None = None
    """
    The part of the owner, or ``None`` when it has none.
    """
